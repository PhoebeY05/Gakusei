# Budget Tracker — developer commands.
# `make dev` runs backend + frontend together; Ctrl-C stops both.

BACKEND := backend
FRONTEND := frontend

.PHONY: help dev dev-backend dev-frontend install test test-backend test-frontend \
        lint gen-api migrate clean

help:
	@echo "Targets:"
	@echo "  install        Install backend (uv) and frontend (npm) deps"
	@echo "  dev            Run backend and frontend dev servers together"
	@echo "  dev-backend    Run only the FastAPI server (127.0.0.1:8787)"
	@echo "  dev-frontend   Run only the Vite dev server (localhost:5173)"
	@echo "  test           Run backend and frontend test suites"
	@echo "  lint           Ruff (backend) + tsc (frontend)"
	@echo "  gen-api        Regenerate frontend API types from OpenAPI"
	@echo "  migrate        Apply database migrations"

install:
	cd $(BACKEND) && uv sync
	cd $(FRONTEND) && npm install

dev:
	@echo "Starting backend (127.0.0.1:8787) and frontend (localhost:5173)..."
	@trap 'kill 0' INT TERM; \
	( cd $(BACKEND) && uv run uvicorn app.main:app --host 127.0.0.1 --port 8787 --reload ) & \
	( cd $(FRONTEND) && npm run dev ) & \
	wait

dev-backend:
	cd $(BACKEND) && uv run uvicorn app.main:app --host 127.0.0.1 --port 8787 --reload

dev-frontend:
	cd $(FRONTEND) && npm run dev

test: test-backend test-frontend

test-backend:
	cd $(BACKEND) && uv run pytest -q

test-frontend:
	cd $(FRONTEND) && npm run test

lint:
	cd $(BACKEND) && uv run ruff check .
	cd $(FRONTEND) && npx tsc -b

gen-api:
	cd $(FRONTEND) && npm run gen:api

migrate:
	cd $(BACKEND) && uv run alembic upgrade head

clean:
	rm -rf $(FRONTEND)/dist $(FRONTEND)/node_modules/.vite
