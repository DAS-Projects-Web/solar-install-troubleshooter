"""Desktop-style app: a local chat page for installers, plus document management and evaluation.

    python src/app.py            # opens http://127.0.0.1:8780 in your browser
    python src/app.py --no-browser --port 9000

This is also the entry point of the portable builds (Windows .exe, Linux AppImage).
Standard library plus `requests` and `pypdf`; it only listens on 127.0.0.1.
"""
import argparse
import json
import re
import threading
import time
import traceback
import webbrowser
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

import config
import discover
from eval_retrieval import evaluate, load_questions
from ingest import build_index, pdf_files
from llm import LLMError
from rag import Retriever, respond


def short_path(p):
    """Show a folder with the home directory as ~, so screenshots don't reveal the username."""
    p = Path(p)
    try:
        return str(Path("~") / p.relative_to(Path.home()))
    except ValueError:
        return str(p)


UI_FILE = config.RESOURCE_DIR / "src" / "ui.html"
MAX_UPLOAD = 60 * 1024 * 1024


class Index:
    """The search index, rebuilt only when documents or the embedding model change."""

    def __init__(self):
        self.lock = threading.Lock()
        self.key, self.retriever, self.report = None, None, []

    def _key(self):
        files = tuple((str(p), p.stat().st_mtime, p.stat().st_size) for p in pdf_files())
        return (config.EMBED_MODEL, config.USE_DEMO_DOCS, files)

    def get(self, log=print):
        with self.lock:
            key = self._key()
            if key != self.key or self.retriever is None:
                chunks, self.report = build_index(log=log)
                self.retriever = Retriever(chunks, config.EMBED_MODEL)
                self.key = key
            return self.retriever


INDEX = Index()


class Job:
    def __init__(self):
        self.lock = threading.Lock()
        self.running, self.stop = False, False
        self.rows, self.log, self.summary, self.error, self.total, self.full = [], [], None, None, 0, False

    def snapshot(self, since=0):
        with self.lock:
            return {"running": self.running, "rows": self.rows[since:], "count": len(self.rows), "total": self.total,
                    "summary": self.summary, "error": self.error, "log": self.log[-40:], "full": self.full}


JOB = Job()


def start_eval(full):
    JOB.running, JOB.stop, JOB.rows, JOB.log, JOB.summary, JOB.error = True, False, [], [], None, None
    JOB.full, JOB.total = full, len(load_questions())

    def on_row(row):
        with JOB.lock:
            JOB.rows.append(row)

    def work():
        try:
            if full and not config.CHAT_MODEL:
                raise SystemExit("Pick a chat model in Settings first.")
            rows, summary = evaluate(full, log=JOB.log.append, on_row=on_row, should_stop=lambda: JOB.stop)
            config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
            (config.RESULTS_DIR / ("eval_full.json" if full else "eval_retrieval.json")).write_text(
                json.dumps({"summary": summary, "rows": rows}, indent=2), encoding="utf-8")
            JOB.summary = summary
        except (InterruptedError, LLMError, SystemExit) as e:
            JOB.error = str(e)
        except Exception as e:
            JOB.error = f"{type(e).__name__}: {e}"
            JOB.log.append(traceback.format_exc())
        finally:
            JOB.running = False
    threading.Thread(target=work, daemon=True).start()


def last_eval():
    out = {}
    for name in ("eval_retrieval", "eval_full"):
        p = config.RESULTS_DIR / f"{name}.json"
        if p.exists():
            out[name] = json.loads(p.read_text(encoding="utf-8"))
    return out


