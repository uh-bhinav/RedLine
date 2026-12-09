#!/usr/bin/env bash
# RedLine local demo launcher for macOS / Linux
# Usage: ./scripts/redline.sh <up|down|status|seed|verify>

set -e

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$DIR/.run"
PY="$DIR/.venv/bin/python"
COMPOSE="$DIR/docker-compose.demo.yml"
API_PORT="${API_PORT:-8000}"

mkdir -p "$RUN_DIR"
cd "$DIR"

# Ensure UTF-8
export PYTHONUTF8=1

test_alive() {
  local name="$1"
  local pidfile="$RUN_DIR/$name.pid"
  if [[ ! -f "$pidfile" ]]; then
    return 1
  fi
  local pid
  pid=$(cat "$pidfile")
  if kill -0 "$pid" 2>/dev/null; then
    return 0
  else
    rm -f "$pidfile"
    return 1
  fi
}

start_bg() {
  local name="$1"
  shift
  if test_alive "$name"; then
    echo "• $name already running (pid $(cat "$RUN_DIR/$name.pid"))"
    return
  fi
  local out="$RUN_DIR/$name.log"
  local err="$RUN_DIR/$name.err.log"
  nohup "$@" > "$out" 2> "$err" &
  local pid=$!
  echo "$pid" > "$RUN_DIR/$name.pid"
  echo "✔ Started $name (pid $pid) -> logs in .run/$name.log"
}

stop_bg() {
  local name="$1"
  local pidfile="$RUN_DIR/$name.pid"
  if [[ -f "$pidfile" ]]; then
    local pid
    pid=$(cat "$pidfile")
    if kill -0 "$pid" 2>/dev/null; then
      # Kill process group or child processes
      pkill -P "$pid" 2>/dev/null || true
      kill "$pid" 2>/dev/null || true
    fi
    rm -f "$pidfile"
    echo "✔ Stopped $name"
  fi
}

wait_http() {
  local url="$1"
  local max_sec="$2"
  local count=0
  while [[ $count -lt $max_sec ]]; do
    if curl -s -f -o /dev/null "$url"; then
      return 0
    fi
    sleep 1
    count=$((count + 1))
  done
  return 1
}

check_prereqs() {
  if ! docker info >/dev/null 2>&1; then
    echo "❌ Error: Docker daemon is not running. Please open Docker Desktop on your Mac."
    exit 1
  fi
  if [[ ! -f "$PY" ]]; then
    echo "❌ Error: .venv is missing. Run: python3 -m venv .venv && source .venv/bin/activate && pip install -r apps/api/requirements.txt"
    exit 1
  fi
  if [[ ! -f "$DIR/.env" ]]; then
    echo "❌ Error: .env file is missing. Copy .env.example to .env first."
    exit 1
  fi
}

cmd_up() {
  check_prereqs
  echo "==> 1. Starting infrastructure containers (Postgres, Redis, Redpanda, ClickHouse)..."
  docker compose -f "$COMPOSE" up -d --wait

  echo "==> 2. Running database migrations..."
  "$PY" -m alembic upgrade head

  echo "==> 3. Initializing topics & ClickHouse..."
  "$PY" -m apps.api.scripts.init_topics
  "$PY" -m apps.api.scripts.init_clickhouse

  echo "==> 4. Starting background services (API, eval worker, load worker)..."
  start_bg "api" "$PY" -m uvicorn apps.api.main:app --host 127.0.0.1 --port "$API_PORT"
  start_bg "worker" "$PY" -m apps.api.workers.eval_worker_v2
  start_bg "load-worker" "$PY" -m apps.api.workers.load_worker

  echo "==> 5. Starting Dashboard (Vite)..."
  if [[ -d "$DIR/apps/dashboard/node_modules" ]]; then
    (cd "$DIR/apps/dashboard" && start_bg "dashboard" npm run dev)
  else
    echo "⚠️ node_modules missing in apps/dashboard. Run 'cd apps/dashboard && npm install'."
  fi

  echo "==> 6. Waiting for API to be ready..."
  if wait_http "http://127.0.0.1:$API_PORT/health" 30; then
    echo "✅ RedLine API is ready on http://127.0.0.1:$API_PORT"
  else
    echo "⚠️ API did not become healthy within 30s. Check .run/api.err.log"
  fi

  echo ""
  echo "🚀 RedLine is up!"
  echo "• Dashboard: http://localhost:5173"
  echo "• API Docs:  http://127.0.0.1:8000/docs"
  echo "• Next step: Seed demo data by running:"
  echo "    ./scripts/redline.sh seed"
}

cmd_seed() {
  check_prereqs
  echo "==> Seeding deterministic demo data..."
  "$PY" -m scripts.seed_demo --reset
  echo "✅ Demo data seeded successfully."
  echo "• Login: demo@redline.dev / DemoPass123!"
}

cmd_status() {
  echo "=== Host Processes ==="
  for name in api worker load-worker dashboard; do
    if test_alive "$name"; then
      echo "  • $name: RUNNING (pid $(cat "$RUN_DIR/$name.pid"))"
    else
      echo "  • $name: STOPPED"
    fi
  done

  echo ""
  echo "=== Docker Containers ==="
  docker compose -f "$COMPOSE" ps
}

cmd_verify() {
  echo "==> Verifying RedLine endpoints..."
  if curl -s -f "http://127.0.0.1:$API_PORT/health" >/dev/null; then
    echo "✔ API /health: OK"
  else
    echo "❌ API /health: UNREACHABLE"
  fi

  if curl -s -f "http://localhost:5173" >/dev/null 2>&1; then
    echo "✔ Dashboard (localhost:5173): OK"
  else
    echo "⚠️ Dashboard (localhost:5173): NOT RUNNING"
  fi
}

cmd_down() {
  echo "==> Stopping background processes..."
  for name in dashboard load-worker worker api; do
    stop_bg "$name"
  done

  echo "==> Stopping Docker containers..."
  docker compose -f "$COMPOSE" down
  echo "✅ RedLine stopped cleanly."
}

case "${1:-status}" in
  up)      cmd_up ;;
  seed)    cmd_seed ;;
  down)    cmd_down ;;
  status)  cmd_status ;;
  verify)  cmd_verify ;;
  *)
    echo "Usage: $0 {up|seed|down|status|verify}"
    exit 1
    ;;
esac
