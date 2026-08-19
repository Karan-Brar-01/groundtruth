.PHONY: setup dev lint typecheck test build check demo-data ingest mine

INPUT ?= fixtures/procurement/paraguay-ocds-small.json
ACTION ?= quality

setup:
	pnpm install
	uv --cache-dir .cache/uv sync --project packages/analytics --all-groups

dev:
	pnpm dev

lint:
	pnpm lint

typecheck:
	pnpm typecheck

test:
	pnpm test

build:
	pnpm build

check:
	pnpm check

demo-data:
	pnpm demo-data

ingest:
	pnpm procurement $(ACTION) $(INPUT)

mine:
	pnpm analyze:procurement --demo --computed-at 2025-01-01T00:00:00Z
	pnpm analyze:network --demo --computed-at 2025-01-01T00:00:00Z
	pnpm analyze:spatial --demo --computed-at 2025-01-01T00:00:00Z
	pnpm analyze:satellite --demo --computed-at 2025-01-01T00:00:00Z
	pnpm analyze:dma --demo --computed-at 2025-01-01T00:00:00Z
