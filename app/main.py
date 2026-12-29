"""FastAPI entry point for Bhumi Saathi.

Serves both the static Hindi frontend and the JSON API from a single process
so the entire app deploys cleanly as one Docker container.
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(
    title="Bhumi Saathi",
    description="Hindi-first helper for reading Uttar Pradesh khatauni land records.",
    version="0.1.0",
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/api/health")
def health_check() -> dict[str, str]:
    """Simple liveness probe used locally and by Render."""
    return {"status": "ok", "service": "bhumi-saathi"}


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    """Serve the main Hindi web page."""
    return FileResponse(STATIC_DIR / "index.html")
