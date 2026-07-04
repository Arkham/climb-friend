.PHONY: check test e2e format lint typecheck py-check viewer-check viewer-install

# One command to match the pre-submit workflow: format, lint, typecheck, test.
check: py-check viewer-check

format:
	uv run ruff format .
	uv run ruff check --fix .
	pnpm --dir viewer format

lint:
	uv run ruff check .
	uv run ruff format --check .
	pnpm --dir viewer format:check

typecheck:
	uv run mypy
	pnpm --dir viewer exec tsc --noEmit

py-check:
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy
	uv run pytest -q

viewer-check:
	pnpm --dir viewer format:check
	pnpm --dir viewer exec tsc --noEmit
	pnpm --dir viewer test

test:
	uv run pytest -q
	pnpm --dir viewer test

e2e:
	pnpm --dir viewer e2e

viewer-install:
	pnpm --dir viewer install
