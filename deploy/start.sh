#!/usr/bin/env bash
# Starts GradFolio inside the deploy/Dockerfile container:
#   1. brings the database schema up to date (alembic upgrade head)
#   2. adds the demo accounts and data if they are not there yet (safe to repeat)
#   3. starts the API on 127.0.0.1:8000 and the web app on $PORT
# If either server stops, the container stops, so the hosting service restarts it.
set -euo pipefail

if [ -z "${DATABASE_URL:-}" ]; then
  echo "ERROR: DATABASE_URL is not set. Paste your database's connection string into the" >&2
  echo "       hosting service's environment settings (see DEPLOY.md, step 3)." >&2
  exit 1
fi

cd /app/backend

echo "==> Updating the database schema"
# A free database may be asleep and take a few seconds to wake up, so try a few times.
for attempt in 1 2 3 4 5; do
  if alembic upgrade head; then break; fi
  if [ "$attempt" = 5 ]; then echo "ERROR: could not reach the database" >&2; exit 1; fi
  echo "    database not ready yet, retrying in 5 seconds ($attempt/5)"
  sleep 5
done

if [ "${SEED_DEMO_DATA:-true}" = "true" ]; then
  echo "==> Adding demo data (skipped if already present)"
  python -m scripts.seed
fi

echo "==> Starting the API on 127.0.0.1:8000"
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --proxy-headers &
api_pid=$!

echo "==> Starting the web app on port ${PORT:-10000}"
cd /app/frontend
PORT="${PORT:-10000}" HOSTNAME=0.0.0.0 node server.js &
web_pid=$!

# Stop both when the hosting service stops the container.
trap 'kill -TERM $api_pid $web_pid 2>/dev/null' TERM INT

# Wait until one of them exits, then stop the other and exit with an error.
wait -n $api_pid $web_pid || true
echo "A server stopped; shutting down so the hosting service restarts the app." >&2
kill -TERM $api_pid $web_pid 2>/dev/null || true
exit 1
