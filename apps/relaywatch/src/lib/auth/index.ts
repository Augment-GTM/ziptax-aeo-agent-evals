import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { getSessionContext, SESSION_COOKIE, type SessionContext } from "./session";

/** Session for the current request in server components and server actions. */
export async function getCurrentSession(): Promise<SessionContext | null> {
  const store = await cookies();
  return getSessionContext(store.get(SESSION_COOKIE)?.value);
}

export async function requireSession(): Promise<SessionContext> {
  const session = await getCurrentSession();
  if (!session) redirect("/login");
  return session;
}

export function canManageOrganization(session: SessionContext): boolean {
  return session.user.role === "owner" || session.user.role === "admin";
}
