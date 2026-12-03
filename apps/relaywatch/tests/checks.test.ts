import { eq } from "drizzle-orm";
import { describe, expect, it } from "vitest";
import { POST as runChecksRoute } from "@/app/api/checks/run/route";
import { isDue, isExpectedStatus, performCheck, runDueChecks } from "@/lib/checks/runner";
import { getDb } from "@/lib/db";
import { checkResults, monitors } from "@/lib/db/schema";
import { addMonitors, apiRequest, createOrgWithUser } from "./helpers";

const target = { url: "https://api.service.test/health", method: "GET" as const, expectedStatus: null };

describe("performCheck", () => {
  it("treats 2xx and 3xx as up unless a status is expected", () => {
    expect(isExpectedStatus(200, null)).toBe(true);
    expect(isExpectedStatus(301, null)).toBe(true);
    expect(isExpectedStatus(500, null)).toBe(false);
    expect(isExpectedStatus(200, 204)).toBe(false);
    expect(isExpectedStatus(204, 204)).toBe(true);
  });

  it("records the status code of a live request", async () => {
    const fetchImpl = (async () => new Response("down", { status: 503 })) as unknown as typeof fetch;
    const outcome = await performCheck(target, { mode: "live", fetchImpl });
    expect(outcome).toMatchObject({ ok: false, statusCode: 503, error: "Unexpected status 503" });
  });

  it("reports timeouts", async () => {
    const fetchImpl = ((_url: string, init?: RequestInit) =>
      new Promise((_resolve, reject) => {
        init?.signal?.addEventListener("abort", () => reject(init.signal!.reason));
      })) as unknown as typeof fetch;
    const outcome = await performCheck(target, { mode: "live", fetchImpl, timeoutMs: 20 });
    expect(outcome).toMatchObject({ ok: false, statusCode: null, error: "Timed out after 20ms" });
  });
});

describe("runDueChecks", () => {
  it("only checks monitors whose interval has elapsed", async () => {
    const { org } = await createOrgWithUser("pro");
    addMonitors(org.id, 3);
    const db = getDb();
    const rows = db.select().from(monitors).where(eq(monitors.organizationId, org.id)).all();
    const now = new Date();

    db.update(monitors).set({ lastCheckedAt: new Date(now.getTime() - 60_000) }).where(eq(monitors.id, rows[0].id)).run();
    db.update(monitors).set({ paused: true }).where(eq(monitors.id, rows[1].id)).run();

    const result = await runDueChecks({ now, organizationId: org.id }, { mode: "simulated", random: () => 0.5 });
    expect(result.checked).toBe(1);
    expect(result.results[0].monitorId).toBe(rows[2].id);

    const recorded = db.select().from(checkResults).where(eq(checkResults.monitorId, rows[2].id)).all();
    expect(recorded).toHaveLength(1);
    const updated = db.select().from(monitors).where(eq(monitors.id, rows[2].id)).get();
    expect(updated?.lastStatus).toBe("up");
  });

  it("isDue respects pause and interval", () => {
    const now = new Date("2026-03-01T00:10:00Z");
    expect(isDue({ paused: false, lastCheckedAt: null, intervalSeconds: 300 }, now)).toBe(true);
    expect(isDue({ paused: true, lastCheckedAt: null, intervalSeconds: 300 }, now)).toBe(false);
    expect(isDue({ paused: false, lastCheckedAt: new Date("2026-03-01T00:06:00Z"), intervalSeconds: 300 }, now)).toBe(false);
    expect(isDue({ paused: false, lastCheckedAt: new Date("2026-03-01T00:05:00Z"), intervalSeconds: 300 }, now)).toBe(true);
  });
});

describe("POST /api/checks/run", () => {
  it("rejects requests without the scheduler secret", async () => {
    process.env.CRON_SECRET = "s3cret";
    const res = await runChecksRoute(apiRequest("/api/checks/run", { method: "POST" }));
    expect(res.status).toBe(401);
  });
});
