import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import fake_server  # noqa: E402


@pytest.fixture
def env(tmp_path, monkeypatch):
    srv, url = fake_server.start()
    monkeypatch.setenv("LLM_BASE_URL", url)
    monkeypatch.setenv("CHAT_MODEL", "qwen/qwen3-8b")
    monkeypatch.setenv("EMBED_MODEL", "")
    monkeypatch.setenv("SIT_DATA_DIR", str(tmp_path))
    import importlib
    import config
    importlib.reload(config)
    yield url, tmp_path
    srv.shutdown()


def test_eval_questions_point_at_real_pages():
    from pypdf import PdfReader
    pages = {p.name: len(PdfReader(str(p)).pages) for p in (ROOT / "docs/demo").glob("*.pdf")}
    qs = [json.loads(l) for l in (ROOT / "eval/questions.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert sum(not q.get("out_of_scope") for q in qs) >= 30 and sum(bool(q.get("out_of_scope")) for q in qs) >= 10
    for q in qs:
        if not q.get("out_of_scope") and q.get("expect") != "clarify":
            assert q["expected_file"] in pages
            assert all(1 <= p <= pages[q["expected_file"]] for p in q["expected_pages"])


def test_ingest_reads_pages_and_drops_demo_footer(env):
    from ingest import build_index
    chunks, report = build_index(embed_model="")
    assert len(report) == 4 and all(r["pages"] > 0 for r in report)
    assert not any("FICTIONAL DEMO DOCUMENT" in c["text"] for c in chunks)
    led = [c for c in chunks if c["file"].startswith("Helio_HX400") and c["page"] == 6]
    assert led and "Flashing orange" in led[0]["text"]


def test_keyword_retrieval_meets_baseline(env):
    from eval_retrieval import evaluate
    _, s = evaluate(full=False, log=lambda *a: None)
    assert s["hitk"] >= 95 and s["hit1"] >= 75 and s["oos_refused"] >= 80


def test_postprocess_citations():
    from rag import postprocess
    hits = [{"doc": "Guide A", "file": "a.pdf", "page": 4, "text": "x", "score": .9, "source": "demo"},
            {"doc": "Guide B", "file": "b.pdf", "page": 2, "text": "y", "score": .8, "source": "demo"}]
    r = postprocess("ANSWER: Do this [S1]. And that [S1, S2]. Bogus [S9].", hits)
    assert r["type"] == "answer" and "[Guide A, p.4]" in r["text"] and "[Guide B, p.2]" in r["text"]
    assert "citation removed" in r["text"] and {c["page"] for c in r["citations"]} == {4, 2}
    assert postprocess("ANSWER: no cites here", hits)["refused_by"] == "citation check"
    for form in ("[Citation: S1]", "[Citation: S1, page 11]", "(S1)", "[Source 1]", "[S1, p.4]"):
        r = postprocess(f"ANSWER: Use Replace device.\n\n{form}", hits)
        assert r["type"] == "answer" and "[Guide A, p.4]" in r["text"], form
    assert postprocess("**CLARIFY:** Which model?", hits)["type"] == "clarify"
    assert postprocess("NOT_COVERED: nope", hits)["type"] == "refuse"


def test_respond_three_layers(env):
    from ingest import build_index
    from rag import Retriever, respond
    r = Retriever(build_index(embed_model="")[0])
    out = respond([{"role": "user", "content": "What's a good recipe for banana bread?"}], r)
    assert out["type"] == "refuse" and out["refused_by"] == "score gate"
    out = respond([{"role": "user", "content": "gateway network light is amber"}], r)
    assert out["type"] == "answer" and out["citations"] and "<think>" not in out["text"]
    out = respond([{"role": "user", "content": "How much does Helio pay for labor on warranty swaps?"}], r)
    assert out["type"] == "refuse"
    out = respond([{"role": "user", "content": "gateway network light is amber"}], r, doc="Northline PowerVault 10 Datasheet")
    assert all(h["doc"] == "Northline PowerVault 10 Datasheet" for h in out["sources"])


def test_embeddings_path_and_cache(env):
    from ingest import build_index
    from rag import Retriever
    chunks, _ = build_index(embed_model="text-embedding-nomic-embed-text-v1.5")
    assert "vector" in chunks[0] and (env[1] / "data" / "index.json").exists()
    r = Retriever(chunks, "text-embedding-nomic-embed-text-v1.5")
    assert r.mode.startswith("hybrid") and r.retrieve("gateway amber light")[0]["semantic_score"] is not None


def test_app_chat_upload_and_eval(env):
    port = 8898
    proc = subprocess.Popen([sys.executable, "src/app.py", "--no-browser", "--port", str(port)], cwd=ROOT,
                            env=os.environ.copy(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    base = f"http://127.0.0.1:{port}"

    def call(path, body=None, headers=None, raw=None):
        data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
        req = urllib.request.Request(base + path, data=data, headers=headers or {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read()
    try:
        for _ in range(50):
            try:
                html = call("/").decode()
                break
            except OSError:
                time.sleep(0.2)
        assert "Solar Install Troubleshooter" in html
        s = json.loads(call("/api/state"))
        assert s["server"] and len(s["docs"]) == 4 and s["chunks"] > 20
        r = json.loads(call("/api/chat", {"history": [{"role": "user", "content": "One of the micros on this job isn't right"}]}))
        assert r["type"] == "clarify"
        pdf = call("/pdf/demo/Helio_HX_Gateway_Install_Guide.pdf")
        assert pdf.startswith(b"%PDF")
        src = (ROOT / "docs/demo/Northline_PowerVault_10_Datasheet.pdf").read_bytes()
        call("/api/upload", raw=src, headers={"X-Filename": "My_Battery_Guide.pdf"})
        s = json.loads(call("/api/state"))
        assert any(d["source"] == "user" and d["file"] == "My_Battery_Guide.pdf" for d in s["docs"])
        call("/api/eval", {"full": False})
        for _ in range(100):
            j = json.loads(call("/api/job"))
            if not j["running"]:
                break
            time.sleep(0.1)
        assert j["error"] is None and j["summary"]["in_scope"] >= 30
    finally:
        try:
            call("/api/quit", {})
        except OSError:
            pass
        proc.wait(timeout=10)
