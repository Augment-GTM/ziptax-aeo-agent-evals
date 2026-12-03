import { and, eq, isNull, lte, or, sql } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { checkResults, monitors, type Monitor } from "@/lib/db/schema";
import { checkConfig } from "@/lib/config";

export interface CheckOutcome {
  ok: boolean;
  statusCode: number | null;
  responseTimeMs: number | null;
  error: string | null;
}

export interface CheckOptions {
  mode?: "live" | "simulated";
  timeoutMs?: number;
  fetchImpl?: typeof fetch;
  random?: () => number;
}

type CheckTarget = Pick<Monitor, "url" | "method" | "expectedStatus">;

export function isExpectedStatus(statusCode: number, expected: number | null): boolean {
  if (expected !== null) return statusCode === expected;
  return statusCode >= 200 && statusCode < 400;
}

export async function performCheck(target: CheckTarget, options: CheckOptions = {}): Promise<CheckOutcome> {
  const mode = options.mode ?? checkConfig.mode;
  if (mode === "simulated") return simulateCheck(target, options.random ?? Math.random);

  const fetchImpl = options.fetchImpl ?? fetch;
  const timeoutMs = options.timeoutMs ?? checkConfig.timeoutMs;
  const started = performance.now();
  try {
    const res = await fetchImpl(target.url, {
      method: target.method,
      redirect: "follow",
      cache: "no-store",
      headers: { "user-agent": "Relaywatch/1.0 (+https://relaywatch.io)" },
      signal: AbortSignal.timeout(timeoutMs),
    });
    const responseTimeMs = Math.round(performance.now() - started);
    const ok = isExpectedStatus(res.status, target.expectedStatus);
    return {
      ok,
      statusCode: res.status,
      responseTimeMs,
      error: ok ? null : `Unexpected status ${res.status}`,
    };
  } catch (err) {
    const timedOut = err instanceof Error && (err.name === "TimeoutError" || err.name === "AbortError");
    return {
      ok: false,
      statusCode: null,
      responseTimeMs: timedOut ? timeoutMs : null,
      error: timedOut ? `Timed out after ${timeoutMs}ms` : errorMessage(err),
    };
  }
}

function errorMessage(err: unknown): string {
  if (err instanceof Error) {
    const cause = (err as Error & { cause?: { code?: string } }).cause;
    return cause?.code ? `${err.message} (${cause.code})` : err.message;
  }
  return "Request failed";
}

function simulateCheck(target: CheckTarget, random: () => number): CheckOutcome {
  const roll = random();
  if (roll < 0.03) {
    return { ok: false, statusCode: 503, responseTimeMs: Math.round(200 + random() * 800), error: "Unexpected status 503" };
  }
  const statusCode = target.expectedStatus ?? 200;
  return { ok: true, statusCode, responseTimeMs: Math.round(60 + random() * 340), error: null };
}

export async function recordCheck(monitorId: number, outcome: CheckOutcome, checkedAt = new Date()) {
  const db = getDb();
  db.transaction((tx) => {
    tx.insert(checkResults).values({ monitorId, checkedAt, ...outcome }).run();
    tx.update(monitors)
      .set({
        lastStatus: outcome.ok ? "up" : "down",
        lastCheckedAt: checkedAt,
        lastResponseMs: outcome.responseTimeMs,
      })
      .where(eq(monitors.id, monitorId))
      .run();
  });
}

export async function runCheck(monitor: Monitor, options?: CheckOptions) {
  const outcome = await performCheck(monitor, options);
  await recordCheck(monitor.id, outcome);
  return outcome;
}

export function isDue(monitor: Pick<Monitor, "paused" | "lastCheckedAt" | "intervalSeconds">, now: Date) {
  if (monitor.paused) return false;
  if (!monitor.lastCheckedAt) return true;
  return now.getTime() - monitor.lastCheckedAt.getTime() >= monitor.intervalSeconds * 1000;
}

/** Runs every active monitor whose interval has elapsed. Optionally scoped to one organization. */
export async function runDueChecks(
  { now = new Date(), organizationId }: { now?: Date; organizationId?: number } = {},
  options?: CheckOptions,
) {
  const dueCondition = and(
    eq(monitors.paused, false),
    or(
      isNull(monitors.lastCheckedAt),
      lte(monitors.lastCheckedAt, sql`${now.getTime()} - ${monitors.intervalSeconds} * 1000`),
    ),
    organizationId ? eq(monitors.organizationId, organizationId) : undefined,
  );
  const due = await getDb().select().from(monitors).where(dueCondition).all();

  const results = await Promise.all(
    due.map(async (m) => ({ monitorId: m.id, ...(await runCheck(m, options)) })),
  );
  return { checked: results.length, failed: results.filter((r) => !r.ok).length, results };
}
