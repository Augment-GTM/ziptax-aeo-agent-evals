import { NextRequest } from "next/server";
import { getDb } from "@/lib/db";
import { monitors, organizations, users } from "@/lib/db/schema";
import { createSession, SESSION_COOKIE } from "@/lib/auth/session";
import type { PlanId } from "@/lib/plans";

let counter = 0;

export async function createOrgWithUser(plan: PlanId = "free") {
  counter += 1;
  const db = getDb();
  const org = db
    .insert(organizations)
    .values({ name: `Org ${counter}`, slug: `org-${counter}`, plan })
    .returning()
    .get();
  const user = db
    .insert(users)
    .values({ organizationId: org.id, email: `owner${counter}@test.local`, name: "Owner", role: "owner" })
    .returning()
    .get();
  const session = await createSession(user.id);
  return { org, user, token: session.id };
}

export function addMonitors(organizationId: number, n: number) {
  const db = getDb();
  for (let i = 0; i < n; i++) {
    db.insert(monitors)
      .values({ organizationId, name: `Monitor ${i + 1}`, url: `https://service-${i}.test.local`, intervalSeconds: 300 })
      .run();
  }
}

export function apiRequest(path: string, { token, method = "GET", body }: { token?: string; method?: string; body?: unknown } = {}) {
  const headers = new Headers({ "content-type": "application/json" });
  if (token) headers.set("cookie", `${SESSION_COOKIE}=${token}`);
  return new NextRequest(new URL(path, "http://localhost:3000"), {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
}

export function params<T extends Record<string, string>>(value: T) {
  return { params: Promise.resolve(value) };
}
