"""
DB-backed execution of one Blast Radius analysis (called by impact_worker).

Error policy -- the distinction matters for the queue's retry/dead-letter logic:
  * user errors (bad ref, PR not found, private/nonexistent repo) are final:
    the analysis is marked failed with a readable message and run_analysis
    returns normally, so the job is NOT retried pointlessly;
  * anything else (network blip, disk, DB) propagates, and the worker's
    retry_or_dead_letter decides whether to try again.
"""
import time
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from apps.api.core.config import get_settings
from apps.api.core.db import SessionLocal
from apps.api.models import ImpactAnalysis, ImpactRepository
from apps.api.services.impact.engine import analyze
from apps.api.services.impact.gitio import InvalidRefError
from apps.api.services.impact.repo_source import GitHubRepo, MirrorCache, RepoSourceError, resolve_pull_request

USER_ERRORS = (RepoSourceError, InvalidRefError)


def _mark_failed(db: Session, analysis: ImpactAnalysis, message: str) -> None:
    analysis.status = "failed"
    analysis.error = message[:2000]
    analysis.completed_at = datetime.now(timezone.utc)
    db.commit()


def run_analysis(analysis_id: uuid.UUID) -> None:
    settings = get_settings()
    db = SessionLocal()
    try:
        analysis = db.get(ImpactAnalysis, analysis_id)
        if analysis is None or analysis.status == "completed":
            return  # deleted, or a re-delivered job that already finished
        repository = db.get(ImpactRepository, analysis.repository_id)
        analysis.status = "running"
        analysis.started_at = datetime.now(timezone.utc)
        analysis.error = None
        db.commit()

        started = time.perf_counter()
        gh = GitHubRepo(repository.owner, repository.name)
        cache = MirrorCache(settings.impact_repo_cache_dir)
        try:
            with cache.locked(gh):
                git = cache.sync(gh)
                if analysis.mode == "pull_request":
                    change = resolve_pull_request(cache, git, gh, analysis.pr_number, settings.github_token)
                    analysis.title = change.title or f"Pull request #{analysis.pr_number}"
                    analysis.author = change.author
                    analysis.pr_url = change.url
                    analysis.base_ref = change.base_label or change.base_ref
                    analysis.head_ref = change.head_label or f"pull/{analysis.pr_number}"
                    base_ref, head_ref = change.base_ref, change.head_ref
                else:
                    base_ref, head_ref = analysis.base_ref, analysis.head_ref
                    analysis.title = analysis.title or f"{base_ref}…{head_ref}"
                report = analyze(git, base_ref, head_ref)
        except USER_ERRORS as exc:
            _mark_failed(db, analysis, str(exc))
            return

        summary = report["summary"]
        analysis.report = report
        analysis.base_sha = report["base_sha"]
        analysis.head_sha = report["head_sha"]
        analysis.risk_score = report["risk"]["score"]
        analysis.risk_level = report["risk"]["level"]
        analysis.files_changed = summary["files_changed"]
        analysis.affected_files = summary["production_affected"]
        analysis.missing_cochanges = summary["missing_cochanges"]
        if analysis.mode == "range" and not analysis.author and summary["authors"]:
            analysis.author = ", ".join(summary["authors"][:3])
        analysis.duration_ms = int((time.perf_counter() - started) * 1000)
        analysis.status = "completed"
        analysis.completed_at = datetime.now(timezone.utc)
        repository.last_analyzed_at = analysis.completed_at
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
