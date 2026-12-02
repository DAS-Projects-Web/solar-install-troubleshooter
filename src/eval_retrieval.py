"""Measure retrieval and refusal quality.

eval/questions.jsonl lines look like:
  {"q": "...", "expected_file": "guide.pdf", "expected_pages": [12, 13]}
  {"q": "...", "out_of_scope": true}

Usage: python src/eval_retrieval.py            (retrieval + score gate only: fast, no chat model)
       python src/eval_retrieval.py --full     (also runs the chat model on every question)
"""
import json
import sys
import time

import config
from ingest import build_index
from rag import Retriever, respond


def load_questions(path=None):
    return [json.loads(l) for l in open(path or config.EVAL_PATH, encoding="utf-8") if l.strip()]


def evaluate(full=False, log=print, on_row=None, should_stop=lambda: False):
    chunks, _ = build_index(log=log)
    r = Retriever(chunks, config.EMBED_MODEL)
    rows = []
    for item in load_questions():
        if should_stop():
            raise InterruptedError("Stopped.")
        t0 = time.time()
        hits = r.retrieve(item["q"])
        top = hits[0]["score"] if hits else 0
        if item.get("expect") == "clarify":  # vague openers: only meaningful with the model
            if full:
                res = respond([{"role": "user", "content": item["q"]}], r)
                rows.append({"q": item["q"], "vague": True, "oos": False, "type": res["type"], "answer": res["text"],
                             "top_score": top, "top_hit": "", "latency_s": round(time.time() - t0, 1)})
                log(f"VAG  -> {res['type']}  {item['q'][:60]}")
                if on_row:
                    on_row(rows[-1])
            continue
        row = {"q": item["q"], "top_score": top, "oos": bool(item.get("out_of_scope")),
               "top_hit": f"{hits[0]['doc']} p.{hits[0]['page']}" if hits else ""}
        if row["oos"]:
            row["refused"] = r.is_weak(hits)
        else:
            found = [(h["file"], h["page"]) for h in hits]
            good = {(item["expected_file"], p) for p in item["expected_pages"]}
            row["hit1"] = bool(found) and found[0] in good
            row["hitk"] = any(f in good for f in found)
            row["gated"] = r.is_weak(hits)
        if full:
            res = respond([{"role": "user", "content": item["q"]}], r)
            row["type"], row["answer"] = res["type"], res["text"]
            row["refused_by"] = res.get("refused_by")
            if row["oos"]:
                row["refused"] = res["type"] == "refuse"
            row["citations"] = [f"{c['doc']} p.{c['page']}" for c in res.get("citations", [])]
            if not row["oos"] and res.get("citations"):
                good = {(item["expected_file"], p) for p in item["expected_pages"]}
                row["cited_expected"] = any((c["file"], c["page"]) in good for c in res["citations"])
        row["latency_s"] = round(time.time() - t0, 1)
        rows.append(row)
        log(("OOS " if row["oos"] else "IN  ") + f"top={top:.3f} "
            + (f"refused={row['refused']}" if row["oos"] else f"hit@1={row['hit1']} hit@{config.TOP_K}={row['hitk']}")
            + (f" -> {row['type']}" if full else "") + f"  {item['q'][:60]}")
        if on_row:
            on_row(row)
    return rows, summarize(rows, r, full)


def summarize(rows, r, full):
    vague = [x for x in rows if x.get("vague")]
    rows = [x for x in rows if not x.get("vague")]
    ins = [x for x in rows if not x["oos"]]
    oos = [x for x in rows if x["oos"]]
    pct = lambda a, b: round(100 * a / b) if b else None  # noqa: E731
    s = {"in_scope": len(ins), "out_of_scope": len(oos), "mode": r.mode, "min_score": r.min_score(),
         "embed_model": r.embed_model, "chat_model": config.CHAT_MODEL if full else "", "full": full,
         "hit1": pct(sum(x["hit1"] for x in ins), len(ins)), "hitk": pct(sum(x["hitk"] for x in ins), len(ins)),
         "top_k": config.TOP_K, "oos_refused": pct(sum(x["refused"] for x in oos), len(oos)),
         "gate_false_refusals": sum(x.get("gated", False) for x in ins),
         "in_scores": sorted(x["top_score"] for x in ins), "oos_scores": sorted(x["top_score"] for x in oos)}
    if full:
        s["false_refusals"] = pct(sum(x["type"] == "refuse" for x in ins), len(ins))
        s["clarify_rate"] = pct(sum(x["type"] == "clarify" for x in ins), len(ins))
        s["vague"] = len(vague)
        s["vague_clarified"] = pct(sum(x["type"] == "clarify" for x in vague), len(vague))
        answered = [x for x in ins if x["type"] == "answer"]
        s["answered"] = pct(len(answered), len(ins))
        s["cited_expected_page"] = pct(sum(bool(x.get("cited_expected")) for x in answered), len(answered))
        s["avg_latency_s"] = round(sum(x["latency_s"] for x in rows) / len(rows), 1) if rows else None
    return s


def main():
    full = "--full" in sys.argv
    rows, s = evaluate(full)
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (config.RESULTS_DIR / ("eval_full.json" if full else "eval_retrieval.json")).write_text(
        json.dumps({"summary": s, "rows": rows}, indent=2), encoding="utf-8")
    print(f"\nSearch: {s['mode']}  (gate: refuse below {s['min_score']})")
    print(f"In-scope questions: {s['in_scope']}  hit@1 {s['hit1']}%  hit@{s['top_k']} {s['hitk']}%")
    print(f"Out-of-scope questions: {s['out_of_scope']}  correctly refused {s['oos_refused']}%")
    if full:
        print(f"In-scope wrongly refused: {s['false_refusals']}%   clarified first: {s['clarify_rate']}%")
        print(f"Answers citing the expected page: {s['cited_expected_page']}%   avg latency {s['avg_latency_s']}s")
        print(f"Vague openers answered with a clarifying question: {s['vague_clarified']}% of {s['vague']}")
    print(f"In-scope top scores:     {s['in_scores'][:5]} ... lowest first")
    print(f"Out-of-scope top scores: {s['oos_scores'][-5:]} ... highest last")


if __name__ == "__main__":
    main()
