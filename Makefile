COMPOSE ?= docker compose
TEST_COMPOSE = $(COMPOSE) -f docker-compose.yml -f docker-compose.test.yml
SERVICE ?= all

BACKEND_SERVICES := users-api catalogue-api campus-a-api campus-b-api campus-c-api campus-a-worker campus-b-worker campus-c-worker
FRONTEND_SERVICES := frontend
NGINX_SERVICES := nginx

DATABASE_SERVICES := users-db-primary users-db-standby catalogue-db-primary catalogue-db-replica-a catalogue-db-replica-b catalogue-db-replica-c campus-a-db campus-b-db campus-c-db

.PHONY: help up up-build down build build-backend test-backend build-frontend build-nginx restart ps logs validate config test-image test-infra test-gateway test-replication test-persistence test-infra-clean test backup restore seed test-failure

help:
	@echo "Library Management System - Docker Commands"
	@echo ""
	@echo "Infrastructure:"
	@echo "  make up                  Start all services"
	@echo "  make up-build            Build images and start services"
	@echo "  make down                Stop services (preserve volumes)"
	@echo "  make restart             Restart services"
	@echo "  make ps                  Show service status"
	@echo "  make logs                Follow all service logs"
	@echo "  make logs SERVICE=name   Follow logs for one service"
	@echo "  make validate            Validate Docker Compose configuration"
	@echo "  make seed                Load the mock data (asks for SEED_PASSWORD)"
	@echo "  make backup              Dump the writable databases to backups/"
	@echo "  make restore BACKUP=dir  Restore a backup made by make backup"
	@echo ""
	@echo "Build:"
	@echo "  make build               Build all Compose images"
	@echo "  make build-backend       Build shared backend runtime image"
	@echo "  make test-backend        Run backend tests inside Docker"
	@echo "  make build-frontend      Build frontend image"
	@echo "  make build-nginx         Build Nginx image"
	@echo "  make build SERVICE=name  Build a specific Compose service"
	@echo ""
	@echo "Infrastructure tests:"
	@echo "  make test                Run all non-disruptive infrastructure tests"
	@echo "  make test-image          Build the infrastructure test image"
	@echo "  make test-infra          Run all infrastructure tests"
	@echo "  make test-gateway        Run Gateway tests only"
	@echo "  make test-replication    Run replication tests"
	@echo "  make test-persistence    Restart databases and verify persistence"
	@echo "  make test-infra-clean    Remove temporary persistence test objects"
	@echo "  make test-failure        Stop/start containers and check failure handling (host Python + pytest)"

up:
	$(COMPOSE) up -d

up-build:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

build:
	@if [ "$(SERVICE)" = "all" ]; then \
		$(COMPOSE) build; \
	else \
		services=""; \
		case "$(SERVICE)" in \
			backend) services="$(BACKEND_SERVICES)" ;; \
			frontend) services="$(FRONTEND_SERVICES)" ;; \
			nginx) services="$(NGINX_SERVICES)" ;; \
			*) services="$(SERVICE)" ;; \
		esac; \
		available="$$($(COMPOSE) config --services)"; \
		selected=""; \
		for service in $$services; do \
			if printf '%s\n' "$$available" | grep -qx "$$service"; then \
				selected="$$selected $$service"; \
			fi; \
		done; \
		if [ -z "$$selected" ]; then \
			echo "No matching services found for: $(SERVICE)"; \
		else \
			$(COMPOSE) build $$selected; \
		fi; \
	fi

build-backend:
	docker build -f backend/Dockerfile --target runtime -t library-system-backend:dev .

test-backend:
	docker build -f backend/Dockerfile --target test -t library-system-backend-test:dev .
	docker run --rm library-system-backend-test:dev

build-frontend: SERVICE = frontend
build-frontend: build

build-nginx: SERVICE = nginx
build-nginx: build

restart:
	@if [ "$(SERVICE)" = "all" ]; then \
		$(COMPOSE) restart; \
	else \
		$(COMPOSE) restart $(SERVICE); \
	fi

ps:
	$(COMPOSE) ps

logs:
	@if [ "$(SERVICE)" = "all" ]; then \
		$(COMPOSE) logs -f --tail=100; \
	else \
		$(COMPOSE) logs -f --tail=100 $(SERVICE); \
	fi

validate:
	$(COMPOSE) config --quiet
	$(TEST_COMPOSE) config --quiet
	@echo "Docker Compose configurations are valid."

config:
	$(COMPOSE) config

test-image:
	$(TEST_COMPOSE) build infra-tests

test-infra: test-image
	$(COMPOSE) up -d nginx
	$(TEST_COMPOSE) run --rm --no-deps infra-tests

test-gateway: test-image
	$(COMPOSE) up -d nginx
	$(TEST_COMPOSE) run --rm --no-deps infra-tests python -m pytest -v /app/tests/infrastructure -k gateway

test-replication: test-image
	$(TEST_COMPOSE) run --rm --no-deps infra-tests python -m pytest -v /app/tests/infrastructure -k replication

test-persistence: test-image
	@set -eu; \
	cleanup() { \
		$(TEST_COMPOSE) run --rm --no-deps infra-tests python tests/infrastructure/persistence_check.py cleanup || true; \
	}; \
	trap cleanup EXIT; \
	echo "Creating temporary persistence markers..."; \
	$(TEST_COMPOSE) run --rm --no-deps infra-tests python tests/infrastructure/persistence_check.py seed; \
	echo "Restarting all nine PostgreSQL containers..."; \
	$(COMPOSE) restart $(DATABASE_SERVICES); \
	echo "Verifying persistence after restart..."; \
	$(TEST_COMPOSE) run --rm --no-deps infra-tests python tests/infrastructure/persistence_check.py verify

test-infra-clean: test-image
	$(TEST_COMPOSE) run --rm --no-deps infra-tests python tests/infrastructure/persistence_check.py cleanup

test: test-infra

backup:
	bash infrastructure/scripts/backup.sh

restore:
	@test -n "$(BACKUP)" || { echo "Usage: make restore BACKUP=backups/<timestamp>"; exit 1; }
	bash infrastructure/scripts/restore.sh "$(BACKUP)"

seed:
	bash infrastructure/scripts/seed.sh

test-failure:
	python -m pytest tests/failure -v -p no:cacheprovider
