# E2E tests, see 'README.md'. Run from this folder, or with 'make -C e2e <target>'.
#   make test                    the e2e tests of LANGUAGE: start the rig, run the tests, stop the rig
#   make up / bruno / down       the same in steps, to keep the rig up while editing the tests
#   make test LANGUAGE=python    another language

# Not '?=': LANGUAGE is also a locale variable of the environment. 'make test LANGUAGE=python' still sets it.
LANGUAGE := typescript
# One pin, in 'run.sh'
BRUNO_CLI_VERSION := $(shell sed -n 's/^BRUNO_CLI_VERSION=//p' run.sh)
COMPOSE := docker compose --profile $(LANGUAGE)

# 'make test IAG_VERSION=<version>' runs both IAG images at that tag instead of the pinned images of '.env'
ifdef IAG_VERSION
export IAG_GATEWAY_IMAGE := indykite/agent-gateway:$(IAG_VERSION)
export IAG_TOKEN_SERVICE_IMAGE := indykite/token-service:$(IAG_VERSION)
endif

.DEFAULT_GOAL := help
.PHONY: help test up bruno down logs ps

help: ## Show the targets
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-12s %s\n", $$1, $$2}'

test: ## Run the e2e tests of LANGUAGE (default typescript), with a fresh rig
	./run.sh $(LANGUAGE)

up: ## Start the rig of LANGUAGE and wait until it is healthy
	$(COMPOSE) up --build --wait --wait-timeout 300

bruno: ## Run the Bruno collection against a running rig
	cd bruno && npx --yes @usebruno/cli@$(BRUNO_CLI_VERSION) run --env $(LANGUAGE)

down: ## Stop the rig and remove its volumes
	$(COMPOSE) down -v --remove-orphans

logs: ## Follow the logs of the rig
	$(COMPOSE) logs -f

ps: ## Show the services of the rig
	$(COMPOSE) ps -a
