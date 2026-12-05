IMAGE ?= campus-route:local
PY := .venv/bin/python

.PHONY: up install train test lint run docker-build docker-run clean

## One command: install, train, build the image and run it on http://localhost:8000
up: train docker-build docker-run

.venv:
	python3 -m venv .venv
	$(PY) -m pip install -r requirements-dev.txt

install: .venv

train: .venv
	$(PY) -m training.train --data data/messages.csv --out models

test: .venv
	$(PY) -m pytest

lint: .venv
	$(PY) -m ruff check .

run: .venv
	$(PY) -m uvicorn app.main:app --reload --port 8000

docker-build:
	docker build -t $(IMAGE) .

docker-run:
	docker run --rm -p 8000:8000 --name campus-route $(IMAGE)

clean:
	rm -rf .venv models .pytest_cache .ruff_cache
