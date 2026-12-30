"""FastAPI entry point for Bhumi Saathi.

Serves both the static Hindi frontend and the JSON API from a single process
so the entire app deploys cleanly as one Docker container. User records are
processed strictly in memory and are never written to disk or logged.
"""

import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.checks import run_all_checks
from app.explain import DISCLAIMER_HI, OFFICIAL_PORTAL_URL, build_explanation
from app.models import AnalyzeResponse, KhatauniRecord, SampleRecord

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
SAMPLES_PATH = BASE_DIR / "samples" / "fictional_records.json"


def _load_samples() -> list[SampleRecord]:
    raw_data = json.loads(SAMPLES_PATH.read_text(encoding="utf-8"))
    return [SampleRecord.model_validate(item) for item in raw_data]


SAMPLES: list[SampleRecord] = _load_samples()

app = FastAPI(
    title="Bhumi Saathi",
    description="Hindi-first helper for reading Uttar Pradesh khatauni land records.",
    version="0.2.0",
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Simple liveness probe used locally and by Render."""
    return {"status": "ok", "service": "bhumi-saathi"}


@app.get("/api/samples", response_model=list[SampleRecord])
def list_samples() -> list[SampleRecord]:
    """Return the six built-in fictional sample khatauni records."""
    return SAMPLES


@app.post("/api/analyze", response_model=AnalyzeResponse)
def analyze_record(record: KhatauniRecord) -> AnalyzeResponse:
    """Analyze a reviewed khatauni record strictly in memory and return plain Hindi."""
    checks = run_all_checks(record)
    explanation_hi, voice_text_hi, checklist = build_explanation(record, checks)
    overall_status = "needs_check" if checklist else "clean"

    return AnalyzeResponse(
        explanation_hi=explanation_hi,
        voice_text_hi=voice_text_hi,
        overall_status=overall_status,
        checks=checks,
        checklist=checklist,
        disclaimer_hi=DISCLAIMER_HI,
        official_portal_url=OFFICIAL_PORTAL_URL,
    )


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    """Serve the main Hindi web page."""
    return FileResponse(STATIC_DIR / "index.html")
