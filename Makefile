# Makefile for dhm-hydro-qc

.PHONY: help install install-dev test lint format clean docs

help:
	@echo "Available commands:"
	@echo "  install      - Install the package in production mode"
	@echo "  install-dev  - Install the package in development mode"
	@echo "  test         - Run tests with coverage"
	@echo "  lint         - Run linters (ruff, mypy)"
	@echo "  format       - Format code with black and ruff"
	@echo "  clean        - Remove build artifacts and cache files"
	@echo "  docs         - Build documentation"

install:
	micromamba env create -f environment.yml -y
	@echo "Activate with: micromamba activate dhm-hydro-qc"

install-dev:
	micromamba env create -f environment-dev.yml -y
	micromamba run -n dhm-hydro-qc-dev pre-commit install
	@echo "Activate with: micromamba activate dhm-hydro-qc-dev"

test:
	pytest

lint:
	ruff check src tests
	mypy src

format:
	ruff format src tests scripts notebooks
	ruff check --fix src tests

clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	rm -rf .ruff_cache/
	rm -rf htmlcov/
	rm -rf .coverage
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete

docs:
	cd docs && make html
