"""
Blast Radius engine: one change in, one explained risk report out.

    analyze(repo, base_ref, head_ref) -> dict (JSON-serialisable)

The change is everything `head` introduces relative to its merge base with
`base` -- exactly what a pull request shows. Both sides are read from git's
object database (no checkout), the dependency graph is built for both so the
report can say what the change *added* (cycles, broken imports, new
dependencies), and history is mined only up to the merge base.
"""
import posixpath
import time
from bisect import bisect_right

from apps.api.services.impact import REPORT_SCHEMA_VERSION, cochange, ownership, tests_map
from apps.api.services.impact.complexity import complexity_of
from apps.api.services.impact.gitio import GitRepo
from apps.api.services.impact.graph import build_graph
from apps.api.services.impact.history import mine
from apps.api.services.impact.risk import Signals, compute_risk
from apps.api.services.impact.sources import (
    MAX_SOURCE_BYTES,
    MAX_SOURCE_FILES,
    is_generated,
    is_skipped_path,
    is_test_file,
    language_of,
)

HISTORY_DEPTH = 2000
GRAPH_NODE_LIMIT = 60
AFFECTED_LIST_LIMIT = 200
HOTSPOT_FLAG = 0.5
HOTSPOT_MIN_POPULATION = 40


def _analysable(tree: dict) -> dict:
    picked = {
        p: e for p, e in tree.items()
        if language_of(p) and not is_skipped_path(p) and e.size <= MAX_SOURCE_BYTES
    }
    if len(picked) > MAX_SOURCE_FILES:
        picked = dict(sorted(picked.items())[:MAX_SOURCE_FILES])
    return picked


def _tsconfigs(tree: dict) -> dict:
    return {
        p: e for p, e in tree.items()
        if posixpath.basename(p).startswith("tsconfig") and p.endswith(".json") and not is_skipped_path(p)
    }


def _percentile(sorted_values: list, v: float) -> float:
    return bisect_right(sorted_values, v) / len(sorted_values) if sorted_values else 0.0


class _Timer:
    def __init__(self):
        self.marks: dict = {}
        self._t = time.perf_counter()

    def lap(self, name: str) -> None:
        now = time.perf_counter()
        self.marks[name] = round((now - self._t) * 1000)
        self._t = now


