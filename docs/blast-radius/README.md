# Blast Radius: change-impact and deployment-risk analysis

> Know what a change will hit before you merge it.

Blast Radius is RedLine's second product. It is independent of the AI-agent evaluation platform: it needs no agent, no eval suite and no LLM. Give it any public GitHub pull request, or two refs in any repository, and it answers the four questions every reviewer has before approving a merge:

1. **What will this change affect?** Every module that transitively imports the changed code, the entry points users will notice, and any imports the change breaks.
2. **What did the author probably forget?** Files that historically change together with the changed files, flagged when they're missing from this change. It pays special attention to couplings no import, compiler or test would ever reveal.
3. **Which tests matter?** It picks only the tests that can observe the change, and lists the changed code that no test reaches at all.
4. **How risky is it to ship, and why?** A 0–100 score broken into seven weighted factors. Each factor states its own evidence.

Everything is **deterministic**. The same change always produces the same report, computed from the repository's code and commit history alone.

---

## Who it's for

| User | What they get |
|---|---|
| **Pull-request reviewers** | A focused checklist: the forgotten files, the hotspots to read carefully, the tests to run, and who else knows this code. |
| **Release managers / SREs** | A comparable risk score per change, a production blast radius, and a list of structural red flags (cycles, broken imports, deleted files still in use). |
| **Engineering leads** | Hotspot maps (churn × complexity), single-owner code (bus factor 1), and author familiarity: where knowledge and defects concentrate. |
| **CI pipelines** | An advisory PR comment on every pull request, or a hard gate with `--fail-on high`. |

## Why not an existing tool?

| Tool | What it does | What it lacks |
|---|---|---|
| Linters / type checkers | Find errors *inside* the changed files | Can't see what the change does to the rest of the codebase, or what was left out |
| Code coverage | Says which lines tests executed, *after* running them | Needs a full test run; says nothing about what to run or what was forgotten |
| CodeScene (commercial) | Hotspots and logical coupling | Paid and closed. Doesn't combine blast radius, test selection and an explained PR-level risk score |
| Dependabot / Snyk | Dependency vulnerabilities | Nothing to do with your own code changes |

Blast Radius combines **static structure** (the import graph) with **behavioural history** (how the team actually changes the code). The combination catches things neither catches alone: a "small" change to a module everything depends on, or a schema change shipped without its client types.

---

## Using it

### Dashboard
Go to **Blast Radius** in the sidebar, paste a GitHub URL, and pick *Pull request* (number) or *Compare refs* (base/head). The example chips analyse real public PRs in one click. The report has these parts:

- **Risk gauge + factor bars.** Hover any bar for its evidence.
- **Headline tiles:** files changed, modules affected, tests to run, likely-forgotten files, hotspots touched, untested changes.
- **Findings:** prioritised next steps, plus authors, familiarity and suggested reviewers.
- **Blast radius:** a layered dependency graph (column = import distance from the change), the entry points affected, and the full list.
- **Forgotten files:** each coupled file with its confidence, support and the actual past commits as evidence.
- **Test impact:** the selected tests with the reason for each, a ready-to-paste `pytest` / `vitest` command, and the code no test reaches.
- **Hotspots:** a churn × complexity scatter of the repository, with the changed files highlighted.
- **Files / Structure:** per-file complexity deltas, dependents, test coverage and owners; new cycles, broken imports, new and removed dependencies.
- **Copy for PR** puts the report on the clipboard as Markdown. **Re-run** analyses the change again, for example after new pushes.

### CI (on RedLine itself)
The **Blast Radius** job in `.github/workflows/ci.yml` runs on every pull request. It posts a single PR comment and updates it in place on later pushes, and writes the same report to the job summary. It's **advisory**: it never blocks a merge.

### CLI
```bash
# against a RedLine server (HTTP only, like every agentbench command)
agentbench impact https://github.com/pallets/flask --pr 6133
agentbench impact https://github.com/org/repo --base main --head release/2.0 --fail-on high

# standalone on any local checkout, no server needed (stdlib only)
python -m apps.api.scripts.blast_radius --base origin/main --head HEAD
python -m apps.api.scripts.blast_radius --base v1.2.0 --head v1.3.0 --json report.json --markdown report.md
```

