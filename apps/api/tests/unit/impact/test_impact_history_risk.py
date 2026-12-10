from collections import Counter

import pytest

from apps.api.services.impact import cochange
from apps.api.services.impact.gitio import ChangedFile, Commit
from apps.api.services.impact.graph import DepGraph
from apps.api.services.impact.history import mine
from apps.api.services.impact.ownership import analyze as ownership_analyze
from apps.api.services.impact.ownership import bus_factor
from apps.api.services.impact.risk import WEIGHTS, Signals, compute_risk

pytestmark = pytest.mark.unit


def _c(i, files, email="a@x", name="A", ts=None):
    return Commit(sha=f"{i:040x}", author_name=name, author_email=email, timestamp=ts or 1_700_000_000 + i,
                  subject=f"c{i}", files=[(f, 1, 0) for f in files])


def _history():
    commits = []
    # schema.py and client.ts change together 4 times; schema alone once
    for i in range(4):
        commits.append(_c(i, ["schema.py", "client.ts"]))
    commits.append(_c(10, ["schema.py"]))
    # CHANGELOG changes in every commit -> no lift, predicts nothing
    commits = [Commit(c.sha, c.author_name, c.author_email, c.timestamp, c.subject, c.files + [("CHANGELOG.md", 1, 0)])
               for c in commits]
    for i in range(20, 26):
        commits.append(_c(i, ["other.py", "CHANGELOG.md"]))
    # one bulk commit touching 40 files must not create coupling
    commits.append(_c(99, [f"bulk{j}.py" for j in range(39)] + ["schema.py"]))
    return list(reversed(commits))


def test_mine_counts_churn_and_excludes_bulk_from_cochange():
    h = mine(_history(), max_cochange_files=30)
    assert h.files["schema.py"].commits == 6
    assert h.files["schema.py"].eligible_commits == 5  # bulk excluded
    assert "bulk0.py" not in h.neighbors
    assert h.neighbors["schema.py"]["client.ts"] == 4


def test_rules_confidence_lift_and_ubiquitous_files_filtered():
    h = mine(_history())
    rules = {r.target: r for r in cochange.rules_from(h, "schema.py")}
    assert rules["client.ts"].support == 4
    assert rules["client.ts"].confidence == 0.8
    assert "CHANGELOG.md" not in rules  # in every commit -> lift ~1


def test_missing_cochange_and_hidden_coupling():
    h = mine(_history())
    g = DepGraph(nodes={"schema.py", "client.ts"})
    result = cochange.analyze(h, {"schema.py"}, {"schema.py", "client.ts", "CHANGELOG.md"}, g)
    assert [m["path"] for m in result["missing"]] == ["client.ts"]
    m = result["missing"][0]
    assert m["hidden_coupling"] is True and m["examples"]
    g.add_edge("client.ts", "schema.py")
    assert cochange.analyze(h, {"schema.py"}, {"schema.py", "client.ts"}, g)["missing"][0]["hidden_coupling"] is False


def test_coupled_file_changed_too_is_satisfied_not_missing():
    h = mine(_history())
    result = cochange.analyze(h, {"schema.py", "client.ts"}, {"schema.py", "client.ts"}, DepGraph())
    assert result["missing"] == [] and result["satisfied"]


def test_deleted_target_is_not_reported_missing():
    h = mine(_history())
    assert cochange.analyze(h, {"schema.py"}, {"schema.py"}, DepGraph())["missing"] == []


# -- ownership -------------------------------------------------------------------
def test_bus_factor():
    assert bus_factor(Counter({"a": 9, "b": 1})) == 1
    assert bus_factor(Counter({"a": 5, "b": 4, "c": 1})) == 2
    assert bus_factor(Counter()) == 0


