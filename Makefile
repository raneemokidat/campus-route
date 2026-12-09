IMAGE ?= campus-route:local
PYTHON ?= python3
PORT ?= 8000
PY := .venv/bin/python

.PHONY: up install train track gate test lint run docker-build docker-run clean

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

clean:
	rm -rf .venv models mlruns mlflow.db .pytest_cache .ruff_cache
