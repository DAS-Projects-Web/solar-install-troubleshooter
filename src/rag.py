"""Retrieval + answer logic for the solar install troubleshooter.

Three layers stop guessing:
  1. Score gate: if nothing in the manuals is a close match, refuse before the model runs.
  2. The model's own NOT_COVERED option, for questions that slip past the gate.
  3. Citation check: an ANSWER with no valid citation is replaced by pointers to the best pages.
"""
import re
import time

import config
from llm import chat, embed
from retrieval import KeywordIndex, hybrid_search, tokenize

SYSTEM_PROMPT = """You are a senior technical support specialist helping licensed solar installers
troubleshoot equipment in the field. You answer ONLY from the numbered SOURCES provided
(excerpts of manufacturer installation manuals and datasheets).

How to respond. Start your reply with exactly one of these tags:
ANSWER: (the default, use it most of the time) Give numbered troubleshooting steps or the exact
  fact. Put a citation like [S2] after every step or fact. Only use facts that appear in the
  sources. If a step involves opening equipment or working on energized conductors, remind them
  to follow the manual's safety and de-energizing steps.
CLARIFY: (rare) Use ONLY if the question is too vague to pick a starting point, for example
  "it's not working" with no symptom or product. Ask ONE short question, like a phone support agent would.
  Never clarify when the question names a symptom, an LED/light color, an error code, or asks for a spec.
NOT_COVERED: The sources do not contain the answer. Say so in one or two sentences and suggest
  contacting the manufacturer's technical support. Do not guess.

Examples of the right tag:
- "What is the max DC input voltage?" -> ANSWER (spec lookup)
- "Status light is blinking orange" -> ANSWER (names the symptom)
- "System isn't working" -> CLARIFY (no symptom given)
- "What size breaker does the city require?" -> NOT_COVERED (if no source says)

Never invent part numbers, voltages, torque values, LED meanings, or settings.
Never suggest bypassing safety devices, rapid shutdown, or code requirements."""

WEAK_MATCH_NOTE = ("\nThe installer's message matched the sources only weakly. If it is too vague to act on, "
                   "use CLARIFY. If the sources don't answer it, use NOT_COVERED. Do not guess.")
GENERIC_WORDS = {"manual", "guide", "install", "installation", "datasheet", "system", "power", "quick", "reference"}
EQUIPMENT_ALIASES = {"micro", "microinverter", "inverter", "gateway", "battery", "module", "panel", "array", "string"}

# Field slang -> the words the manuals use, so keyword search still matches.
SLANG = [(r"\bmicros?\b", "microinverter"), (r"\bwi-?fi\b", "wifi wi-fi"), (r"\bbatt\b", "battery"),
         (r"\bgw\b", "gateway"), (r"\bcts?\b", "current transformer CT")]


def expand_query(text):
    for pattern, repl in SLANG:
        text = re.sub(pattern, lambda m: f"{m.group(0)} {repl}", text, flags=re.I)
    return text


REFUSAL = ("I couldn't find this in the installation documents I have loaded, so I won't guess. "
           "Please check with the manufacturer's technical support.")


class Retriever:
    def __init__(self, chunks, embed_model=""):
        self.chunks = chunks
        self.embed_model = embed_model if chunks and "vector" in chunks[0] else ""
        self.keyword = KeywordIndex([f"{c['doc']}\n{c['text']}" for c in chunks])

    @property
    def mode(self):
        return "hybrid (keywords + embeddings)" if self.embed_model else "keyword search"

    def is_weak(self, hits):
        """True when the best passages are a poor match. With embeddings BOTH signals must pass:
        in the first real run, nomic-embed-text gave off-topic questions cosine scores (0.55-0.69)
        overlapping real ones (0.64+), while keyword coverage still separated them."""
        if not hits:
            return True
        keyword = max(h["keyword_score"] for h in hits)
        if self.embed_model:
            return hits[0]["score"] < config.MIN_SCORE or keyword < config.MIN_KEYWORD_SCORE
        return keyword < config.MIN_KEYWORD_SCORE

    def min_score(self):
        return config.MIN_SCORE if self.embed_model else config.MIN_KEYWORD_SCORE

    def equipment_words(self):
        """Product words from the loaded document names (plus common field slang like 'micro')."""
        names = " ".join(re.sub(r"([a-z])(\d)", r"\1 \2", d, flags=re.I) for d in self.docs())  # HX400 -> HX 400
        words = {w for w in tokenize(names) if not w.isdigit()} - set(tokenize(" ".join(GENERIC_WORDS)))
        return words | set(tokenize(" ".join(EQUIPMENT_ALIASES)))

    def mentions_equipment(self, text):
        return bool(set(tokenize(text)) & self.equipment_words())

    def docs(self):
        return sorted({c["doc"] for c in self.chunks})

    def retrieve(self, query, k=None, doc=None):
        query = expand_query(query)
        qvec = None
        if self.embed_model:
            qvec = embed([config.EMBED_QUERY_PREFIX + query], self.embed_model, config.BASE_URL,
                         config.API_KEY, config.TIMEOUT)[0]
        if doc:  # "model filter": only search one document
            idx = [i for i, c in enumerate(self.chunks) if c["doc"] == doc]
            sub = [self.chunks[i] for i in idx]
            return hybrid_search(query, sub, KeywordIndex([f"{c['doc']}\n{c['text']}" for c in sub]),
                                 qvec, k=k or config.TOP_K, metric="coverage")
        return hybrid_search(query, self.chunks, self.keyword, qvec, k=k or config.TOP_K, metric="coverage")


