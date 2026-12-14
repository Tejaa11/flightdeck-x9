"""Loopback-only web app. Static files are explicitly allowlisted."""
import json
import os
import re
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

from assess import QUESTIONS, matches
from indexer import MANUAL
from models import ROOT, CHAT, EMBED, PROVIDER, REPORT
from rag import database, inspect_answer

STATIC = ROOT / "static"
FILES = {
    "/": (STATIC / "index.html", "text/html; charset=utf-8"),
    "/style.css": (STATIC / "style.css", "text/css"),
    "/app.js": (STATIC / "app.js", "text/javascript"),
    "/x9.png": (STATIC / "x9.png", "image/png"),
    "/manual.pdf": (MANUAL, "application/pdf"),
}


def keywords_for(question, enabled):
    """Only explicitly opted-in public custom questions may reach free Gemini."""
    if not enabled or PROVIDER != "gemini_free":
        return None
    normalized = re.sub(r"\W+", "", question.casefold())
    if any(re.sub(r"\W+", "", q.casefold()) in normalized for q in QUESTIONS):
        return None
    from free_mode import public_keywords
    return public_keywords(question)


class Handler(BaseHTTPRequestHandler):
    def send(self, data, mime="application/json", code=200):
        if mime == "application/json":
            data = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

    def valid_host(self):
        port = self.server.server_port
        return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

    def do_GET(self):
        if not self.valid_host():
            return self.send_error(403)
        path = urlsplit(self.path).path
        if path in FILES:
            file, mime = FILES[path]
            return self.send(file.read_bytes(), mime)
        if path == "/status":
            return self.send({"questions": QUESTIONS, "count": database().collection.count(),
                              "provider": PROVIDER, "embedding": EMBED, "model": CHAT,
                              "keyConfigured": bool(os.getenv("GOOGLE_API_KEY", "").strip()
                                                    or os.getenv("GEMINI_API_KEY", "").strip()),
                              "results": json.loads(REPORT.read_text()) if REPORT.exists() else []})
        self.send_error(404)

    def do_POST(self):
        if not self.valid_host() or self.headers.get("Origin", "http://" + self.headers["Host"]) != "http://" + self.headers["Host"]:
            return self.send_error(403)
        if self.path != "/ask" or self.headers.get_content_type() != "application/json":
            return self.send_error(400)
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 8192:
                raise ValueError
            payload = json.loads(self.rfile.read(size))
            q = payload["question"]
            if not isinstance(q, str) or not 0 < len(q.strip()) <= 600:
                raise ValueError
        except (ValueError, TypeError, KeyError):
            return self.send({"error": "Enter a question of 1 to 600 characters."}, code=400)
        start = time.monotonic()
        try:
            keywords = keywords_for(q, payload.get("public_keywords") is True)
            result = inspect_answer(q, keywords=keywords)
            result["keywords"] = keywords
        except RuntimeError as exc:
            return self.send({"error": str(exc)}, code=503)
        if q in QUESTIONS:
            result["passed"] = matches(QUESTIONS.index(q), {k: result[k] for k in ("answer", "sources")})
        self.send({**result, "question": q, "seconds": round(time.monotonic() - start, 2)})


if __name__ == "__main__":
    import argparse
    args = argparse.ArgumentParser()
    args.add_argument("--port", type=int, default=8787)
    port = args.parse_args().port
    print(f"{database().collection.count()} chunks loaded", flush=True)
    with HTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"Flightdeck is ready at http://127.0.0.1:{port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
