"""
Integration tests for Blast Radius (/impact): real Postgres, real Redpanda
publish, real TestClient(app), two tenants -- same fixture conventions as
test_dashboard_v2_endpoints.py. The runner is exercised end to end against a
local git repository (MirrorCache swapped for a local one so the test needs no
network access).

Requires: docker compose up postgres redpanda redis; alembic upgrade head.
    pytest apps/api/tests/integration/test_impact_api_end_to_end.py -m integration
"""
from __future__ import annotations

import hashlib
import os
import secrets
import subprocess
import uuid
from contextlib import contextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from apps.api.core.db import SessionLocal
from apps.api.main import app
from apps.api.models import ApiKey, ImpactAnalysis, ImpactRepository, Job, Tenant
from apps.api.services.impact import runner
from apps.api.services.impact.gitio import GitRepo

pytestmark = pytest.mark.integration

client = TestClient(app)


def _tenant(db, label: str, role: str = "admin") -> tuple:
    tenant = Tenant(name=f"impact-test-{label}-{uuid.uuid4().hex[:8]}")
    db.add(tenant)
    db.flush()
    raw = f"rl_live_{secrets.token_urlsafe(32)}"
    db.add(ApiKey(tenant_id=tenant.id, name=f"impact-{label}", key_hash=hashlib.sha256(raw.encode()).hexdigest(), role=role))
    viewer = f"rl_live_{secrets.token_urlsafe(32)}"
    db.add(ApiKey(tenant_id=tenant.id, name=f"impact-{label}-viewer",
                  key_hash=hashlib.sha256(viewer.encode()).hexdigest(), role="viewer"))
    db.commit()
    return tenant, {"Authorization": f"Bearer {raw}"}, {"Authorization": f"Bearer {viewer}"}


@pytest.fixture
def tenants():
    db = SessionLocal()
    a = _tenant(db, "a")
    b = _tenant(db, "b")
    yield a, b
    for tenant, _, _ in (a, b):
        db.execute(delete(ImpactAnalysis).where(ImpactAnalysis.tenant_id == tenant.id))
        db.execute(delete(ImpactRepository).where(ImpactRepository.tenant_id == tenant.id))
        db.execute(delete(Job).where(Job.tenant_id == tenant.id))
        db.execute(delete(ApiKey).where(ApiKey.tenant_id == tenant.id))
        db.execute(delete(Tenant).where(Tenant.id == tenant.id))
    db.commit()
    db.close()


@pytest.fixture
def local_repo(tmp_path, monkeypatch):
    """A tiny git repo with history, served to the runner in place of GitHub."""
    path = str(tmp_path / "repo")
    os.makedirs(path)
    env = {**os.environ, "GIT_AUTHOR_NAME": "Dev", "GIT_AUTHOR_EMAIL": "dev@example.com",
           "GIT_COMMITTER_NAME": "Dev", "GIT_COMMITTER_EMAIL": "dev@example.com", "HOME": path}

    def git(*args):
        subprocess.run(["git", "-C", path, *args], check=True, capture_output=True, env=env)

    def commit(files, msg):
        for rel, content in files.items():
            os.makedirs(os.path.dirname(os.path.join(path, rel)) or path, exist_ok=True)
            with open(os.path.join(path, rel), "w") as fh:
                fh.write(content)
        git("add", "-A")
        git("commit", "-q", "-m", msg)

    git("init", "-q", "-b", "main")
    commit({"lib/__init__.py": "", "lib/core.py": "X = 1\n", "lib/api.py": "from lib.core import X\n",
            "tests/test_api.py": "from lib.api import X\n"}, "init")
    for i in range(3):
        commit({"lib/core.py": f"X = {i}\n", "docs/core.md": f"v{i}\n"}, f"core v{i}")
    for i in range(5):  # unrelated history, so the core<->docs coupling has real lift
        commit({"README.md": f"r{i}\n"}, f"readme {i}")
    git("checkout", "-q", "-b", "feature")
    commit({"lib/core.py": "X = 42\n"}, "change core")
    git("checkout", "-q", "main")

    class LocalCache:
        def __init__(self, root):
            pass

        @contextmanager
        def locked(self, repo):
            yield

        def sync(self, repo):
            return GitRepo(path)

    monkeypatch.setattr(runner, "MirrorCache", LocalCache)
    return path


