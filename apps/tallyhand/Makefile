PY ?= python3
VENV := .venv
BIN := $(VENV)/bin

.PHONY: install seed reseed run test lint format clean

$(BIN)/python:
	$(PY) -m venv $(VENV)

install: $(BIN)/python
	$(BIN)/pip install -e ".[dev]"

seed:
	$(BIN)/python -m scripts.seed

reseed:
	$(BIN)/python -m scripts.seed --reset

run:
	$(BIN)/uvicorn app.main:app --reload

test:
	$(BIN)/pytest

lint:
	$(BIN)/ruff check .
	$(BIN)/ruff format --check .

format:
	$(BIN)/ruff check --fix .
	$(BIN)/ruff format .

clean:
	rm -f tallyhand.db
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
