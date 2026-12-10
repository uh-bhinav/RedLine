from __future__ import annotations

import time

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from apps.cli.api_client import APIError, RedLineClient
from apps.cli.config import ConfigError, get_config

console = Console()
POLL_INTERVAL = 2
LEVEL_COLOR = {"low": "green", "medium": "yellow", "high": "dark_orange", "critical": "red"}
LEVEL_ORDER = ["low", "medium", "high", "critical"]


def impact_cmd(
    repo: str = typer.Argument(..., help="Public GitHub repository URL, e.g. https://github.com/pallets/flask"),
    pr: int = typer.Option(None, "--pr", help="Pull request number to analyse"),
    base: str = typer.Option(None, "--base", help="Base ref (with --head) instead of a PR"),
    head: str = typer.Option(None, "--head", help="Head ref (with --base) instead of a PR"),
    fail_on: str = typer.Option(None, "--fail-on", help="Exit 1 at or above this risk level (low|medium|high|critical)"),
) -> None:
    """Blast Radius: change-impact and deployment-risk analysis of a pull
    request or commit range. Reports what the change affects, likely-forgotten
    files, the tests that matter and an explained risk score. No LLM involved."""
    if fail_on and fail_on not in LEVEL_ORDER:
        console.print(f"[red]--fail-on must be one of {', '.join(LEVEL_ORDER)}[/red]")
        raise typer.Exit(2)
    try:
        base_url, api_key = get_config()
    except ConfigError as e:
        console.print(f"[red]{e}[/red]")
        raise typer.Exit(1)

    payload: dict = {"repo_url": repo, "triggered_by": "api"}
    if pr is not None:
        payload["pr_number"] = pr
    else:
        payload.update(base_ref=base, head_ref=head)

    client = RedLineClient(base_url, api_key)
    try:
        analysis = client.post("/impact/analyses", payload)
    except APIError as e:
        console.print(f"[red]Could not start analysis:[/red] {e.detail}")
        raise typer.Exit(1)

    with console.status("Analysing change (first run on a repository clones it)..."):
        while analysis["status"] in ("pending", "running"):
            time.sleep(POLL_INTERVAL)
            try:
                analysis = client.get(f"/impact/analyses/{analysis['id']}")
            except APIError as e:
                console.print(f"[red]Poll error:[/red] {e.detail}")
                raise typer.Exit(1)

    if analysis["status"] == "failed":
        console.print(f"[red]Analysis failed:[/red] {analysis.get('error')}")
        raise typer.Exit(1)

    report = analysis["report"]
    risk, s = report["risk"], report["summary"]
    color = LEVEL_COLOR[risk["level"]]
    console.print(f"\n[bold]{analysis.get('title') or analysis['repo']}[/bold]  ({analysis['repo']})")
    console.print(f"Risk: [bold {color}]{risk['level'].upper()} {risk['score']}/100[/bold {color}]   "
                  f"files {s['files_changed']} · modules affected {s['production_affected']}/{s['production_files']} · "
                  f"tests {s['tests_selected']}/{s['tests_total']} · forgotten {s['missing_cochanges']}")

    table = Table(show_header=True, header_style="bold")
    table.add_column("Factor")
    table.add_column("Points", justify="right")
    table.add_column("Evidence")
    for f in risk["factors"]:
        table.add_row(f["label"], f"{f['points']:g}/{f['weight']}", f["detail"])
    console.print(table)

    for r in report["recommendations"][:8]:
        console.print(f"  {escape('[' + r['severity'] + ']')} [bold]{escape(r['title'])}[/bold]: {escape(r['detail'])}")
    console.print(f"\nFull report: {base_url.rstrip('/')}/blast-radius/{analysis['id']}")

    if fail_on and LEVEL_ORDER.index(risk["level"]) >= LEVEL_ORDER.index(fail_on):
        raise typer.Exit(1)
