"""
Logical coupling via association rules over commit history.

For files A and B:
    support(A,B)    = commits that changed both
    confidence(A→B) = support / commits that changed A
    lift(A→B)       = confidence / P(B)        (P(B) = B's share of commits)

A rule A→B is kept when support, confidence and lift all clear their
thresholds -- lift filters out files that change in *every* commit (a
CHANGELOG, a version file) and therefore predict nothing.

"Missing co-change": the change touches A, history says A→B with high
confidence, and the change does not touch B. When A and B have no import
relationship in either direction the coupling is *hidden* -- the kind no
compiler, linter or test will catch (API schema ↔ generated client types,
config ↔ docs, migration ↔ model).
"""
import posixpath
from dataclasses import dataclass

from apps.api.services.impact.sources import GENERATED_NAMES

MIN_SUPPORT = 3
MIN_CONFIDENCE = 0.5
MIN_LIFT = 1.5


@dataclass
class Rule:
    source: str
    target: str
    support: int
    confidence: float
    lift: float


def rules_from(history, source: str, *, min_support: int = MIN_SUPPORT, min_confidence: float = MIN_CONFIDENCE,
               min_lift: float = MIN_LIFT) -> list:
    fh = history.files.get(source)
    if fh is None or fh.eligible_commits == 0 or history.eligible_commits == 0:
        return []
    rules = []
    for target, support in history.neighbors.get(source, {}).items():
        if support < min_support:
            continue
        confidence = support / fh.eligible_commits
        p_target = history.files[target].eligible_commits / history.eligible_commits
        lift = confidence / p_target if p_target else 0.0
        if confidence >= min_confidence and lift >= min_lift:
            rules.append(Rule(source, target, support, round(confidence, 3), round(lift, 2)))
    return sorted(rules, key=lambda r: (-r.confidence, -r.support, r.target))


def _linked(graph, a: str, b: str) -> bool:
    return b in graph.forward.get(a, ()) or a in graph.forward.get(b, ())


def _path_between(graph, a: str, b: str, limit: int = 4) -> bool:
    """True if either file reaches the other within `limit` import hops."""
    for src, dst in ((a, b), (b, a)):
        frontier, seen = {src}, {src}
        for _ in range(limit):
            nxt = set()
            for n in frontier:
                for m in graph.forward.get(n, ()):
                    if m == dst:
                        return True
                    if m not in seen:
                        seen.add(m)
                        nxt.add(m)
            frontier = nxt
            if not frontier:
                break
    return False


def analyze(history, changed: set, head_paths: set, graph, *, limit: int = 15) -> dict:
    """-> {"missing": [...], "satisfied": [...]}, JSON-ready."""
    missing: dict = {}
    satisfied = []
    for source in sorted(changed):
        if posixpath.basename(source) in GENERATED_NAMES:
            continue  # lockfiles change with everything; weak evidence as a *source*
        for rule in rules_from(history, source):
            if rule.target in changed:
                if rule.source < rule.target:
                    satisfied.append(
                        {"source": rule.source, "target": rule.target, "confidence": rule.confidence, "support": rule.support}
                    )
                continue
            if rule.target not in head_paths:
                continue  # deleted/renamed away since -- nothing to forget
            entry = missing.get(rule.target)
            because = {"source": rule.source, "confidence": rule.confidence, "support": rule.support, "lift": rule.lift}
            if entry is None:
                missing[rule.target] = {"path": rule.target, "because": [because]}
            else:
                entry["because"].append(because)

    out = []
    for target, entry in missing.items():
        entry["because"].sort(key=lambda b: (-b["confidence"], -b["support"]))
        best = entry["because"][0]
        pair = tuple(sorted((best["source"], target)))
        entry.update(
            confidence=best["confidence"],
            support=best["support"],
            lift=best["lift"],
            hidden_coupling=not any(_path_between(graph, b["source"], target) or _linked(graph, b["source"], target)
                                    for b in entry["because"]),
            examples=[{"sha": sha, "subject": subj} for sha, subj in history.examples.get(pair, [])],
        )
        out.append(entry)
    out.sort(key=lambda e: (-e["confidence"], -e["support"], e["path"]))
    return {"missing": out[:limit], "satisfied": satisfied[:limit], "missing_total": len(out)}
