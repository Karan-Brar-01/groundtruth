# Current limitations

The canonical schema, ingestion adapter, conservative entity resolution, procurement baselines,
network mining, location resolution, spatial mining, and an optional Earth Engine satellite adapter
now exist, but no migration has been applied
to the remote project and no live procurement or geometry data has been ingested. Resolution,
anomaly, graph, and spatial behavior has only been exercised on deterministic synthetic fixtures;
thresholds are not calibrated on live Paraguay records. No live Earth Engine extraction has been
verified in this repository environment because credentials are intentionally absent. Initial
spectral change features and administrative alignment now exist, but they do not establish physical
completion. The transparent RGS implementation has only been exercised on synthetic multi-view
inputs and has not been calibrated against reviewed Paraguay outcomes. The system does not yet load
generated RGS artifacts into production or render a production map. Fixture and seed scores remain
synthetic examples.

The portfolio now uses MapLibre, deck.gl, OpenFreeMap, selectable project layers, dedicated
investigation pages, and the custom Reality Gap Timeline. It still renders only the seven
deterministic fixture geographies and their bridged DMA artifacts; large-layer performance and live
curated-view behavior have not been exercised. OpenFreeMap is an external public basemap without an
SLA. A clearly labeled local context fallback preserves evidence selection when it is unavailable.
Public list queries are paginated and the map RPC is capped at 1,000 rows per viewport, but load and
query plans still require validation against a realistically sized Paraguay production dataset.

No full real dataset has yet been profiled for alias frequency, identifier reliability, bidder-data
coverage, graph stability, or score stability. Repeated same-tender appearances have many ordinary
explanations and require contextual review. PageRank and communities are run-specific descriptive
features. Spatial thresholds and the Paraguay metric CRS require validation before another geography
or live deployment. Isolation-Forest percentiles are relative to the fitted run and are not
comparable across model versions. Public views currently serve ranking and detail contracts only;
reviewed network, spatial, review-queue, and procurement-baseline views will be added with their
consuming UI.

Sentinel-2 optical observations are affected by cloud, shadow, seasonal vegetation, water, sensor
coverage, and AOI quality. Scene cloud metadata is not an AOI-specific cloud fraction. Monthly or
quarterly medians can hide short events; consecutive-index deltas are descriptive review signals,
not semantic construction labels. Live thresholds, CRS selection, quota behavior, and licensing
must be validated before scaling beyond the default three-project batch.

Robust thresholds, K-means cluster count, component transformations, and ensemble weights are
versioned engineering baselines. Cluster interpretations compare centroids within a run and are not
semantic truth. Missing-view renormalization improves usability but can make scores from different
data-completeness patterns less directly comparable. The synthetic anomaly recovery exercise tests
sensitivity to one known injection; it is not an estimate of field accuracy, recall, or fairness.
