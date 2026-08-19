# Satellite and Google Earth Engine

## Scope and safety boundary

The satellite stage is an offline batch process. It accepts reviewed project geometry, requests a
bounded set of Sentinel-2 composites, and stores only aggregate feature values and evidence. It
does not run in a Next.js request, download source scenes, or persist raw imagery. Satellite change
is a review signal, not proof of construction status or wrongdoing.

`DemoSatelliteBackend` reads `fixtures/demo/satellite-observations.json` and requires no network or
credentials. `EarthEngineBackend` imports and initializes the optional Earth Engine SDK only when a
live run is explicitly selected.

## Exact setup

Earth Engine requires a Google Cloud project with the Earth Engine API enabled and the project
registered for Earth Engine use. Follow Google's [access setup](https://developers.google.com/earth-engine/guides/access)
before running the adapter.

Install the optional SDK:

```bash
uv sync --project packages/analytics --all-groups --extra earth-engine
```

For interactive user credentials, authenticate once and export the registered Cloud project in the
shell that runs the batch job:

```bash
uv run --project packages/analytics --extra earth-engine earthengine authenticate
export EARTH_ENGINE_PROJECT="your-google-cloud-project-id"
```

The adapter calls `ee.Initialize(project=...)`; it never starts an interactive authentication flow.
This follows Google's [Python authentication and initialization guidance](https://developers.google.com/earth-engine/guides/auth).

For a service account, store its JSON key outside the repository and use an absolute path:

```bash
export EARTH_ENGINE_PROJECT="your-google-cloud-project-id"
export EARTH_ENGINE_SERVICE_ACCOUNT="batch-account@your-google-cloud-project-id.iam.gserviceaccount.com"
export GOOGLE_APPLICATION_CREDENTIALS="/absolute/private/path/earth-engine-service-account.json"
```

See Google's [service-account guide](https://developers.google.com/earth-engine/guides/service_account).
Never add the key, its JSON contents, or elevated database credentials to `.env.example`,
`apps/web/.env.local`, source control, CLI arguments, or `NEXT_PUBLIC_*` variables. The repository
ignores common service-account key filenames as a second line of defense.

Run a small live batch over explicit GeoJSON project geometries:

```bash
uv run --project packages/analytics --extra earth-engine groundtruth-analytics \
  analyze-satellite /absolute/path/projects.geojson \
  --project provider-project-id-1 \
  --project provider-project-id-2 \
  --start-date 2024-01-01 \
  --end-date 2025-01-01 \
  --cadence monthly \
  --max-projects 2 \
  --output-dir artifacts/live/satellite-features-v1
```

`--end-date` is exclusive. Defaults enforce at most three projects, twelve composite periods, a
366-day window, and a 250 km² AOI. Raise these only after cost and quality review in code.

## AOI and quality policy

- Only non-rejected HIGH/MEDIUM locations already approved by the location-resolution stage enter
  automatic extraction. LOW-confidence administrative geometry is skipped.
- Polygon footprints are used directly. Point and line geometry is buffered by 250 m and 100 m,
  respectively, in the configured metric CRS. The derivation and source geometry ID are retained.
- Each calendar period filters `COPERNICUS/S2_SR_HARMONIZED` by AOI, date, and scene cloud metadata.
- `COPERNICUS/S2_CLOUD_PROBABILITY` is joined by `system:index`. Pixels above the configured cloud
  probability plus SCL cloud, shadow, cirrus, snow, saturated, and defective classes are masked.
- The remaining images form a median composite. Reduction specifies 20 m scale, `maxPixels`, and
  `bestEffort=false`, following Google's [region reduction guidance](https://developers.google.com/earth-engine/guides/reducers_reduce_region).
- Output features are mean NDVI, NDWI, NDBI, and optical brightness. Coverage is the valid composite
  fraction inside the AOI. `cloud_fraction` is the mean scene-level cloud metadata, clearly labelled
  as not being an AOI pixel fraction.
- A physical-change event is emitted only when the root-mean-square consecutive-period delta across
  NDVI, NDWI, and NDBI reaches the versioned threshold. Its confidence is the lowest contributing
  observation quality.

The cloud-probability join follows Google's [Sentinel-2 cloud-probability example](https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_CLOUD_PROBABILITY).

## Thumbnail strategy

Thumbnails are off by default. `--thumbnails` generates at most two cropped, masked RGB URLs at a
maximum of 512 × 512 pixels (384 × 384 by default) and
prints those ephemeral URLs to the requesting terminal. The pipeline never fetches the PNG and the
artifact writer deliberately omits the signed URLs. A production UI should request a short-lived
thumbnail through an authenticated server-side workflow, display it temporarily, and retain only
the composite period and parameters as provenance.

## Offline and live tests

The normal suite is fully deterministic:

```bash
pnpm test:analytics
```

The live initialization test is marked `earth_engine`. Without `EARTH_ENGINE_PROJECT`, it reports a
clear skip instead of failing. To run only that check after configuration:

```bash
uv run --project packages/analytics --extra earth-engine pytest \
  -m earth_engine packages/analytics/tests/test_satellite_pipeline.py
```
