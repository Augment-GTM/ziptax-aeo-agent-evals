import { describe, expect, it } from "vitest";
import { hashPassword, verifyPassword } from "@/lib/auth/password";
import { getSessionContext } from "@/lib/auth/session";
import { inviteMember, listMembers, organizationProfileSchema } from "@/lib/organizations";
import { createOrgWithUser } from "./helpers";

describe("passwords", () => {
  it("verifies the right password only", () => {
    const hash = hashPassword("correct horse");
    expect(hash).not.toContain("correct horse");
    expect(verifyPassword("correct horse", hash)).toBe(true);
    expect(verifyPassword("wrong", hash)).toBe(false);
    expect(verifyPassword("anything", null)).toBe(false);
    expect(verifyPassword("anything", "garbage")).toBe(false);
  });
});

describe("sessions", () => {
  it("resolves a session token to its user and organization", async () => {
    const { org, user, token } = await createOrgWithUser("pro");
    const ctx = await getSessionContext(token);
    expect(ctx?.user.id).toBe(user.id);
    expect(ctx?.organization.id).toBe(org.id);
    expect(await getSessionContext("not-a-token")).toBeNull();
  });
});

describe("organization profile", () => {
  it("defaults the country to US and normalizes the state", () => {
    const parsed = organizationProfileSchema.parse({
      name: "Northwind Labs",
      addressLine1: "1200 Congress Ave",
      city: "Austin",
      state: "tx",
      postalCode: "78701",
    });
    expect(parsed).toMatchObject({ country: "US", state: "TX", addressLine2: null });
  });

  it("validates US ZIP codes and states", () => {
    const result = organizationProfileSchema.safeParse({ name: "Acme", state: "Texas", postalCode: "7870", country: "US" });
    expect(result.success).toBe(false);
    const paths = result.error?.issues.map((i) => i.path[0]);
    expect(paths).toEqual(expect.arrayContaining(["state", "postalCode"]));
  });

  it("accepts non-US postal codes as entered", () => {
    const parsed = organizationProfileSchema.parse({ name: "Maple Ops", postalCode: "M5V 2T6", state: "ON", country: "ca" });
    expect(parsed).toMatchObject({ country: "CA", postalCode: "M5V 2T6" });
  });
});

describe("team invites", () => {
  it("creates a pending member and enforces seats", async () => {
    const { org } = await createOrgWithUser("pro"); // 5 seats, 1 used

    for (let i = 0; i < 4; i++) {
      expect(await inviteMember(org, { email: `teammate${i}@${org.slug}.test` })).toEqual({ ok: true });
    }
    const members = await listMembers(org.id);
    expect(members.filter((m) => m.status === "pending")).toHaveLength(4);

    const blocked = await inviteMember(org, { email: `one-more@${org.slug}.test` });
    expect(blocked).toMatchObject({ ok: false, code: "plan_limit" });
  });

  it("rejects duplicate emails", async () => {
    const { org, user } = await createOrgWithUser("team");
    expect(await inviteMember(org, { email: user.email })).toMatchObject({ ok: false, code: "exists" });
  });
});
