#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
#  AI Data Governance Platform — one-command launcher
#
#  Brings up the whole stack and prints URLs you can open from your PHONE
#  (same WiFi). Run from the project root:
#
#      bash run_all.sh              # start everything
#      bash run_all.sh --seed       # also re-seed all 4 databases first
#      bash run_all.sh --stop       # stop the API + dashboard
#
#  Postgres auth must already be set up once:  sudo bash setup/setup_postgres.sh
# ─────────────────────────────────────────────────────────────────────────────
set -e
cd "$(dirname "$0")"

PY="./setup/venv/bin/python3"
API_PORT=8000
DASH_PORT=8501
LAN_IP=$(hostname -I | awk '{print $1}')
LOG_DIR="./.run"
mkdir -p "$LOG_DIR"

green() { printf "\033[92m%s\033[0m\n" "$1"; }
yellow(){ printf "\033[93m%s\033[0m\n" "$1"; }
red()   { printf "\033[91m%s\033[0m\n" "$1"; }

stop_stack() {
    yellow "Stopping API + dashboard…"
    fuser -k ${API_PORT}/tcp  2>/dev/null || true
    fuser -k ${DASH_PORT}/tcp 2>/dev/null || true
    green "Stopped."
    exit 0
}

[ "$1" == "--stop" ] && stop_stack

echo "=================================================================="
green " AI Data Governance Platform — starting full stack"
echo "=================================================================="

# ── 1. Databases ─────────────────────────────────────────────────────────────
yellow "[1/5] Starting databases…"
docker start mongo-local qdrant-local neo4j-local >/dev/null 2>&1 || \
    red "  (docker containers may already be running or need attention)"

# Wait for the 3 container ports + postgres to accept connections
for probe in "PostgreSQL:5432" "MongoDB:27017" "Qdrant:6333" "Neo4j:7687"; do
    name=${probe%%:*}; port=${probe##*:}
    for i in $(seq 1 30); do
        if (echo > /dev/tcp/localhost/$port) 2>/dev/null; then
            echo "  ✔ $name ($port) up"; break
        fi
        [ "$i" == "30" ] && red "  x $name ($port) not reachable"
        sleep 1
    done
done

# ── 2. Seed (only if asked, or if the DB looks empty) ────────────────────────
NEED_SEED=0
[ "$1" == "--seed" ] && NEED_SEED=1
if [ "$NEED_SEED" == "0" ]; then
    $PY -c "import psycopg2,sys; sys.path.insert(0,'.'); from db import config; \
c=psycopg2.connect(**config.pg_dsn()); cur=c.cursor(); \
cur.execute(\"SELECT to_regclass('public.customer')\"); \
sys.exit(0 if cur.fetchone()[0] else 7)" 2>/dev/null || NEED_SEED=1
fi
if [ "$NEED_SEED" == "1" ]; then
    yellow "[2/5] Seeding all 4 databases (this takes ~30s)…"
    $PY -m db.seed
else
    green "[2/5] Databases already seeded — skipping (use --seed to force)."
fi

# ── 3. API (bind 0.0.0.0 so your phone can reach it) ─────────────────────────
yellow "[3/5] Starting API on 0.0.0.0:${API_PORT} (loading classifier ~15s)…"
fuser -k ${API_PORT}/tcp 2>/dev/null || true
sleep 1
PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True \
    nohup $PY -m uvicorn api.main:app --host 0.0.0.0 --port ${API_PORT} \
    > "$LOG_DIR/api.log" 2>&1 &
disown

# Wait for the classifier to finish loading
for i in $(seq 1 60); do
    grep -q "classifier loaded" "$LOG_DIR/api.log" 2>/dev/null && break
    grep -q "Traceback" "$LOG_DIR/api.log" 2>/dev/null && { red "  API failed — see $LOG_DIR/api.log"; exit 1; }
    sleep 1
done
green "  ✔ API ready"

# ── 4. Dashboard (bind 0.0.0.0 for phone access) ─────────────────────────────
yellow "[4/5] Starting dashboard on 0.0.0.0:${DASH_PORT}…"
fuser -k ${DASH_PORT}/tcp 2>/dev/null || true
sleep 1
nohup $PY -m streamlit run dashboard/app.py \
    --server.address 0.0.0.0 --server.port ${DASH_PORT} \
    --server.headless true --browser.gatherUsageStats false \
    > "$LOG_DIR/dashboard.log" 2>&1 &
disown
for i in $(seq 1 30); do
    (echo > /dev/tcp/localhost/${DASH_PORT}) 2>/dev/null && break
    sleep 1
done
green "  ✔ Dashboard ready"

# ── 5. Done — print the URLs ─────────────────────────────────────────────────
green "[5/5] Stack is up!"
echo "=================================================================="
green " OPEN ON THIS COMPUTER:"
echo "     Dashboard : http://localhost:${DASH_PORT}"
echo "     API docs  : http://localhost:${API_PORT}/docs"
echo ""
green " OPEN ON YOUR PHONE  (must be on the SAME WiFi):"
echo "     Dashboard : http://${LAN_IP}:${DASH_PORT}"
echo "     API docs  : http://${LAN_IP}:${API_PORT}/docs"
echo "=================================================================="
yellow " Logs:  $LOG_DIR/api.log   $LOG_DIR/dashboard.log"
yellow " Stop:  bash run_all.sh --stop"
echo ""
