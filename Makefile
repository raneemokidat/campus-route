IMAGE ?= campus-route:local
PYTHON ?= python3
PORT ?= 8000
PY := .venv/bin/python

.PHONY: up install train track gate golden-eval test lint run docker-build docker-run agent agent-docker-build monitoring-up tracing-up alerts-test traffic clean

## One command: install, train, build the image and run it on http://localhost:$(PORT)
up: train docker-build docker-run

.venv:
	$(PYTHON) -m venv .venv
	$(PY) -m pip install -r requirements-dev.txt

install: .venv

train: .venv
	$(PY) -m training.train --data data/messages.csv --out models

## Train + log the run in MLflow (set MLFLOW_TRACKING_URI to use a server)
track: .venv
	$(PY) -m training.track --data data/messages.csv --out models

## Promotion gate: fails if the new model is worse than training/champion.json
gate: .venv
	$(PY) -m training.promote

## Evaluate the trained route model on the Part 2 golden set
golden-eval: train
	$(PY) -m evaluation.evaluate_golden --model models/model.joblib --json-output models/golden_metrics.json

test: .venv
	$(PY) -m pytest

lint: .venv
	$(PY) -m ruff check .

run: .venv
	$(PY) -m uvicorn app.main:app --reload --port $(PORT)

docker-build:
	docker build -t $(IMAGE) .

docker-run:
	docker run --rm -p $(PORT):8000 --name campus-route $(IMAGE)

## Part 2 agent on http://localhost:8002 (needs `make run` on 8000 and Ollama on 11434)
agent: .venv
	$(PY) -m uvicorn agent.main:app --reload --port 8002

agent-docker-build:
	docker build -f Dockerfile.agent -t campus-agent:local .

## Prometheus with the SLO alert rules on http://localhost:9090 (scrapes the agent on :8002)
monitoring-up:
	docker compose up -d prometheus

## Jaeger UI and OTLP receiver for Part 2 agent traces
tracing-up:
	docker compose up -d jaeger

## unit tests for monitoring/alerts.yml with promtool
alerts-test:
	docker run --rm -v "$(CURDIR)/monitoring:/m" --entrypoint promtool prom/prometheus:v3.17.0 test rules /m/alerts_test.yml

## send real questions to the agent and print p50 / p95 latency
traffic: .venv
	$(PY) -m monitoring.traffic

clean:
	rm -rf .venv models mlruns mlflow.db .pytest_cache .ruff_cache

.PHONY: grafana
grafana:
	docker compose -f docker-compose.yml -f docker-compose.grafana.yml up -d prometheus grafana
