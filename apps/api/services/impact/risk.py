"""
Deployment-risk score: a pure, explainable function of the analysis signals.

Seven factors, each normalised to 0..1, weighted to sum to 100. Every factor
reports its raw evidence so the score is never a black box -- a reviewer can
see exactly which points came from where and disagree with any of them.

    factor        weight  saturates at
    blast_radius    20    25% of the codebase transitively affected / ~15 direct dependents
    change_size     15    ~500 changed lines or ~25 files (exponential saturation)
    hotspot         15    touching the repo's top churn x complexity file
    cochange_gap    15    P(at least one historically-coupled file was forgotten)
    test_gap        15    100% of changed source lines unreachable from any test
    unfamiliarity   10    authors have never committed to any of the changed files
    structural      10    new import cycles, broken imports, deleted depended-on files, complexity jumps

Like gate_engine._compute_gate_result, this function must stay pure: no I/O,
no clock, no randomness -- same signals, same score, every time.
"""
import math
from dataclasses import asdict, dataclass

WEIGHTS = {
    "blast_radius": 20,
    "change_size": 15,
    "hotspot": 15,
    "cochange_gap": 15,
    "test_gap": 15,
    "unfamiliarity": 10,
    "structural": 10,
}

LABELS = {
    "blast_radius": "Blast radius",
    "change_size": "Change size",
    "hotspot": "Hotspot exposure",
    "cochange_gap": "Missing co-changes",
    "test_gap": "Test gap",
    "unfamiliarity": "Author unfamiliarity",
    "structural": "Structural changes",
}

LEVELS = ((25, "low"), (50, "medium"), (70, "high"), (101, "critical"))


@dataclass
class Signals:
    lines_changed: int = 0
    files_changed: int = 0
    graph_size: int = 0
    affected_files: int = 0
    direct_dependents: int = 0
    max_hotspot: float = 0.0
    hotspot_file: str | None = None
    missing_confidences: tuple = ()
    changed_source_lines: int = 0
    untested_source_lines: int = 0
    familiarity: float | None = None  # None = unknown (no history / no authors)
    new_cycles: int = 0
    broken_imports: int = 0
    deleted_with_dependents: int = 0
    complexity_increase: int = 0


@dataclass
class Factor:
    key: str
    label: str
    weight: int
    value: float
    points: float
    detail: str


def _sat(x: float, scale: float) -> float:
    return 1.0 - math.exp(-max(x, 0.0) / scale)


def compute_risk(s: Signals) -> dict:
    factors = []

    frac = (s.affected_files / s.graph_size) if s.graph_size else 0.0
    v = max(min(1.0, frac * 4), _sat(s.direct_dependents, 15))
    factors.append(("blast_radius", v,
                    f"{s.affected_files} of {s.graph_size} modules ({frac:.0%}) transitively depend on the change; "
                    f"{s.direct_dependents} import it directly"))

    v = max(_sat(s.lines_changed, 500), _sat(s.files_changed, 25))
    factors.append(("change_size", v, f"{s.lines_changed} lines across {s.files_changed} files (generated files excluded)"))

    v = min(max(s.max_hotspot, 0.0), 1.0)
    detail = (f"touches {s.hotspot_file} (hotspot score {s.max_hotspot:.2f})" if s.hotspot_file and s.max_hotspot > 0
              else "no frequently-changed complex files touched")
    factors.append(("hotspot", v, detail))

    p_none = 1.0
    for c in s.missing_confidences:
        p_none *= 1.0 - min(max(c, 0.0), 1.0)
    v = 1.0 - p_none
    factors.append(("cochange_gap", v,
                    f"{len(s.missing_confidences)} file(s) usually changed alongside these were not changed"
                    if s.missing_confidences else "every historically coupled file was changed too"))

    v = (s.untested_source_lines / s.changed_source_lines) if s.changed_source_lines else 0.0
    factors.append(("test_gap", v,
                    f"{s.untested_source_lines} of {s.changed_source_lines} changed source lines are in files no test reaches"
                    if s.changed_source_lines else "no source code changed"))

    if s.familiarity is None:
        v, detail = 0.0, "no prior history for these files or authors (not scored)"
    else:
        v, detail = 1.0 - s.familiarity, f"authors have previously worked on {s.familiarity:.0%} of the changed lines"
    factors.append(("unfamiliarity", v, detail))

    raw = 0.5 * s.new_cycles + 0.6 * s.broken_imports + 0.4 * s.deleted_with_dependents + (
        0.3 if s.complexity_increase >= 10 else 0.0)
    parts = []
    if s.new_cycles:
        parts.append(f"{s.new_cycles} new import cycle(s)")
    if s.broken_imports:
        parts.append(f"{s.broken_imports} broken import(s)")
    if s.deleted_with_dependents:
        parts.append(f"{s.deleted_with_dependents} deleted file(s) still depended on")
    if s.complexity_increase >= 10:
        parts.append(f"+{s.complexity_increase} cyclomatic complexity")
    factors.append(("structural", min(raw, 1.0), ", ".join(parts) if parts else "no structural red flags"))

    out = []
    for key, value, detail in factors:
        value = round(min(max(value, 0.0), 1.0), 3)
        out.append(Factor(key, LABELS[key], WEIGHTS[key], value, round(value * WEIGHTS[key], 1), detail))
    score = int(round(sum(f.points for f in out)))
    score = min(max(score, 0), 100)
    level = next(name for bound, name in LEVELS if score < bound)
    return {"score": score, "level": level, "factors": [asdict(f) for f in out]}