def respond(history, retriever, doc=None):
    """history = list of {"role": "user"|"assistant", "content": str, "type"?: str}; last item is the user.

    Returns {"type": "answer"|"clarify"|"refuse", "text": str, "sources": [...], "gate": {...}}.
    """
    t0 = time.time()
    # Search with the recent user turns so follow-up answers ("it's blinking red") keep context.
    recent_user = [m["content"] for m in history if m["role"] == "user"][-3:]
    hits = retriever.retrieve(" ".join(recent_user), doc=doc)
    top = hits[0]["score"] if hits else 0
    keyword = max((h["keyword_score"] for h in hits), default=0)
    gate = {"top_score": top, "min_score": retriever.min_score(), "mode": retriever.mode,
            "keyword_score": keyword, "min_keyword_score": config.MIN_KEYWORD_SCORE}

    asked = sum(1 for m in history if m.get("type") == "clarify")
    weak = retriever.is_weak(hits)
    # A weak match that still names equipment we have manuals for ("one of the micros isn't right")
    # goes to the model so it can ask a clarifying question, like a phone agent would. Anything
    # else that scores low is refused before the model runs.
    if weak and not (hits and asked < config.MAX_CLARIFYING_QUESTIONS and retriever.mentions_equipment(recent_user[-1])):
        return {"type": "refuse", "text": REFUSAL, "sources": hits, "gate": {**gate, "passed": False},
                "latency_s": round(time.time() - t0, 1), "refused_by": "score gate"}

    sources = "\n\n".join(f"[S{i}] {h['doc']}, page {h['page']}\n{h['text']}" for i, h in enumerate(hits, 1))
    extra = (WEAK_MATCH_NOTE if weak else "") + ("\nYou have already asked enough clarifying questions. Do NOT use CLARIFY now."
             if asked >= config.MAX_CLARIFYING_QUESTIONS else "")
    messages = [{"role": "system", "content": SYSTEM_PROMPT + extra + "\n\nSOURCES:\n" + sources}]
    messages += [{"role": m["role"], "content": m["content"]} for m in history[-8:]]
    raw = chat(messages, model=config.CHAT_MODEL, base_url=config.BASE_URL, api_key=config.API_KEY,
               temperature=0.1, timeout=config.TIMEOUT)
    out = postprocess(raw, hits)
    out.update(gate={**gate, "passed": not weak, "weak_match": weak}, latency_s=round(time.time() - t0, 1))
    return out


def postprocess(raw, hits):
    tag_match = re.match(r"\s*\**\s*(CLARIFY|ANSWER|NOT_COVERED)\s*\**\s*:?\s*\**\s*", raw)
    tag = tag_match.group(1) if tag_match else "ANSWER"
    text = raw[tag_match.end():].strip() if tag_match else raw.strip()

    if tag == "CLARIFY":
        return {"type": "clarify", "text": text, "sources": hits}
    if tag == "NOT_COVERED":
        return {"type": "refuse", "text": text, "sources": hits, "refused_by": "model (NOT_COVERED)"}

    # Every [S#] must point at a source we actually provided. Normalize the forms small models use:
    # (S1), [Source 1], [S1, p.6], [S1, S3] -> [S1] / [S1][S3].
    text = re.sub(r"[\[(]\s*Source\s*(\d+)\s*[\])]", r"[S\1]", text, flags=re.I)
    text = re.sub(r"\(\s*(S\d+)\s*\)", r"[\1]", text)
    text = re.sub(r"\[\s*(S\d+)\s*,\s*(?:p\.?|page)\s*\d+\s*\]", r"[\1]", text, flags=re.I)
    text = re.sub(r"\[\s*(S\d+(?:\s*,\s*S\d+)+)\s*\]",
                  lambda m: "".join(f"[{s.strip()}]" for s in m.group(1).split(",")), text)
    cited = sorted({int(n) for n in re.findall(r"\[S(\d+)\]", text)})
    valid = [n for n in cited if 1 <= n <= len(hits)]
    if not valid:
        return {"type": "refuse", "sources": hits, "refused_by": "citation check",
                "text": "I found related documents but couldn't produce an answer I can back up "
                        "with a citation. Here is where to look: "
                        + "; ".join(f"{h['doc']} p.{h['page']}" for h in hits[:3])}
    citations = []
    for n in valid:  # [S2] -> {{cite:2}} placeholder the UI turns into a link to the exact page
        h = hits[n - 1]
        text = text.replace(f"[S{n}]", f"[{h['doc']}, p.{h['page']}]")
        citations.append({"n": n, "doc": h["doc"], "file": h["file"], "page": h["page"], "source": h.get("source")})
    text = re.sub(r"\[S\d+\]", "[citation removed: not in sources]", text)
    return {"type": "answer", "text": text, "sources": [hits[n - 1] for n in valid], "citations": citations}
