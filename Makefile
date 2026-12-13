# Atajos (en Windows funcionan desde Git Bash; en PowerShell usa los comandos `uv run ...` del README)
.PHONY: install test lint format typecheck check dagster ingest-trafico ingest-aire silver clean

install:
	uv sync --extra orquestacion
	uv run pre-commit install

test:
	uv run pytest --cov=pulso_madrid --cov-report=term-missing

lint:
	uv run ruff check .
	uv run ruff format --check .

format:
	uv run ruff check --fix .
	uv run ruff format .

typecheck:
	uv run mypy src

check: lint typecheck test

dagster:
	uv run dagster dev

ingest-trafico:
	uv run pulso ingest trafico

ingest-aire:
	uv run pulso ingest calidad_aire

silver:
	uv run pulso silver trafico
	uv run pulso silver calidad_aire

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache htmlcov .coverage
