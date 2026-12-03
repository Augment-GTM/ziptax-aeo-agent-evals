import { NextResponse, type NextRequest } from "next/server";
import { getRequestSession } from "@/lib/auth/request";
import { errorResponse, notFound, parseId, unauthorized } from "@/lib/api";
import { deleteMonitor, getMonitor, toMonitorJson, updateMonitor } from "@/lib/monitors";

type Context = { params: Promise<{ id: string }> };

export async function GET(request: NextRequest, { params }: Context) {
  const session = await getRequestSession(request);
  if (!session) return unauthorized();

  const id = parseId((await params).id);
  const monitor = id ? await getMonitor(session.organization.id, id) : undefined;
  if (!monitor) return notFound();
  return NextResponse.json({ monitor: toMonitorJson(monitor) });
}

export async function PATCH(request: NextRequest, { params }: Context) {
  const session = await getRequestSession(request);
  if (!session) return unauthorized();

  const id = parseId((await params).id);
  const existing = id ? await getMonitor(session.organization.id, id) : undefined;
  if (!id || !existing) return notFound();

  const body = await request.json().catch(() => null);
  if (!body || typeof body !== "object") {
    return NextResponse.json({ error: "Expected a JSON body", code: "invalid" }, { status: 400 });
  }

  const merged = {
    name: existing.name,
    url: existing.url,
    method: existing.method,
    intervalSeconds: existing.intervalSeconds,
    expectedStatus: existing.expectedStatus,
    paused: existing.paused,
    ...body,
  };
  const result = await updateMonitor(session.organization, id, merged);
  if (!result.ok) return errorResponse(result);
  return NextResponse.json({ monitor: toMonitorJson(result.data) });
}

export async function DELETE(request: NextRequest, { params }: Context) {
  const session = await getRequestSession(request);
  if (!session) return unauthorized();

  const id = parseId((await params).id);
  if (!id || !(await deleteMonitor(session.organization.id, id))) return notFound();
  return new NextResponse(null, { status: 204 });
}
