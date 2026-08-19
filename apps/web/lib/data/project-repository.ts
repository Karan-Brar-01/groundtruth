import type {ProjectDetailRow, ProjectSummary} from "./types";

export type ProjectQuery = {
  search?: string;
  risk?: "high" | "moderate" | "low";
  evidence?: "procurement" | "network" | "temporal" | "physical" | "spatial";
  page: number;
  pageSize: number;
};

export type ProjectPage = {
  items: readonly ProjectSummary[];
  total: number;
  page: number;
  pageSize: number;
};

export type MapBounds = {west: number; south: number; east: number; north: number};
export type MapProject = Pick<ProjectSummary, "id" | "externalSourceId" | "name" | "rgs" | "coordinates">;

export interface ProjectRepository {
  listRankedProjects(): Promise<readonly ProjectSummary[]>;
  listProjectPage(query: ProjectQuery): Promise<ProjectPage>;
  listMapProjects(bounds: MapBounds, limit: number): Promise<readonly MapProject[]>;
  getProjectDetail(id: string): Promise<ProjectDetailRow | null>;
}
