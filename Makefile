COMPOSE ?= docker compose
SERVICE ?= all

BACKEND_SERVICES := users-api catalogue-api campus-a-api campus-b-api campus-c-api campus-a-worker campus-b-worker campus-c-worker
FRONTEND_SERVICES := frontend
NGINX_SERVICES := nginx

.PHONY: help up up-build down build build-backend build-frontend build-nginx restart ps logs validate config

help:
	@echo "Library Management System - Docker Commands"
	@echo ""
	@echo "Infrastructure:"
	@echo "  make up                  Start all services"
	@echo "  make up-build            Build images and start services"
	@echo "  make down                Stop services (preserve volumes)"
	@echo "  make restart             Restart all services"
	@echo "  make ps                  Show service status"
	@echo "  make logs                Follow all service logs"
	@echo "  make logs SERVICE=name   Follow logs for one service"
	@echo "  make validate            Validate Docker Compose configuration"
	@echo ""
	@echo "Build:"
	@echo "  make build               Build all images"
	@echo "  make build-backend       Build backend images"
	@echo "  make build-frontend      Build frontend image"
	@echo "  make build-nginx         Build Nginx image"
	@echo "  make build SERVICE=name  Build a specific service"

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
	$(MAKE) build SERVICE=backend

build-frontend:
	$(MAKE) build SERVICE=frontend

build-nginx:
	$(MAKE) build SERVICE=nginx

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
	@echo "Docker Compose configuration is valid."

config:
	$(COMPOSE) config