def test_validation_rbac_and_enqueue(tenants):
    (tenant, admin, viewer), _ = tenants
    bad = [
        {"repo_url": "https://gitlab.com/a/b", "pr_number": 1},
        {"repo_url": "https://github.com/a/b"},
        {"repo_url": "https://github.com/a/b", "pr_number": 1, "base_ref": "main", "head_ref": "x"},
        {"repo_url": "https://github.com/a/b", "base_ref": "--upload-pack=x", "head_ref": "main"},
    ]
    for body in bad:
        assert client.post("/impact/analyses", json=body, headers=admin).status_code == 422, body

    assert client.post("/impact/analyses", json={"repo_url": "https://github.com/a/b", "pr_number": 1},
                       headers=viewer).status_code == 403

    r = client.post("/impact/analyses", json={"repo_url": "https://github.com/Pallets/flask.git", "pr_number": 7},
                    headers=admin)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "pending" and body["mode"] == "pull_request" and body["repo"] == "Pallets/flask"
    assert body["pr_url"] == "https://github.com/Pallets/flask/pull/7"

    db = SessionLocal()
    try:
        jobs = db.execute(select(Job).where(Job.tenant_id == tenant.id, Job.job_type == "impact.requested")).scalars().all()
        assert [j.payload["impact_analysis_id"] for j in jobs] == [body["id"]]
    finally:
        db.close()


def test_tenant_isolation(tenants):
    (_, admin_a, _), (_, admin_b, _) = tenants
    created = client.post("/impact/analyses", json={"repo_url": "https://github.com/a/b", "pr_number": 3},
                          headers=admin_a).json()
    assert client.get(f"/impact/analyses/{created['id']}", headers=admin_b).status_code == 404
    assert client.get(f"/impact/analyses/{created['id']}/markdown", headers=admin_b).status_code == 404
    assert client.post(f"/impact/analyses/{created['id']}/rerun", headers=admin_b).status_code == 404
    assert client.get("/impact/analyses", headers=admin_b).json() == []
    assert client.get("/impact/repositories", headers=admin_b).json() == []
    assert len(client.get("/impact/analyses", headers=admin_a).json()) == 1


def test_active_analysis_limit(tenants):
    (_, admin, _), _ = tenants
    for n in range(5):
        assert client.post("/impact/analyses", json={"repo_url": "https://github.com/a/b", "pr_number": n + 1},
                           headers=admin).status_code == 201
    r = client.post("/impact/analyses", json={"repo_url": "https://github.com/a/b", "pr_number": 99}, headers=admin)
    assert r.status_code == 429


def test_runner_completes_range_analysis_and_api_serves_report(tenants, local_repo):
    (_, admin, viewer), _ = tenants
    created = client.post("/impact/analyses", json={"repo_url": "https://github.com/acme/demo",
                                                    "base_ref": "main", "head_ref": "feature"}, headers=admin).json()
    assert client.get(f"/impact/analyses/{created['id']}/markdown", headers=admin).status_code == 409

    runner.run_analysis(uuid.UUID(created["id"]))

    detail = client.get(f"/impact/analyses/{created['id']}", headers=viewer).json()
    assert detail["status"] == "completed", detail["error"]
    assert detail["risk_level"] in ("low", "medium", "high", "critical")
    assert detail["files_changed"] == 1 and detail["head_sha"] and detail["duration_ms"] is not None
    report = detail["report"]
    assert {a["path"] for a in report["blast_radius"]["affected"]} == {"lib/api.py", "tests/test_api.py"}
    assert report["cochange"]["missing"][0]["path"] == "docs/core.md"
    assert detail["missing_cochanges"] == 1

    md = client.get(f"/impact/analyses/{created['id']}/markdown", headers=viewer).json()["markdown"]
    assert "Blast Radius" in md and "docs/core.md" in md

    repos = client.get("/impact/repositories", headers=viewer).json()
    assert repos[0]["repo"] == "acme/demo" and repos[0]["analyses"] == 1 and repos[0]["last_analyzed_at"]

    rerun = client.post(f"/impact/analyses/{created['id']}/rerun", headers=admin)
    assert rerun.status_code == 201 and rerun.json()["head_ref"] == "feature"


def test_runner_marks_user_errors_failed_without_raising(tenants, local_repo):
    (_, admin, _), _ = tenants
    created = client.post("/impact/analyses", json={"repo_url": "https://github.com/acme/demo",
                                                    "base_ref": "main", "head_ref": "no-such-branch"}, headers=admin).json()
    runner.run_analysis(uuid.UUID(created["id"]))  # must not raise -> no pointless queue retries
    detail = client.get(f"/impact/analyses/{created['id']}", headers=admin).json()
    assert detail["status"] == "failed" and "no-such-branch" in detail["error"]
