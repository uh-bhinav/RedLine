"""End-to-end engine tests on real (throwaway) git repositories."""
import json

import pytest

from apps.api.scripts import blast_radius as cli
from apps.api.services.impact.engine import analyze
from apps.api.services.impact.gitio import GitRepo, InvalidRefError
from apps.api.services.impact.markdown import COMMENT_MARKER, render

pytestmark = pytest.mark.unit

BASE_FILES = {
    "app/__init__.py": "",
    "app/core.py": "def compute(x):\n    return x * 2\n",
    "app/service.py": "from app.core import compute\n\ndef run(x):\n    return compute(x)\n",
    "app/api.py": "from app.service import run\n\ndef handler(req):\n    return run(req)\n",
    "app/schema.py": "FIELDS = ['id']\n",
    "app/orphan.py": "def lonely():\n    return 1\n",
    "web/src/types.ts": "export type Row = { id: string };\n",
    "web/src/view.ts": "import type { Row } from './types';\nexport const show = (r: Row) => r.id;\n",
    "tests/test_service.py": "from app.service import run\n\ndef test_run():\n    assert run(1) == 2\n",
}


@pytest.fixture
def project(repo):
    repo.commit(BASE_FILES, "initial")
    # schema.py and web/src/types.ts always change together (hidden coupling: no import between them)
    for i in range(4):
        repo.commit({"app/schema.py": f"FIELDS = ['id', 'f{i}']\n",
                     "web/src/types.ts": f"export type Row = {{ id: string; f{i}: string }};\n"}, f"schema v{i}")
    for i in range(3):
        repo.commit({"app/core.py": f"def compute(x):\n    return x * 2 + {i}\n"}, f"core tweak {i}",
                    author=("Bob", "bob@example.com"))
    return repo


def test_core_change_blast_radius_and_test_selection(project):
    base = project.commit({}, "base marker")
    project.branch("feature")
    project.commit({"app/core.py": "def compute(x):\n    if x < 0:\n        return 0\n    return x * 2\n"}, "guard")
    r = analyze(GitRepo(project.path), base, "feature")

    affected = {a["path"]: a["depth"] for a in r["blast_radius"]["affected"]}
    assert affected == {"app/service.py": 1, "app/api.py": 2, "tests/test_service.py": 2}
    assert r["blast_radius"]["surfaces"] == ["app/api.py"]
    assert [s["path"] for s in r["tests"]["selected"]] == ["tests/test_service.py"]
    assert r["tests"]["untested_changes"] == []
    assert r["summary"]["files_changed"] == 1
    assert r["ownership"]["suggested_reviewers"][0]["name"] == "Bob"
    row = r["changed_files"][0]
    assert row["complexity_delta"] == 1 and row["covering_tests"] == 1
    json.dumps(r)  # report must be JSON-serialisable


def test_forgotten_cochange_is_flagged_as_hidden_coupling(project):
    base = project.commit({}, "base marker")
    project.branch("feature")
    project.commit({"app/schema.py": "FIELDS = ['id', 'email']\n"}, "add email")
    r = analyze(GitRepo(project.path), base, "feature")
    missing = r["cochange"]["missing"]
    assert missing and missing[0]["path"] == "web/src/types.ts"
    assert missing[0]["hidden_coupling"] is True and missing[0]["support"] == 5  # 4 schema commits + initial
    assert any("web/src/types.ts" in rec["title"] for rec in r["recommendations"])
    assert r["risk"]["factors"][3]["key"] == "cochange_gap" and r["risk"]["factors"][3]["points"] > 0


def test_untested_change_detected(project):
    base = project.commit({}, "base marker")
    project.branch("feature")
    project.commit({"app/orphan.py": "def lonely():\n    return 2\n"}, "tweak orphan")
    r = analyze(GitRepo(project.path), base, "feature")
    assert r["tests"]["untested_changes"] == ["app/orphan.py"]
    test_gap = next(f for f in r["risk"]["factors"] if f["key"] == "test_gap")
    assert test_gap["value"] == 1.0


