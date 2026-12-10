"""
Test-impact analysis: which tests can observe this change, and which changed
code no test can reach at all.

A test is selected when it
  1. is itself changed, or
  2. transitively imports a changed file (reverse dependency BFS), or
  3. historically changes together with a changed file (co-change rule) --
     catches integration tests that exercise code over HTTP/CLI rather than
     importing it.
"""
import posixpath

from apps.api.services.impact.cochange import rules_from
from apps.api.services.impact.sources import is_test_file, language_of


def analyze(graph, changed_files: list, history, all_test_files: set) -> dict:
    changed_paths = {cf.path for cf in changed_files if cf.status != "D"}
    changed_sources = [
        cf for cf in changed_files
        if cf.status != "D" and language_of(cf.path) and not is_test_file(cf.path)
    ]
    reasons: dict = {}

    for p in sorted(changed_paths):
        if p in all_test_files:
            reasons.setdefault(p, []).append("changed in this change")

    reached_by: dict = {}  # changed source -> tests that reach it
    for cf in changed_sources:
        deps = graph.dependents([cf.path])
        tests = sorted(t for t in deps if t in all_test_files)
        reached_by[cf.path] = set(tests)
        for t in tests:
            depth = deps[t][0]
            hop = "imports" if depth == 1 else f"reaches via {depth} imports"
            reasons.setdefault(t, []).append(f"{hop} {cf.path}")

    for cf in changed_sources:
        for rule in rules_from(history, cf.path):
            if rule.target in all_test_files:
                reached_by[cf.path].add(rule.target)
                reasons.setdefault(rule.target, []).append(
                    f"changed together with {cf.path} in {round(rule.confidence * 100)}% of its commits"
                )

    selected = [{"path": t, "reasons": r[:3]} for t, r in sorted(reasons.items())]
    untested = sorted(p for p, tests in reached_by.items() if not tests)

    py_tests = [s["path"] for s in selected if s["path"].endswith(".py") and posixpath.basename(s["path"]) != "conftest.py"]
    js_tests = [s["path"] for s in selected if language_of(s["path"]) in ("typescript", "javascript")]
    commands = {}
    if py_tests:
        commands["pytest"] = "pytest " + " ".join(py_tests[:40])
    if js_tests:
        commands["vitest"] = "npx vitest run " + " ".join(js_tests[:40])

    total = len(all_test_files)
    return {
        "selected": selected,
        "selected_count": len(selected),
        "total_tests": total,
        "reduction_pct": round(100 * (1 - len(selected) / total), 1) if total else 0.0,
        "untested_changes": untested,
        "commands": commands,
        "covering": {p: len(t) for p, t in reached_by.items()},
    }
