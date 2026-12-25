PYTHON ?= python

.PHONY: test test-api coverage

test:
	$(PYTHON) -m pytest

test-api:
	$(PYTHON) -m pytest tests/api/ -v

coverage:
	$(PYTHON) -m pytest --cov=src/ai_assistant --cov-report=term-missing
