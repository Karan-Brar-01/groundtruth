# Architecture decisions

## ADR-001: Offline analytics, lightweight web runtime

**Accepted.** Expensive data mining runs in Python batch jobs. Next.js reads precomputed results. This keeps page loads predictable and deployment inexpensive.

## ADR-002: PostgreSQL/PostGIS is canonical

**Accepted.** Normalized relational tables and spatial indexes support provenance, joins, and geographic analysis. A graph database is unnecessary for the MVP; NetworkX and relational edge tables are sufficient.

## ADR-003: Credential-free deterministic demo mode

**Accepted.** Synthetic fixtures exercise representative evidence patterns and are clearly labelled. External providers remain optional adapters.

## ADR-004: Shared fixture at the repository root

**Accepted.** Web and Python tests read the same versioned JSON fixture, preventing parallel demo datasets from drifting.

## ADR-005: Defer heavy dependencies

**Accepted.** Phase 0 installs only the web runtime and Python quality tools. Polars, GeoPandas, scikit-learn, MapLibre, deck.gl, and provider SDKs will be added when their first real feature is implemented.

## ADR-006: Separate raw, canonical, and public schemas

**Accepted.** Immutable payloads live in `raw`, normalized and derived data lives in `groundtruth`, and the exposed `public` schema contains curated views only. This makes API exposure an explicit publishing step rather than an accident of table location.

## ADR-007: Security-invoker views over published-row RLS

**Accepted.** Public views use PostgreSQL 15 `security_invoker` behavior and underlying select-only RLS policies. Browser roles cannot write. Offline batch jobs use a separately supplied elevated role.

## ADR-008: Repository-selected data source

**Accepted.** Next.js reads through a typed project repository. `DEMO_MODE=true` never initializes Supabase; configured mode reads only the curated public view with a publishable key.

## ADR-009: Candidate-first conservative entity resolution

**Accepted.** Resolution blocks organizations before fuzzy comparison, requires an exact identifier
or legal-name anchor for automatic merges, and sends fuzzy-only high similarity to manual review.
Clusters use complete-link coherence to reduce transitive false merges. Source organizations and
aliases are retained in separate versioned membership rows.

## ADR-010: Separate procurement baselines from RGS

**Accepted.** Robust statistics and deterministic Isolation Forest produce versioned procurement
baseline rows in a dedicated table. They do not populate final anomaly components or RGS tables.
This preserves the evidence-view boundary until cross-view normalization is designed and reviewed.

## ADR-011: Sparse evidence graphs and relational persistence

**Accepted.** Network mining uses a sparse organization–project graph plus a tender-local weighted
co-bid graph. Candidate pairs are generated within each tender instead of across all organizations.
Weighted PageRank and greedy modularity provide descriptive structure; betweenness is deferred.
Edges, recurring groups, and traceable source-project evidence remain in PostgreSQL tables, so a
separate graph database is unnecessary for the MVP.

## ADR-012: Explicit geometry, confidence gating, and dual spatial engines

**Accepted.** Location resolution never derives exact coordinates from vague administrative text.
Every resolved geometry retains source, method, confidence, original text, review status, and
provenance. HIGH/MEDIUM non-rejected geometry may enter automatic analysis; LOW remains review-only.
Shapely/STRtree supports deterministic offline analysis, while canonical PostGIS geometry and an
indexed `ST_DWithin` candidate function support production scale. Corrections use a service-only
database queue and attributed review function instead of a large admin product.

## ADR-013: Lazy, aggregate-only Earth Engine integration

**Accepted.** Earth Engine is an optional Python dependency initialized only for explicit live batch
runs. The adapter accepts confidence-gated geometry, enforces project/window/AOI/pixel limits, and
reduces masked Sentinel-2 composites inside Earth Engine. Only versioned aggregate features and
change evidence are persisted. Demo mode uses deterministic aggregate fixtures; absent live
configuration produces a clear skip in integration tests rather than a fake external success.

## ADR-014: Robust signatures, unlabeled clusters, separate interpretations

**Accepted.** Satellite features and physical signatures use median/MAD normalization with bounded
fallbacks. Meaningful changes are quality-weighted and thresholded with versioned robust rules.
K-means receives numeric signatures without archetype labels; stable cluster assignments are stored
before a separate versioned comparative-interpretation step. This prevents expected narratives from
defining the clusters they are supposed to explain.

## ADR-015: Transparent five-view RGS ensemble

**Accepted.** RGS is a configurable weighted mean of separately persisted procurement, network,
temporal, physical, and spatial component scores. Missing views are explicit, observed weights are
renormalized, and at least three views are required. Stable structured explanations derive from
stored thresholds and evidence. RGS prioritizes human review and is not a fraud probability.
