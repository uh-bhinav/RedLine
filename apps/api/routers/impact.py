"""
Blast Radius endpoints -- RedLine's change-impact & deployment-risk product.

Owned by impact_service (port 8004). Like /load-runs, analysis is async:
POST creates an ImpactAnalysis row (status=pending), publishes
`impact.requested` to Redpanda and returns immediately; impact_worker clones
or fetches the repository and runs the deterministic engine. Clients poll
GET /impact/analyses/{id}.

Shares only tenancy and auth with the agent-evaluation platform: no agent,
eval suite or LLM is involved anywhere in this flow.
"""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from apps.api.core.config import get_settings
from apps.api.core.db import get_db
from apps.api.core.redpanda_queue import RedpandaJobQueue
from apps.api.core.security import TenantContext, get_tenant_context, require_tenant_role
from apps.api.models import ImpactAnalysis, ImpactRepository
from apps.api.schemas.impact import (
    ImpactAnalysisCreate,
    ImpactAnalysisDetail,
    ImpactAnalysisSummary,
    ImpactMarkdownResponse,
    ImpactRepositoryResponse,
)
from apps.api.services.impact.markdown import render
from apps.api.services.impact.repo_source import parse_github_url

router = APIRouter(prefix="/impact", tags=["blast-radius"])

_ACTIVE = ("pending", "running")


def _summary(a: ImpactAnalysis, repo: ImpactRepository) -> dict:
    return {
        "id": a.id, "repository_id": a.repository_id, "repo": f"{repo.owner}/{repo.name}", "repo_url": repo.url,
        "mode": a.mode, "pr_number": a.pr_number, "base_ref": a.base_ref, "head_ref": a.head_ref,
        "status": a.status, "triggered_by": a.triggered_by, "title": a.title, "author": a.author,
        "pr_url": a.pr_url, "base_sha": a.base_sha, "head_sha": a.head_sha, "risk_score": a.risk_score,
        "risk_level": a.risk_level, "files_changed": a.files_changed, "affected_files": a.affected_files,
        "missing_cochanges": a.missing_cochanges, "error": a.error, "duration_ms": a.duration_ms,
        "started_at": a.started_at, "completed_at": a.completed_at, "created_at": a.created_at,
    }


def _get_owned(db: Session, analysis_id: uuid.UUID, tenant_id: uuid.UUID) -> tuple:
    row = db.execute(
        select(ImpactAnalysis, ImpactRepository)
        .join(ImpactRepository, ImpactRepository.id == ImpactAnalysis.repository_id)
        .where(ImpactAnalysis.id == analysis_id, ImpactAnalysis.tenant_id == tenant_id)
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="analysis not found")
    return row[0], row[1]


def _enqueue(db: Session, ctx: TenantContext, payload: ImpactAnalysisCreate) -> dict:
    active = db.execute(
        select(func.count()).select_from(ImpactAnalysis)
        .where(ImpactAnalysis.tenant_id == ctx.tenant_id, ImpactAnalysis.status.in_(_ACTIVE))
    ).scalar_one()
    if active >= get_settings().impact_max_active_per_tenant:
        raise HTTPException(status_code=429, detail="too many analyses in progress; wait for one to finish")

    gh = parse_github_url(payload.repo_url)
    repo = db.execute(
        select(ImpactRepository).where(ImpactRepository.tenant_id == ctx.tenant_id, ImpactRepository.url == gh.url)
    ).scalar_one_or_none()
    if repo is None:
        repo = ImpactRepository(tenant_id=ctx.tenant_id, url=gh.url, owner=gh.owner, name=gh.name)
        db.add(repo)
        db.flush()

    analysis = ImpactAnalysis(
        tenant_id=ctx.tenant_id,
        repository_id=repo.id,
        mode="pull_request" if payload.pr_number is not None else "range",
        pr_number=payload.pr_number,
        base_ref=payload.base_ref,
        head_ref=payload.head_ref,
        pr_url=f"{gh.url}/pull/{payload.pr_number}" if payload.pr_number else None,
        status="pending",
        triggered_by=payload.triggered_by,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)

    RedpandaJobQueue(db).publish(ctx.tenant_id, "impact.requested", {"impact_analysis_id": str(analysis.id)})
    return _summary(analysis, repo)


@router.post("/analyses", response_model=ImpactAnalysisSummary, status_code=201)
def create_analysis(
    payload: ImpactAnalysisCreate,
    ctx: TenantContext = Depends(require_tenant_role("admin", "developer")),
    db: Session = Depends(get_db),
) -> dict:
    return _enqueue(db, ctx, payload)


@router.get("/analyses", response_model=list[ImpactAnalysisSummary])
def list_analyses(
    repository_id: uuid.UUID | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> list:
    stmt = (
        select(ImpactAnalysis, ImpactRepository)
        .join(ImpactRepository, ImpactRepository.id == ImpactAnalysis.repository_id)
        .where(ImpactAnalysis.tenant_id == ctx.tenant_id)
        .order_by(ImpactAnalysis.created_at.desc())
        .limit(limit)
    )
    if repository_id is not None:
        stmt = stmt.where(ImpactAnalysis.repository_id == repository_id)
    return [_summary(a, r) for a, r in db.execute(stmt).all()]


@router.get("/analyses/{analysis_id}", response_model=ImpactAnalysisDetail)
def get_analysis(
    analysis_id: uuid.UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> dict:
    a, repo = _get_owned(db, analysis_id, ctx.tenant_id)
    return {**_summary(a, repo), "report": a.report}


@router.get("/analyses/{analysis_id}/markdown", response_model=ImpactMarkdownResponse)
def get_analysis_markdown(
    analysis_id: uuid.UUID,
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> dict:
    a, _ = _get_owned(db, analysis_id, ctx.tenant_id)
    if a.report is None:
        raise HTTPException(status_code=409, detail=f"analysis is {a.status}; no report yet")
    return {"markdown": render(a.report, title=a.title)}


@router.post("/analyses/{analysis_id}/rerun", response_model=ImpactAnalysisSummary, status_code=201)
def rerun_analysis(
    analysis_id: uuid.UUID,
    ctx: TenantContext = Depends(require_tenant_role("admin", "developer")),
    db: Session = Depends(get_db),
) -> dict:
    a, repo = _get_owned(db, analysis_id, ctx.tenant_id)
    payload = ImpactAnalysisCreate(
        repo_url=repo.url,
        pr_number=a.pr_number if a.mode == "pull_request" else None,
        base_ref=None if a.mode == "pull_request" else a.base_ref,
        head_ref=None if a.mode == "pull_request" else a.head_ref,
    )
    return _enqueue(db, ctx, payload)


@router.get("/repositories", response_model=list[ImpactRepositoryResponse])
def list_repositories(
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> list:
    counts = (
        select(ImpactAnalysis.repository_id, func.count().label("n"))
        .where(ImpactAnalysis.tenant_id == ctx.tenant_id)
        .group_by(ImpactAnalysis.repository_id)
        .subquery()
    )
    rows = db.execute(
        select(ImpactRepository, func.coalesce(counts.c.n, 0))
        .outerjoin(counts, counts.c.repository_id == ImpactRepository.id)
        .where(ImpactRepository.tenant_id == ctx.tenant_id)
        .order_by(ImpactRepository.last_analyzed_at.desc().nullslast(), ImpactRepository.created_at.desc())
    ).all()
    return [
        {"id": r.id, "url": r.url, "repo": f"{r.owner}/{r.name}", "analyses": n,
         "last_analyzed_at": r.last_analyzed_at, "created_at": r.created_at}
        for r, n in rows
    ]
