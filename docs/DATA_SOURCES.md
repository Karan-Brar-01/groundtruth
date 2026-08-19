# Data sources

## Initial case study

- Geography: Paraguay
- Domain: public road and infrastructure works
- Target: roughly 1,000–3,000 usable projects after filtering
- Implemented adapter: `ParaguayOCDSProvider`

The application is not Paraguay-specific. Providers normalize external schemas into internal models and preserve source URL, source identifier, retrieval time, payload hash, package metadata, and provenance. Downstream mining receives canonical procurement records and does not read OCDS keys.

## Paraguay DNCP OCDS

The initial procurement provider accepts OCDS record packages, release packages, individual
records/releases, JSON Lines, gzip, and zip inputs. Inputs may be local files, standard input, or
HTTP(S) URLs. A bearer token can be supplied through `PY_PROCUREMENT_ACCESS_TOKEN`; it is never
written to provenance or output.

Verified publisher constraints:

- DNCP API v3 publishes Paraguay procurement data in OCDS and requires registered OAuth access
  for routine API use. Access tokens are short-lived.
- List endpoints are capped at 10,000 results. DNCP recommends its bulk historical downloads for
  mass acquisition.
- Static annual files preserve historical releases, while a record package's `compiledRelease`
  is the preferred current normalized snapshot.
- Paraguay's registered OCID prefix is `ocds-03ad3f`.
- The publisher data page labels the datasets CC BY 4.0.

Authoritative references: [DNCP API v3 documentation](https://contrataciones.gov.py/datos/api/v3/doc/),
[DNCP bulk data](https://www.contrataciones.gov.py/datos/data), and
[DNCP OCDS information](https://contrataciones.gov.py/datos/open-contracting-info).

`fixtures/procurement/paraguay-ocds-small.json` is synthetic and only exercises the provider.
It contains one relatively complete contracting process and one process with optional fields
absent. Internet access is never required by tests.

### Normalization policy

- Missing optional OCDS sections remain empty or null and appear in the quality report.
- ISO 8601 dates are converted to UTC; timezone-free dates assume UTC and generate an information
  finding; invalid dates become warnings and null values.
- Monetary values become two-decimal `Decimal` amounts. `Gs`, `Gs.`, `₲`, and `PYG` normalize to
  `PYG`; invalid amounts do not abort the record.
- Organization names receive only Unicode, case, punctuation, and whitespace normalization.
  No fuzzy matching, alias merging, or entity resolution occurs in this ingestion phase.
- No coordinates are inferred from place names. Textual administrative areas and localities are
  retained for a later explicit geocoding stage.

## Project geometries

`GeoJSONLocationProvider` accepts explicit Point, LineString, Polygon, and compatible multi-geometry
records with project ID, source, method, original text, and review status. The provider does not
call a geocoder. Text-only locations remain unresolved, and source administrative boundaries are
LOW-confidence review geometry rather than exact coordinates.

`fixtures/demo/project-geometries.json` is a synthetic GeoJSON FeatureCollection shared by Python
tests and the dashboard map. It is not factual Paraguay infrastructure data.

## Satellite observations

The implemented optional adapter uses Google Earth Engine to reduce
`COPERNICUS/S2_SR_HARMONIZED` together with `COPERNICUS/S2_CLOUD_PROBABILITY`. It stores derived
numeric features and provenance, not source scenes or pixels. Earth Engine access is credentialed,
lazy, and isolated behind the satellite backend contract. The deterministic demo backend uses a
synthetic aggregate fixture, so automated tests and demo mode never depend on Earth Engine.

Source dataset terms and Earth Engine access remain the operator's responsibility. Configuration,
quality masks, limits, and authoritative Google references are documented in
`SATELLITE_EARTH_ENGINE.md`. A direct Copernicus provider remains a future option.

## Synthetic seed

`supabase/seed.sql` is deterministic development data derived from the shared fixture. Its source URL uses the `fixture://` scheme, every project is marked synthetic, and the source license label explicitly prohibits factual use. The seed should only be applied to local, test, or disposable demo environments.
