# भूमि साथी (Bhumi Saathi)

Plain-Hindi reader for Uttar Pradesh khatauni land records — built for **Hack Uttar Pradesh 2026** (track: *AI for Bharat & Vernacular Tech*).

> **Important notice:** Bhumi Saathi never declares a land record "wrong" and does not give legal advice. It highlights points worth checking (`जाँचने लायक`) with the lekhpal, tehsil, or the official UP Bhulekh portal: <https://upbhulekh.gov.in>.

## Quick Links & Project Details

- **Live Demo:** `[PLACEHOLDER: add Render live URL here]`
- **Demo Video (2 min):** `[PLACEHOLDER: add demo video link here]`
- **Demo Script (Hindi):** [docs/demo.md](docs/demo.md)

### Team

| Name | Role |
| --- | --- |
| `[PLACEHOLDER: Member 1 Name]` | `[PLACEHOLDER: Role]` |
| `[PLACEHOLDER: Member 2 Name]` | `[PLACEHOLDER: Role]` |
| `[PLACEHOLDER: Member 3 Name]` | `[PLACEHOLDER: Role]` |

### User Interview Evidence

- `[PLACEHOLDER: add short summary of user interviews, participant count, key quotes, or link to interview notes — do not include real personal land records]`

---

## The Problem

Uttar Pradesh khatauni land records are written in dense legal and administrative Hindi covering khata numbers, gata numbers, plot areas, co-owners, fractional shares, and remarks. Many landowners, especially elderly farmers and legal heirs, struggle to interpret these entries on their own and have to depend on middlemen just to understand what is written on their record. Even small oversights — such as shares that do not total 1, a deceased owner still listed, a name-spelling mismatch against ID documents, or a bank charge noted in remarks — often go unnoticed until a sale, loan, or inheritance mutation stalls.

## What the App Does

Bhumi Saathi is a calm, mobile-first (360px+), Hindi-first web application where a landowner either types a khatauni record or loads one of six fictional demo records, reviews and edits every field, and receives:

1. **A plain-Hindi explanation** of the record (plot details, co-owners, exact share total, and remarks).
2. **A Hindi voice readout** using the browser's built-in Web Speech API (`hi-IN`), with **Play** and **Stop** buttons only and clear Hindi setup instructions when no Hindi voice is installed on the device.
3. **A checklist of `जाँचने लायक` points** with polite, ready-to-ask questions for the lekhpal, tehsil, or bank.

All processing runs strictly in memory inside a single FastAPI container. There is no LLM, no API key, no database, no file persistence, and no logging of submitted record contents.

## The Four Rule-Based Checks

Every check lives in [app/checks.py](app/checks.py) and uses deterministic Python standard library code:

1. **Owner shares sum to 1 (`shares`)**
   - Uses Python's exact integer `fractions.Fraction` (never floating point).
   - Accepts ASCII or Devanagari digits (`१/२`), fractions (`1/2`, `2/5`), integers (`1`), and decimals (`0.25`).
   - Flags `जाँचने लायक` if the total is short or over 1 (showing the exact fraction difference, such as `5/6`, short by `1/6`), if there are no owners, or if any share is blank/unparseable.
2. **Deceased owner still listed (`deceased_owner`)**
   - Checks both the explicit `is_deceased` checkbox and leading deceased prefixes after Unicode NFC normalization and zero-width character removal (`स्व.`, `स्वः`, `स्वर्गीय`, `मृतक`, `मृत`, `दिवंगत`, `Late`, `Deceased`).
   - Requires a dot, colon, or whitespace after `स्व` so normal names like `स्वाति देवी` or `स्वदेश कुमार` are not falsely flagged.
3. **Owner name vs. user ID name (`name_match`)**
   - Optional check: skipped cleanly as `जाँच नहीं की गई` when the user leaves the ID name blank.
   - Normalizes Unicode (`NFC`), removes zero-width characters (`\u200b`, `\u200c`, `\u200d`, `\u2060`, `\ufeff`), collapses whitespace, converts punctuation to spaces, lowercases ASCII, and repeatedly strips leading honorific/deceased prefixes (such as `स्व. श्री`, `श्रीमती`, `Shri`, `Smt.`, `Late`).
   - Compares the normalized ID name against every listed owner using `difflib.SequenceMatcher`:
     - Exact match (`1.0`) passes immediately without raising alarms for similarly named co-owners.
     - Ratio in `[0.72, 1.0)` flags a **near-match** (`जाँचने लायक` — likely spelling/matra difference).
     - Ratio `< 0.72` for all owners flags **no close match** separately.
   - *Why `0.72`:* On typical 12–25 character Devanagari full names, a matra or spelling variation changes ~10–25% of characters (~0.75–0.95 ratio), whereas unrelated names sharing a common surname typically score ~0.40–0.65. Both sides of this threshold are unit-tested in [tests/test_checks.py](tests/test_checks.py).
4. **Loan, mortgage, or bank charge in remarks (`remarks_charge`)**
   - Searches remarks for Hindi and English charge terms (`बंधक`, `ऋण`, `लोन`, `कर्ज`, `रेहन`, `भार`, `गिरवी`, `किसान क्रेडिट कार्ड`, `KCC`, `बैंक`, `loan`, `mortgage`, `lien`, `charge`, etc.) with ASCII word boundaries so words like `riverbank` or `discharge` do not trigger.
   - Splits remarks into clauses so an explicit clean statement like `कोई ऋण या भार दर्ज नहीं।` does not false-positive, while a mixed remark like `कोई ऋण दर्ज नहीं। बैंक बंधक दर्ज।` still flags.
   - If a remark mentions loan release (`ऋण मुक्त`, `बंधक मुक्त`, `no dues`), it still flags gently so the owner checks that the release order is properly recorded.

