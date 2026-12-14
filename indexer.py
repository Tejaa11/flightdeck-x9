"""Verify the assignment corpus, chunk its clauses, and persist Nomic vectors."""
import hashlib
import json
import os
import re
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener

import chromadb
from chromadb.config import Settings
from dotenv import load_dotenv
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
MANUAL = ROOT / "data/aerovantage_x9_drone_manual_50p.pdf"
DIGEST = "231ddba4668ab657db79b9a992c1d0fe70036296989c2e128356d37d807114eb"
EMBED = os.getenv("EMBED_MODEL", "nomic-embed-text:v1.5")
CHAT = os.getenv("CHAT_MODEL", "qwen2.5:3b")
PORT = int(os.getenv("OLLAMA_PORT", "11434"))
SCHEMA = "clause-pairs-v1"


def ollama(endpoint, **data):
    """Skip proxy settings for all local model calls."""
    url = f"http://127.0.0.1:{PORT}/api/{endpoint}"
    request = Request(url, json.dumps(data).encode(), {"Content-Type": "application/json"})
    try:
        with build_opener(ProxyHandler({})).open(request, timeout=120) as response:
            return json.load(response)
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"Check Ollama and installed model {data['model']}: {exc}") from exc


def embed(texts, *, query=False):
    prefix = "search_query: " if query else "search_document: "
    return ollama("embed", model=EMBED, input=[prefix + t for t in texts],
                  truncate=False)["embeddings"]


def verify():
    if not MANUAL.is_file():
        raise FileNotFoundError(f"Place the assigned manual at {MANUAL}")
    if hashlib.sha256(MANUAL.read_bytes()).hexdigest() != DIGEST:
        raise ValueError("PDF checksum mismatch. Use the original Project 3 file.")


def sections(raw):
    """Separate printed headings from prose without trusting the running module title."""
    body = re.split(r"={10,}\n", raw, maxsplit=1)[1]
    body = re.split(r"\nPage \d+ of \d+ \|", body)[0].strip()
    if body.startswith("SECTION "):
        heading, body = body.split("\n", 1)
        main, _, note = body.partition("Operational Compliance Note")
        yield heading, main
        if note:
            yield "Operational Compliance Note", note
    else:
        for block in re.split(r"\n(?=\d+\. )", body):
            title, prose = block.split(")\n", 1)
            yield " ".join(title.split()) + ")", prose


def chunks():
    pages = PdfReader(MANUAL).pages
    if len(pages) != 50:
        raise ValueError("Expected a 50-page manual")
    for number, page in enumerate(pages, 1):
        raw = page.extract_text()
        if f"Document Page {number} of 50" not in raw:
            raise ValueError(f"Page label mismatch on page {number}")
        for section, (title, prose) in enumerate(sections(raw), 1):
            units = []
            for block in re.split(r"\n- ", prose.strip()):
                line = " ".join(block.split())
                units.extend(re.split(r"(?<=[.!?]) (?=[A-Z])", line))
            # Keep a sentence of overlap. Never join two pages or two sections.
            for pos in range(max(1, len(units) - 1)):
                passage = "\n".join(units[pos:pos + 2])
                ident = f"p{number:02d}-s{section}-{pos + 1}"
                yield ident, passage, {"page": number, "heading": title}


class Index:
    def __init__(self, directory=ROOT / ".chroma"):
        verify()
        key = hashlib.sha256(f"{SCHEMA}:{DIGEST}:{EMBED}".encode()).hexdigest()[:16]
        self.client = chromadb.PersistentClient(
            path=str(directory), settings=Settings(anonymized_telemetry=False)
        )
        self.collection = self.client.get_or_create_collection(
            name=f"x9-{key}", embedding_function=None, metadata={"hnsw:space": "cosine"}
        )
        self.reused = self.collection.count() == self.collection.metadata.get("completed", -1)
        if not self.reused:
            rows = list(chunks())
            for start in range(0, len(rows), 16):
                ids, docs, meta = zip(*rows[start:start + 16])
                vectors = embed([m["heading"] + "\n" + d for d, m in zip(docs, meta)])
                self.collection.upsert(ids=list(ids), documents=list(docs),
                                       embeddings=vectors, metadatas=list(meta))
            if self.collection.count() != len(rows):
                raise RuntimeError("Incomplete index")
            self.collection.modify(metadata={"completed": len(rows), "model": EMBED})

    def search(self, question, limit=16):
        result = self.collection.query(query_embeddings=embed([question], query=True),
                                       n_results=limit, include=["documents", "metadatas", "distances"])
        for ident, doc, meta, distance in zip(*(result[k][0] for k in
                                                ("ids", "documents", "metadatas", "distances"))):
            yield {"id": ident, **meta, "text": doc, "similarity": 1 - distance}


if __name__ == "__main__":
    index = Index()
    print("Reloaded" if index.reused else "Indexed", index.collection.count(), "chunks.")
