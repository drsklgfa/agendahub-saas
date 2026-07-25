$ErrorActionPreference = "Stop"
if (-not (Test-Path ".venv")) { python -m venv .venv }
. .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
$env:DATABASE_URL = "sqlite:///./agendahub.db"
$env:AUTO_CREATE_DB = "true"
$env:SEED_DEMO = "true"
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
