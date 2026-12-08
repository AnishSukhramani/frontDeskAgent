.PHONY: init-env up down logs migrate seed reset-db test evals scan-secrets

COMPOSE = docker compose

init-env:
	@if [ -f .env ]; then \
		echo ".env already exists; leaving it unchanged."; \
		exit 0; \
	fi
	@cp .env.example .env
	@python3 scripts/init_env.py

up:
	$(COMPOSE) up -d --build --wait

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f --tail=200

migrate:
	$(COMPOSE) exec -T backend python manage.py migrate

seed:
	$(COMPOSE) exec -T backend python manage.py seed

reset-db:
	$(COMPOSE) down -v
	$(COMPOSE) up -d --build --wait
	$(COMPOSE) exec -T backend python manage.py seed

test:
	cd backend && uv run pytest
	cd agent && uv run pytest

evals:
	cd agent && uv run pytest ../evals/test_scenarios.py -o asyncio_mode=auto --tb=line; \
	status=$$?; \
	uv run python ../evals/report.py; \
	exit $$status

scan-secrets:
	docker run --rm -v "$(CURDIR):/repo" -w /repo ghcr.io/gitleaks/gitleaks:v8.24.2 detect --source /repo --config /repo/.gitleaks.toml --no-git --redact
