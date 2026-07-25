#!/usr/bin/env sh
set -eu

ROOT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$ROOT_DIR"

python -m compileall -q app tests scripts
node --check app/static/app.js
node --check showcase/app.js
python scripts/validate_repo.py
python -m ruff check .
python -m ruff format --check .

for script in scripts/*.sh; do
  sh -n "$script"
done

MIGRATION_DB="${TMPDIR:-/tmp}/agendahub-migration-check.db"
rm -f "$MIGRATION_DB"
DATABASE_URL="sqlite:///$MIGRATION_DB" alembic upgrade head
DATABASE_URL="sqlite:///$MIGRATION_DB" alembic downgrade base
DATABASE_URL="sqlite:///$MIGRATION_DB" alembic upgrade head
rm -f "$MIGRATION_DB"

python -m pytest --cov=app --cov-report=term-missing
