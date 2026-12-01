"""Read every PDF (built-in demo manuals + your own), split pages into chunks, embed them, cache to disk.

Usage: python src/ingest.py          (re-runs automatically from the app when documents change)
"""
import hashlib
import json
import re
from pathlib import Path

from pypdf import PdfReader

import config
from llm import embed


def pdf_files():
    files = []
    if config.USE_DEMO_DOCS:
        files += sorted(config.DEMO_DOCS_DIR.glob("*.pdf"))
    if config.USER_DOCS_DIR.exists():
        files += sorted(config.USER_DOCS_DIR.glob("*.pdf"))
    return files


def doc_name(path):
    """Helio_HX400_Microinverter_Manual.pdf -> 'Helio HX400 Microinverter Manual' (shown in citations)."""
    return re.sub(r"\s+", " ", Path(path).stem.replace("_", " ").replace("-", " ")).strip()


def pdf_pages(path):
    reader = PdfReader(str(path))
    for number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r".*FICTIONAL DEMO DOCUMENT.*\n?", "", text)  # drop the demo footer line
        text = re.sub(r"(?m)^\s*Page \d+\s*$\n?", "", text)            # and bare page-number lines
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if len(text) > 40:  # skip blank/cover-only pages
            yield number, text


def chunk_text(text, size=None, overlap=None):
    size, overlap = size or config.CHUNK_CHARS, overlap or config.CHUNK_OVERLAP
    if len(text) <= size:
        return [text]
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):  # try to end on a sentence or line break
            cut = max(text.rfind(". ", start, end), text.rfind("\n", start, end))
            if cut > start + size // 2:
                end = cut + 1
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = end - overlap
    return chunks


def extract(files=None, log=print):
    chunks, report = [], []
    for pdf in files if files is not None else pdf_files():
        try:
            pages = list(pdf_pages(pdf))
        except Exception as e:  # a broken or encrypted PDF shouldn't stop the others
            log(f"Skipped {pdf.name}: {e}")
            report.append({"file": pdf.name, "pages": 0, "error": str(e)})
            continue
        for page, text in pages:
            for piece in chunk_text(text):
                chunks.append({"doc": doc_name(pdf), "file": pdf.name, "page": page, "text": piece,
                               "source": "demo" if pdf.parent == config.DEMO_DOCS_DIR else "user"})
        report.append({"file": pdf.name, "doc": doc_name(pdf), "pages": len(pages),
                       "source": "demo" if pdf.parent == config.DEMO_DOCS_DIR else "user",
                       "error": None if pages else "no text found (scanned PDF? needs OCR)"})
    return chunks, report


def build_index(embed_model=None, log=print, force=False):
    """Return (chunks, report). Vectors are added when an embedding model is set; cached by content hash."""
    model = config.EMBED_MODEL if embed_model is None else embed_model
    chunks, report = extract(log=log)
    if not chunks:
        return chunks, report
    if not model:
        return chunks, report
    fp = hashlib.sha256((model + json.dumps([[c["file"], c["page"], c["text"]] for c in chunks])).encode()).hexdigest()
    path = Path(config.INDEX_PATH)
    if path.exists() and not force:
        cached = json.loads(path.read_text(encoding="utf-8"))
        if cached.get("fingerprint") == fp:
            return cached["chunks"], report
    log(f"Embedding {len(chunks)} chunks with {model} (one time, cached afterwards)...")
    texts = [config.EMBED_DOC_PREFIX + f"{c['doc']} p.{c['page']}\n{c['text']}" for c in chunks]
    for c, v in zip(chunks, embed(texts, model, config.BASE_URL, config.API_KEY, config.TIMEOUT)):
        c["vector"] = v
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"fingerprint": fp, "embed_model": model, "chunks": chunks}), encoding="utf-8")
    return chunks, report


if __name__ == "__main__":
    chunks, report = build_index()
    for r in report:
        print(f"{r['file']}: {r['pages']} pages" + (f"  ({r['error']})" if r.get("error") else ""))
    print(f"{len(chunks)} chunks" + (f", embedded with {config.EMBED_MODEL}" if config.EMBED_MODEL else ", keyword search only"))
