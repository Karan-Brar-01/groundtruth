import type {InvestigationProject, SatelliteFrame} from "../investigation-data";
import {evidenceKeys, reviewBand} from "../investigation-data";
import type {Json, ProjectDetailRow} from "./types";

function record(value: Json | undefined | null): Record<string, Json | undefined> {
  return value && typeof value === "object" && !Array.isArray(value) ? value : {};
}

function array(value: Json | undefined | null): Json[] {
  return Array.isArray(value) ? value : [];
}

function text(value: Json | undefined): string | null {
  return typeof value === "string" ? value : null;
}

function number(value: Json | undefined, fallback = 0): number {
  return typeof value === "number" ? value : fallback;
}

function addDays(date: string, days: number): string {
  const value = new Date(`${date}T00:00:00Z`);
  value.setUTCDate(value.getUTCDate() + days);
  return value.toISOString().slice(0, 10);
}

export function mapProjectDetailRow(row: ProjectDetailRow): InvestigationProject {
  const temporal = record(row.temporal_evidence);
  const contracts = array(row.contracts).map(record);
  const contract = contracts[0] ?? {};
  const firstChange = text(temporal.firstMeaningfulChange);
  const offset = typeof temporal.activityStartOffsetDays === "number" ? temporal.activityStartOffsetDays : null;
  const administrativeStart = text(contract.executionStartAt)
    ?? (firstChange && offset !== null ? addDays(firstChange, -offset) : row.calculated_at.slice(0, 10));
  const administrativeEnd = text(contract.plannedCompletionAt) ?? addDays(administrativeStart, 304);
  const components = {
    procurement: Math.round(row.procurement_score ?? 0), network: Math.round(row.network_score ?? 0),
    temporal: Math.round(row.temporal_score ?? 0), physical: Math.round(row.physical_score ?? 0),
    spatial: Math.round(row.spatial_score ?? 0),
  };
  const primaryEvidence = evidenceKeys.reduce((highest, key) => components[key] > components[highest] ? key : highest);
  const explanations = array(row.explanations).map((value) => {
    const item = record(value);
    return {code: text(item.code) ?? "EVIDENCE_CONTEXT", component: text(item.component) ?? primaryEvidence,
      message: text(item.message) ?? "Precomputed evidence requires contextual review.", severity: number(item.severity)};
  });
  const satelliteFrames: SatelliteFrame[] = array(row.satellite_frames).map((value) => {
    const item = record(value); const features = record(item.features);
    return {date: text(item.date) ?? administrativeStart, activity: Math.max(0, number(features.activity_magnitude)),
      vegetation: number(features.ndvi_mean), builtSurface: number(features.ndbi_mean), quality: number(item.quality, .5)};
  }).slice(0, 12);
  const changePoints = array(temporal.changePoints).map((value) => {
    const item = record(value);
    return {date: text(item.event_date) ?? administrativeStart, magnitude: number(item.magnitude),
      meaningful: item.meaningful === true, quality: number(item.quality_score, .5)};
  });
  const overlaps = array(row.overlap_evidence).map((value) => {
    const item = record(value); const types = array(item.types).filter((entry): entry is string => typeof entry === "string");
    const metric = typeof item.overlapRatio === "number" ? `${Math.round(item.overlapRatio * 100)}% overlap` :
      typeof item.minimumDistanceM === "number" ? `${Math.round(item.minimumDistanceM)} m minimum distance` : "Curated spatial relation";
    return {relatedProjectId: text(item.relatedProjectId) ?? "", relatedProjectName: text(item.relatedProjectName) ?? "Related published project", types, metric};
  });
  return {
    id: row.project_id, analysisId: row.external_source_id, name: row.name,
    department: row.administrative_area ?? "Unspecified", contractor: row.contractor_name ?? "Not available",
    contractValueUsd: row.currency === "USD" || row.currency === "INR" ? row.contract_value ?? 0 : 0,
    coordinates: row.longitude !== null && row.latitude !== null ? [row.longitude, row.latitude] : [75.34, 31.14],
    rgs: Math.round(row.reality_gap_score), status: reviewBand(row.reality_gap_score), components, primaryEvidence,
    reason: row.primary_reason ?? explanations[0]?.message ?? "Precomputed evidence requires contextual review.",
    scoreId: row.project_id, scoringVersion: row.scoring_version, calculatedAt: row.calculated_at,
    explanations: explanations.length ? explanations : [{code: "EVIDENCE_CONTEXT", component: primaryEvidence, message: "Precomputed evidence requires contextual review.", severity: components[primaryEvidence] / 100}],
    temporal: {administrativeStart, administrativeEnd, firstMeaningfulChange: firstChange,
      majorChange: text(temporal.majorChange), stabilization: text(temporal.stabilization), activityStartOffsetDays: offset,
      activityMagnitude: number(temporal.activityMagnitude), activityDurationDays: number(temporal.activityDurationDays),
      changeDuringExecution: number(temporal.changeDuringExecution), preStartChange: number(temporal.preStartChange), changePoints},
    satelliteFrames, geometry: row.geometry_geojson,
    location: {source: row.source_provider, method: "curated_primary_geometry", confidence: row.location_confidence ?? "LOW",
      originalText: `${row.administrative_area ?? "Punjab, India"}${row.locality ? ` · ${row.locality}` : ""}`, reviewStatus: "published"},
    overlapEvidence: overlaps.filter((item) => item.relatedProjectId),
  };
}