### API (served by `impact_service`, port 8004; gateway prefix `/impact`)
| Method & path | Role | Purpose |
|---|---|---|
| `POST /impact/analyses` | developer | Start an analysis: `{repo_url, pr_number}` or `{repo_url, base_ref, head_ref}`. Returns `201` with status `pending`. |
| `GET /impact/analyses` | viewer | List analyses (`?repository_id=`, `?limit=`). |
| `GET /impact/analyses/{id}` | viewer | Status, headline numbers and the full report. |
| `GET /impact/analyses/{id}/markdown` | viewer | The report as PR-comment Markdown. |
| `POST /impact/analyses/{id}/rerun` | developer | Analyse the same change again. |
| `GET /impact/repositories` | viewer | Repositories analysed, with counts. |

Every endpoint is tenant-scoped. Each tenant may have at most 5 analyses pending or running at once (`429` beyond that).

---

## How it works

```
POST /impact/analyses ─► impact_analyses row (pending) ─► Redpanda: impact.requested
                                                                │
impact_worker ◄─────────────────────────────────────────────────┘
  ├─ mirror: bare `git clone`/`fetch` into a cache volume (per-repo file lock)
  ├─ resolve: PR → base/head (GitHub API → refs/pull/N/merge → default branch)
  └─ engine.analyze(repo, base, head) ─► report JSON ─► impact_analyses.report (JSONB)
```

The engine (`apps/api/services/impact/`) uses only the Python standard library. It reads trees and blobs straight from git's object database: nothing is checked out, and **repository code is never executed**.

### 1. The change
`diff(merge-base(base, head), head)` with rename detection, which is exactly what a pull request shows. If `head` is already merged into `base`, the engine compares against the commit just before the merge, so merged PRs can still be analysed.

### 2. Dependency graph (built for both base and head)
- **Python:** imports come from the real AST. Imports resolve against the source roots: the repo root, folders with `pyproject.toml`/`setup.py`/`setup.cfg`, and `src/`, `lib/`, `python/` folders. Relative imports are handled. **Re-exports are followed:** `from flask import Flask` depends on `flask/app.py`, not on everything `flask/__init__.py` imports. Without this, package hubs would make every change look repo-wide.
- **TypeScript/JavaScript:** a scanner that understands strings and comments extracts `import`/`export … from`/`require()`/`import()`. Resolution handles relative paths, `index.*`, ESM `.js`→`.ts`, and **`tsconfig.json` path aliases** (`@/*`), including `extends`, `references` and JSON-with-comments.
- Blobs shared by base and head are parsed once (cached by blob SHA).

### 3. Blast radius
A reverse breadth-first search from the changed files gives every dependent's **depth** and its **via** (the module one hop closer to the change), which is what the graph tree draws. **Entry points** are affected modules that nothing imports. The *production* blast radius excludes tests, which are reported separately.

### 4. Structural diff
- **New cycles:** strongly connected components (iterative Tarjan) present at head but not at base that touch the change.
- **Broken imports:** internal-looking imports that resolved at base and no longer resolve at head. This includes unchanged files broken by a deletion or rename.
- Deleted files still imported, dependencies added and removed, and **complexity increases** per Python function.

### 5. History mining
Up to 2,000 non-merge commits reachable from the merge base: only what the team knew before this change. **Bulk commits** (more than 30 files: initial imports, formatting sweeps) are excluded from churn and co-change. They couple everything to everything.

### 6. Missing co-changes (association rules)
For files A (changed) and B (not changed):

| Measure | Definition |
|---|---|
| support(A,B) | commits that changed both |
| confidence(A→B) | support ÷ commits that changed A |
| lift(A→B) | confidence ÷ P(B) |

B is reported when support ≥ 3, confidence ≥ 0.5 and **lift ≥ 1.5**. Lift drops files that change in every commit (a CHANGELOG), because they predict nothing. Lockfiles are never rule *sources*, though they can be targets: "you changed `package.json` but not `package-lock.json`". A finding is marked **hidden coupling** when neither file reaches the other within four import hops.

### 7. Test impact
A test is selected when it changed, transitively imports a changed file, or historically changes with one. That last case catches HTTP and CLI-level tests that don't import the code. A changed source file that no selected test covers is an **untested change**.