def analyze(repo: GitRepo, base_ref: str, head_ref: str, *, authors: dict | None = None,
            history_depth: int = HISTORY_DEPTH) -> dict:
    timer = _Timer()
    base_sha = repo.resolve(base_ref)
    head_sha = repo.resolve(head_ref)
    merge_base = repo.merge_base(base_sha, head_sha)
    if merge_base == head_sha and base_sha != head_sha:
        # head is already merged into base (e.g. a merged pull request):
        # compare against base as it was just before the merge.
        before_merge = repo.merged_base(base_sha, head_sha)
        if before_merge:
            base_sha = before_merge
            merge_base = repo.merge_base(base_sha, head_sha)
    changed = repo.diff(merge_base, head_sha)
    timer.lap("diff")

    head_tree = repo.ls_tree(head_sha)
    base_tree = repo.ls_tree(merge_base)
    head_src = _analysable(head_tree)
    base_src = _analysable(base_tree)
    head_ts, base_ts = _tsconfigs(head_tree), _tsconfigs(base_tree)
    changed_blobs = [head_tree[cf.path].blob for cf in changed if cf.path in head_tree and head_tree[cf.path].size <= 4096 * 1024]
    wanted = [e.blob for e in (*head_src.values(), *base_src.values(), *head_ts.values(), *base_ts.values())]
    raw = repo.read_blobs(wanted + changed_blobs)
    text = {sha: data.decode("utf-8", "replace") for sha, data in raw.items()}
    timer.lap("read")

    parse_cache: dict = {}
    head_graph = build_graph(
        {p: (e.blob, text.get(e.blob, "")) for p, e in head_src.items()},
        set(head_tree), {p: text.get(e.blob, "") for p, e in head_ts.items()}, parse_cache,
    )
    base_graph = build_graph(
        {p: (e.blob, text.get(e.blob, "")) for p, e in base_src.items()},
        set(base_tree), {p: text.get(e.blob, "") for p, e in base_ts.items()}, parse_cache,
    )
    timer.lap("graph")

    history = mine(repo.log(merge_base, history_depth))
    if authors is None:
        authors = {}
        for c in repo.log(head_sha, 500, exclude=merge_base):
            authors.setdefault(c.author_email, c.author_name)
    timer.lap("history")

    # -- complexity & hotspots ---------------------------------------------
    cx_cache: dict = {}

    def cx(path: str, blob: str):
        key = (blob, language_of(path))
        if key not in cx_cache:
            cx_cache[key] = complexity_of(path, text.get(blob, ""))
        return cx_cache[key]

    candidates = []
    for p, e in head_src.items():
        fh = history.files.get(p)
        # Churn = non-bulk commits: an initial import or a repo-wide format
        # sweep touches every file once and says nothing about instability.
        if fh is None or fh.eligible_commits < 2 or is_test_file(p) or is_generated(p, raw.get(e.blob, b"")[:400]):
            continue
        c = cx(p, e.blob).total
        if c > 0:
            candidates.append((p, fh.eligible_commits, c))
    churn_sorted = sorted(c[1] for c in candidates)
    cx_sorted = sorted(c[2] for c in candidates)
    # Percentiles are relative; with a short history every file that changed
    # twice would look "hot". Scale by how much evidence there is (full
    # strength from HOTSPOT_MIN_POPULATION candidate files upward).
    evidence = min(1.0, len(candidates) / HOTSPOT_MIN_POPULATION)
    hotspot_score = {
        p: round(_percentile(churn_sorted, ch) * _percentile(cx_sorted, c) * evidence, 3) for p, ch, c in candidates
    }
    changed_paths = {cf.path for cf in changed}
    hotspot_points = sorted(
        ({"path": p, "churn": ch, "complexity": c, "score": hotspot_score[p], "changed": p in changed_paths}
         for p, ch, c in candidates),
        key=lambda h: (-h["score"], h["path"]),
    )
    timer.lap("complexity")

    # -- blast radius -------------------------------------------------------
    starts = sorted(cf.path for cf in changed if cf.status != "D" and cf.path in head_graph.nodes)
    deps = head_graph.dependents(starts)
    direct = sum(1 for d, _ in deps.values() if d == 1)
    affected = [
        {"path": p, "depth": d, "via": via, "is_test": is_test_file(p)}
        for p, (d, via) in sorted(deps.items(), key=lambda kv: (kv[1][0], kv[0]))
    ]
    surfaces = [
        a["path"] for a in affected
        if not a["is_test"] and not head_graph.reverse.get(a["path"])
    ]

    deleted_with_dependents = []
    for cf in changed:
        if cf.status == "D" or (cf.status == "R" and cf.old_path):
            gone = cf.old_path if cf.status == "R" else cf.path
            still = sorted(i for i in base_graph.reverse.get(gone, ()) if i in head_tree and i not in changed_paths)
            if still:
                deleted_with_dependents.append({"path": gone, "dependents": still[:10]})

    graph_nodes = [{"id": p, "depth": 0, "via": None, "changed": True, "is_test": is_test_file(p),
                    "language": language_of(p)} for p in starts]
    for a in affected:
        if len(graph_nodes) >= GRAPH_NODE_LIMIT:
            break
        if a["depth"] <= 3:
            graph_nodes.append({"id": a["path"], "depth": a["depth"], "via": a["via"], "changed": False,
                                "is_test": a["is_test"], "language": language_of(a["path"])})
    node_ids = {n["id"] for n in graph_nodes}
    graph_edges = sorted(
        ({"source": s, "target": t} for s in node_ids for t in head_graph.forward.get(s, ()) if t in node_ids),
        key=lambda e: (e["source"], e["target"]),
    )

    # -- structure diff -----------------------------------------------------
    base_cycles = {frozenset(c) for c in base_graph.cycles()}
    new_cycles = [c for c in head_graph.cycles() if frozenset(c) not in base_cycles and set(c) & changed_paths]
    base_unresolved = {(b.file, b.spec) for b in base_graph.unresolved}
    broken = [
        {"file": b.file, "spec": b.spec, "line": b.line}
        for b in head_graph.unresolved if (b.file, b.spec) not in base_unresolved
    ]
    head_edges, base_edges = head_graph.edges(), base_graph.edges()
    edges_added = sorted((s, t) for s, t in head_edges - base_edges if s in changed_paths)
    edges_removed = sorted((s, t) for s, t in base_edges - head_edges if s in changed_paths)

    complexity_increases = []
    file_rows = []
    total_cx_delta = 0
    for cf in changed:
        lang = language_of(cf.path)
        before = after = None
        if lang:
            old = cf.old_path or cf.path
            if cf.status != "A" and old in base_tree and old in base_src:
                before = cx(old, base_tree[old].blob)
            if cf.status != "D" and cf.path in head_src:
                after = cx(cf.path, head_tree[cf.path].blob)
            if before and after and lang == "python":
                for fn, cc in after.functions.items():
                    prev = before.functions.get(fn)
                    if prev is not None and cc - prev >= 3:
                        complexity_increases.append({"path": cf.path, "function": fn, "before": prev, "after": cc})
        delta = (after.total if after else 0) - (before.total if before else 0)
        if lang and not is_test_file(cf.path):
            total_cx_delta += max(delta, 0)
        head_entry = head_tree.get(cf.path)
        generated = is_generated(cf.path, raw.get(head_entry.blob, b"")[:400] if head_entry else None)
        fh = history.files.get(cf.old_path or cf.path)
        file_dependents = head_graph.dependents([cf.path]) if cf.path in head_graph.nodes else {}
        file_rows.append({
            "path": cf.path,
            "old_path": cf.old_path,
            "status": cf.status,
            "language": lang,
            "added": cf.added,
            "deleted": cf.deleted,
            "binary": cf.binary,
            "generated": generated,
            "is_test": is_test_file(cf.path),
            "complexity_before": before.total if before else None,
            "complexity_after": after.total if after else None,
            "complexity_delta": delta if lang else None,
            "hotspot_score": hotspot_score.get(cf.path, 0.0),
            "churn_commits": fh.commits if fh else 0,
            "direct_dependents": sum(1 for d, _ in file_dependents.values() if d == 1),
            "transitive_dependents": len(file_dependents),
        })
    complexity_increases.sort(key=lambda c: (-(c["after"] - c["before"]), c["path"], c["function"]))
    timer.lap("structure")

    # -- tests, co-change, ownership ---------------------------------------
    all_tests = {p for p in head_src if is_test_file(p)}
    tests = tests_map.analyze(head_graph, changed, history, all_tests)
    covering = tests["covering"]
    co = cochange.analyze(history, changed_paths | {cf.old_path for cf in changed if cf.old_path}, set(head_tree), head_graph)
    own = ownership.analyze(history, changed, authors)
    for row in file_rows:
        row["covering_tests"] = covering.get(row["path"], 0)
        row.update(own["per_file"].get(row["path"], {}))
    timer.lap("insights")

    # -- risk ----------------------------------------------------------------
    counted = [r for r in file_rows if not r["generated"] and not r["binary"]]
    lines_changed = sum(r["added"] + r["deleted"] for r in counted)
    src_rows = [r for r in counted if r["language"] and not r["is_test"] and r["status"] != "D"]
    untested = set(tests["untested_changes"])
    modified_hot = [(r["hotspot_score"], r["path"]) for r in file_rows if r["status"] in ("M", "R")]
    max_hot = max(modified_hot, default=(0.0, None))
    signals = Signals(
        lines_changed=lines_changed,
        files_changed=len(counted),
        # Production blast radius: tests can observe the change too, but they
        # are reported (and scored) by test impact, not as deployment surface.
        graph_size=sum(1 for n in head_graph.nodes if not is_test_file(n)),
        affected_files=sum(1 for p in deps if not is_test_file(p)),
        direct_dependents=sum(1 for p, (d, _) in deps.items() if d == 1 and not is_test_file(p)),
        max_hotspot=max_hot[0],
        hotspot_file=max_hot[1],
        # Shrink by support: 3-for-3 is suggestive, 30-for-30 is near-certain.
        missing_confidences=tuple(m["confidence"] * m["support"] / (m["support"] + 2) for m in co["missing"]),
        changed_source_lines=sum(r["added"] + r["deleted"] for r in src_rows),
        untested_source_lines=sum(r["added"] + r["deleted"] for r in src_rows if r["path"] in untested),
        familiarity=own["familiarity"],
        new_cycles=len(new_cycles),
        broken_imports=len(broken),
        deleted_with_dependents=len(deleted_with_dependents),
        complexity_increase=total_cx_delta,
    )
    risk = compute_risk(signals)
    timer.lap("risk")

    structure = {
        "new_cycles": new_cycles[:10],
        "broken_imports": broken[:25],
        "deleted_with_dependents": deleted_with_dependents,
        "edges_added": [{"source": s, "target": t} for s, t in edges_added[:50]],
        "edges_removed": [{"source": s, "target": t} for s, t in edges_removed[:50]],
        "complexity_increases": complexity_increases[:15],
    }
    report = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "base_sha": base_sha,
        "head_sha": head_sha,
        "merge_base_sha": merge_base,
        "risk": risk,
        "summary": {
            "files_changed": len(changed),
            "lines_added": sum(cf.added for cf in changed),
            "lines_deleted": sum(cf.deleted for cf in changed),
            "graph_files": len(head_graph.nodes),
            "affected_files": len(deps),
            "direct_dependents": direct,
            "blast_radius_pct": round(100 * signals.affected_files / signals.graph_size, 1) if signals.graph_size else 0.0,
            "production_files": signals.graph_size,
            "production_affected": signals.affected_files,
            "tests_selected": tests["selected_count"],
            "tests_total": tests["total_tests"],
            "untested_changes": len(tests["untested_changes"]),
            "missing_cochanges": co["missing_total"],
            "hotspots_touched": sum(1 for r in file_rows if r["hotspot_score"] >= HOTSPOT_FLAG),
            "new_cycles": len(new_cycles),
            "broken_imports": len(broken),
            "history_commits": history.commits_considered,
            "authors": own["authors"],
        },
        "changed_files": file_rows,
        "blast_radius": {
            "affected": affected[:AFFECTED_LIST_LIMIT],
            "affected_total": len(affected),
            "surfaces": surfaces[:25],
            "graph": {"nodes": graph_nodes, "edges": graph_edges, "truncated": len(starts) + len(affected) > len(graph_nodes)},
        },
        "cochange": co,
        "tests": tests,
        "hotspots": {"points": hotspot_points[:250], "top": hotspot_points[:10]},
        "ownership": {
            "suggested_reviewers": own["suggested_reviewers"],
            "familiarity": own["familiarity"],
            "authors": own["authors"],
        },
        "structure": structure,
        "recommendations": recommendations(risk, co, tests, structure, file_rows, own),
        "stats": {
            "durations_ms": timer.marks,
            "parse_errors": head_graph.parse_errors,
            "languages": _language_counts(head_src),
        },
    }
    return report


