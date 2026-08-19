# Location resolution and spatial analysis

Location is treated as uncertain evidence. The pipeline resolves only an explicit source geometry
or a reviewed manual correction. Administrative-area or district text without geometry stays in
the unresolved queue; it is never converted to an invented point or centroid.

## Location contract

Each resolved geometry retains:

- WGS84 geometry (`EPSG:4326`)
- geometry source and source identifier
- resolution/digitization method
- `HIGH`, `MEDIUM`, or `LOW` confidence
- original location text
- review status (`unverified`, `validated`, `rejected`, or `manually_corrected`)
- provider and resolution provenance

Confidence is deterministic from the method:

- `HIGH`: explicit GPS, surveyed footprint, authoritative cadastral footprint, or validated manual
  geometry.
- `MEDIUM`: a source-supplied/digitized footprint or approximate corridor with a documented method.
- `LOW`: a coarse source geometry or source-supplied administrative boundary. It is retained for
  review and display but excluded from automatic mining.

Unknown methods default to `LOW`. Rejected geometries are also ineligible for automatic analysis.
These rules are versioned as `location-resolution-v1`.

`GeoJSONLocationProvider` accepts a FeatureCollection of explicit project geometries. The
deterministic demo provider reads `fixtures/demo/project-geometries.json`; tests never require a
network call. The fixture is synthetic and contains points, corridors, footprints, and a coarse
review-only boundary.

## Spatial analysis

The Python batch stage uses Shapely with an STRtree candidate query and a configured Paraguay
metric CRS (`EPSG:32721`). It avoids a global pairwise scan. Exact metrics are calculated only for
nearby candidate envelopes from eligible HIGH/MEDIUM geometries.

`spatial-features-v1` detects:

- `high_overlap`: polygon intersection-over-union at least 0.60
- `near_duplicate_footprint`: polygon overlap at least 0.80 and Hausdorff distance at most 150 m
- `repeated_corridor`: buffered line overlap, length similarity, and Hausdorff distance all meet
  their configured thresholds
- `nearby_project`: distinct geometries with minimum distance at most 2,000 m

Every relation stores the contributing geometry IDs, exact project IDs, relation types, overlap,
distance, confidence, CRS, and review status. Proximity alone is ordinary contextual evidence and
must not be described as wrongdoing. Semantic similarity and RGS fusion remain deferred.

PostGIS remains the production candidate surface. Migration `0005_location_resolution_spatial_analysis.sql`
adds an indexed geography expression and the service-only `spatial_candidate_pairs(distance_meters)`
function using `ST_DWithin`. Shapely calculates deterministic offline/demo metrics; PostGIS can
generate indexed production candidates from the same canonical geometries.

## Manual correction workflow

The workflow deliberately uses Supabase Studio/SQL and database fields instead of a separate admin
application.

1. Insert a proposal into `groundtruth.location_corrections`, supplying `proposed_location` or
   `proposed_geometry`, source, method, confidence, original text, reason, and provenance.
2. Review pending rows in the service-only `groundtruth.location_correction_queue` view.
3. Apply a decision with:

```sql
select groundtruth.review_location_correction(
    '<correction-uuid>',
    'accepted',
    '<reviewer>',
    'Checked against the cited source.'
);
```

Use `rejected` for a rejected proposal. Acceptance demotes the prior primary records, creates a
new primary point/geometry with `manually_corrected` status, and records the reviewer in provenance.
The function is security-invoker and executable only by `service_role`; browser roles have no
access to the queue or function.

## Commands and UI

```bash
pnpm analyze:spatial --demo --computed-at 2025-01-01T00:00:00Z
pnpm analyze:spatial /path/to/project-geometries.geojson
```

Outputs land in `artifacts/demo/spatial-features-v1` by default and include database-ready geometry,
point-location, and relation bundles plus unresolved and summary reports. The dashboard renders the
shared GeoJSON fixture directly, with selectable geometry provenance, confidence, review status,
and qualifying fixture relationships. Page requests never run spatial mining.
