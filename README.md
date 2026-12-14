# Flightdeck X9

**Project 3 · Industrial Drone & Hardware Technical Manual Assistant**

Ask a question about the AeroVantage X9 and follow the citation to the exact page in the assigned manual. Flightdeck runs locally. It uses Nomic embeddings, ChromaDB and a Qwen reader constrained to passages from the PDF.

**50 pages · 151 indexed chunks · 5/5 assessment checks passed**

![Live execution of all five questions with page citations and check results](docs/execution.jpg)

[Generated outputs](docs/results.json) · [Questions](questions.json) · [Retrieval code](rag.py) · [Tests](tests/test_rag.py)

## Run locally

Use Python 3.12 and a running Ollama service. The PDF is marked confidential. Obtain the original from the Project 3 assignment and save it as `data/aerovantage_x9_drone_manual_50p.pdf` after cloning. The PDF and ChromaDB files stay on your computer.

```bash
git clone https://github.com/Tejaa11/flightdeck-x9.git
cd flightdeck-x9
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
ollama pull nomic-embed-text:v1.5
ollama pull qwen2.5:3b
# Place the assigned PDF in data/ before indexing.
python indexer.py
python app.py
```

Open [Flightdeck](http://127.0.0.1:8787). **Manual lookup** accepts a custom question or a preset. The evidence panel highlights the selected sentence and links to the original PDF page. **Assessment** shows the saved run on startup. Select **Run all five** for a fresh in-memory evaluation.

The app binds to the loopback interface. If Ollama is offline, launch the Ollama desktop app or run `ollama serve` in a separate terminal. Model names and the local Ollama port can be set in `.env`. No API keys are needed. Keep secrets in the environment or the ignored `.env` file.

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
    O --> N[Nomic document vectors]
    N --> DB[(Local ChromaDB)]
    Q[Question] --> E[Nomic query vector]
    E --> DB
    DB --> R[Top 16 chunks]
    R --> S[Rank evidence spans]
    S --> M[Qwen selection]
    M -->|Valid ID| A[Exact passage and page]
    M -->|No support| X[No answer]
    S -->|Empty| X
```

1. **Ingestion.** [indexer.py](indexer.py) checks the SHA-256 digest of the original PDF. On first ingestion, pypdf reads 50 pages and checks their printed page numbers. The parser strips running headers and footers. The local section title takes precedence over the module banner, which can describe an unrelated topic.
2. **Chunking.** Keep bullet boundaries and split prose into sentences. Slide a two-unit window by one unit within each section. This gives one sentence of overlap wherever adjacent windows exist. Every chunk has a stable ID, page and heading. No chunk spans pages.
3. **Embeddings and persistence.** Ollama runs `nomic-embed-text:v1.5` on batches of 16 headed passages using the document prefix. ChromaDB stores the 768-dimensional vectors and evidence under `.chroma/` with cosine distance. The collection key includes the PDF hash, chunking version and model name. Only a completed collection with the recorded count is reused. Restarting embeds new queries only.
4. **Retrieval.** A query embedding retrieves 16 nearest chunks. Individual sentences are ranked using cosine similarity (50%), query word coverage within the sentence (30%) and coverage including the heading (20%). The filter requires lexical support and checks supplied numbers before deduplicating overlapping passages.
5. **Generation.** Qwen 2.5 3B receives at most seven evidence candidates and generates a JSON selection under a schema. ID zero means insufficient evidence. The renderer copies the selected sentence from the retrieved chunk and takes its page from metadata. Empty candidates, invalid selections and abstentions yield `[not found]`. This preserves units, error codes and wording.
6. **Evaluation.** The question list and expected facts are separate from the answer engine. [assess.py](assess.py) calls the same public function used for custom lookups and checks its result against the reference facts and page. The browser uses the same pipeline with extra evidence details.

## Assessment • expected versus generated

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
python assess.py                        # Updates docs/results.json and fails on any mismatch.
python -m unittest discover -s tests -v
```

The six tests cover all 50 page labels and unique chunk IDs, reload without embedding, empty input, invalid model output, altered counts and three additional queries. The integration tests require the assigned PDF and local models.

**Scope.** This is a single-passage reader for the assigned assessment corpus. Questions requiring synthesis across sections, unusual paraphrases and ambiguous wording can lead to abstention or selection of a related passage. The highlighted excerpt makes that choice inspectable. The checks measure agreement on these questions only. This educational corpus is not a flight authorization or a substitute for real aircraft documentation.
