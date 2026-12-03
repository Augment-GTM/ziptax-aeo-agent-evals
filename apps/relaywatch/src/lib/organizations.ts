import { asc, count, eq } from "drizzle-orm";
import { z } from "zod";
import { getDb } from "@/lib/db";
import { organizations, users } from "@/lib/db/schema";
import { canAddSeat } from "@/lib/limits";
import type { PlanId } from "@/lib/plans";

export const US_STATES = [
  "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL", "GA", "HI", "ID", "IL", "IN", "IA",
  "KS", "KY", "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM",
  "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA",
  "WV", "WI", "WY",
] as const;

const optionalText = (max: number) =>
  z
    .string()
    .trim()
    .max(max)
    .optional()
    .transform((v) => (v ? v : null));

export const organizationProfileSchema = z
  .object({
    name: z.string().trim().min(2, "Organization name is required").max(100),
    addressLine1: optionalText(120),
    addressLine2: optionalText(120),
    city: optionalText(80),
    state: optionalText(80),
    postalCode: optionalText(20),
    country: z
      .string()
      .trim()
      .length(2, "Use a two-letter country code")
      .transform((v) => v.toUpperCase())
      .default("US"),
  })
  .superRefine((data, ctx) => {
    if (data.country !== "US") return;
    if (data.state && !(US_STATES as readonly string[]).includes(data.state.toUpperCase())) {
      ctx.addIssue({ code: "custom", path: ["state"], message: "Use a two-letter state code" });
    }
    if (data.postalCode && !/^\d{5}(-\d{4})?$/.test(data.postalCode)) {
      ctx.addIssue({ code: "custom", path: ["postalCode"], message: "Enter a 5-digit ZIP code" });
    }
  })
  .transform((data) =>
    data.country === "US" && data.state ? { ...data, state: data.state.toUpperCase() } : data,
  );

export async function updateOrganizationProfile(organizationId: number, raw: unknown) {
  const parsed = organizationProfileSchema.safeParse(raw);
  if (!parsed.success) {
    return {
      ok: false as const,
      fieldErrors: z.flattenError(parsed.error).fieldErrors as Record<string, string[]>,
    };
  }
  await getDb().update(organizations).set(parsed.data).where(eq(organizations.id, organizationId)).run();
  return { ok: true as const };
}

export async function listMembers(organizationId: number) {
  return getDb()
    .select({
      id: users.id,
      name: users.name,
      email: users.email,
      role: users.role,
      status: users.status,
      invitedAt: users.invitedAt,
      createdAt: users.createdAt,
    })
    .from(users)
    .where(eq(users.organizationId, organizationId))
    .orderBy(asc(users.status), asc(users.createdAt))
    .all();
}

export async function countSeats(organizationId: number): Promise<number> {
  const row = await getDb()
    .select({ value: count() })
    .from(users)
    .where(eq(users.organizationId, organizationId))
    .get();
  return row?.value ?? 0;
}

export const inviteSchema = z.object({
  email: z.string().trim().toLowerCase().email("Enter a valid email address"),
  role: z.enum(["admin", "member"]).default("member"),
});

export type InviteResult =
  | { ok: true }
  | { ok: false; error: string; code: "invalid" | "plan_limit" | "exists" };

/** Creates a pending member. Invite emails are sent separately by the team for now. */
export async function inviteMember(
  org: { id: number; plan: PlanId },
  raw: unknown,
): Promise<InviteResult> {
  const parsed = inviteSchema.safeParse(raw);
  if (!parsed.success) {
    return { ok: false, code: "invalid", error: parsed.error.issues[0]?.message ?? "Invalid invite" };
  }

  const seat = canAddSeat(org.plan, await countSeats(org.id));
  if (!seat.ok) return { ok: false, code: "plan_limit", error: seat.reason };

  const db = getDb();
  const existing = await db.select({ id: users.id }).from(users).where(eq(users.email, parsed.data.email)).get();
  if (existing) return { ok: false, code: "exists", error: "That email already belongs to a Relaywatch user." };

  await db
    .insert(users)
    .values({
      organizationId: org.id,
      email: parsed.data.email,
      role: parsed.data.role,
      status: "pending",
      invitedAt: new Date(),
    })
    .run();
  return { ok: true };
}
