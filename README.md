# GROUNDTRUTH

An explainable infrastructure-procurement review prototype that separates **offline Python evidence mining** from an **online Next.js investigation interface**. PostgreSQL/PostGIS provides the canonical data model and curated read interfaces.

The Reality Gap Score prioritizes projects for human review. It is **not a fraud probability, finding of wrongdoing, or verified measure of construction completion**. Demonstrations and evaluation artifacts use deterministic synthetic data.

[Web demo](https://groundtruth-web-seven.vercel.app/) · [Architecture](docs/ARCHITECTURE.md) · [Data model](docs/DATA_MODEL.md) · [Limitations](docs/LIMITATIONS.md) · [Deployment runbook](docs/DEPLOYMENT.md)

The demo URL returned HTTP 200 on November 28, 2026. Reachability does not establish live procurement ingestion or production database operation.

## Architecture and engineering boundaries

```mermaid
flowchart LR
    Providers[Procurement inputs and optional satellite provider] --> Raw[Raw records with provenance]
    Raw --> Batch[Python normalization and evidence mining]
    Batch --> Score[Five-view scoring and explanations]
    Score --> Artifacts[Versioned aggregate artifacts]
    Artifacts --> DB[(PostgreSQL and PostGIS curated views)]
    Fixtures[Deterministic synthetic fixtures] --> Demo[Demo repository]
    DB --> Repository[Read-only project repository]
    Demo --> Repository
    Repository --> Web[Next.js pages and REST handlers]
    Web --> Map[MapLibre and deck.gl investigation UI]
```

- `packages/analytics` contains the Python batch pipeline: provider normalization, entity resolution, procurement anomaly baselines, NetworkX graph features, spatial analysis, satellite aggregates, temporal features, scoring, and explanations.
- `apps/web` contains **Next.js 16.3.1 / React 19**, TypeScript, MapLibre/deck.gl presentation, and lightweight API handlers. Page requests do not run the mining pipeline.
- `supabase/migrations` defines raw, canonical, and curated schemas plus RLS and PostGIS access patterns. Curated ranking/detail views and a bounded map RPC support read-only publication.
- `fixtures` and `artifacts/demo` preserve reproducible inputs and derived examples. The demo repository works without cloud credentials.

The web API includes `/api/health`, paginated `/api/projects`, and viewport-bounded `/api/projects/map`. Project details live at `/projects/[id]`; `/methodology` explains the evidence model. The data layer separates a deterministic demo implementation from a Supabase-backed repository. Web tests cover these contracts, including mocked Supabase behavior; they do not prove a live database deployment.

## Implemented analytics

The five score components remain inspectable: **procurement, network, temporal, physical, and spatial**. The ensemble renormalizes weights for missing views and records explanations/provenance. Robust and Isolation Forest procurement baselines, recurring bidder/network features, confidence-aware spatial resolution, and temporal/physical signature analysis are implemented in separate modules.

The current provider code supports Punjab GePNIC-shaped input and Paraguay OCDS compatibility. Local fixture ingestion is not proof of a live Punjab portal crawler or a continuously synchronized government dataset. Some retained documentation and synthetic artifacts use the earlier Paraguay context; geographic thresholds and coordinate systems require validation before applying them to a new real dataset.

An optional Earth Engine adapter exists for offline Sentinel-2 aggregates. Its presence is not evidence of a completed live extraction. Synthetic anomaly-recovery results are engineering checks, not estimates of real-world accuracy, recall, or fairness.

## Local setup

Prerequisites: Node.js 20.9+, pnpm 10.x (repository package-manager version: 10.28.1), Python 3.12, and uv.

```bash
pnpm install --frozen-lockfile
uv --cache-dir .cache/uv sync --project packages/analytics --all-groups
pnpm dev
```

Open `http://localhost:3000`. Demo mode is the default when `DEMO_MODE` is unset or true; external basemap availability is separate from local fixture availability.

```bash
make ingest      # offline quality report for the Punjab-shaped fixture
make mine        # deterministic demo mining stages with fixed computation time
pnpm check       # lint, type checks, web/analytics tests, production web build
pnpm security:bundle
```

`make mine` writes derived artifacts; run it in a disposable checkout when comparing outputs. No live-provider credentials are required for the default demo commands.

## Configuration and data ownership

Web names: `DEMO_MODE`, `NEXT_PUBLIC_SITE_URL`, `NEXT_PUBLIC_SUPABASE_URL`, and `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`. Set `DEMO_MODE=false` only when the curated views and appropriate database policies are ready.

Offline configuration includes `DATABASE_URL`; optional provider setup is documented through `.env.example` and the relevant provider docs. Elevated database/provider credentials belong only in the batch environment, never the browser or public README. Use [the deployment runbook](docs/DEPLOYMENT.md) to distinguish migration credentials from publishable read access. No cloud resources were provisioned for this review.

## Reproduced checks

On **November 28, 2026**, `pnpm check` passed for source commit `662a831` using already-installed local dependencies:

- JavaScript/Python lint and TypeScript/mypy checks passed.
- **16 web tests passed** across seven files.
- **58 analytics tests passed, 1 skipped**.
- The Next.js production build passed.

This validates the checked-in offline/demo paths and tested contracts. It is not a clean-machine dependency-install test, live Earth Engine result, migration deployment test, or production-scale benchmark.

## Limitations

The system has not established calibrated review thresholds on a labelled real-world procurement dataset. Graph centrality, spatial overlaps, spectral changes, and missing-view fusion all require context. Optical satellite changes can reflect weather, vegetation, water, or observation quality. The interactive map and timeline use synthetic example evidence; they must not be presented as verified findings about actual contractors.

See [current limitations](docs/LIMITATIONS.md), [data sources](docs/DATA_SOURCES.md), and [scoring](docs/SCORING.md) for the deeper assumptions and remaining validation work.
