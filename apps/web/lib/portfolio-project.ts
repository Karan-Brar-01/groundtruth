import type {ProjectSummary} from "./data/types";
import {evidenceKeys, type EvidenceKey, type InvestigationProject} from "./investigation-data";

export type PortfolioProject = Pick<InvestigationProject,
  "id" | "analysisId" | "name" | "department" | "contractor" |
  "coordinates" | "rgs" | "status" | "components" | "primaryEvidence" | "reason"
> & {contractValueUsd: number | null; location: {confidence: "HIGH" | "MEDIUM" | "LOW"}; geometry?: unknown};

export function toPortfolioProject(project: InvestigationProject): PortfolioProject {
  return {
    id: project.id,
    analysisId: project.analysisId,
    name: project.name,
    department: project.department,
    contractor: project.contractor,
    contractValueUsd: project.contractValueUsd,
    coordinates: project.coordinates,
    rgs: project.rgs,
    status: project.status,
    components: project.components,
    primaryEvidence: project.primaryEvidence,
    reason: project.reason,
    location: {confidence: project.location.confidence},
    geometry: project.geometry,
  };
}

export function summaryToPortfolioProject(project: ProjectSummary): PortfolioProject | null {
  if (!project.coordinates) return null;
  const components = Object.fromEntries(evidenceKeys.map((key) => [key, Math.round(project.components[key] ?? 0)])) as Record<EvidenceKey, number>;
  const primaryEvidence = evidenceKeys.reduce((highest, key) => components[key] > components[highest] ? key : highest);
  return {
    id: project.id,
    analysisId: project.externalSourceId,
    name: project.name,
    department: project.department,
    contractor: project.contractor,
    contractValueUsd: project.contractValueUsd,
    coordinates: project.coordinates,
    rgs: Math.round(project.rgs),
    status: project.rgs >= 70 ? "high" : project.rgs >= 45 ? "moderate" : "low",
    components,
    primaryEvidence,
    reason: project.reason,
    location: {confidence: "MEDIUM"},
  };
}
