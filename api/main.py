"""
FastAPI entry point for the Agentic SAST web dashboard backend.

Run with:
    uvicorn api.main:app --reload --port 8000
"""

from __future__ import annotations

import logging

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv()

from api import db  # noqa: E402  (ensure schema migration on import)
from api.routes.scans import router as scans_router  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
)

app = FastAPI(title="Agentic SAST Dashboard API", version="1.0.0")

# The Next.js dev server runs on :3000 by default. In production both
# are served from the same origin; this middleware is a no-op then.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _init_db() -> None:
    db.get_conn()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


app.include_router(scans_router)
