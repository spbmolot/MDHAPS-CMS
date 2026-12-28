#!/usr/bin/env bash
# Direct Linux / container startup. Run migrations once before spawning workers.
set -euo pipefail
cd "$(dirname -- "$0")"
if [[ -x venv/bin/python ]]; then
    export PATH="$PWD/venv/bin:$PATH"
fi
export ENVIRONMENT="${ENVIRONMENT:-production}"
for var in DATABASE_URL REDIS_URL SECRET_KEY JWT_SECRET_KEY; do
    if [[ -z "${!var:-}" ]]; then
        echo "Missing required environment variable $var" >&2
        exit 1
    fi
done

python app/db/init_db.py
exec python -m gunicorn --config gunicorn.conf.py \
    --bind "${BIND:-${API_HOST:-0.0.0.0}:${API_PORT:-8000}}" \
    --workers "${WORKERS:-${API_WORKERS:-1}}" app.main:app