def _language_counts(src: dict) -> dict:
    counts: dict = {}
    for p in src:
        lang = language_of(p)
        counts[lang] = counts.get(lang, 0) + 1
    return counts


def recommendations(risk: dict, co: dict, tests: dict, structure: dict, rows: list, own: dict) -> list:
    """Deterministic, prioritised next steps for the reviewer."""
    recs = []
    for b in structure["broken_imports"][:5]:
        recs.append({"severity": "critical", "title": f"Broken import in {b['file']}",
                     "detail": f"line {b['line']}: `{b['spec']}` no longer resolves to a file in the repository."})
    for d in structure["deleted_with_dependents"][:5]:
        recs.append({"severity": "high", "title": f"{d['path']} was removed but is still imported",
                     "detail": "Still imported by " + ", ".join(d["dependents"][:5]) + "."})
    for c in structure["new_cycles"][:3]:
        recs.append({"severity": "high", "title": "New import cycle",
                     "detail": " → ".join(c[:6]) + (" → …" if len(c) > 6 else "")})
    for m in co["missing"][:6]:
        sev = "high" if m["confidence"] >= 0.7 else "medium"
        src = m["because"][0]["source"]
        hidden = " There is no import between them, so no compiler or test will flag it." if m["hidden_coupling"] else ""
        recs.append({"severity": sev, "title": f"Did you forget {m['path']}?",
                     "detail": f"It changed together with {src} in {round(m['confidence'] * 100)}% of past commits "
                               f"({m['support']} times).{hidden}"})
    hot = sorted((r for r in rows if r["hotspot_score"] >= HOTSPOT_FLAG and r["status"] in ("M", "R")),
                 key=lambda r: -r["hotspot_score"])
    for r in hot[:3]:
        recs.append({"severity": "medium", "title": f"Extra scrutiny: {r['path']} is a hotspot",
                     "detail": f"Changed in {r['churn_commits']} commits and among the most complex files "
                               f"(complexity {r['complexity_after']}). Defects cluster in files like this."})
    for p in tests["untested_changes"][:4]:
        recs.append({"severity": "medium", "title": f"No test reaches {p}",
                     "detail": "No test file imports it, directly or transitively, and none changes with it historically."})
    for c in structure["complexity_increases"][:3]:
        recs.append({"severity": "low", "title": f"Complexity up in {c['function']}",
                     "detail": f"{c['path']}: cyclomatic complexity {c['before']} → {c['after']}."})
    if own["suggested_reviewers"]:
        names = ", ".join(r["name"] for r in own["suggested_reviewers"])
        recs.append({"severity": "info", "title": "Suggested reviewers", "detail": f"Most history on the changed code: {names}."})
    single = [r["path"] for r in rows if r.get("bus_factor") == 1 and r["status"] != "A"]
    if single:
        recs.append({"severity": "info", "title": f"Single-owner code ({len(single)} file(s))",
                     "detail": "One person made ≥75% of the commits to " + ", ".join(single[:3]) + "."})
    if tests["selected"]:
        recs.append({"severity": "info",
                     "title": f"Run {tests['selected_count']} of {tests['total_tests']} test files",
                     "detail": "Only these can observe the change: " +
                               ", ".join(s["path"] for s in tests["selected"][:5]) +
                               (" …" if tests["selected_count"] > 5 else "")})
    if not recs or risk["level"] == "low" and not any(r["severity"] in ("critical", "high") for r in recs):
        recs.insert(0, {"severity": "info", "title": "Low-risk change",
                        "detail": "Small blast radius and nothing historically coupled appears to be missing."})
    return recs
