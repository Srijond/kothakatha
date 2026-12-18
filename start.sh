#!/bin/zsh
# Starts the API (8010) and the web app (3010). Ctrl+C stops both.
set -e
cd "${0:A:h}"
[ -f .env ] || { echo "Create .env first (see README)"; exit 1; }
pg_isready -q || { echo "PostgreSQL is not running: brew services start postgresql@17"; exit 1; }
(cd backend && uv run alembic upgrade head)
trap 'kill 0' INT TERM EXIT
(cd backend && exec uv run uvicorn app.main:app --port 8010) &
(cd frontend && exec npm run ${1:-dev}) &
echo "Open http://localhost:3010"
wait
