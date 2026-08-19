export type Json =
  | string
  | number
  | boolean
  | null
  | {[key: string]: Json | undefined}
  | Json[];

export type ReviewStatus =
  | "low-review-priority"
  | "review"
  | "high-priority-review";

export type EvidenceComponents = {
  procurement: number | null;
  network: number | null;
  temporal: number | null;
  physical: number | null;
  spatial: number | null;
};

export type ProjectSummary = {
  id: string;
  externalSourceId: string;
  name: string;
  department: string;
  contractor: string;
  contractValueUsd: number | null;
  rgs: number;
  status: ReviewStatus;
  pattern: string;
  coordinates: [number, number] | null;
  components: EvidenceComponents;
  reason: string;
  isSynthetic: boolean;
};

export type ProjectRankingRow = {
  project_id: string;
  external_source_id: string;
  name: string;
  description: string | null;
  country_code: string;
  administrative_area: string | null;
  locality: string | null;
  sector: string;
  project_status: string;
  is_synthetic: boolean;
  source_provider: string;
  contract_id: string | null;
  contract_value: number | null;
  currency: string | null;
  contractor_name: string | null;
  longitude: number | null;
  latitude: number | null;
  location_confidence: "HIGH" | "MEDIUM" | "LOW" | null;
  reality_gap_score: number;
  scoring_version: string;
  calculated_at: string;
  review_status: ReviewStatus;
  procurement_score: number | null;
  network_score: number | null;
  temporal_score: number | null;
  physical_score: number | null;
  spatial_score: number | null;
  primary_pattern: string | null;
  primary_reason: string | null;
};

export type ProjectDetailRow = ProjectRankingRow & {
  contracts: Json;
  explanations: Json;
  geometry_geojson: Json | null;
  temporal_evidence: Json | null;
  satellite_frames: Json;
  overlap_evidence: Json;
  relationship_evidence: Json | null;
};

export type Database = {
  public: {
    Tables: Record<never, never>;
    Views: {
      project_rankings: {
        Row: ProjectRankingRow;
        Relationships: [];
      };
      project_details: {
        Row: ProjectDetailRow;
        Relationships: [];
      };
    };
    Functions: {
      project_map_points: {
        Args: {
          minimum_longitude?: number;
          minimum_latitude?: number;
          maximum_longitude?: number;
          maximum_latitude?: number;
          maximum_rows?: number;
        };
        Returns: Array<{
          project_id: string;
          external_source_id: string;
          name: string;
          reality_gap_score: number;
          longitude: number;
          latitude: number;
        }>;
      };
    };
    Enums: Record<never, never>;
    CompositeTypes: Record<never, never>;
  };
};
