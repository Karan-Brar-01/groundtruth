import "server-only";

import {cache} from "react";

import {createProjectRepository, isDemoMode} from "./data/repository";
import type {MapBounds, ProjectQuery} from "./data/project-repository";
import {investigationProjects} from "./investigation-data";
import {mapProjectDetailRow} from "./data/project-detail-mapper";
import {summaryToPortfolioProject, toPortfolioProject, type PortfolioProject} from "./portfolio-project";

export const MAX_PROJECT_PAGE_SIZE = 50;
export const MAX_MAP_ROWS = 1000;

export async function listPortfolioProjects(query: ProjectQuery): Promise<{items: PortfolioProject[]; total: number; page: number; pageSize: number}> {
  const safeQuery = {
    ...query,
    page: Math.max(1, Math.floor(query.page)),
    pageSize: Math.min(MAX_PROJECT_PAGE_SIZE, Math.max(1, Math.floor(query.pageSize))),
    search: query.search?.slice(0, 120),
  };
  if (isDemoMode()) {
    const search = safeQuery.search?.trim().toLocaleLowerCase();
    const filtered = investigationProjects.filter((project) => (!search || [project.name, project.contractor, project.department, project.id]
      .some((value) => value.toLocaleLowerCase().includes(search)))
      && (!safeQuery.risk || project.status === safeQuery.risk)
      && (!safeQuery.evidence || project.primaryEvidence === safeQuery.evidence));
    const start = (safeQuery.page - 1) * safeQuery.pageSize;
    return {items: filtered.slice(start, start + safeQuery.pageSize).map(toPortfolioProject), total: filtered.length, page: safeQuery.page, pageSize: safeQuery.pageSize};
  }
  const repository = await createProjectRepository();
  const result = await repository.listProjectPage(safeQuery);
  return {...result, items: result.items.map(summaryToPortfolioProject).filter((item): item is PortfolioProject => item !== null)};
}

export async function listPortfolioMapProjects(bounds: MapBounds, limit: number) {
  if (isDemoMode()) {
    return investigationProjects.filter((project) => project.coordinates[0] >= bounds.west
      && project.coordinates[0] <= bounds.east && project.coordinates[1] >= bounds.south
      && project.coordinates[1] <= bounds.north).slice(0, Math.min(MAX_MAP_ROWS, limit)).map((project) => ({
        id: project.id, externalSourceId: project.analysisId, name: project.name, rgs: project.rgs, coordinates: project.coordinates,
      }));
  }
  const repository = await createProjectRepository();
  return repository.listMapProjects(bounds, Math.min(MAX_MAP_ROWS, Math.max(1, Math.floor(limit))));
}

export const getPortfolioProject = cache(async (id: string) => {
  if (isDemoMode()) return investigationProjects.find((project) => project.id === id) ?? null;
  const repository = await createProjectRepository();
  const row = await repository.getProjectDetail(id);
  return row ? mapProjectDetailRow(row) : null;
});
