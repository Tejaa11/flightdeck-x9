"""Backend selection is explicit. A configured API key alone never enables cloud calls."""
import os
import re
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")
PROVIDER = os.getenv("PROVIDER", "ollama").strip().lower()
if PROVIDER == "ollama":
    EMBED = os.getenv("EMBED_MODEL", "nomic-embed-text:v1.5")
    CHAT = os.getenv("CHAT_MODEL", "qwen2.5:3b")
    REPORT = ROOT / "docs/results.json"
    VECTOR_SPACE = EMBED  # Preserve the original local collection key.
elif PROVIDER in {"gemini", "gemini_free"}:
    EMBED = "local-hash-2048" if PROVIDER == "gemini_free" else "gemini-embedding-2"
    CHAT = os.getenv("GEMINI_CHAT_MODEL", "gemini-3.1-flash-lite").strip()
    if not re.fullmatch(r"gemini-[a-z0-9._-]+", CHAT):
        raise ValueError("Set GEMINI_CHAT_MODEL to a bare Gemini model ID.")
    REPORT = ROOT / ("docs/results-free.json" if PROVIDER == "gemini_free" else "docs/results-gemini.json")
    VECTOR_SPACE = "local:hash:2048:v1" if PROVIDER == "gemini_free" else f"gemini:{EMBED}:qa:768"
else:
    raise ValueError("PROVIDER must be ollama, gemini_free or gemini.")


def api_key():
    key = os.getenv("GOOGLE_API_KEY", "").strip() or os.getenv("GEMINI_API_KEY", "").strip()
    if PROVIDER == "gemini" and os.getenv("ALLOW_CLOUD_DOCUMENTS") != "yes":
        raise RuntimeError("Full Gemini mode sends manual text to Google. Use gemini_free for local indexing. "
                           "Only set ALLOW_CLOUD_DOCUMENTS=yes with appropriate terms and permission.")
    if not key:
        raise RuntimeError("Gemini mode requires GOOGLE_API_KEY or GEMINI_API_KEY in .env or the environment.")
    return key


def _post(url, data, headers=None):
    # Keep credentials out of URLs, redirects, proxy settings and error messages.
    try:
        reply = httpx.post(url, json=data, headers=headers, timeout=120,
                           follow_redirects=False, trust_env=False)
    except httpx.HTTPError:
        hint = "Check your network." if PROVIDER != "ollama" else "Start Ollama."
        raise RuntimeError(f"Could not reach {PROVIDER}. {hint}") from None
    if not reply.is_success:
        hints = {400: "Check the API key and model configuration.",
                 401: "Check GEMINI_API_KEY.", 403: "Check API key permissions.",
                 404: "Check model availability.", 429: "Quota or rate limit reached. Retry later."}
        hint = hints.get(reply.status_code, "Please retry later.")
        raise RuntimeError(f"{PROVIDER} HTTP {reply.status_code}. {hint}")
    try:
        result = reply.json()
        if not isinstance(result, dict):
            raise ValueError
        return result
    except ValueError:
        raise RuntimeError(f"Invalid JSON response from {PROVIDER}.") from None


def _gemini(model, method, data):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:{method}"
    return _post(url, data, {"x-goog-api-key": api_key()})


def _ollama(method, **data):
    port = int(os.getenv("OLLAMA_PORT", "11434"))
    return _post(f"http://127.0.0.1:{port}/api/{method}", data)


def _format_text(text, query):
    if query:
        return f"task: question answering | query: {text}"
    heading, sep, body = text.partition("\n")
    return f"title: {heading if sep else 'none'} | text: {body if sep else text}"


def embed(texts, *, query=False):
    if PROVIDER == "gemini_free":
        from free_mode import local_vector
        return [local_vector(text) for text in texts]
    if PROVIDER == "gemini":
        requests = [
            {"model": f"models/{EMBED}", "outputDimensionality": 768,
             "content": {"parts": [{"text": _format_text(text, query)}]}}
            for text in texts
        ]
        response = _gemini(EMBED, "batchEmbedContents", {"requests": requests})
        try:
            vectors = [item["values"] for item in response["embeddings"]]
            if any(not isinstance(v, list) or len(v) != 768 for v in vectors):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise RuntimeError("Expected 768-dimensional Gemini embeddings.") from None
    else:
        prefix = "search_query: " if query else "search_document: "
        vectors = _ollama("embed", model=EMBED, input=[prefix + t for t in texts],
                          truncate=False).get("embeddings")
    if not isinstance(vectors, list) or len(vectors) != len(texts):
        raise RuntimeError(f"Incomplete embedding batch from {PROVIDER}.")
    return vectors


def generate(system, payload, schema):
    if PROVIDER == "gemini_free":
        raise RuntimeError("Free mode does not send evidence to a model.")
    if PROVIDER == "gemini":
        reply = _gemini(CHAT, "generateContent", {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": payload}]}],
            "generationConfig": {"responseMimeType": "application/json",
                                 "responseJsonSchema": schema},
        })
        try:
            parts = reply["candidates"][0]["content"]["parts"]
            return next(p["text"] for p in parts if "text" in p and not p.get("thought"))
        except (KeyError, IndexError, TypeError, StopIteration):
            raise RuntimeError("Gemini returned no usable selection.") from None
    reply = _ollama("chat", model=CHAT, stream=False, format=schema,
                    messages=[{"role": "system", "content": system},
                              {"role": "user", "content": payload}],
                    options={"temperature": 0, "seed": 42, "num_predict": 30})
    return reply.get("message", {}).get("content")
