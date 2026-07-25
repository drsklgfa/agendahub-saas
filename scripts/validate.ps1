$ErrorActionPreference = "Stop"
python -m compileall -q app tests scripts
node --check app/static/app.js
node --check showcase/app.js
python scripts/validate_repo.py
python -m ruff check .
python -m ruff format --check .
python -m pytest --cov=app --cov-report=term-missing
