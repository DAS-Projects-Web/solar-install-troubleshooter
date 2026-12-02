"""All the knobs in one place.

How settings are chosen, highest priority first:
  1. Environment variables, or a .env file in the data folder (written by the app's Settings panel)
  2. Auto-detection: find LM Studio (or Ollama) on localhost, read this machine's specs,
     and pick a chat model and (if there is one) an embedding model.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FROZEN = getattr(sys, "frozen", False)  # True inside the portable app (PyInstaller build)
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", ROOT))   # bundled read-only files
DATA_DIR = Path(os.getenv("SIT_DATA_DIR") or (Path.home() / "SolarTroubleshooter" if FROZEN else ROOT))

for _stream in (sys.stdout, sys.stderr):  # never crash on an emoji in a Windows console
    try:
        _stream.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass

ENV_PATH = DATA_DIR / ".env"


def _load_dotenv(path=ENV_PATH):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.split(" #", 1)[0].strip().strip('"').strip("'"))


_load_dotenv()

# Built-in FICTIONAL demo manuals (shipped with the app) + your own public PDFs (added in the app,
# or copied into <data folder>/docs). See docs/SOURCES.md.
DEMO_DOCS_DIR = RESOURCE_DIR / "docs" / "demo"
USER_DOCS_DIR = DATA_DIR / "docs" / "user"
USE_DEMO_DOCS = os.getenv("USE_DEMO_DOCS", "1") != "0"
INDEX_PATH = DATA_DIR / "data" / "index.json"
EVAL_PATH = RESOURCE_DIR / "eval" / "questions.jsonl"
RESULTS_DIR = DATA_DIR / "results"

CHUNK_CHARS = 1000      # about 200-250 words per chunk
CHUNK_OVERLAP = 200     # repeat a little text between chunks so steps aren't cut in half
TOP_K = 5
MAX_CLARIFYING_QUESTIONS = 2
API_KEY = os.getenv("LLM_API_KEY", "lm-studio")


def _auto():
    import discover
    url, chat_models, embed_models = discover.find_server(os.getenv("LLM_BASE_URL"))
    pick = discover.recommend(chat_models, embed_models, discover.device_report()) if chat_models else {}
    return {"base_url": url, **pick}


_auto_cfg = _auto() if not (os.getenv("CHAT_MODEL") and os.getenv("LLM_BASE_URL")) else {}

BASE_URL = os.getenv("LLM_BASE_URL") or _auto_cfg.get("base_url") or "http://localhost:1234/v1"
CHAT_MODEL = os.getenv("CHAT_MODEL") or _auto_cfg.get("chat") or ""
EMBED_MODEL = os.getenv("EMBED_MODEL", _auto_cfg.get("embed") or "")  # empty = keyword search only
TIMEOUT = int(os.getenv("LLM_TIMEOUT") or _auto_cfg.get("timeout") or 600)

# If the best match scores below these, refuse before the model even runs (with embeddings, both must
# pass). Tuned with src/eval_retrieval.py; see the README for the real-run numbers.
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.55"))                  # cosine similarity (embeddings)
MIN_KEYWORD_SCORE = float(os.getenv("MIN_KEYWORD_SCORE", "0.3"))    # keyword match strength (no embeddings)

# nomic-embed-text (bundled with LM Studio) expects these prefixes; other models ignore them harmlessly.
EMBED_DOC_PREFIX = os.getenv("EMBED_DOC_PREFIX", "search_document: ")
EMBED_QUERY_PREFIX = os.getenv("EMBED_QUERY_PREFIX", "search_query: ")


def save(values):
    """Persist settings to the .env file and apply them to this running process."""
    current = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                current[k.strip()] = v.strip()
    current.update({k: str(v) for k, v in values.items()})
    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    ENV_PATH.write_text("# Saved by the Solar Install Troubleshooter app. Edit freely.\n"
                        + "".join(f"{k}={v}\n" for k, v in current.items()), encoding="utf-8")
    g = globals()
    mapping = {"LLM_BASE_URL": ("BASE_URL", str), "CHAT_MODEL": ("CHAT_MODEL", str),
               "EMBED_MODEL": ("EMBED_MODEL", str), "LLM_TIMEOUT": ("TIMEOUT", int),
               "MIN_SCORE": ("MIN_SCORE", float), "MIN_KEYWORD_SCORE": ("MIN_KEYWORD_SCORE", float),
               "USE_DEMO_DOCS": ("USE_DEMO_DOCS", lambda v: str(v) != "0")}
    for k, v in values.items():
        if k in mapping:
            name, cast = mapping[k]
            g[name] = cast(v)