def test_deletion_breaks_importers_and_new_cycle_detected(project):
    base = project.commit({}, "base marker")
    project.branch("feature")
    project.commit({
        "app/service.py": None,  # still imported by api.py and the test
        "app/core.py": "from app.api import handler\n\ndef compute(x):\n    return x\n",  # core -> api -> ... cycle? no: service gone
        "app/schema.py": "from app.orphan import lonely\nFIELDS = []\n",
        "app/orphan.py": "from app.schema import FIELDS\n\ndef lonely():\n    return 1\n",
    }, "refactor")
    r = analyze(GitRepo(project.path), base, "feature")
    broken = {(b["file"], b["spec"]) for b in r["structure"]["broken_imports"]}
    assert ("app/api.py", "app.service") in broken
    assert ("tests/test_service.py", "app.service") in broken
    assert r["structure"]["deleted_with_dependents"][0]["path"] == "app/service.py"
    assert ["app/orphan.py", "app/schema.py"] in r["structure"]["new_cycles"]
    assert r["recommendations"][0]["severity"] == "critical"
    assert r["risk"]["level"] in ("medium", "high", "critical")


def test_typescript_rename_tracked(project):
    base = project.commit({}, "base marker")
    project.branch("feature")
    project.mv("web/src/types.ts", "web/src/models.ts")
    project.commit({"web/src/view.ts": "import type { Row } from './models';\nexport const show = (r: Row) => r.id;\n"},
                   "rename types")
    r = analyze(GitRepo(project.path), base, "feature")
    statuses = {c["path"]: (c["status"], c["old_path"]) for c in r["changed_files"]}
    assert statuses["web/src/models.ts"] == ("R", "web/src/types.ts")
    assert r["structure"]["broken_imports"] == []


def test_merge_base_excludes_unrelated_base_progress(project):
    fork = project.commit({}, "fork point")
    project.branch("feature")
    project.commit({"app/orphan.py": "def lonely():\n    return 3\n"}, "feature work")
    project.checkout("main")
    project.commit({"app/core.py": "def compute(x):\n    return 0\n"}, "unrelated main work")
    r = analyze(GitRepo(project.path), "main", "feature")
    assert r["merge_base_sha"] == fork
    assert [c["path"] for c in r["changed_files"]] == ["app/orphan.py"]


def test_already_merged_branch_still_analysed(project):
    project.commit({}, "fork point")
    project.branch("feature")
    project.commit({"app/orphan.py": "def lonely():\n    return 4\n"}, "feature work")
    project.checkout("main")
    project.commit({"app/core.py": "def compute(x):\n    return 1\n"}, "main moves on")
    project.merge("feature", "Merge feature")
    project.commit({"app/api.py": "from app.service import run\n"}, "after merge")
    r = analyze(GitRepo(project.path), "main", "feature")
    assert [c["path"] for c in r["changed_files"]] == ["app/orphan.py"]


def test_empty_change_is_low_risk(project):
    sha = project.commit({}, "noop")
    r = analyze(GitRepo(project.path), sha, sha)
    assert r["risk"]["score"] == 0 and r["recommendations"][0]["title"] == "Low-risk change"


def test_invalid_ref_raises(project):
    with pytest.raises(InvalidRefError):
        analyze(GitRepo(project.path), "--upload-pack=evil", "HEAD")
    with pytest.raises(InvalidRefError):
        analyze(GitRepo(project.path), "does-not-exist", "HEAD")


def test_markdown_render_and_cli(project, tmp_path, monkeypatch):
    base = project.commit({}, "base marker")
    project.branch("feature")
    project.commit({"app/schema.py": "FIELDS = ['id', 'x']\n"}, "schema only")
    r = analyze(GitRepo(project.path), base, "feature")
    md = render(r, title="Add x", link="https://example.test/r/1")
    assert md.startswith(COMMENT_MARKER)
    assert "Blast Radius" in md and "web/src/types.ts" in md and "https://example.test/r/1" in md

    out_json, out_md, summary = tmp_path / "r.json", tmp_path / "r.md", tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    code = cli.main(["--repo", project.path, "--base", base, "--head", "feature",
                     "--json", str(out_json), "--markdown", str(out_md), "--step-summary"])
    assert code == 0
    assert json.loads(out_json.read_text())["risk"]["level"] == r["risk"]["level"]
    assert out_md.read_text().startswith(COMMENT_MARKER) and summary.read_text()
    assert cli.main(["--repo", project.path, "--base", base, "--head", "feature", "--fail-on", "low"]) == 1
    assert cli.main(["--repo", project.path, "--base", "nope", "--head", "feature"]) == 2
