"""FastAPI application entrypoint bound to localhost."""

import sys
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from api.routes.jobs import router as jobs_router
from api.routes.scan import router as scan_router

app = FastAPI(title="MediaCompress API", version="0.1.0")

# Localhost-only CORS for Vite dev server and local preview
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

app.include_router(scan_router)
app.include_router(jobs_router)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


def _resolve_web_dist() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "web" / "dist"  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent / "web" / "dist"


web_dist = _resolve_web_dist()
if web_dist.exists():
    app.mount("/", StaticFiles(directory=str(web_dist), html=True), name="web")
