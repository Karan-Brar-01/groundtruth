# Entity resolution

Entity resolution is a separate, versioned batch stage over normalized organizations. It never
changes raw source records and never silently discards source names.

## Conservative pipeline

1. Collect all aliases observed for each provider external ID.
2. Normalize Unicode, accents, case, punctuation, and whitespace.
3. Build a legal-name key by removing a limited documented set of business wrappers and suffixes:
   `M/S`, `S.A.`, `S.R.L.`, `LTDA`, `LIMITADA`, `EAS`, `SOCIEDAD ANONIMA`, and
   `SOCIEDAD DE RESPONSABILIDAD LIMITADA`.
4. Generate candidate pairs from exact identifier, informative token, token-prefix, and acronym
   blocks. Oversized blocks are skipped by configuration. The pipeline does not compare the full
   Cartesian product.
5. Score only generated candidates using RapidFuzz token-set and character similarity, plus
   optional exact identifier, country, and address evidence.
6. Apply deterministic thresholds from `ResolutionConfig`.
7. Merge only strong-identity pairs, then require complete-link coherence before joining a third
   member to a cluster.
8. Export uncertain pairs to the manual-review queue.

Version `entity-resolution-v1` uses an automatic threshold of `0.93` and a manual-review threshold
of `0.75`. Exact normalized registration identifiers or exact legal-name keys are strong identity
anchors. Fuzzy similarity alone can create a review candidate but cannot automatically merge two
organizations. Conflicting identifiers, conflicting countries, and differing numeric identity
tokens are hard no-match evidence.

The scoring implementation uses RapidFuzz's documented normalized character ratio and token-set
ratio. Token-set scores are never treated as proof because subset names can receive very high
similarity. See the [RapidFuzz scoring documentation](https://rapidfuzz.github.io/RapidFuzz/Usage/fuzz.html).

## Outputs

- `organization_resolution_clusters`: versioned canonical cluster metadata.
- `organization_resolution_members`: every retained alias and its normalized/legal key.
- `organization_resolution_candidates`: all generated pair decisions; `pending` rows form the
  manual-review queue.

No source organization is deleted by this stage. Human decisions are stored separately from the
model's proposed decision. Tests explicitly protect against merging similarly named east/west
contractors, construction/consulting companies sharing an acronym, numeric-name variants, and
exact names with conflicting identifiers.
