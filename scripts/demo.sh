#!/usr/bin/env sh
set -eu
python -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-dev.txt
export DATABASE_URL=sqlite:///./agendahub.db
export AUTO_CREATE_DB=true
export SEED_DEMO=true
exec python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