## Architecture

![Bhumi Saathi single-container architecture](docs/architecture.png)

```mermaid
flowchart LR
    U["Landowner Browser (Mobile 360px+ & Desktop)"]
    TTS["Web Speech API (hi-IN, client-side)"]
    P["UP Bhulekh Portal (upbhulekh.gov.in)"]

    subgraph Container["Single Docker Container (FastAPI + Uvicorn)"]
        UI["Static Frontend (app/static/)"]
        S["Fictional Samples JSON (6 records)"]
        API["FastAPI Routes (app/main.py)"]
        C["Rule-Based Checks Engine (app/checks.py)"]
        E["Plain-Hindi Builder (app/explain.py)"]
    end

    U <-->|HTTP| UI
    U -->|JSON: GET /api/samples, POST /api/analyze| API
    S --> API
    API --> C
    C --> E
    E -->|JSON response| API
    U -->|voice_text_hi| TTS
    Container -.->|External verification link only| P
```

## Run Locally on Windows 11 (PowerShell)

Prerequisites: Python 3.12+ (or Docker Desktop) and VS Code.

```powershell
# 1. Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install runtime and test dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# 3. Run the automated test suite
pytest -v

# 4. Start the app locally
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000` in Chrome or Edge. Health check endpoint: `http://127.0.0.1:8000/api/health`.

## Run with Docker and Deploy to Render

### Local Docker

```powershell
docker build -t bhumi-saathi .
docker run --rm -p 8000:8000 -e PORT=8000 bhumi-saathi
```

Open `http://127.0.0.1:8000`.

### Render Deployment

1. Push the repository to GitHub.
2. In Render, choose **New -> Web Service** and connect the repository.
3. Select **Docker** as the runtime (Render automatically detects the root `Dockerfile`).
4. Set **Health Check Path** to `/api/health`.
5. No environment variables or API keys are required; Render injects `PORT` automatically, and the container `CMD` reads `${PORT:-8000}`.

## Libraries and Licenses

No external frontend libraries or CDN fonts are used. The UI uses plain HTML, CSS, vanilla JavaScript, and system Devanagari fonts (`Nirmala UI`, `Noto Sans Devanagari`, `Kohinoor Devanagari`).

### Direct Dependencies

| Library | Version (tested) | Scope | License |
| --- | --- | --- | --- |
| `fastapi` | `0.170.3` | Runtime (`requirements.txt`) | MIT |
| `uvicorn` | `0.58.0` | Runtime (`requirements.txt`) | BSD-3-Clause |
| `pytest` | `9.2.0` | Dev/Test (`requirements-dev.txt`) | MIT |
| `httpx` | `0.29.0` | Dev/Test (`requirements-dev.txt`) | BSD-3-Clause |

### Transitive Dependencies

| Library | Version (tested) | Scope | License |
| --- | --- | --- | --- |
| `pydantic` | `2.14.4` | Runtime | MIT |
| `pydantic-core` | `2.50.5` | Runtime | MIT |
| `starlette` | `1.11.2` | Runtime | BSD-3-Clause |
| `anyio` | `4.16.0` | Runtime | MIT |
| `click` | `8.5.1` | Runtime | BSD-3-Clause |
| `h11` | `0.16.0` | Runtime | MIT |
| `idna` | `3.22` | Runtime | BSD-3-Clause |
| `annotated-doc` | `0.0.7` | Runtime | MIT |
| `annotated-types` | `0.9.0` | Runtime | MIT |
| `typing-extensions` | `4.16.0` | Runtime | PSF-2.0 |
| `typing-inspection` | `0.4.5` | Runtime | MIT |
| `httpcore` | `1.0.9` | Dev/Test | BSD-3-Clause |
| `certifi` | `2026.11.20` | Dev/Test | MPL-2.0 |
| `pluggy` | `1.7.0` | Dev/Test | MIT |
| `iniconfig` | `2.3.1` | Dev/Test | MIT |
| `packaging` | `26.4` | Dev/Test | Apache-2.0 OR BSD-2-Clause |
| `pygments` | `2.21.1` | Dev/Test | BSD-2-Clause |
| `colorama` | `0.4.6` | Dev/Test | BSD-3-Clause |

Core rule logic uses only the Python standard library (`fractions`, `unicodedata`, `difflib`, `re`, `json`, `pathlib`) under the PSF-2.0 license. Base container image: `python:3.12-slim`.

## Honest Limits

- **No file upload or OCR yet:** Users currently enter details manually or load one of the six fictional sample records. Reading `.txt`, `.json`, PDFs, or scanned photos is planned as a future in-memory step.
- **Tested only on fictional records:** All six bundled samples and unit tests use invented names, fictional villages, and fictional bank names. Real-world khatauni variations (handwritten remarks, older regional units, complex nested shares) have not yet been tested at scale.
- **Rules are heuristics, not legal advice:** A flagged `जाँचने लायक` item only highlights something worth confirming with a lekhpal, tehsil, or bank. Passing all four rules does not guarantee a record is legally clear or free of pending disputes.
- **Hindi voice depends on the device:** Web Speech API (`hi-IN`) relies on voices installed by the user's browser or OS. If no Hindi voice is installed, the app displays setup instructions in Hindi and keeps the written explanation as the primary output.
- **Free-tier cold starts:** On Render's free tier, the container may sleep after inactivity and take a few seconds to respond on the first request.
