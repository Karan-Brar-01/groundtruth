# Reality Gap Score

The Reality Gap Score (RGS) is a 0–100 audit-prioritization score, not a probability of fraud.

Implemented component inputs remain separately visible:

- procurement anomaly
- network anomaly
- temporal anomaly
- physical anomaly
- spatial anomaly

Each component is normalized with documented missing-data behavior. Version
`rgs-transparent-ensemble-v1` stores nominal/effective weights, transformations, and contributions.
Deterministic explanation records contain a code, severity, plain-language message, and structured
evidence. See `DMA_INTELLIGENCE.md` for exact formulas and evaluation.

`groundtruth.anomaly_component_scores` stores the normalized score, effective weight, contribution,
evidence, and model version for each evidence view. `groundtruth.reality_gap_scores` stores versioned
totals and identifies the current score. `groundtruth.anomaly_explanations` stores deterministic
codes, severity, messages, and evidence.

Legacy fixture and SQL-seed scores remain authored synthetic examples for UI contract testing and
use `demo-authored-v1`. Generated DMA artifacts use the implemented transparent ensemble, remain
synthetic, and are still not calibrated against real investigation outcomes.

Procurement baseline analysis now exists separately under `procurement-baseline-v1`. It retains a
robust statistical score, Isolation-Forest raw score, within-run percentile, feature evidence, and
an equal-weight baseline ranking. The DMA layer explicitly promotes that versioned baseline into
the procurement component while retaining its model inputs, reasons, versions, and configuration.
Other views likewise remain separate rows before fusion.
