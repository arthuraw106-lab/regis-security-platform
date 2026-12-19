# REGIS Makefile - Common development commands
# Usage: make <target>

.PHONY: help install dev test lint typecheck security format check doctor migrate-up migrate-down db-shell clean

# Default target
help:
	@echo "REGIS Development Commands"
	@echo ""
	@echo "Setup:"
	@echo "  make install       - Install dev dependencies"
	@echo "  make dev           - Start dev stack (postgres + redis)"
	@echo "  make dev-down      - Stop dev stack"
	@echo ""
	@echo "Database:"
	@echo "  make migrate-up    - Run alembic migrations up"
	@echo "  make migrate-down  - Run alembic migrations down (1 step)"
	@echo "  make migrate-reset - Reset DB and run all migrations"
	@echo "  make db-shell      - Open psql shell"
	@echo ""
	@echo "Code Quality:"
	@echo "  make lint          - Run ruff linting"
	@echo "  make format        - Run ruff formatting"
	@echo "  make typecheck     - Run mypy type checking"
	@echo "  make security      - Run bandit security scan"
	@echo "  make import-check  - Run import-linter contracts"
	@echo "  make audit         - Run pip-audit for vulnerabilities"
	@echo "  make check         - Run all checks (lint, typecheck, security, import-check, audit)"
	@echo ""
	@echo "Testing:"
	@echo "  make test          - Run all tests"
	@echo "  make test-unit     - Run unit tests only"
	@echo "  make test-integration - Run integration tests only"
	@echo "  make test-cov      - Run tests with coverage"
	@echo ""
	@echo "Application:"
	@echo "  make run           - Run FastAPI server (dev)"
	@echo "  make doctor        - Run regis doctor health checks"
	@echo ""
	@echo "Utilities:"
	@echo "  make clean         - Clean cache and build artifacts"
	@echo "  make pre-commit    - Install pre-commit hooks"

# Install dependencies
install:
	cd backend && pip install -e ".[dev]"

# Development stack
dev:
	docker compose -f infra/compose/dev.yml up -d
	@echo "Waiting for services to be healthy..."
	@sleep 3
	@docker compose -f infra/compose/dev.yml ps

dev-down:
	docker compose -f infra/compose/dev.yml down

dev-logs:
	docker compose -f infra/compose/dev.yml logs -f

# Database migrations
migrate-up:
	cd backend && alembic upgrade head

migrate-down:
	cd backend && alembic downgrade -1

migrate-reset:
	cd backend && alembic downgrade base && alembic upgrade head

migrate-create:
	@read -p "Migration message: " msg; \
	cd backend && alembic revision --autogenerate -m "$$msg"

db-shell:
	docker exec -it regis-postgres psql -U regis -d regis

# Code quality
lint:
	cd backend && ruff check .

format:
	cd backend && ruff format .

typecheck:
	cd backend && mypy .

security:
	cd backend && bandit -r regis -f json -o bandit-report.json && bandit -r regis

import-check:
	cd backend && import-linter

audit:
	cd backend && pip-audit --desc --format=json --output=audit-report.json && pip-audit --desc

check: lint typecheck security import-check audit
	@echo "All checks passed!"

# Testing
test:
	cd backend && pytest

test-unit:
	cd backend && pytest -m "unit"

test-integration:
	cd backend && pytest -m "integration"

test-cov:
	cd backend && pytest --cov=regis --cov-report=term-missing --cov-report=html:htmlcov

test-watch:
	cd backend && pytest --watch

# Application
run:
	cd backend && uvicorn regis.main:app --reload --host 0.0.0.0 --port 8000

doctor:
	cd backend && python -m regis.cli.doctor

# Pre-commit
pre-commit:
	cd backend && pre-commit install
	cd backend && pre-commit run --all-files

# Clean
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".ruff_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name ".coverage" -delete 2>/dev/null || true
	find . -type f -name "bandit-report.json" -delete 2>/dev/null || true
	find . -type f -name "audit-report.json" -delete 2>/dev/null || true
	rm -rf backend/dist backend/build backend/*.egg-info 2>/dev/null || true