#!/bin/sh
# Production bootstrap, run by the `migrate` one-off container in
# docker-compose.prod.yml on every deploy. Every step is idempotent.
#
# Seed output is discarded on purpose: seed.py prints the admin password and a
# raw API key, and deploy logs on a public repo are world-readable (security rule 8).
set -e
cd /app

LABEL="${DEPLOY_VERSION_LABEL:-prod}"

echo "==> alembic upgrade head"
alembic upgrade head

echo "==> Redpanda topics"
python -m apps.api.scripts.init_topics

echo "==> ClickHouse schema"
python -m apps.api.scripts.init_clickhouse

echo "==> Seed tenant/admin (output suppressed)"
python -m apps.api.scripts.seed > /dev/null

echo "==> Eval suites + agent versions"
for pair in \
  "rag-agent:rag_agent" \
  "demo-support-agent:demo_support_agent" \
  "demo-research-agent:demo_research_agent" \
  "stateful-support-agent:stateful_support_agent" \
  "research-pipeline-agent:research_pipeline_agent"; do
  name="${pair%%:*}"
  module="${pair##*:}"
  python -m apps.api.scripts.push_suite "eval-suites/${name}/baseline.yaml"
  python -m apps.api.scripts.register_agent_version \
    --agent "${name}" \
    --entrypoint "agents.${module}.agent:run_turn" \
    --model gemini-3.5-flash-lite \
    --version-label "${LABEL}" \
    || echo "warning: could not register ${name} (non-fatal)"
done

echo "==> Bootstrap complete"
