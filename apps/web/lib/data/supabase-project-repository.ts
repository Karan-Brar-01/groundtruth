import {createClient, type SupabaseClient} from "@supabase/supabase-js";

import type {MapBounds, MapProject, ProjectPage, ProjectQuery, ProjectRepository} from "./project-repository";
import {mapProjectRankingRow} from "./project-ranking-mapper";
import type {Database, ProjectDetailRow, ProjectSummary} from "./types";

export class SupabaseProjectRepository implements ProjectRepository {
  private readonly client: SupabaseClient<Database>;

  constructor(url: string, publishableKey: string) {
    this.client = createClient<Database>(url, publishableKey, {
      auth: {
        autoRefreshToken: false,
        detectSessionInUrl: false,
        persistSession: false,
      },
    });
  }

  async listRankedProjects(): Promise<readonly ProjectSummary[]> {
    const {data, error} = await this.client
      .from("project_rankings")
      .select("*")
      .order("reality_gap_score", {ascending: false});

    if (error) {
      throw new Error(`Unable to load curated project rankings: ${error.message}`);
    }

    return (data ?? []).map(mapProjectRankingRow);
  }

  async listProjectPage(query: ProjectQuery): Promise<ProjectPage> {
    const start = (query.page - 1) * query.pageSize;
    let request = this.client.from("project_rankings").select("*", {count: "exact"});
    const search = query.search?.replace(/[%,()]/g, " ").trim();
    if (search) {
      request = request.or(`name.ilike.%${search}%,contractor_name.ilike.%${search}%,administrative_area.ilike.%${search}%`);
    }
    if (query.risk === "high") request = request.gte("reality_gap_score", 70);
    if (query.risk === "moderate") request = request.gte("reality_gap_score", 45).lt("reality_gap_score", 70);
    if (query.risk === "low") request = request.lt("reality_gap_score", 45);
    if (query.evidence) request = request.ilike("primary_pattern", `${query.evidence.toUpperCase()}%`);
    const {data, error, count} = await request.order("reality_gap_score", {ascending: false}).range(start, start + query.pageSize - 1);
    if (error) throw new Error(`Unable to load curated project page: ${error.message}`);
    return {items: (data ?? []).map(mapProjectRankingRow), total: count ?? 0, page: query.page, pageSize: query.pageSize};
  }

  async listMapProjects(bounds: MapBounds, limit: number): Promise<readonly MapProject[]> {
    const {data, error} = await this.client.rpc("project_map_points", {
      minimum_longitude: bounds.west,
      minimum_latitude: bounds.south,
      maximum_longitude: bounds.east,
      maximum_latitude: bounds.north,
      maximum_rows: Math.min(Math.max(limit, 1), 1000),
    });
    if (error) throw new Error(`Unable to load bounded map projects: ${error.message}`);
    return (data ?? []).map((row) => ({
      id: row.project_id,
      externalSourceId: row.external_source_id,
      name: row.name,
      rgs: row.reality_gap_score,
      coordinates: [row.longitude, row.latitude],
    }));
  }

  async getProjectDetail(id: string): Promise<ProjectDetailRow | null> {
    const {data, error} = await this.client.from("project_details").select("*").eq("project_id", id).maybeSingle();
    if (error) throw new Error(`Unable to load curated project detail: ${error.message}`);
    return data;
  }
}
