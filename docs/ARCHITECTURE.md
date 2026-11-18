# Architecture

## System shape

GROUNDTRUTH separates offline evidence mining from online investigation. Provider adapters collect immutable source records. A restartable Python batch pipeline normalizes entities, derives view-specific features, computes explainable scores, and writes curated results to PostgreSQL/PostGIS. The Next.js application reads those precomputed results through lightweight route handlers or read-only database access.

```text
Procurement providers       Satellite providers
          |                         |
          +------ immutable raw ----+
                         |
                  Python batch pipeline
        normalize -> resolve -> mine -> score -> explain
                         |
                  Supabase PostgreSQL/PostGIS
                         |
                 Next.js investigation UI
```

Page requests never trigger expensive mining. The application starts in deterministic demo mode when cloud configuration is absent.

## Boundaries

- `apps/web` owns presentation, shareable filters, investigation routes, and lightweight status/data endpoints.
- `packages/analytics` owns provider contracts and offline cleaning, resolution, mining, scoring, and export stages.
- PostgreSQL/PostGIS is canonical for normalized and derived production records.
- `fixtures/demo` is explicitly synthetic and supports development, tests, and portfolio demonstrations.
- `fixtures/procurement` contains synthetic source-shaped provider fixtures for offline ingestion tests.
- Raw source data remains immutable; each derived artifact records source and pipeline version.

## Database schema boundaries

- `raw` contains append-only provider payloads and is never exposed to browser roles.
- `groundtruth` contains normalized procurement, location, feature, observation, score, and explanation tables.
- `public` contains curated `project_rankings` and `project_details` views only. PostgreSQL 15 `security_invoker` semantics make the views obey RLS on their underlying tables.
- `anon` and `authenticated` receive read access only to the curated view dependencies for explicitly published projects. They receive no write privileges.
- `service_role` is reserved for offline batch jobs and never enters Next.js environment access.

The web application uses a `ProjectRepository` boundary. Demo mode resolves to the shared fixture repository without creating a Supabase client. Configured mode reads the curated views with a publishable key.

Portfolio listing requests cross a server-only repository boundary and are paginated and filtered
before serialization. Viewport-scale map reads use the bounded `project_map_points` RPC, which
applies a PostGIS envelope predicate against the primary-geometry GiST index and returns no detail
payload. Public API responses carry short CDN freshness and stale-while-revalidate directives.

The portfolio interface presents the versioned, precomputed evidence model through a dominant
MapLibre map with deck.gl project layers. OpenFreeMap Liberty is the default basemap and requires no
browser credential. If the external style cannot load, the client switches to a bounded local
Punjab state context layer so selection and evidence review remain usable rather than simulating a
successful basemap request. `/projects/[id]` keeps administrative, temporal, physical, network, and
spatial evidence visibly separate around the transparent RGS explanation.

## Provider contracts

`ProcurementProvider` accepts a provider-neutral loaded input, extracts immutable raw envelopes,
and returns source-agnostic normalization outcomes with structured findings. Input acquisition is
separate and supports local files, standard input, and HTTP(S) content. The implemented
`PunjabEprocProvider` maps tender documents and awards from Punjab's e-Procurement portal
(`eproc.punjab.gov.in`, NIC-GePNIC framework), while `ParaguayOCDSProvider` provides OCDS compatibility.

`DemoProcurementProvider` remains a separate deterministic adapter for the already-normalized web
fixture; it does not impersonate a real procurement source. The satellite backend contract exposes
quality-aware aggregate composites for a project AOI and time period. Its deterministic adapter
reads synthetic observations; the lazy Earth Engine adapter reduces Sentinel-2 imagery server-side
and returns no raw pixels. See `SATELLITE_EARTH_ENGINE.md`.

Normalized procurement then enters two provider-neutral batch modules. Entity resolution performs
candidate blocking, explainable pair scoring, conservative clustering, and manual-review export.
Procurement analysis consumes resolved identities to compute reproducible features and separate
robust/Isolation-Forest baselines. Neither module reads OCDS keys. See `ENTITY_RESOLUTION.md` and
`PROCUREMENT_ANALYSIS.md`.

Network mining consumes the same provider-neutral records and resolved identities. It constructs
sparse organization–project and tender-local co-bid graphs, persists versioned edges and node
features, and leaves the web application to render precomputed fixture or curated results. See
`NETWORK_MINING.md`.

Location resolution consumes explicit provider geometries without geocoding vague text. Shapely
derives fixture/offline spatial relations after confidence filtering; PostGIS stores canonical
geometry, generates indexed production candidates, and supports a service-only manual-correction
queue. See `LOCATION_SPATIAL.md`.

Satellite mining consumes only HIGH/MEDIUM non-rejected resolved geometry. It runs as a bounded
offline batch, writes aggregate spectral observations and explainable change events into the
existing canonical tables. The DMA intelligence stage robustly normalizes those series, detects
change, clusters unlabeled development signatures, constructs five independent component scores,
and applies the versioned transparent RGS ensemble. See `DMA_INTELLIGENCE.md`.

The PostgreSQL loader connects directly with `DATABASE_URL` from the offline environment. Browser
publishable keys cannot access `raw` or `groundtruth`, and elevated credentials are never sent to
Next.js client code.

The Vercel runtime never imports or initializes the Earth Engine adapter. Optional Earth Engine
extraction remains an offline batch concern, and the web consumes only persisted aggregate features.

## Deployment direction

The web application deploys independently from scheduled or manually invoked batch jobs. Supabase provides managed PostgreSQL/PostGIS. See `DEPLOYMENT.md` for environment separation and `DECISIONS.md` for accepted choices.
