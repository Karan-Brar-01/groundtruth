# GROUNDTRUTH

[![Live Demo](https://img.shields.io/badge/Live_Demo-groundtruth--web--seven.vercel.app-2ea44f?style=for-the-badge&logo=vercel)](https://groundtruth-web-seven.vercel.app/)
[![Next.js](https://img.shields.io/badge/Next.js-14-black?style=for-the-badge&logo=next.js)](https://nextjs.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-PostGIS-336791?style=for-the-badge&logo=postgresql)](https://www.postgresql.org/)

> 🚀 **INTERVIEWER / REVIEWER QUICK DEMO:**  
> **[👉 Click here to open the Live Web App (groundtruth-web-seven.vercel.app)](https://groundtruth-web-seven.vercel.app/)**  
> *(Fully deployed on Vercel — credential-free interactive demo mode enabled by default; no sign-in or local setup needed)*

---

GROUNDTRUTH is an explainable data-mining system that compares public infrastructure procurement records with independent physical and relational evidence. Its output, the Reality Gap Score (RGS), prioritizes projects for human review; it is not a fraud probability.

This repository contains the credential-free web foundation, canonical PostGIS schema, Punjab
(India) e-Procurement (NIC GePNIC) ingestion based on [eproc.punjab.gov.in](https://eproc.punjab.gov.in/nicgep/app?page=Home&service=page),
conservative entity resolution, procurement baselines, and a sparse network-mining
layer. Confidence-aware location resolution, spatial mining, bounded satellite/physical-change
mining, transparent five-view RGS scoring, and interactive fixture-backed network and geometry
prototypes are also implemented.

## Quick Links

| Resource | Direct Link |
| :--- | :--- |
| 🌐 **Live Web Application** | **[groundtruth-web-seven.vercel.app](https://groundtruth-web-seven.vercel.app/)** |
| 📖 **System Architecture** | [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| 📐 **Design Decisions** | [docs/DECISIONS.md](docs/DECISIONS.md) |
| ⚙️ **Production Deployment Runbook** | [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) |

---

## Local Setup & Development

### 💻 Local Setup

#### Prerequisites

- Node.js 20.9 or newer
- pnpm 10.x
- Python 3.12
- uv

```bash
make setup
make dev
```

Open `http://localhost:3000`. The health endpoint is `http://localhost:3000/api/health`.

No cloud credentials are required. Demo mode is the default when `DEMO_MODE` is unset or true.

## Commands

```bash
make setup       # install locked JavaScript and Python dependencies
make dev         # run the Next.js application
make demo-data   # inspect the deterministic synthetic fixture summary
make ingest      # quality-check the local Punjab eProcurement fixture (override INPUT/ACTION)
make mine        # run all implemented synthetic evidence-mining stages
make lint        # lint TypeScript and Python
make typecheck   # type-check TypeScript and Python
make test        # run web and analytics tests
make build       # create the production web build
make check       # run lint, types, tests, and build
pnpm security:bundle # scan web source and built browser assets for elevated secrets
```

`make ingest` defaults to the offline quality report. For example,
`make ingest ACTION=normalize INPUT=/path/to/package.json`. `make mine` produces separate
procurement, network, spatial, satellite, temporal, RGS, explanation, and evaluation artifacts.
Run only the final intelligence/evaluation stage with `pnpm analyze:dma --demo`.

## Database

The canonical schema is versioned in `supabase/migrations`; deterministic synthetic development data is in `supabase/seed.sql`. Applying the migrations creates:

- append-only raw source records in `raw`;
- normalized procurement, location, evidence, and scoring tables in `groundtruth`;
- select-only curated `public.project_rankings` and `public.project_details` views.

Use a migration-capable database connection or the Supabase CLI to apply schema changes. The browser publishable key cannot run migrations. Never apply `supabase/seed.sql` to production data.

## Repository layout

- `apps/web` — Next.js web application
- `packages/analytics` — offline Python data-mining package
- `supabase/migrations` — versioned PostgreSQL/PostGIS schema changes
- `fixtures/demo` — deterministic synthetic demo data
- `fixtures/procurement` — deterministic, source-shaped ingestion fixtures
- `artifacts/demo/procurement-baseline-v1` — versioned synthetic resolution/analysis outputs
- `artifacts/demo/network-features-v1` — versioned synthetic network evidence outputs
- `artifacts/demo/spatial-features-v1` — versioned synthetic location/spatial evidence outputs
- `artifacts/demo/satellite-features-v1` — versioned synthetic satellite/change evidence outputs
- `artifacts/demo/dma-intelligence-v1` — temporal signatures, RGS, explanations, and evaluation
- `docs` — architecture, data, deployment, scoring, and limitation notes

Start with [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [docs/DECISIONS.md](docs/DECISIONS.md).
The public deployment runbook is [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).
