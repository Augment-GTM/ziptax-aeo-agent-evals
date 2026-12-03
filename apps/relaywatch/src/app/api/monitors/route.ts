import { NextResponse, type NextRequest } from "next/server";
import { getRequestSession } from "@/lib/auth/request";
import { createMonitor, listMonitors, toMonitorJson } from "@/lib/monitors";
import { errorResponse, unauthorized } from "@/lib/api";

export async function GET(request: NextRequest) {
  const session = await getRequestSession(request);
  if (!session) return unauthorized();

  const rows = await listMonitors(session.organization.id);
  return NextResponse.json({ monitors: rows.map(toMonitorJson) });
}

export async function POST(request: NextRequest) {
  const session = await getRequestSession(request);
  if (!session) return unauthorized();

  const body = await request.json().catch(() => null);
  if (!body || typeof body !== "object") {
    return NextResponse.json({ error: "Expected a JSON body", code: "invalid" }, { status: 400 });
  }

  const result = await createMonitor(session.organization, body);
  if (!result.ok) return errorResponse(result);
  return NextResponse.json({ monitor: toMonitorJson(result.data) }, { status: 201 });
}
