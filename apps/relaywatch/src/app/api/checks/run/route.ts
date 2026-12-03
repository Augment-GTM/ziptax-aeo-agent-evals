import { timingSafeEqual } from "node:crypto";
import { NextResponse, type NextRequest } from "next/server";
import { runDueChecks } from "@/lib/checks/runner";

function authorized(request: NextRequest): boolean {
  const secret = process.env.CRON_SECRET;
  if (!secret) return false;
  const header = request.headers.get("authorization") ?? "";
  const expected = Buffer.from(`Bearer ${secret}`);
  const actual = Buffer.from(header);
  return expected.length === actual.length && timingSafeEqual(expected, actual);
}

/**
 * Runs all due checks. Called by the scheduler every 30 seconds in production:
 *   curl -X POST -H "Authorization: Bearer $CRON_SECRET" https://app.relaywatch.io/api/checks/run
 */
export async function POST(request: NextRequest) {
  if (!authorized(request)) {
    return NextResponse.json({ error: "Unauthorized", code: "unauthorized" }, { status: 401 });
  }
  const { checked, failed } = await runDueChecks();
  return NextResponse.json({ checked, failed });
}
