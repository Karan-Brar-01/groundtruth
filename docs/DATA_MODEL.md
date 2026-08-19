# Data model

PostgreSQL with PostGIS is the canonical production store. Geometry is stored in WGS84 (`EPSG:4326`) unless a documented calculation temporarily reprojects it. Geometry columns receive GiST indexes.

## Schema boundaries

- `raw.source_records` is append-only and versions immutable payloads by source identity and SHA-256 hash.
- `groundtruth` holds the canonical normalized and derived model.
- `public` holds read-only curated views; it does not hold canonical tables.

## Canonical domains

- Sources and runs: `data_sources`, `pipeline_runs`, `raw.source_records`
- Procurement: `projects`, `contracts`, `organizations`, `organization_aliases`, `bids`, `awards`
- Entity resolution: `organization_resolution_clusters`, `organization_resolution_members`,
  `organization_resolution_candidates`
- Location: `project_locations`, `project_geometries`, `location_corrections`
- Derived evidence: `procurement_features`, `procurement_anomaly_baselines`, `graph_features`,
  `organization_project_edges`, `organization_cobid_edges`, `recurring_bidder_groups`,
  `recurring_bidder_group_members`, `satellite_observations`, `physical_change_events`,
  `temporal_features`, `spatial_overlap_edges`
- Scoring: `anomaly_component_scores`, `reality_gap_scores`, `anomaly_explanations`

Bidder and supplier identities are organizations connected through `bids` and `awards`; separate bidder/supplier entity tables would duplicate organization identity. Each externally sourced entity has a stable internal UUID plus a provider-scoped external source identifier. Derived rows carry pipeline and version identifiers.

Only one primary location, primary geometry, and current RGS may exist per project. Score inputs remain separate by component and version. Explanations remain structured child records rather than an opaque score narrative.

Normalized tables, stable external identifiers, foreign keys, stage/version columns, and idempotent upserts are preferred over large opaque JSON documents. JSONB is reserved for source provenance and sparse evidence whose structure is also versioned.

Resolution clusters are non-destructive: original organizations remain source-addressable and each
cluster membership retains the source alias. Candidate decisions are stored independently so a
manual reviewer can accept or reject uncertain pairs without rewriting model history.

`procurement_anomaly_baselines` stores robust and Isolation-Forest outputs separately from
`anomaly_component_scores` and `reality_gap_scores`. Baselines cannot become a public RGS merely by
being computed; later fusion requires a separate versioned scoring phase.

The canonical migration adds GiST indexes for point and project geometry columns, plus indexes for source lookup, joins, date access, feature filters, and score ranking. Public rows require `projects.is_public = true` and a non-null publication timestamp.

Network edge tables retain exact project evidence and both canonical organization and resolved
cluster identifiers. They remain internal under RLS. `graph_features` stores node metrics while
recurring group membership remains normalized in a child table rather than an opaque member array.

`project_geometries` retains source, method, confidence, original location text, review status, and
provenance. `location_corrections` stores proposals separately until an attributed review applies
or rejects them. Spatial relation rows link the exact input geometries and retain one or more
interpretable relation types, distances, overlap measures, input confidence, and review status.

`satellite_observations` stores one numeric feature per project/composite period with provider,
quality, cloud, coverage, pipeline version, AOI derivation, collection, and mask provenance.
`physical_change_events` stores thresholded consecutive-composite spectral deltas and confidence.
Both existing tables already provide the necessary uniqueness and project-period indexes, so the
Earth Engine adapter requires no schema migration. Raw scenes and signed thumbnail URLs are not
canonical data.

Migration `0006_dma_intelligence.sql` adds explicit activity magnitude, duration, change count,
normalization version, and signature fields to `temporal_features`. Discovered cluster IDs remain on
those rows with `cluster_description` null. Post-clustering comparative descriptions live in the
separate internal `physical_signature_cluster_interpretations` table.

`anomaly_component_scores` contains exactly one row per project, evidence view, and model version,
including raw score, normalized 0–100 score, effective weight, contribution, and structured source
evidence. `reality_gap_scores` stores the configured ensemble methodology and total.
`anomaly_explanations` stores stable codes and deterministic messages separately from the number.

`public.project_rankings` is the list/map contract. `public.project_details` adds structured contracts, explanations, and GeoJSON geometry for an investigation page. Both views use `security_invoker = true` so underlying RLS is enforced.

Migration `0007_public_portfolio_deployment.sql` adds the bounded `public.project_map_points` RPC,
publication/search/timeline indexes, and bounded detail aggregates for temporal, satellite, graph,
and spatial evidence. The map RPC returns at most 1,000 score points inside a supplied envelope;
project detail returns no more than 12 aggregate satellite periods and never exposes raw imagery or
thumbnail URLs.
