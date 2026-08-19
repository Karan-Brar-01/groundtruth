# GROUNDTRUTH Engineering Guide

## Product guardrails

- Treat GROUNDTRUTH as an explainable data-mining and audit-prioritization system, not a fraud classifier.
- Use “high-priority review” and evidence-based language; never make unsupported legal allegations.
- Keep procurement, network, temporal, physical, and spatial evidence as distinct views before fusion.
- Preserve raw source records and provenance. Normalized and derived outputs belong in separate stages.
- External data, database, and satellite access must sit behind provider interfaces with deterministic demo implementations.

## Architecture

- `apps/web`: Next.js App Router UI and lightweight route handlers. Pages read precomputed results; they do not run mining.
- `packages/analytics`: Python 3.12 batch analytics managed by uv.
- `supabase/migrations`: canonical PostgreSQL/PostGIS migrations.
- `fixtures/demo`: synthetic, deterministic, credential-free data shared by tests and demo mode.
- `docs`: detailed architecture and decisions. Update the relevant document when behavior changes.

## Working rules

- Read this file and the relevant docs before editing. State assumptions and keep changes phase-scoped.
- Prefer strict types, normalized schemas, stable identifiers, idempotent jobs, and structured errors.
- Never commit secrets. Browser code may only receive publishable keys; elevated keys are batch/server-only.
- Do not add overlapping libraries or a permanent Python web service without an accepted decision record.
- Add or update tests with behavior changes. Run `pnpm check` before declaring work complete.
- Keep demo mode working without credentials. Do not fake successful external calls.

