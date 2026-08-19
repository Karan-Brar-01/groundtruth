import {NextRequest, NextResponse} from "next/server";

import type {EvidenceKey} from "@/lib/investigation-data";
import {listPortfolioProjects} from "@/lib/portfolio-service";

const evidence = new Set<EvidenceKey>(["procurement", "network", "temporal", "physical", "spatial"]);
const risk = new Set(["high", "moderate", "low"] as const);

export async function GET(request: NextRequest) {
  const params = request.nextUrl.searchParams;
  const riskValue = params.get("risk");
  const evidenceValue = params.get("evidence");
  try {
    const result = await listPortfolioProjects({
      search: params.get("search") ?? undefined,
      risk: riskValue && risk.has(riskValue as "high") ? riskValue as "high" | "moderate" | "low" : undefined,
      evidence: evidenceValue && evidence.has(evidenceValue as EvidenceKey) ? evidenceValue as EvidenceKey : undefined,
      page: Number(params.get("page") ?? 1),
      pageSize: Number(params.get("pageSize") ?? 12),
    });
    return NextResponse.json(result, {headers: {"Cache-Control": "public, s-maxage=60, stale-while-revalidate=300"}});
  } catch (error) {
    return NextResponse.json({error: error instanceof Error ? error.message : "Unable to load projects"}, {status: 503, headers: {"Cache-Control": "no-store"}});
  }
}
