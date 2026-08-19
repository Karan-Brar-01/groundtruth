# Batch pipeline

The offline Python pipeline is restartable and stage-oriented:

1. Fetch immutable raw records through a provider and append them to `raw.source_records` using a content hash.
2. Validate each record and emit accepted, skipped, and rejected counts.
3. Normalize into internal models while retaining provenance.
4. Resolve organization aliases with candidate-first pair evidence, conservative complete-link
   clusters, and a manual-review export. **Implemented for normalized inputs.**
5. Derive procurement, graph, temporal, physical, and spatial features independently.
   **Procurement, network, location, spatial, aggregate satellite, and initial consecutive-period
   physical-change features are implemented. Contract-schedule temporal alignment remains
   deferred.**
6. Normalize five component anomaly scores, fuse them into a versioned transparent RGS, and
   generate structured reasons. **Implemented for version-matched inputs and deterministic demo.**
7. Upsert normalized/derived records in `groundtruth`, mark only reviewed projects public, and finish the `pipeline_runs` record.

The implemented Paraguay ingestion stage accepts local and remote JSON/JSONL, gzip, and zip
inputs. It extracts each source envelope, computes a canonical SHA-256 hash, normalizes records,
and emits a structured report with accepted/rejected counts, duplicate source IDs, issue codes,
and missing optional-field counts. A malformed record does not terminate the complete run. Raw
inputs are never overwritten.

`normalize` and `load` CLI actions preserve raw envelopes in `.groundtruth/raw` by default and
write source-agnostic normalized JSON. `load` additionally requires a server-side `DATABASE_URL`
and writes in one PostgreSQL transaction. Raw rows use the immutable hash-version constraint;
canonical rows use stable UUIDs and unique-key upserts. A changed raw payload creates a new raw
version while its canonical contracting process is refreshed.

OCDS bids are tender-scoped, while the current canonical database requires a contract relation.
The loader persists them only when exactly one contract exists. Awards use `contract.awardID`
when available and otherwise use the sole contract. Ambiguous relationships are counted as
skipped rather than invented.

`make mine` runs deterministic entity resolution, procurement-only baselines, network mining,
location resolution, spatial mining, and satellite/physical-change mining over synthetic fixtures.
It writes database-ready versioned
JSON plus human-inspection summaries. Network pairs are generated within tenders, node metrics use
a sparse organization–project graph, and recurring groups require repeated tender appearances.
Live calibration and production database loading remain deferred. The SQL seed mirrors the
shared web fixture and is not a substitute for pipeline output.

The spatial stage resolves only explicit source geometries, applies deterministic confidence rules,
and excludes LOW/rejected inputs from automatic mining. An STRtree narrows candidates before exact
Shapely metrics. Production PostGIS candidate generation uses the indexed
`spatial_candidate_pairs` function. Derived spatial evidence remains separate from RGS.

The satellite stage accepts at most three reviewed project geometries by default, builds clipped
monthly or quarterly periods, and asks its backend only for aggregate Sentinel-2 features. Missing
scenes and low coverage create explicit skipped cases. Consecutive spectral deltas become separate
physical-change evidence; raw imagery and ephemeral thumbnail URLs are not written to artifacts.

The DMA stage robustly normalizes satellite features, derives quality-weighted changes and temporal
signatures, clusters without predefined labels, and stores interpretations separately. It then
constructs procurement, network, temporal, physical, and spatial components and calculates the
versioned RGS. `make mine` finishes by producing evaluation distribution, top-K, ablation, and
synthetic-injection recovery artifacts. It does not load remote tables.