def test_ownership_familiarity_and_reviewers_exclude_authors():
    commits = [_c(i, ["core.py"], email="owner@x", name="Owner") for i in range(5)]
    commits += [_c(10, ["core.py", "ui.ts"], email="dev@x", name="Dev")]
    h = mine(commits)
    changed = [ChangedFile("core.py", "M", added=10), ChangedFile("ui.ts", "M", added=30), ChangedFile("new.py", "A", added=5)]
    own = ownership_analyze(h, changed, {"dev@x": "Dev"})
    assert own["familiarity"] == 1.0  # Dev touched both existing files before
    assert [r["name"] for r in own["suggested_reviewers"]] == ["Owner"]
    assert own["per_file"]["new.py"]["new_file"] is True
    stranger = ownership_analyze(h, changed, {"new@x": "Newcomer"})
    assert stranger["familiarity"] == 0.0
    assert ownership_analyze(h, changed, {})["familiarity"] is None


# -- risk ------------------------------------------------------------------------
def test_weights_sum_to_100():
    assert sum(WEIGHTS.values()) == 100


def test_empty_change_is_zero_low():
    r = compute_risk(Signals())
    assert r["score"] == 0 and r["level"] == "low"
    assert {f["key"] for f in r["factors"]} == set(WEIGHTS)


def test_risk_is_bounded_and_maxes_at_critical():
    r = compute_risk(Signals(
        lines_changed=10_000, files_changed=500, graph_size=100, affected_files=100, direct_dependents=200,
        max_hotspot=1.0, hotspot_file="x.py", missing_confidences=(1.0,), changed_source_lines=100,
        untested_source_lines=100, familiarity=0.0, new_cycles=5, broken_imports=5,
    ))
    assert 95 <= r["score"] <= 100 and r["level"] == "critical"
    assert all(0 <= f["value"] <= 1 for f in r["factors"])


@pytest.mark.parametrize("field,low,high", [
    ("lines_changed", 10, 800), ("affected_files", 1, 40), ("untested_source_lines", 0, 50),
    ("broken_imports", 0, 1), ("new_cycles", 0, 1),
])
def test_risk_is_monotonic(field, low, high):
    base = dict(graph_size=100, changed_source_lines=50, familiarity=1.0)
    a = compute_risk(Signals(**base, **{field: low}))["score"]
    b = compute_risk(Signals(**base, **{field: high}))["score"]
    assert b > a


def test_cochange_gap_combines_probabilities():
    one = compute_risk(Signals(missing_confidences=(0.5,)))
    two = compute_risk(Signals(missing_confidences=(0.5, 0.5)))
    f1 = next(f for f in one["factors"] if f["key"] == "cochange_gap")
    f2 = next(f for f in two["factors"] if f["key"] == "cochange_gap")
    assert f1["value"] == 0.5 and f2["value"] == 0.75


def test_unknown_familiarity_not_scored():
    f = next(f for f in compute_risk(Signals(familiarity=None))["factors"] if f["key"] == "unfamiliarity")
    assert f["points"] == 0 and "not scored" in f["detail"]


@pytest.mark.parametrize("lines,level", [(0, "low")])
def test_levels(lines, level):
    assert compute_risk(Signals(lines_changed=lines))["level"] == level


def test_risk_is_deterministic():
    s = Signals(lines_changed=321, files_changed=7, graph_size=50, affected_files=9, direct_dependents=3,
                missing_confidences=(0.6, 0.8), changed_source_lines=200, untested_source_lines=40, familiarity=0.4)
    assert compute_risk(s) == compute_risk(s)


def test_lockfile_is_never_a_rule_source_but_can_be_a_target():
    commits = [_c(i, ["package.json", "package-lock.json"]) for i in range(5)] + [_c(9 + i, ["src/a.ts"]) for i in range(10)]
    h = mine(list(reversed(commits)))
    assert cochange.analyze(h, {"package-lock.json"}, {"package.json", "package-lock.json"}, DepGraph())["missing"] == []
    missing = cochange.analyze(h, {"package.json"}, {"package.json", "package-lock.json"}, DepGraph())["missing"]
    assert [m["path"] for m in missing] == ["package-lock.json"]
