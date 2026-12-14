# Flightdeck X9

**Project 3 · Industrial Drone & Hardware Technical Manual Assistant**

Ask a question about the AeroVantage X9 and follow the citation to the exact page in the assigned manual. Choose Gemini with your own API key or run both models locally with Ollama. Both modes use persistent local ChromaDB and return text from the retrieved evidence.

| Mode | Embeddings | Evidence selection | What you need |
|---|---|---|---|
| Gemini | Gemini Embedding 2 | Gemini 3.1 Flash-Lite | Internet access and your own Gemini API key. No Ollama installation or local model downloads. |
| Ollama (default) | Nomic Embed Text v1.5 | Qwen 2.5 3B | A running Ollama server and both models. No API key. |

**Ollama reference run · 50 pages · 151 chunks · 5/5 checks passed**

![Live execution of all five questions with page citations and check results](docs/execution.jpg)

[Generated outputs](docs/results.json) · [Questions](questions.json) · [Retrieval code](rag.py) · [Provider code](models.py)

## Shared setup

Use Python 3.12. Obtain the original confidential PDF through the Project 3 assignment. The repository excludes the PDF, database and private configuration. Both modes require the same file.

```bash
git clone https://github.com/Tejaa11/flightdeck-x9.git
cd flightdeck-x9
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Place the PDF at `data/aerovantage_x9_drone_manual_50p.pdf`. On Windows PowerShell, use `py -3.12 -m venv .venv`, `.\.venv\Scripts\Activate.ps1` and `Copy-Item .env.example .env` for the equivalent setup steps. If upgrading, keep your existing `.env` and add the provider settings below.

### Option A • Gemini without Ollama

**Check permission before enabling cloud processing.** Indexing sends extracted text from the entire manual to Google for embeddings. Lookups send your question and, when available, candidate passages. The original PDF file and ChromaDB remain local. Use Ollama if the document must stay entirely on your device.

1. Create a key in [Google AI Studio](https://aistudio.google.com/apikey). Review the [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing) and [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) for your account.
2. Edit the ignored file `.env`. Set these values, replacing the placeholder with your own key.

```dotenv
PROVIDER=gemini
GEMINI_API_KEY=your_own_key_here
GEMINI_CHAT_MODEL=gemini-3.1-flash-lite
```

3. Run the commands in **Start Flightdeck** below. Skip the Ollama setup.

The Python backend reads the key from the environment or `.env` and sends it in Google's API header. Keep it out of source files, screenshots and the tracked `.env.example`. Shell variables take precedence over `.env`. The provider must be explicitly selected. If your account cannot access the default reader, set `GEMINI_CHAT_MODEL` to a compatible model ID that supports structured output.

[Gemini embedding guide](https://ai.google.dev/gemini-api/docs/embeddings) · [Structured outputs](https://ai.google.dev/gemini-api/docs/structured-output) · [Reader model](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite)

### Option B • Local Ollama

Keep `PROVIDER=ollama` in `.env`. Launch the [Ollama](https://ollama.com/) desktop app or run `ollama serve` in a second terminal. Download the two local models once.

```bash
ollama pull nomic-embed-text:v1.5
ollama pull qwen2.5:3b
```

### Start Flightdeck

```bash
python indexer.py
python app.py
```

Open [Flightdeck](http://127.0.0.1:8787). **Manual lookup** accepts a custom question or a preset. The evidence panel highlights the selected sentence and links to the original PDF page. **Assessment** displays the selected provider's saved run when available. Select **Run all five** for a fresh in-memory evaluation.

To switch modes, stop the app, change `PROVIDER` in `.env` and restart. Each provider builds its own index on first use. Switching back reuses it. The app never falls back to a different provider on failure.

| Issue | Action |
|---|---|
| Missing key or HTTP 400, 401 or 403 | Check the active environment, key, model ID and project permissions. Restart after editing `.env`. |
| HTTP 404 | Check model availability for the selected provider. |
| HTTP 429 | Review your quota. After it resets, rerun `python indexer.py` to resume incomplete batches. |
| File missing or checksum mismatch | Place the original, unmodified assignment file in `data/`. |

## Python interface

```python
from rag import answer

result = answer("What does a solid green LED mean?")
print(result["answer"])
print(result["sources"])
```

`answer(question: str) -> dict` returns a string and a list of one-based page numbers. A missing answer is exactly `{"answer": "[not found]", "sources": []}`. The empty list avoids citing an unrelated passage. A missing file, checksum mismatch or unavailable model raises an error so that an operational failure cannot be mistaken for a successful search.

## How a question becomes an answer

```mermaid
flowchart LR
    PDF[Verified PDF] --> P[Page and clause parsing]
    P --> O[Overlapping passages]
    O --> N[Provider document vectors]
    N --> DB[(Local ChromaDB)]
    Q[Question] --> E[Provider query vector]
    E --> DB
    DB --> R[Top 16 chunks]
    R --> S[Rank evidence spans]
    S --> M[Gemini or Qwen selection]
    M -->|Valid ID| A[Exact passage and page]
    M -->|No support| X[No answer]
    S -->|Empty| X
