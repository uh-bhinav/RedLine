"""
Impact Service -- Blast Radius, RedLine's change-impact & deployment-risk product.

Owns: /impact (analyses, repositories, markdown export).
Port: 8004 (internal).

Why a separate service: Blast Radius is a standalone product with its own
users (reviewers, release managers, SREs), its own release cadence and its
own scaling profile. Its worker (apps.api.workers.impact_worker) runs from
this image too, because only this image ships the `git` binary.
"""
from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from apps.api.core.db import get_db
from apps.api.core.telemetry import setup_metrics
from apps.api.routers import auth, impact

app = FastAPI(
    title="RedLine Impact Service (Blast Radius)",
    version="0.1.0",
    docs_url="/docs",
    openapi_url="/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:8000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

setup_metrics(app, "impact-service")

app.include_router(impact.router)
app.include_router(auth.router)


@app.get("/health")
def health(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"DB check failed: {exc}") from exc
    return {"status": "ok", "service": "impact-service"}