### 8. Hotspots and ownership
- **Complexity:** exact McCabe per function for Python (AST); a token heuristic for TS/JS. The TS/JS heuristic is the same for base and head, so deltas are meaningful.
- **Hotspot score** = percentile(churn) × percentile(complexity), scaled down when fewer than 40 files have history, because percentiles over tiny populations aren't meaningful.
- **Bus factor** is the fewest people who made 75% of a file's commits. **Familiarity** is the share of changed lines in files the authors have committed to before. **Suggested reviewers** are the strongest owners of the changed lines, excluding the authors. People are matched by email and shown by name. Emails never appear in a report.

### 9. Risk score (`risk.py`, a pure function)
| Factor | Weight | Full marks at |
|---|---:|---|
| Blast radius | 20 | 25% of production modules affected, or ~15 direct importers |
| Change size | 15 | ~500 lines or ~25 files (exponential saturation; generated files excluded) |
| Hotspot exposure | 15 | modifying the repository's top hotspot |
| Missing co-changes | 15 | 1 − Π(1 − cᵢ), each confidence shrunk by support: c·s/(s+2) |
| Test gap | 15 | every changed source line is in a file no test reaches |
| Author unfamiliarity | 10 | the authors never touched any changed file (unknown history is not scored) |
| Structural changes | 10 | new cycles, broken imports, deleted files still in use, a +10 complexity jump |

The level is **low** below 25, **medium** below 50, **high** below 70, and **critical** from 70 up. Like `gate_engine._compute_gate_result`, `compute_risk` has no I/O, clock or randomness.

---

## Architecture

| Layer | Location |
|---|---|
| Engine (stdlib-only) | `apps/api/services/impact/{gitio,sources,graph,complexity,history,cochange,tests_map,ownership,risk,engine,markdown,repo_source}.py` |
| Runner (DB) | `apps/api/services/impact/runner.py` |
| API | `apps/api/routers/impact.py`, `apps/api/schemas/impact.py` |
| Data | `apps/api/models/impact.py`, migration `0012`: `impact_repositories`, `impact_analyses` (report = immutable JSONB snapshot) |
| Worker | `apps/api/workers/impact_worker.py`: topic `impact.requested`, consumer group `impact-worker` |
| Service | `apps/impact_service/` (port 8004). Its image is the only one with `git`, and it runs as a non-root user. |
| Frontend | `apps/dashboard/src/pages/BlastRadius*.tsx`, `src/components/impact/`, `src/lib/impact.ts`, `src/hooks/useImpact.ts` |
| CLI | `apps/cli/commands/impact.py` (HTTP-only); `apps/api/scripts/blast_radius.py` (local) |
| Deploy | `docker-compose*.yml`: `impact_service`, `impact_worker` with the `impact_repos` volume; gateway `/impact`; Helm `impact-service` + `impact-worker` (KEDA scale-to-zero) |

It shares only tenancy, authentication, Postgres, Redpanda and the UI kit with the eval platform.

## Security
- Only `https://github.com/<owner>/<repo>` is accepted: no other hosts, no `ssh://`/`file://`, no credentials in URLs. This blocks SSRF and local-file reads.
- Refs are validated before they reach `git` (no leading `-`, no `..`), so they can't be injected as options. `git` runs with prompts and system config disabled, `protocol.file.allow=never`, and timeouts.
- Repository code is never checked out or executed. It's parsed (`ast.parse`) or scanned as text. The service runs as a non-root user.

## Testing
- `apps/api/tests/unit/impact/`: about 105 unit tests. Most run against **real throwaway git repositories** built commit by commit: resolution (aliases, re-exports, src layouts), graph and cycles, complexity, mining, rules, ownership, risk properties (bounds, monotonicity, determinism), merged-branch handling, URL and ref validation, the CLI.
- `apps/api/tests/integration/test_impact_api_end_to_end.py`: real Postgres + Redpanda covering validation, RBAC, tenant isolation, the active-analysis limit, and the runner end to end, including user-error handling.
- `apps/dashboard/src/lib/impact.test.ts`: graph layout and labels.

## Known limitations
- Languages: Python and TypeScript/JavaScript build the graph. All files take part in history, co-change and ownership.
- Dynamic imports by computed string, plugin registries and dependency injection are invisible to static analysis. Co-change mining partially compensates.
- Only public GitHub repositories through the server. The CLI script works on any local checkout, private ones included.
- Very large repositories: the first clone is bounded by a 10-minute timeout, and source files over 512 KB or beyond 20,000 files are skipped.
