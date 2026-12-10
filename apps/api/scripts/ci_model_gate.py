"""
CI ML-model validation gate.

Runs an eval suite against the agent code checked out in THIS commit (not the copy
deployed on a server), then applies RedLine's own gate logic. Exits 1 if the gate
fails, which fails the GitHub Actions job and so blocks the PR from merging.

Expects the same setup as the integration tests: infra up, migrated, seeded, suite
pushed, and agent version registered.

Usage:
    python -m apps.api.scripts.ci_model_gate \
        --entrypoint agents.rag_agent.agent:run_turn --suite baseline \
        --min-pass-rate 0.66 --max-avg-latency-ms 20000 --max-avg-cost-usd 0.01

Writes a markdown report to $GITHUB_STEP_SUMMARY when that variable is set.
"""
import argparse
import os
import sys
import time

from sqlalchemy import select

from apps.api.core.db import SessionLocal

from apps.api.models import AgentVersion, EvalCase, EvalCaseResult, EvalRun, EvalSuite, Tenant

from apps.api.services import eval_engine
from apps.api.services.gate_engine import _compute_gate_result


MAX_ATTEMPTS = 3
TRANSIENT_MARKERS = ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "overloaded", "high demand")


def _is_transient(error: str) -> bool:
    return any(marker in error for marker in TRANSIENT_MARKERS)


def _write_summary(markdown: str) -> None:
    print(markdown)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(markdown + "\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--entrypoint", required=True)
    parser.add_argument("--suite", default="baseline")
    parser.add_argument("--min-pass-rate", type=float, default=0.66)
    parser.add_argument("--max-avg-latency-ms", type=int, default=20000)
    parser.add_argument("--max-avg-cost-usd", type=float, default=0.01)
    args = parser.parse_args()

    db = SessionLocal()
    try:
        tenant = db.execute(select(Tenant).limit(1)).scalar_one_or_none()
        suite = db.execute(
            select(EvalSuite).where(EvalSuite.name == args.suite).limit(1)
        ).scalar_one_or_none()
        version = db.execute(
            select(AgentVersion)
            .where(AgentVersion.entrypoint == args.entrypoint)
            .order_by(AgentVersion.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()
        if tenant is None or suite is None or version is None:
            _write_summary(
                "## ❌ ML Model Gate: setup incomplete\n"
                f"tenant={tenant is not None} suite={suite is not None} "
                f"version={version is not None}. Run seed, push_suite and "
                "register_agent_version first."
            )
            return 1

        # Provider-side transient errors (503 "high demand", 429 rate limit) say
        # nothing about the agent's quality, so they're retried instead of
        # failing the PR. Anything else, including a genuinely bad answer, isn't.
        started = time.monotonic()
        eval_run = None
        last_error = ""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            eval_run = EvalRun(
                tenant_id=tenant.id,
                agent_version_id=version.id,
                suite_id=suite.id,
                status="pending",
                triggered_by="ci",
            )
            db.add(eval_run)
            db.commit()
            db.refresh(eval_run)
            try:
                # Same synchronous code path the eval worker runs.
                eval_engine.run_eval(eval_run.id)
                db.expire(eval_run)
                db.refresh(eval_run)
                last_error = eval_run.error or ""
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
            if eval_run.status == "completed":
                break
            if attempt < MAX_ATTEMPTS and _is_transient(last_error):
                wait = 30 * attempt
                print(f"attempt {attempt} hit a transient LLM provider error, retrying in {wait}s: {last_error[:200]}")
                time.sleep(wait)
                continue
            _write_summary(f"## ❌ ML Model Gate: eval did not complete\n`{last_error or 'no error recorded'}`")
            return 1
        elapsed = time.monotonic() - started

        results = db.execute(
            select(EvalCaseResult, EvalCase.case_key)
            .join(EvalCase, EvalCase.id == EvalCaseResult.case_id)
            .where(EvalCaseResult.eval_run_id == eval_run.id)
            .order_by(EvalCase.case_key)
        ).all()

        total = len(results)
        passed_count = sum(1 for r, _ in results if r.passed)
        avg_cost = sum(r.metrics.get("cost_usd", 0.0) for r, _ in results) / total if total else 0.0
        avg_latency = sum(r.metrics.get("latency_ms", 0) for r, _ in results) / total if total else 0.0

        gate = _compute_gate_result(
            passed_count=passed_count,
            total=total,
            avg_cost_usd=avg_cost,
            avg_latency_ms=avg_latency,
            min_pass_rate=args.min_pass_rate,
            max_avg_cost_usd=args.max_avg_cost_usd,
            max_avg_latency_ms=args.max_avg_latency_ms,
        )

        lines = [
            f"## {'✅' if gate.passed else '❌'} ML Model Gate: {'PASSED' if gate.passed else 'FAILED'}",
            "",
            f"Agent `{args.entrypoint}` · suite `{args.suite}` · eval run `{eval_run.id}` · {elapsed:.1f}s",
            "",
            "| Metric | Value | Threshold |",
            "|---|---|---|",
            f"| Pass rate | {passed_count}/{total} ({(passed_count / total if total else 0):.0%}) | ≥ {args.min_pass_rate:.0%} |",
            f"| Avg latency | {avg_latency:.0f} ms | ≤ {args.max_avg_latency_ms} ms |",
            f"| Avg cost | ${avg_cost:.6f} | ≤ ${args.max_avg_cost_usd} |",
            "",
            "| Case | Result | Scorers |",
            "|---|---|---|",
        ]
        for r, case_key in results:
            scorers = ", ".join(
                f"{name}: {'✓' if v.get('passed') else '✗'}" for name, v in (r.scorer_results or {}).items()
            )
            lines.append(f"| `{case_key}` | {'✅ pass' if r.passed else '❌ fail'} | {scorers} |")
        if gate.reasons:
            lines += ["", "**Why it failed:**"] + [f"- {reason}" for reason in gate.reasons]

        _write_summary("\n".join(lines))
        return 0 if gate.passed else 1
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
