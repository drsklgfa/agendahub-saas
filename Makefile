.PHONY: install dev test check migrate seed docker-up docker-down clean

install:
	python -m pip install -r requirements-dev.txt

dev:
	AUTO_CREATE_DB=true SEED_DEMO=true uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

test:
	pytest --cov=app --cov-report=term-missing

check:
	./scripts/check.sh

migrate:
	alembic upgrade head

seed:
	python -m app.infrastructure.seed

docker-up:
	docker compose up --build

docker-down:
	docker compose down

clean:
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -rf .pytest_cache .coverage htmlcov
