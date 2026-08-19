import {NextRequest, NextResponse} from "next/server";

import {listPortfolioMapProjects} from "@/lib/portfolio-service";

function finite(value: string | null, fallback: number): number {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : fallback;
}

export async function GET(request: NextRequest) {
  const params = request.nextUrl.searchParams;
  try {
    const items = await listPortfolioMapProjects({
      west: finite(params.get("west"), -63), south: finite(params.get("south"), -28),
      east: finite(params.get("east"), -54), north: finite(params.get("north"), -19),
    }, finite(params.get("limit"), 500));
    return NextResponse.json({items}, {headers: {"Cache-Control": "public, s-maxage=300, stale-while-revalidate=900"}});
  } catch (error) {
    return NextResponse.json({error: error instanceof Error ? error.message : "Unable to load map layer"}, {status: 503, headers: {"Cache-Control": "no-store"}});
  }
}
