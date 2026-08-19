import {NextResponse} from "next/server";

import {buildHealthStatus} from "@/lib/health";

export const dynamic = "force-dynamic";

export function GET() {
  return NextResponse.json(buildHealthStatus(), {
    headers: {"Cache-Control": "no-store"},
  });
}

