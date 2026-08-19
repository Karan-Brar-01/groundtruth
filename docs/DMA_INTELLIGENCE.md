# Primary DMA intelligence layer

This stage turns normalized satellite feature time series and the previously separate evidence
views into a transparent review-prioritization score. It does not classify fraud, infer intent, or
replace source review.

## Temporal and physical signatures

Version `temporal-physical-signatures-v1` consumes project-level NDVI, NDWI, NDBI, and brightness
composites with quality scores and separate administrative start/end dates.

1. Each spectral feature is normalized across the run with its median and scaled median absolute
   deviation. IQR and a unit fallback handle zero-MAD cohorts. Values are clipped to `[-8, 8]` so a
   single extreme observation cannot dominate distance calculations.
2. Consecutive normalized feature vectors become quality-weighted root-mean-square change values.
3. A project-specific meaningful-change threshold is the larger of `0.15` and median change plus
   one scaled MAD. The first threshold crossing, maximum crossing, peak, and first stable two-period
   window after the peak are retained.
4. Activity magnitude is the sum of consecutive change magnitudes. Duration spans changes at least
   35% of the project peak. Pre-start, execution-window, and post-completion shares are calculated
   against administrative dates without merging the two timelines.
5. Eight derived signature fields are robustly normalized and clustered using deterministic K-means
   (`random_state=1729`, `n_init=20`). Cluster IDs are hashes of their members, not semantic names.

No archetype is assigned before clustering. The `temporal_features.cluster_description` output is
left null. Versioned interpretations are generated afterward from the two strongest centroid
differences versus the cohort median and stored in
`physical_signature_cluster_interpretations`. These summaries are comparative descriptions, not
ground-truth labels.

## Component inputs

Each evidence view remains inspectable before fusion:

- **Procurement:** the existing robust/Isolation-Forest baseline score and reasons.
- **Network:** the maximum of repeated co-bidding, supplier–agency concentration, and bounded
  weighted-degree/PageRank percentile signals. Same-tender recurrence is not treated as collusion.
- **Temporal:** the maximum of pre-start change share, absolute first-activity offset, and lack of
  execution-window change.
- **Physical:** robust activity-magnitude, duration, and peak outliers; cluster-distance percentile;
  and an explicit low-detectable-activity signal.
- **Spatial:** relation-specific review weights. Ordinary nearby geometry scores `0.10`, repeated
  corridor `0.70`, high overlap `0.80`, and near-duplicate footprint `0.95`.

All transformations and source evidence are stored with the component row. These initial weights
are transparent engineering baselines for evaluation, not calibrated probabilities.

## Reality Gap Score

Version `rgs-transparent-ensemble-v1` uses a weighted arithmetic mean:

```text
RGS = Σ(normalized component score × effective component weight)
```

Nominal weights are procurement `0.25`, network `0.15`, temporal `0.25`, physical `0.25`, and
spatial `0.10`. Inputs are on `[0, 1]`; persisted component and total scores are on `[0, 100]`.

Missing evidence is never converted into a positive or negative finding. Missing component rows are
stored with score/contribution/effective weight zero and a missing reason. Observed weights are
renormalized, and no total is produced with fewer than three observed views. The methodology payload
stores nominal weights, effective weights, policy, version, and the statement that RGS is not a
fraud probability.

Explanations use deterministic uppercase codes, non-accusatory messages, severities, source
evidence, and stable ordering. A multi-view explanation requires at least two components at or above
70. Component explanations normally require a score of 60.

## Evaluation script

Run the complete credential-free analysis and evaluation:

```bash
pnpm analyze:dma --demo --computed-at 2025-01-01T00:00:00Z
```

Outputs in `artifacts/demo/dma-intelligence-v1` include:

- database-ready temporal features, cluster interpretations, five component scores, RGS rows, and
  explanations;
- score distribution and a top-K review table;
- one-view-at-a-time ablation with score delta and top-K overlap;
- a known synthetic pre-start spectral-shift injection and rank-recovery result;
- `top_k_review.csv` for direct inspection.

The synthetic recovery check evaluates pipeline sensitivity only. It is not a claim of real-world
precision, recall, or legal validity.
