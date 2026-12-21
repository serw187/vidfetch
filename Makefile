# Makefile — VidFetch
.PHONY: install lint typecheck test test-cov clean

install:
	uv sync --all-extras

lint:
	uv run ruff check vidfetch tests tools
	uv run ruff format --check vidfetch tests tools

typecheck:
	uv run mypy --strict vidfetch/

test:
	uv run pytest tests/

test-cov:
	uv run pytest tests/ --cov=vidfetch --cov-report=term-missing --cov-report=html

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .mypy_cache .ruff_cache .pytest_cache htmlcov .coverage dist build
