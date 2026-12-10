"""
Blast Radius worker -- consumes `impact.requested` from Redpanda.

Same skeleton as load_worker.py (DistributedLock re-delivery guard, commit
the offset only after processing, retry_or_dead_letter on failure) because
the JobQueue contract doesn't care what a job carries. It gets its own
process and consumer group because its resource profile -- git network I/O
plus CPU-bound parsing of an entire repository -- is unlike eval or load
jobs, so it must scale independently.

    python -m apps.api.workers.impact_worker
"""
import traceback
import uuid

from apps.api.core.config import get_settings
from apps.api.core.db import SessionLocal
from apps.api.core.redis_client import DistributedLock
from apps.api.core.redpanda_queue import RedpandaEvalWorker
from apps.api.services.impact import runner

POLL_TIMEOUT_SECONDS = 2.0


def run_worker_loop() -> None:
    settings = get_settings()
    worker = RedpandaEvalWorker(group_id="impact-worker", topics=[settings.topic_impact_requested])
    lock = DistributedLock(ttl_seconds=1800)  # first clone of a large repo can take minutes
    print(f"impact_worker started (Redpanda consumer, group=impact-worker, topic={settings.topic_impact_requested})")
    try:
        while True:
            claimed = worker.consume_one(timeout_seconds=POLL_TIMEOUT_SECONDS)
            if claimed is None:
                continue
            job_id = claimed.id
            analysis_id_str = claimed.payload.get("impact_analysis_id")
            if analysis_id_str is None:
                print(f"[skip] job {job_id}: missing impact_analysis_id in payload")
                worker.commit_offset()
                continue
            if not lock.acquire(job_id):
                print(f"[skip] job {job_id}: lock held by another worker (re-delivery), committing offset")
                worker.commit_offset()
                continue

            print(f"claimed job {job_id} (impact_analysis_id={analysis_id_str})")
            db = SessionLocal()
            try:
                worker.update_status(job_id, "in_progress", db=db)
                runner.run_analysis(uuid.UUID(analysis_id_str))
                worker.update_status(job_id, "completed", result={"impact_analysis_id": analysis_id_str}, db=db)
                worker.commit_offset()
                print(f"job {job_id} completed")
            except Exception as exc:
                error_text = f"{exc}\n{traceback.format_exc()}"
                dead_lettered = worker.retry_or_dead_letter(claimed, error_text)
                final_status = "failed" if dead_lettered else "pending"
                worker.update_status(job_id, final_status, error=error_text, db=db)
                if dead_lettered:
                    _mark_dead_lettered(analysis_id_str, str(exc))
                worker.commit_offset()
                tag = "DEAD-LETTERED" if dead_lettered else f"retrying (attempt {claimed.retry_count + 1})"
                print(f"job {job_id} FAILED, {tag}: {exc}")
            finally:
                lock.release(job_id)
                db.close()
    finally:
        worker.close()


def _mark_dead_lettered(analysis_id_str: str, message: str) -> None:
    """A dead-lettered job will never run again: don't leave the analysis
    'running' forever in the UI."""
    from datetime import datetime, timezone

    from apps.api.models import ImpactAnalysis

    db = SessionLocal()
    try:
        analysis = db.get(ImpactAnalysis, uuid.UUID(analysis_id_str))
        if analysis is not None and analysis.status != "completed":
            analysis.status = "failed"
            analysis.error = f"analysis failed after retries: {message}"[:2000]
            analysis.completed_at = datetime.now(timezone.utc)
            db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


if __name__ == "__main__":
    run_worker_loop()
