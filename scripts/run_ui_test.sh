#!/usr/bin/env bash
# Starts Flask against a throw-away test database, runs the React UI journey test, then drops the test database.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export DB_NAME=culinary_atlas_test
export PORT=5001
export ATLAS_API="http://127.0.0.1:${PORT}"
PY="${ROOT}/backend/.venv/bin/python"
[ -x "$PY" ] || PY=python3
"$PY" - <<'PY'
import sys; sys.path.insert(0, "database")
import db_tools
c = db_tools.cfg("culinary_atlas_test"); db_tools.drop_database(c); db_tools.setup(c, quiet=True); db_tools.import_dataset(c)
PY
(cd backend && exec "$PY" app.py >/tmp/atlas_flask_test.log 2>&1) &
FLASK_PID=$!
trap 'pkill -P "$FLASK_PID" 2>/dev/null || true; kill "$FLASK_PID" 2>/dev/null || true; "$PY" -c "import sys; sys.path.insert(0,\"database\"); import db_tools; db_tools.drop_database(db_tools.cfg(\"culinary_atlas_test\"))"' EXIT
for i in $(seq 1 30); do curl -sf "${ATLAS_API}/api/health" >/dev/null && break; sleep 0.5; done
(cd frontend && npx vitest run)
