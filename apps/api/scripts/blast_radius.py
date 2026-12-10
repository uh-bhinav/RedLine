"""
Blast Radius from the command line -- analyse a change in a local git checkout.

    python -m apps.api.scripts.blast_radius --base origin/main --head HEAD
    python -m apps.api.scripts.blast_radius --base v1.2.0 --head v1.3.0 --json report.json

Stdlib-only (the engine has no third-party dependencies), so CI runs it on a
bare GitHub runner without installing RedLine. Used by the "Blast Radius"
job in .github/workflows/ci.yml to post an advisory risk report on every PR.

Exit code is 0 regardless of risk (advisory by design); pass
--fail-on high|critical to make it a gate.
"""
import argparse
import json
import os
import sys

from apps.api.services.impact.engine import analyze
from apps.api.services.impact.gitio import GitError, GitRepo, InvalidRefError
from apps.api.services.impact.markdown import render

LEVEL_ORDER = ["low", "medium", "high", "critical"]


def main(argv: list | None = None) -> int:
    parser = argparse.ArgumentParser(description="Change-impact and deployment-risk analysis for a git change.")
    parser.add_argument("--repo", default=".", help="path to the git repository (default: .)")
    parser.add_argument("--base", required=True, help="base ref, e.g. origin/main")
    parser.add_argument("--head", default="HEAD", help="head ref (default: HEAD)")
    parser.add_argument("--title", help="title shown in the markdown report")
    parser.add_argument("--json", dest="json_out", help="write the full JSON report here")
    parser.add_argument("--markdown", dest="md_out", help="write the markdown report here")
    parser.add_argument("--step-summary", action="store_true", help="append markdown to $GITHUB_STEP_SUMMARY")
    parser.add_argument("--fail-on", choices=LEVEL_ORDER, help="exit 1 when risk is at or above this level")
    args = parser.parse_args(argv)

    try:
        report = analyze(GitRepo(args.repo), args.base, args.head)
    except (GitError, InvalidRefError) as exc:
        print(f"blast radius: {exc}", file=sys.stderr)
        return 2

    md = render(report, title=args.title)
    if args.json_out:
        with open(args.json_out, "w") as fh:
            json.dump(report, fh, indent=2)
    if args.md_out:
        with open(args.md_out, "w") as fh:
            fh.write(md)
    if args.step_summary and os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as fh:
            fh.write(md + "\n")

    risk = report["risk"]
    s = report["summary"]
    print(f"Blast Radius: {risk['level'].upper()} ({risk['score']}/100)  "
          f"files={s['files_changed']} affected={s['affected_files']}/{s['graph_files']} "
          f"tests={s['tests_selected']}/{s['tests_total']} missing_cochanges={s['missing_cochanges']}")
    for f in risk["factors"]:
        print(f"  {f['label']:<22} {f['points']:>5}/{f['weight']:<3} {f['detail']}")
    for r in report["recommendations"][:8]:
        print(f"  - [{r['severity']}] {r['title']}")

    if args.fail_on and LEVEL_ORDER.index(risk["level"]) >= LEVEL_ORDER.index(args.fail_on):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
