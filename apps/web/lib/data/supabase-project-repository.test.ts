import {describe, expect, it} from "vitest";

import {mapProjectRankingRow} from "./project-ranking-mapper";
import type {ProjectRankingRow} from "./types";

const row: ProjectRankingRow = {
  project_id: "20000000-0000-4000-8000-000000000007",
  external_source_id: "demo-py-007",
  name: "Ruta estratégica Alto Paraná — Tramo 12",
  description: "Synthetic test row",
  country_code: "PY",
  administrative_area: "Alto Paraná",
  locality: null,
  sector: "roads",
  project_status: "active",
  is_synthetic: true,
  source_provider: "demo-py",
  contract_id: "30000000-0000-4000-8000-000000000007",
  contract_value: 9420000,
  currency: "USD",
  contractor_name: "Consorcio Horizonte Vial",
  longitude: -54.74,
  latitude: -25.48,
  location_confidence: "HIGH",
  reality_gap_score: 89,
  scoring_version: "demo-authored-v1",
  calculated_at: "2026-01-15T00:00:00Z",
  review_status: "high-priority-review",
  procurement_score: 82,
  network_score: 77,
  temporal_score: 93,
  physical_score: 91,
  spatial_score: 69,
  primary_pattern: "MULTI_VIEW_DIVERGENCE",
  primary_reason: "Multiple synthetic evidence streams diverge.",
};

describe("Supabase project ranking mapping", () => {
  it("maps the curated SQL view to the app domain without leaking internal fields", () => {
    expect(mapProjectRankingRow(row)).toEqual({
      id: row.project_id,
      externalSourceId: "demo-py-007",
      name: row.name,
      department: "Alto Paraná",
      contractor: "Consorcio Horizonte Vial",
      contractValueUsd: 9420000,
      rgs: 89,
      status: "high-priority-review",
      pattern: "multi-view-divergence",
      coordinates: [-54.74, -25.48],
      components: {procurement: 82, network: 77, temporal: 93, physical: 91, spatial: 69},
      reason: "Multiple synthetic evidence streams diverge.",
      isSynthetic: true,
    });
  });

  it("keeps uncertain location and non-USD values explicit", () => {
    const mapped = mapProjectRankingRow({
      ...row,
      longitude: null,
      latitude: null,
      currency: "PYG",
    });

    expect(mapped.coordinates).toBeNull();
    expect(mapped.contractValueUsd).toBeNull();
  });
});