```

1. **Ingestion.** [indexer.py](indexer.py) checks the SHA-256 digest of the original PDF. On first ingestion, pypdf reads 50 pages and checks their printed page numbers. The parser strips running headers and footers. The local section title takes precedence over the module banner, which can describe an unrelated topic.
2. **Chunking.** Keep bullet boundaries and split prose into sentences. Slide a two-unit window by one unit within each section. This gives one sentence of overlap wherever adjacent windows exist. Every chunk has a stable ID, page and heading. No chunk spans pages.
3. **Embeddings and persistence.** Flightdeck embeds up to 16 passages per batch. Gemini mode uses `batchEmbedContents` with one request per passage and distinct document and question prefixes. Ollama mode uses Nomic search prefixes. ChromaDB stores the 768-dimensional vectors and evidence under `.chroma/` with cosine distance. The collection key includes the PDF hash, chunking version and embedding space. Only a completed collection with the recorded count is reused. Restarting embeds new queries only.
4. **Retrieval.** A query embedding retrieves 16 nearest chunks. Individual sentences are ranked using cosine similarity (50%), query word coverage within the sentence (30%) and coverage including the heading (20%). The filter requires lexical support and checks supplied numbers before deduplicating overlapping passages.
5. **Generation.** The selected Gemini or Qwen reader receives at most seven evidence candidates and generates a JSON selection under a schema. ID zero means insufficient evidence. The renderer copies the selected sentence from the retrieved chunk and takes its page from metadata. Empty candidates, invalid selections and abstentions yield `[not found]`. This preserves units, error codes and wording.
6. **Evaluation.** The question list and expected facts are separate from the answer engine. [assess.py](assess.py) calls the same public function used for custom lookups and checks its result against the reference facts and page. The browser uses the same pipeline with extra evidence details.

## Assessment • expected versus generated (Ollama)

The reference column records a manual review of the assigned PDF. For Q2 and Q5, no supporting passage was located. A missing claim cannot establish a negative answer.

| ID | Assessment question | Expected from manual | Actual generated answer | Source | Check |
|---|---|---|---|---|---|
| Q1 | What does the diagnostic LED pattern of three rapid red flashes followed by two solid amber flashes indicate on the X9 flight controller? | Primary IMU magnetometer calibration fault and compass interference lockout, code `ERR_IMU_MAG_07` | 3 Rapid Red Flashes followed by 2 Solid Amber Flashes: Indicates a Primary IMU Magnetometer Calibration Fault and Compass Interference Lockout (Error Code ERR_IMU_MAG_07). | p. 12 | Pass |
| Q2 | Can the AeroVantage X9 be used for underwater sonar mapping at a depth of 50 metres? | `[not found]` | `[not found]` | — | Pass |
| Q3 | At what minimum per-cell voltage, in volts, does the X9 trigger a forced emergency Return-to-Home (RTH) landing? | Stage 2 RTH at 3.45 V per cell | Stage 2 Forced Emergency Return-to-Home (RTH): Triggered automatically when any cell drops to a minimum threshold of 3.45 Volts per cell. | p. 29 | Pass |
| Q4 | What is the maximum sustained wind speed at which the X9 is certified to operate safely? | 38 knots (70 km/h or 19.5 m/s) | The AeroVantage X9 is certified for safe industrial flight operations in maximum sustained wind speeds of 38 knots (equivalent to 70 km/h or 19.5 m/s). | p. 44 | Pass |
| Q5 | Who is the current Chief Executive Officer of DJI Innovations? | `[not found]` | `[not found]` | — | Pass |

## Reproduce the checks

```bash
python indexer.py                       # Second run prints Reloaded 151 chunks.
python rag.py "What does solid green mean?"
python assess.py                        # Save a fresh report and check the reference facts.
python -m unittest discover -s tests -v
```

The CLI writes Ollama results to `docs/results.json` and Gemini results to the ignored `docs/results-gemini.json`. The table and screenshot above show the verified Ollama run. A live Gemini assessment requires your key and permission to process the manual.

The full test suite uses the configured provider and assigned PDF for integration tests. For five offline Gemini adapter tests with a synthetic document, simulated HTTP responses and real temporary ChromaDB, run the following command. It requires no key or Ollama service.

```bash
python -m unittest discover -s tests -p "test_gemini.py" -v
```

**Scope.** This is a single-passage reader for the assigned assessment corpus. Questions requiring synthesis across sections, unusual paraphrases and ambiguous wording can lead to abstention or selection of a related passage. The highlighted excerpt makes that choice inspectable. The checks measure agreement on these questions only. This educational corpus is not a flight authorization or a substitute for real aircraft documentation.
