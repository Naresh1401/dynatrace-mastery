# Run `make help` for the list of targets.
PYTHON ?= python
COLLECTOR_IMAGE := ghcr.io/dynatrace/dynatrace-otel-collector/dynatrace-otel-collector:0.63.0

.PHONY: help install test test-labs check-docs check-js validate validate-k8s validate-collector

help:
	@echo "make install             install Python dependencies"
	@echo "make test                every offline lab test and checker (no network, no Docker)"
	@echo "make validate            online checks: DynaKube manifests against the operator CRD, Collector configs with Docker"

install:
	$(PYTHON) -m pip install -r requirements.txt

test: test-labs check-docs check-js

test-labs:
	cd labs/trailkart && $(PYTHON) -m pytest -q -W error::DeprecationWarning tests
	cd 11-intelligence-and-alerting/labs && $(PYTHON) -m pytest -q
	cd 13-slos-and-release-validation/labs && $(PYTHON) -m pytest -q
	cd 15-apis-and-config-as-code && $(PYTHON) -m pytest -q dtapi
	cd 18-ai-observability-and-mcp/labs && $(PYTHON) -m pytest -q
	cd 20-troubleshooting-playbooks && $(PYTHON) -m pytest -q

check-docs:
	$(PYTHON) tools/check_dql.py
	$(PYTHON) tools/check_monaco.py

check-js:
	@if command -v node >/dev/null 2>&1; then \
		for f in 14-workflows-and-appengine/scripts/*.js; do node --check "$$f" && echo "node --check $$f: OK"; done; \
	else echo "node not found: skipping JavaScript syntax check"; fi

validate: validate-k8s validate-collector

validate-k8s:
	$(PYTHON) tools/validate_dynakube.py 04-kubernetes-and-cloud/manifests/*.yaml

validate-collector:
	@for cfg in local dynatrace; do \
		docker run --rm -e DT_ENDPOINT=https://example.live.dynatrace.com/api/v2/otlp -e DT_PLATFORM_TOKEN=dummy \
			-v "$$PWD/labs/trailkart/collector/$$cfg.yaml:/cfg.yaml:ro" $(COLLECTOR_IMAGE) validate --config=/cfg.yaml \
			&& echo "collector $$cfg.yaml: OK" || exit 1; \
	done
