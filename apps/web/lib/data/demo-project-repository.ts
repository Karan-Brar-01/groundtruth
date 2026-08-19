import {rankedProjects} from "../demo-data";
import type {MapBounds, MapProject, ProjectPage, ProjectQuery, ProjectRepository} from "./project-repository";
import type {ProjectDetailRow, ProjectSummary} from "./types";

export class DemoProjectRepository implements ProjectRepository {
  async listRankedProjects(): Promise<readonly ProjectSummary[]> {
    return rankedProjects;
  }

  async listProjectPage(query: ProjectQuery): Promise<ProjectPage> {
    const search = query.search?.trim().toLocaleLowerCase();
    const items = rankedProjects.filter((project) => {
      const band = project.rgs >= 70 ? "high" : project.rgs >= 45 ? "moderate" : "low";
      const evidenceMatches = !query.evidence || project.pattern.includes(query.evidence);
      return (!search || [project.name, project.contractor, project.department, project.externalSourceId]
        .some((value) => value.toLocaleLowerCase().includes(search)))
        && (!query.risk || band === query.risk)
        && evidenceMatches;
    });
    const start = (query.page - 1) * query.pageSize;
    return {items: items.slice(start, start + query.pageSize), total: items.length, page: query.page, pageSize: query.pageSize};
  }

  async listMapProjects(bounds: MapBounds, limit: number): Promise<readonly MapProject[]> {
    return rankedProjects.filter((project) => project.coordinates && project.coordinates[0] >= bounds.west
      && project.coordinates[0] <= bounds.east && project.coordinates[1] >= bounds.south
      && project.coordinates[1] <= bounds.north).slice(0, limit);
  }

  async getProjectDetail(id: string): Promise<ProjectDetailRow | null> {
    void id;
    return null;
  }
}