def state(scan_url=None):
    url, chat_models, embed_models = discover.find_server(scan_url or config.BASE_URL)
    specs = discover.device_report()
    pick = discover.recommend(chat_models, embed_models, specs) if chat_models else {}
    try:
        r = INDEX.get()
        docs, index_error = INDEX.report, None
    except (LLMError, OSError) as e:
        r, docs, index_error = None, [], str(e)
    return {
        "specs": specs, "server": url, "chat_models": chat_models, "embed_models": embed_models, "suggested": pick,
        "config": {"base_url": config.BASE_URL, "chat": config.CHAT_MODEL, "embed": config.EMBED_MODEL,
                   "timeout": config.TIMEOUT, "min_score": config.MIN_SCORE,
                   "min_keyword_score": config.MIN_KEYWORD_SCORE, "use_demo_docs": config.USE_DEMO_DOCS},
        "docs": docs, "doc_names": r.docs() if r else [], "chunks": len(r.chunks) if r else 0,
        "search_mode": r.mode if r else "", "index_error": index_error,
        "user_docs_dir": short_path(config.USER_DOCS_DIR), "data_dir": short_path(config.DATA_DIR),
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _send(self, code, body, ctype="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _raw(self, limit=MAX_UPLOAD):
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit:
            raise ValueError("too large")
        return self.rfile.read(n)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            return self._send(200, UI_FILE.read_bytes(), "text/html; charset=utf-8")
        if u.path == "/api/state":
            return self._send(200, state())
        if u.path == "/api/job":
            since = int(dict(p.split("=") for p in u.query.split("&") if "=" in p).get("since", 0))
            return self._send(200, JOB.snapshot(since))
        if u.path == "/api/last_eval":
            return self._send(200, last_eval())
        m = re.match(r"^/pdf/(demo|user)/([^/]+\.pdf)$", u.path)
        if m:  # open a cited page: the browser's PDF viewer honours #page=N
            base = config.DEMO_DOCS_DIR if m.group(1) == "demo" else config.USER_DOCS_DIR
            target = (base / unquote(m.group(2))).resolve()
            if target.parent == base.resolve() and target.is_file():
                return self._send(200, target.read_bytes(), "application/pdf")
        self._send(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        if path == "/api/upload":
            name = unquote(self.headers.get("X-Filename", ""))
            name = re.sub(r"[^\w.\- ]", "_", name.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]).strip()
            if not name.lower().endswith(".pdf"):
                return self._send(400, {"error": "Only PDF files can be added."})
            try:
                data = self._raw()
            except ValueError:
                return self._send(413, {"error": "That file is too large (60 MB max)."})
            if not data.startswith(b"%PDF"):
                return self._send(400, {"error": "That doesn't look like a PDF."})
            config.USER_DOCS_DIR.mkdir(parents=True, exist_ok=True)
            (config.USER_DOCS_DIR / name).write_bytes(data)
            return self._send(200, {"ok": True, "file": name})
        try:
            body = json.loads(self._raw(2_000_000) or b"{}")
        except ValueError:
            return self._send(400, {"error": "bad JSON"})
        if path == "/api/scan":
            return self._send(200, state(body.get("url") or None))
        if path == "/api/settings":
            if not (body.get("base_url") and body.get("chat")):
                return self._send(400, {"error": "Choose a server and a chat model."})
            try:
                config.save({"LLM_BASE_URL": body["base_url"], "CHAT_MODEL": body["chat"],
                             "EMBED_MODEL": body.get("embed") or "", "LLM_TIMEOUT": int(body.get("timeout") or 600),
                             "MIN_SCORE": float(body.get("min_score", config.MIN_SCORE)),
                             "MIN_KEYWORD_SCORE": float(body.get("min_keyword_score", config.MIN_KEYWORD_SCORE))})
            except (TypeError, ValueError):
                return self._send(400, {"error": "Timeout and thresholds must be numbers."})
            return self._send(200, {"ok": True})
        if path == "/api/docs":
            if "use_demo_docs" in body:
                config.save({"USE_DEMO_DOCS": "1" if body["use_demo_docs"] else "0"})
            if body.get("remove"):
                target = (config.USER_DOCS_DIR / body["remove"]).resolve()
                if target.parent == config.USER_DOCS_DIR.resolve() and target.is_file():
                    target.unlink()
            return self._send(200, {"ok": True})
        if path == "/api/chat":
            history = [m for m in body.get("history", []) if m.get("role") in ("user", "assistant")]
            if not history or history[-1]["role"] != "user":
                return self._send(400, {"error": "Send a message first."})
            if not config.CHAT_MODEL:
                return self._send(400, {"error": "No chat model selected. Open Settings and pick one from LM Studio."})
            try:
                r = INDEX.get()
                if not r.chunks:
                    return self._send(400, {"error": "No documents loaded. Add PDFs on the Documents tab."})
                return self._send(200, respond(history, r, doc=body.get("doc") or None))
            except LLMError as e:
                return self._send(502, {"error": str(e)})
        if path == "/api/eval":
            if JOB.running:
                return self._send(409, {"error": "An evaluation is already running."})
            start_eval(bool(body.get("full")))
            return self._send(200, {"ok": True})
        if path == "/api/stop":
            JOB.stop = True
            return self._send(200, {"ok": True})
        if path == "/api/quit":
            JOB.stop = True
            self._send(200, {"ok": True})
            threading.Thread(target=self.server.shutdown, daemon=True).start()
            return
        self._send(404, {"error": "not found"})


def main():
    ap = argparse.ArgumentParser(description="Solar Install Troubleshooter app")
    ap.add_argument("--port", type=int, default=8780)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()
    server = None
    for port in range(args.port, args.port + 20):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    if server is None:
        raise SystemExit("No free port found.")
    url = f"http://127.0.0.1:{server.server_port}"
    print(f"Solar Install Troubleshooter is running at {url}")
    print(f"Settings, your PDFs and results are saved in {config.DATA_DIR}")
    print("Close this window (or press Ctrl+C) to quit.")
    if not args.no_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
