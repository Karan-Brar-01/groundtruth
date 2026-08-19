# Procurement analysis baselines

This stage computes procurement-only evidence from source-agnostic normalized records. It does not
calculate the Reality Gap Score and its output is not a fraud probability.

## Feature version `procurement-features-v1`

- `contract_value`: sum of all contract amounts when every amount has one consistent currency;
  otherwise a consistent award total is used and recorded as a fallback.
- `currency`: normalized ISO-style currency code paired with contract value.
- `tender_duration_days`: tender end minus tender start.
- `bidder_count`: distinct resolved bidder clusters; null when bid details were absent.
- `single_bid`: true only when an observed bidder count equals one; null when bids were absent.
- `repeated_supplier_rate`: fraction of a project's winning suppliers appearing on more than one
  process in the input dataset.
- `supplier_agency_share`: largest winning supplier share within the project's buyer.
- `award_delay_days`: earliest award date minus tender end date.
- `completion_delay_days`: largest actual-minus-planned completion interval when both dates exist.
- `amendment_count`: sum of observed contract amendment counts.
- `comparable_value_robust_z`: robust z-score of log contract value within sector and currency.
- `agency_supplier_hhi` and `agency_bidder_hhi`: Herfindahl concentration indices within the buyer.

Unsupported or absent values remain null and appear in `missing_fields`. Currency-inconsistent
amounts are not summed. Values are never compared across currencies. Comparable groups require at
least three observations.

## Model version `procurement-baseline-v1`

The transparent robust baseline takes the strongest absolute median/MAD z-score across available
numeric procurement features and maps it to `[0, 1]`. The Isolation Forest baseline uses 200 trees,
`random_state=1729`, `contamination="auto"`, and median imputation. It runs only with at least eight
projects and two observed model features. Its raw score and deterministic within-run percentile are
both retained.

The displayed `baseline_outlier_score` is an equal-weight average of available robust and Isolation
Forest evidence. It is a procurement-only ranking aid, not an RGS component yet. Model inputs,
feature-level robust scores, reasons, versions, and configuration are retained with every output.
Scikit-learn documents Isolation Forest as isolating observations through random feature/split
partitions, where shorter average paths indicate unusual observations; see the
[official IsolationForest documentation](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.IsolationForest.html).

## Artifacts

`make mine` uses twelve deterministic synthetic processes and writes versioned artifacts to
`artifacts/demo/procurement-baseline-v1`:

- alias clusters;
- unresolved/manual-review cases;
- feature distributions;
- highest baseline procurement outliers;
- database-ready rows for resolution clusters, memberships, candidates, procurement features, and
  procurement anomaly baselines.

The manifest explicitly records `rgs_calculated: false` and `synthetic: true`.
