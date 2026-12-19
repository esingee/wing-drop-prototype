-include .env
export

.PHONY: setup dev test lint e2e fixtures

setup:
	cd backend && uv sync
	cd frontend && npm install

dev:
	@trap "kill 0" INT TERM EXIT; \
	(cd backend && uv run uvicorn app.main:app --host 127.0.0.1 --port 8000 --timeout-graceful-shutdown 1) & \
	(cd frontend && npm run dev) & \
	wait

test:
	cd backend && uv run pytest -q

lint:
	cd frontend && npm run lint

e2e:
	cd frontend && npm run e2e

fixtures:
	cd backend && uv run python -m app.swiggy.recorder "$(ADDRESS_ID)"
