.PHONY: setup backend frontend dev test test-demos docker-image check clean

VENV := .venv/bin

setup:
	python3 -m venv .venv
	$(VENV)/pip install --upgrade pip
	$(VENV)/pip install -r requirements.txt
	$(VENV)/pip install -e .
	cd frontend && npm install

backend:
	$(VENV)/uvicorn backend.app:app --reload --reload-dir backend --port 8000

frontend:
	cd frontend && npm run dev

dev:
	@echo "Starting ReproFirst backend (:8000) and frontend (:5173)..."
	@$(VENV)/uvicorn backend.app:app --reload --reload-dir backend --port 8000 & \
	BACKEND_PID=$$!; \
	trap "kill $$BACKEND_PID 2>/dev/null" EXIT; \
	cd frontend && npm run dev

test:
	$(VENV)/pytest tests/ -v

test-demos:
	@for repo in date_utils shopping_cart csv_parser; do \
		echo "=== Testing demo_repos/$$repo ==="; \
		(cd demo_repos/$$repo && ../../$(VENV)/pytest -v); \
	done

docker-image:
	docker build -f Dockerfile.sandbox -t reprofirst-sandbox:3.11 .

check:
	$(VENV)/reprofirst check

clean:
	rm -rf runs/
