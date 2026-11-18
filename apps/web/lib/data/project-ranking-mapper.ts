import type {ProjectRankingRow, ProjectSummary} from "./types";

export function mapProjectRankingRow(row: ProjectRankingRow): ProjectSummary {
  const coordinates =
    row.longitude === null || row.latitude === null
      ? null
      : ([row.longitude, row.latitude] satisfies [number, number]);

  return {
    id: row.project_id,
    externalSourceId: row.external_source_id,
    name: row.name,
    department: row.administrative_area ?? "Unspecified",
    contractor: row.contractor_name ?? "Not available",
    contractValueUsd: row.currency === "USD" || row.currency === "INR" ? row.contract_value : null,
    rgs: row.reality_gap_score,
    status: row.review_status,
    pattern: row.primary_pattern?.toLowerCase().replaceAll("_", "-") ?? "no-structured-reason",
    coordinates,
    components: {
      procurement: row.procurement_score,
      network: row.network_score,
      temporal: row.temporal_score,
      physical: row.physical_score,
      spatial: row.spatial_score,
    },
    reason: row.primary_reason ?? "No structured explanation is currently available.",
    isSynthetic: row.is_synthetic,
  };
}

