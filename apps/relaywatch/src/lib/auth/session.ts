import { randomBytes } from "node:crypto";
import { and, eq, gt } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { organizations, sessions, users, type Organization, type User } from "@/lib/db/schema";

export const SESSION_COOKIE = "rw_session";
export const SESSION_TTL_MS = 30 * 24 * 60 * 60 * 1000;

export interface SessionContext {
  sessionId: string;
  user: User;
  organization: Organization;
}

export async function createSession(userId: number): Promise<{ id: string; expiresAt: Date }> {
  const id = randomBytes(32).toString("hex");
  const expiresAt = new Date(Date.now() + SESSION_TTL_MS);
  await getDb().insert(sessions).values({ id, userId, expiresAt });
  return { id, expiresAt };
}

export async function deleteSession(id: string): Promise<void> {
  await getDb().delete(sessions).where(eq(sessions.id, id));
}

export async function getSessionContext(
  token: string | undefined | null,
): Promise<SessionContext | null> {
  if (!token) return null;
  const row = await getDb()
    .select({ session: sessions, user: users, organization: organizations })
    .from(sessions)
    .innerJoin(users, eq(users.id, sessions.userId))
    .innerJoin(organizations, eq(organizations.id, users.organizationId))
    .where(
      and(eq(sessions.id, token), gt(sessions.expiresAt, new Date()), eq(users.status, "active")),
    )
    .get();
  if (!row) return null;
  return { sessionId: row.session.id, user: row.user, organization: row.organization };
}

export function sessionCookieOptions(expiresAt: Date) {
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    secure: process.env.NODE_ENV === "production",
    path: "/",
    expires: expiresAt,
  };
}
