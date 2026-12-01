"""A fake OpenAI-compatible server for offline tests (and UI checks). Its answers are NOT a real model's.

Mimics LM Studio's model listing and answers the troubleshooter prompt with simple rules:
CLARIFY for vague questions, NOT_COVERED for permits/pricing, otherwise an ANSWER citing [S1].
"""
import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODELS = [("qwen/qwen3-8b", "llm"), ("text-embedding-nomic-embed-text-v1.5", "embeddings")]


def answer(messages):
    user = messages[-1]["content"].lower()
    sources = messages[0]["content"].split("SOURCES:", 1)[-1]
    first = re.search(r"\[S1\] (.+?), page (\d+)\n(.+)", sources)
    if "isn't right" in user or "not working" in user:
        return "CLARIFY: What color is the LED on that microinverter, and does it show in the app?"
    if any(w in user for w in ("labor", "permit", "price")):
        return "NOT_COVERED: The documents don't cover that. Please contact the manufacturer."
    fact = first.group(3)[:160] if first else "See the manual."
    return f"**ANSWER:** Here's what the manual says.\n1. {fact} [S1]\n2. Follow the safety steps before servicing [S1, S2]."


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, code, obj):
        out = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(out)

    def do_GET(self):
        if self.path.endswith("/v1/models"):
            return self._json(200, {"data": [{"id": m} for m, _ in MODELS]})
        if self.path.endswith("/api/v0/models"):
            return self._json(200, {"data": [{"id": m, "type": t} for m, t in MODELS]})
        self._json(404, {})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path.endswith("/embeddings"):
            vecs = []
            for i, text in enumerate(body["input"]):
                v = [0.0] * 64
                for w in re.findall(r"[a-z]+", text.lower()):
                    v[sum(map(ord, w)) % 64] += 1.0
                vecs.append({"index": i, "embedding": v})
            return self._json(200, {"data": vecs})
        text = "<think>checking sources</think>" + answer(body["messages"])
        self._json(200, {"choices": [{"message": {"role": "assistant", "content": text}}]})


def start(port=0):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f"http://127.0.0.1:{srv.server_port}/v1"


if __name__ == "__main__":
    import sys
    import time
    s, url = start(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    print(url, flush=True)
    while True:
        time.sleep(3600)
