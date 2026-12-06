GO      ?= go
BIN     := bin
PKGS    := ./...
UV      ?= uv
METRICS := cd pkg/metrics && $(UV) run --no-sync --project ../..

.PHONY: setup lint type test docs ci all build go-test race vet fmt cover census metrics py-test py-lint clean help

setup: ## Install the locked Python toolchain
	$(UV) sync --locked

lint: py-lint vet ## Lint and format-check Python and Go
	@test -z "$$(gofmt -l .)" || { echo "not gofmt'd:"; gofmt -l .; exit 1; }

type: ## Strict type check of src/
	$(UV) run --no-sync mypy

test: py-test go-test ## Run every test

docs: ## Check relative links in the Markdown files
	python3 scripts/check_links.py

ci: lint type test docs build ## What CI runs, except the audit and the no-network sandbox

all: ci ## Same as ci

build: ## Build all binaries into bin/
	@mkdir -p $(BIN)
	$(GO) build -o $(BIN)/ $(PKGS)

go-test: ## Run the Go suite (until Go is removed, ADR 0004)
	$(GO) test $(PKGS)

race: ## Run tests with the race detector (this is what CI runs)
	$(GO) test -race $(PKGS)

vet: ## Run go vet
	$(GO) vet $(PKGS)

fmt: ## Format all Go source
	$(GO) fmt $(PKGS)

cover: ## Run tests with coverage and write coverage.html
	$(GO) test -coverprofile=coverage.out $(PKGS)
	$(GO) tool cover -html=coverage.out -o coverage.html
	@$(GO) tool cover -func=coverage.out | tail -1

census: ## Ingest the full pool census from live mainnet Horizon
	$(GO) run ./cmd/ingest -out data/runs

metrics: ## Print the metrics table for a run (make metrics RUN=data/runs/...)
	@test -n "$(RUN)" || { echo "usage: make metrics RUN=data/runs/<run>"; exit 2; }
	$(METRICS) python -m gauge_metrics $(abspath $(RUN))

py-test: ## Run both Python suites
	$(UV) run --no-sync pytest -q
	$(METRICS) python -m pytest -q

py-lint: ## Lint and format-check all Python
	$(UV) run --no-sync ruff check .
	$(UV) run --no-sync ruff format --check .
	$(METRICS) ruff check .
	$(METRICS) ruff format --check .

clean: ## Remove build and coverage artifacts
	rm -rf $(BIN) coverage.out coverage.html

help: ## List available targets
	@grep -hE '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-8s\033[0m %s\n", $$1, $$2}'
