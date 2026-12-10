"""
Render a Blast Radius report as GitHub-flavoured markdown (PR comment and
CI step summary). The hidden marker lets the CI job update its own comment
in place instead of posting a new one on every push.
"""
COMMENT_MARKER = "<!-- redline-blast-radius -->"

_LEVEL_ICON = {"low": "🟢", "medium": "🟡", "high": "🟠", "critical": "🔴"}
_SEV_ICON = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "⚪", "info": "ℹ️"}


def _bar(value: float, width: int = 10) -> str:
    filled = int(round(max(0.0, min(1.0, value)) * width))
    return "█" * filled + "░" * (width - filled)


def render(report: dict, *, title: str | None = None, link: str | None = None) -> str:
    risk = report["risk"]
    s = report["summary"]
    icon = _LEVEL_ICON.get(risk["level"], "")
    lines = [
        COMMENT_MARKER,
        f"## {icon} Blast Radius: {risk['level'].upper()} risk ({risk['score']}/100)",
        "",
    ]
    if title:
        lines += [f"**{title}**", ""]
    lines += [
        f"**{s['files_changed']}** files changed (+{s['lines_added']} / −{s['lines_deleted']}) · "
        f"**{s['affected_files']}** of {s['graph_files']} modules affected ({s['blast_radius_pct']}%) · "
        f"**{s['tests_selected']}** of {s['tests_total']} test files relevant · "
        f"**{s['missing_cochanges']}** likely-forgotten file(s)",
        "",
        "| Factor | Score | Points | Evidence |",
        "|---|---|---:|---|",
    ]
    for f in risk["factors"]:
        lines.append(f"| {f['label']} | `{_bar(f['value'])}` | {f['points']:g}/{f['weight']} | {f['detail']} |")
    lines.append("")

    recs = [r for r in report["recommendations"] if r["severity"] != "info"] or report["recommendations"]
    if recs:
        lines += ["### What to check", ""]
        for r in recs[:8]:
            lines.append(f"- {_SEV_ICON.get(r['severity'], '')} **{r['title']}**: {r['detail']}")
        lines.append("")

    missing = report["cochange"]["missing"]
    if missing:
        lines += ["<details><summary>Historically coupled files not in this change</summary>", "",
                  "| File | Usually changes with | Confidence | Times | Hidden coupling |", "|---|---|---:|---:|:---:|"]
        for m in missing[:10]:
            lines.append(f"| `{m['path']}` | `{m['because'][0]['source']}` | {round(m['confidence'] * 100)}% | "
                         f"{m['support']} | {'yes' if m['hidden_coupling'] else ''} |")
        lines += ["", "</details>", ""]

    tests = report["tests"]
    if tests["selected"] or tests["untested_changes"]:
        lines += ["<details><summary>Test impact</summary>", ""]
        for t in tests["selected"][:20]:
            lines.append(f"- `{t['path']}`: {t['reasons'][0]}")
        if tests["untested_changes"]:
            lines += ["", "**No test reaches:** " + ", ".join(f"`{p}`" for p in tests["untested_changes"][:10])]
        for name, cmd in tests["commands"].items():
            lines += ["", f"```bash\n{cmd}\n```"]
        lines += ["", "</details>", ""]

    affected = report["blast_radius"]["affected"]
    if affected:
        lines += ["<details><summary>Affected modules</summary>", ""]
        for a in affected[:25]:
            lines.append(f"- `{a['path']}` (depth {a['depth']}, via `{a['via']}`)")
        more = report["blast_radius"]["affected_total"] - 25
        if more > 0:
            lines.append(f"- …and {more} more")
        lines += ["", "</details>", ""]

    reviewers = report["ownership"]["suggested_reviewers"]
    footer = "_Deterministic analysis by RedLine Blast Radius: import graph, git history and complexity. No LLM involved._"
    if reviewers:
        lines.append("**Suggested reviewers:** " + ", ".join(r["name"] for r in reviewers))
        lines.append("")
    if link:
        lines.append(f"[Open the full interactive report]({link})")
        lines.append("")
    lines.append(footer)
    return "\n".join(lines)
