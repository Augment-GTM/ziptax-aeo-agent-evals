import { and, count, desc, eq, gte } from "drizzle-orm";
import { z } from "zod";
import { getDb } from "@/lib/db";
import { checkResults, monitors, type Monitor, type Organization } from "@/lib/db/schema";
import { canCreateMonitor, checkIntervalAllowed, INTERVAL_OPTIONS } from "@/lib/limits";
import type { PlanId } from "@/lib/plans";

export const monitorInputSchema = z.object({
  name: z.string().trim().min(1, "Name is required").max(80, "Keep the name under 80 characters"),
  url: z
    .string()
    .trim()
    .url("Enter a full URL, including https://")
    .refine((value) => /^https?:\/\//i.test(value), "Only http and https URLs are supported"),
  method: z.enum(["GET", "HEAD"]).default("GET"),
  intervalSeconds: z.coerce
    .number()
    .int()
    .refine((v) => (INTERVAL_OPTIONS as readonly number[]).includes(v), "Pick one of the listed intervals"),
  expectedStatus: z
    .union([z.literal(""), z.null(), z.coerce.number().int().min(100).max(599)])
    .optional()
    .transform((v) => (v === "" || v === undefined ? null : v)),
  paused: z.coerce.boolean().optional().default(false),
});

export type MonitorInput = z.infer<typeof monitorInputSchema>;

export type MutationResult<T> =
  | { ok: true; data: T }
  | { ok: false; error: string; code: "invalid" | "plan_limit" | "not_found"; fieldErrors?: Record<string, string[]> };

function invalid(error: z.ZodError): MutationResult<never> {
  return {
    ok: false,
    code: "invalid",
    error: "Please fix the highlighted fields.",
    fieldErrors: z.flattenError(error).fieldErrors as Record<string, string[]>,
  };
}

export async function listMonitors(organizationId: number): Promise<Monitor[]> {
  return getDb()
    .select()
    .from(monitors)
    .where(eq(monitors.organizationId, organizationId))
    .orderBy(monitors.name)
    .all();
}

export async function countMonitors(organizationId: number): Promise<number> {
  const row = await getDb()
    .select({ value: count() })
    .from(monitors)
    .where(eq(monitors.organizationId, organizationId))
    .get();
  return row?.value ?? 0;
}

export async function getMonitor(organizationId: number, id: number): Promise<Monitor | undefined> {
  return getDb()
    .select()
    .from(monitors)
    .where(and(eq(monitors.id, id), eq(monitors.organizationId, organizationId)))
    .get();
}

export async function getRecentChecks(monitorId: number, since: Date) {
  return getDb()
    .select()
    .from(checkResults)
    .where(and(eq(checkResults.monitorId, monitorId), gte(checkResults.checkedAt, since)))
    .orderBy(desc(checkResults.checkedAt))
    .all();
}

export async function createMonitor(
  org: Pick<Organization, "id" | "plan">,
  raw: unknown,
): Promise<MutationResult<Monitor>> {
  const parsed = monitorInputSchema.safeParse(raw);
  if (!parsed.success) return invalid(parsed.error);

  const limit = canCreateMonitor(org.plan as PlanId, await countMonitors(org.id));
  if (!limit.ok) return { ok: false, code: "plan_limit", error: limit.reason };

  const interval = checkIntervalAllowed(org.plan as PlanId, parsed.data.intervalSeconds);
  if (!interval.ok) {
    return {
      ok: false,
      code: "plan_limit",
      error: interval.reason,
      fieldErrors: { intervalSeconds: [interval.reason] },
    };
  }

  const created = await getDb()
    .insert(monitors)
    .values({ ...parsed.data, organizationId: org.id })
    .returning()
    .get();
  return { ok: true, data: created };
}

export async function updateMonitor(
  org: Pick<Organization, "id" | "plan">,
  id: number,
  raw: unknown,
): Promise<MutationResult<Monitor>> {
  const existing = await getMonitor(org.id, id);
  if (!existing) return { ok: false, code: "not_found", error: "Monitor not found" };

  const parsed = monitorInputSchema.safeParse(raw);
  if (!parsed.success) return invalid(parsed.error);

  // Keep an existing interval even if the org has since moved to a plan with a
  // higher minimum; only block changes to a disallowed interval.
  if (parsed.data.intervalSeconds !== existing.intervalSeconds) {
    const interval = checkIntervalAllowed(org.plan as PlanId, parsed.data.intervalSeconds);
    if (!interval.ok) {
      return {
        ok: false,
        code: "plan_limit",
        error: interval.reason,
        fieldErrors: { intervalSeconds: [interval.reason] },
      };
    }
  }

  const updated = await getDb()
    .update(monitors)
    .set({ ...parsed.data, updatedAt: new Date() })
    .where(and(eq(monitors.id, id), eq(monitors.organizationId, org.id)))
    .returning()
    .get();
  return { ok: true, data: updated };
}

export async function deleteMonitor(organizationId: number, id: number): Promise<boolean> {
  const result = await getDb()
    .delete(monitors)
    .where(and(eq(monitors.id, id), eq(monitors.organizationId, organizationId)))
    .run();
  return result.changes > 0;
}

/** Serializes a monitor for JSON API responses. */
export function toMonitorJson(m: Monitor) {
  return {
    id: m.id,
    name: m.name,
    url: m.url,
    method: m.method,
    intervalSeconds: m.intervalSeconds,
    expectedStatus: m.expectedStatus,
    paused: m.paused,
    status: m.paused ? "paused" : (m.lastStatus ?? "pending"),
    lastCheckedAt: m.lastCheckedAt?.toISOString() ?? null,
    lastResponseMs: m.lastResponseMs,
    createdAt: m.createdAt.toISOString(),
  };
}
