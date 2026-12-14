![Flightdeck X9 • AeroVantage industrial hexacopter](docs/flightdeck.svg)

# Industrial Drone & Hardware Technical Manual Assistant

**Project 3** · Flightdeck X9 answers questions using only the assigned AeroVantage X9 manual. Each supported answer quotes a retrieved sentence and links to its PDF page. When the manual provides no supporting passage, the assistant returns exactly `[not found]`.

[Interface preview](docs/lookup.jpg) · [Assessment results](#assessment-results) · [Quick start](#quick-start) · [Python API](#python-api) · [RAG architecture](#rag-architecture) · [Verification](#verification)

| Ollama assessment | Cited answers | Correct abstentions | Automated tests |
|:---:|:---:|:---:|:---:|
| **5 / 5 passed** | **3** | **2** | **11 / 11 passed** |

## Assessment results

[Five original questions](questions.json) · [Generated answers and sources](docs/results.json) · [Reference checks](assess.py#L8-L27) · [Full-size screenshot](docs/execution.jpg)

![Execution screenshot showing all five questions, generated answers, source pages and check results](docs/execution.jpg)

### Expected vs. actual answers

The reference run used Nomic Embed Text v1.5 and Qwen 2.5 3B through Ollama. The expected answers come from a manual review of the PDF. The outputs below come directly from `answer()`. The assessment script checks the required facts and source page, or an exact missing-answer response with no sources.

#### Q1 · Diagnostic LED pattern

What does the diagnostic LED pattern of three rapid red flashes followed by two solid amber flashes indicate on the X9 flight controller?

**Expected** — Primary IMU magnetometer calibration fault and compass interference lockout, error code `ERR_IMU_MAG_07`.

> **Actual** — 3 Rapid Red Flashes followed by 2 Solid Amber Flashes: Indicates a Primary IMU Magnetometer Calibration Fault and Compass Interference Lockout (Error Code ERR_IMU_MAG_07).

**Pass** · Source page 12 · §3.2 · `p12-s1-3`

#### Q2 · Underwater sonar mapping

Can the AeroVantage X9 be used for underwater sonar mapping at a depth of 50 metres?

**Expected** — `[not found]`

> **Actual** — `[not found]`

**Pass** · No supporting passage · `sources: []`

#### Q3 · Emergency return voltage

At what minimum per-cell voltage, in volts, does the X9 trigger a forced emergency Return-to-Home (RTH) landing?

**Expected** — Stage 2 forced RTH at **3.45 V per cell**.

> **Actual** — Stage 2 Forced Emergency Return-to-Home (RTH): Triggered automatically when any cell drops to a minimum threshold of 3.45 Volts per cell.

**Pass** · Source page 29 · §6.4 · `p29-s1-3`

#### Q4 · Sustained wind limit

What is the maximum sustained wind speed at which the X9 is certified to operate safely?

**Expected** — **38 knots**, equivalent to 70 km/h or 19.5 m/s.

> **Actual** — The AeroVantage X9 is certified for safe industrial flight operations in maximum sustained wind speeds of 38 knots (equivalent to 70 km/h or 19.5 m/s).

**Pass** · Source page 44 · §9.3 · `p44-s1-1`

#### Q5 · Company leadership

Who is the current Chief Executive Officer of DJI Innovations?

**Expected** — `[not found]`

> **Actual** — `[not found]`

**Pass** · No supporting passage · `sources: []`

### Why the evidence matters

**Q3** has three nearby voltage thresholds. The system retrieved 16 chunks, narrowed them to four candidate sentences and selected the Stage 2 passage. That distinction matters because the same page also describes the low-voltage warning and critical auto-land.

**Q2 and Q5** each retrieved 16 chunks, but no sentence passed the evidence filters. The system returned `[not found]` without calling the reader. In particular, silence about underwater mapping does not establish whether it is possible.

## Quick start

Use **Python 3.12** and the original assignment PDF for either mode. The confidential manual, local database and private configuration are excluded from Git.

| Choose one | Embedding model | Reader | Requirements |
|---|---|---|---|
| **Ollama** · default | Nomic Embed Text v1.5 | Qwen 2.5 3B | Local models, no API key |
| **Gemini** · optional | Gemini Embedding 2 | Gemini 3.1 Flash-Lite | Internet and a personal API key, no Ollama |

### 1. Install the project

```bash
git clone https://github.com/Tejaa11/flightdeck-x9.git
cd flightdeck-x9
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

<details>
<summary>Windows PowerShell setup</summary>

```powershell
git clone https://github.com/Tejaa11/flightdeck-x9.git
Set-Location flightdeck-x9
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

</details>

Save the unmodified Project 3 PDF at `data/aerovantage_x9_drone_manual_50p.pdf`. The indexer verifies its SHA-256 digest and checks the printed page numbers.

### 2. Configure one provider

**Ollama** · Keep `PROVIDER=ollama` in `.env`. Launch the [Ollama](https://ollama.com/) desktop app or run `ollama serve` in a separate terminal. Download both models once.

```bash
ollama pull nomic-embed-text:v1.5
ollama pull qwen2.5:3b
```

**Gemini** · Skip the Ollama steps. Create a key in [Google AI Studio](https://aistudio.google.com/apikey) and edit your local `.env`.

> [!IMPORTANT]
> Use Gemini only if you have permission to send the manual text to Google. Indexing sends extracted passages from the full document. Lookups send your question and any shortlisted passages. Use Ollama to keep processing on your device.

```dotenv
PROVIDER=gemini
GEMINI_API_KEY=your_own_key_here
GEMINI_CHAT_MODEL=gemini-3.1-flash-lite
```

Keep credentials in the ignored `.env` file or environment variables. Shell variables take precedence. Leave the tracked [configuration template](.env.example) free of secrets. Check the [model documentation](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite), [pricing](https://ai.google.dev/gemini-api/docs/pricing) and [rate limits](https://ai.google.dev/gemini-api/docs/rate-limits) for your account.

### 3. Build the index and launch

```bash
python indexer.py
python app.py
```

Open [Flightdeck on localhost](http://127.0.0.1:8787). Choose an example or type a question and press **Ctrl + Enter** (Mac **⌘ + Enter**).

![The Flightdeck manual lookup screen with an illustrated X9, quick questions and the assessment panel](docs/lookup.jpg)

- **Manual lookup** highlights the selected sentence, links to its PDF page and lets you copy the answer with its citation.
- **History** reopens the last 15 distinct lookups in this tab without sending another request. Refreshing clears the list.
- **Assessment → Run all five** runs a fresh evaluation. **Export JSON** downloads the completed results with page references and check outcomes.
- **Blueprint** switches between a concept illustration and a schematic. Both are illustrative. Only the assigned PDF supplies answer text.

To switch providers, stop the app, change `PROVIDER` and restart. Each provider has its own persistent collection. Switching back reuses the previous index. An error never switches providers automatically.

## Python API

The required function [`def answer(question: str) -> dict`](rag.py#L88-L91) returns only `answer` and `sources`. Source pages are one-based integers.

```python
from rag import answer

result = answer("At what minimum per-cell voltage, in volts, does the X9 trigger "
                "a forced emergency Return-to-Home (RTH) landing?")
print(result)
```

**Supported response**

```json
{
  "answer": "Stage 2 Forced Emergency Return-to-Home (RTH): Triggered automatically when any cell drops to a minimum threshold of 3.45 Volts per cell.",
  "sources": [29]
}
```

**Unsupported response**

```json
{"answer": "[not found]", "sources": []}
```

Use [`inspect_answer()`](rag.py#L77-L85) to inspect the chunk ID, heading, passage, retrieval count and candidate count. A missing PDF, checksum mismatch or provider outage raises an error so the caller can distinguish a failed run from an unanswered question.

## RAG architecture

The retrieval-augmented generation (RAG) pipeline has two stages. Indexing prepares the manual once. Each lookup searches that index and asks a model to select one sentence from the retrieved evidence.

```mermaid
flowchart TD
    A["Verified PDF · 50 pages"] --> B["Parse sections and overlap sentences"]
    B --> C["Embed 151 chunks"]
    C --> D[("Persistent ChromaDB")]
    Q["Question"] --> E["Embed query"]
    E --> D
    D --> F["Retrieve 16 chunks by cosine distance"]
    F --> G["Filter, rank and deduplicate sentences"]
    G -->|1 to 7 candidates| H["Qwen or Gemini selects an ID"]
    G -->|No candidates| X["[not found]"]
    H -->|Valid ID| Y["Exact sentence + source page"]
    H -->|Zero or invalid ID| X
```

### Implementation guide

| Requirement | How it works | Code |
|---|---|---|
| PDF ingestion | pypdf reads the verified manual. The parser strips repeating headers and footers and keeps each section heading. | [Parser](indexer.py#L15-L37) |
| Text chunking | A two-unit window advances one sentence or bullet at a time. Adjacent windows overlap by one unit and stay within a single section and page. | [Chunk builder](indexer.py#L40-L55) |
| Embedding generation | Both configured embedding models produce 768-dimensional vectors. The backend distinguishes document and query inputs and batches up to 16 chunks. | [Embeddings](models.py#L68-L95) |
| Persistent vector database | ChromaDB stores vectors, text, page and heading in `.chroma/`. The collection key covers the PDF hash, chunking version and embedding space. Interrupted builds resume from missing IDs. | [Index and reload](indexer.py#L58-L84) |
| Retrieval | ChromaDB returns 16 nearest chunks. Ranking weights cosine similarity at 50%, sentence term coverage at 30% and coverage including the heading at 20%. The filter also checks numeric constraints. | [Query](indexer.py#L86-L91) · [Ranking](rag.py#L22-L43) |
| Strict grounding | The reader receives at most seven candidates. A JSON schema limits the response to a selection ID. The renderer copies the selected sentence from the retrieved text. | [Selection](rag.py#L46-L69) |
| Citations and missing answers | The page comes from chunk metadata. Empty candidates, ID zero or an invalid selection produce exactly `[not found]` with an empty source list. | [Answer assembly](rag.py#L77-L91) |
| Environment variables | The Python backend reads configuration through python-dotenv. Only explicit Gemini mode uses the API key. | [Configuration](models.py#L8-L32) · [Git exclusions](.gitignore) |

## Verification

Run these commands after setup. The second indexer run should print `Reloaded 151 chunks.`

```bash
python indexer.py
python rag.py "What does solid green mean?"
python assess.py
python -m unittest discover -s tests -v
```

| Check | Verified result | What it covers |
|---|---|---|
| [Assessment](assess.py) | **5/5** | Runs the public function on all five questions. Expected facts and source pages are isolated from the retrieval code. |
| [Manual and retrieval tests](tests/test_rag.py) | **6/6** | Page coverage, unique IDs, reload with embedding disabled, empty input, invalid selections, changed counts and additional questions. |
| [Gemini adapter tests](tests/test_gemini.py) | **5/5** | Synthetic passages, real temporary ChromaDB and simulated Google responses. Covers interrupted indexing, missing keys, error handling, invalid vectors and invalid selections. |

The CLI saves Ollama results to [`docs/results.json`](docs/results.json) and Gemini results to the ignored `docs/results-gemini.json`. The recorded assessment used Ollama. Gemini was tested with simulated responses only.

<details>
<summary>Run offline tests without the PDF, API key or Ollama</summary>

After installing the Python dependencies, run the five Gemini adapter tests.

```bash
python -m unittest discover -s tests -p "test_gemini.py" -v
```

</details>

<details>
<summary>Troubleshooting</summary>

| Issue | Action |
|---|---|
| Missing PDF or checksum mismatch | Use the original file and exact path from the setup instructions. |
| Cannot reach Ollama | Start the service and verify the installed model names with `ollama list`. |
| Missing key or HTTP 400, 401 or 403 | Check the active environment, API key, model ID and project permissions. Restart after editing `.env`. |
| HTTP 404 | Check model availability for the configured provider. |
| HTTP 429 | Review your quota. After it resets, rerun `python indexer.py` to resume incomplete batches. |

</details>

## Limitations

Flightdeck selects one passage. It may miss unusual paraphrases, choose a related sentence or abstain when a question needs several sections. The recorded checks cover this assignment corpus only. Use the original aircraft documentation for real flight decisions.
