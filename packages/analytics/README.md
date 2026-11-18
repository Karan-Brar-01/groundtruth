# GROUNDTRUTH analytics

Python 3.12 package for offline provider adapters and batch data-mining stages. It includes a
deterministic web fixture provider, the Punjab (eproc.punjab.gov.in) GePNIC ingestion boundary, and the Paraguay DNCP OCDS boundary.

```bash
uv sync --project packages/analytics --all-groups
uv run --project packages/analytics pytest
uv run --project packages/analytics groundtruth-analytics demo-summary
uv run --project packages/analytics groundtruth-analytics procurement quality \
  fixtures/procurement/punjab-eproc-small.json
uv run --project packages/analytics groundtruth-analytics procurement normalize \
  fixtures/procurement/punjab-eproc-small.json
uv run --project packages/analytics groundtruth-analytics analyze-procurement --demo
uv run --project packages/analytics groundtruth-analytics analyze-network --demo
uv run --project packages/analytics groundtruth-analytics analyze-spatial --demo
uv run --project packages/analytics groundtruth-analytics analyze-satellite --demo
uv run --project packages/analytics groundtruth-analytics analyze-dma --demo
```

Procurement actions are `validate`, `quality`, `normalize`, and `load`. `normalize` preserves
content-addressed raw envelopes under `.groundtruth/raw` and writes canonical JSON under
`.groundtruth/normalized` unless paths are overridden. `load` performs the same work and then
requires `DATABASE_URL` to point to a migrated Supabase PostgreSQL database.

For authenticated HTTP input, set `PY_PROCUREMENT_ACCESS_TOKEN`. The token is only used as a
Bearer header and is never serialized. Local files need no credentials.

`analyze-procurement` accepts a normalized `schema_version=1.0.0` JSON bundle or `--demo`. It writes
alias clusters, manual-review cases, feature distributions, ranked procurement baselines, and
database-ready rows. The default output is `artifacts/demo/procurement-baseline-v1`. No RGS is
calculated by this command.

`analyze-network` accepts the same normalized bundle shape or `--demo`. It writes weighted co-bid
and organization–project edges, graph features, recurring bidder groups, and traceable evidence.
It does not load a database, make legal inferences, or calculate RGS.

`analyze-spatial` accepts explicit project-geometry GeoJSON or `--demo`. It resolves confidence,
preserves text/source/method/review state, excludes LOW-confidence geometry from automatic mining,
and writes interpretable Shapely spatial relations. It never geocodes administrative text.

`analyze-satellite --demo` reads deterministic aggregate observations and writes database-ready
satellite and physical-change artifacts without credentials. Live extraction requires the optional
`earth-engine` dependency, explicit geometry, and `EARTH_ENGINE_PROJECT`; see
`docs/SATELLITE_EARTH_ENGINE.md`. No command downloads or stores source imagery.

`analyze-dma --demo` derives robust temporal/physical signatures, clusters them without predefined
labels, attaches separate comparative interpretations, builds five component scores, calculates the
transparent versioned RGS, and writes deterministic explanations. Its evaluation report covers score
distribution, top-K review, evidence-view ablation, and synthetic anomaly injection/recovery. See
`docs/DMA_INTELLIGENCE.md`.
