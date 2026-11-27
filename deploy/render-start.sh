#!/bin/sh
# Starts Zynet in one container (Render). Render sets $PORT for the public website.
set -e
cd /app/backend
python manage.py migrate --noinput
if [ "${DEMO_DATA:-0}" = "1" ]; then python manage.py seed_demo || true; fi
gunicorn config.wsgi:application --bind 127.0.0.1:8000 --workers "${WEB_CONCURRENCY:-2}" --timeout 60 &
if [ -n "${REDIS_URL:-}" ] && [ "${RUN_WORKER:-1}" = "1" ]; then
  celery -A config worker -B -l warning --concurrency 1 &
fi
cd /app/web
PORT="${PORT:-10000}" exec node server.js
