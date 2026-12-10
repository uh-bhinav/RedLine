"""
Blast Radius -- RedLine's change-impact and deployment-risk analyzer.

A standalone product capability, independent of the AI-agent evaluation
platform: given any git repository and a change (a pull request or a commit
range), it answers "what will this change affect, what did the author probably
forget, which tests matter, and how risky is it to ship?" -- deterministically,
from the code and its history alone. No LLM, no network calls in the engine.

Module map (engine modules are stdlib-only so the CI step can run them on a
bare GitHub runner without installing RedLine's API dependencies):

    gitio        -- subprocess wrapper around git (trees, blobs, diffs, log)
    sources      -- source-file discovery + Python/TS/JS import extraction
    graph        -- module dependency graph, reverse BFS, Tarjan SCC cycles
    complexity   -- cyclomatic complexity (Python AST, TS/JS token heuristic)
    history      -- commit-history mining (churn, authors, co-change pairs)
    cochange     -- association rules -> "missing co-change" findings
    tests_map    -- test-impact selection + untested-change detection
    ownership    -- owners, bus factor, author familiarity, reviewers
    risk         -- pure risk-score function (explained, weighted factors)
    engine       -- orchestrates the above into one JSON report
    markdown     -- renders a report as a PR comment
    repo_source  -- GitHub URL validation, mirror cache, PR ref resolution

`runner` (DB-backed, used by the worker) is intentionally NOT imported here so
importing the engine never pulls in SQLAlchemy or settings.
"""

REPORT_SCHEMA_VERSION = 1
