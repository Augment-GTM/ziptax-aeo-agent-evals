"use server";

import { eq } from "drizzle-orm";
import { cookies } from "next/headers";
import { redirect } from "next/navigation";
import { getDb } from "@/lib/db";
import { users } from "@/lib/db/schema";
import { verifyPassword } from "@/lib/auth/password";
import { createSession, deleteSession, SESSION_COOKIE, sessionCookieOptions } from "@/lib/auth/session";

export interface LoginState {
  error?: string;
  email?: string;
}

export async function loginAction(_prev: LoginState, formData: FormData): Promise<LoginState> {
  const email = String(formData.get("email") ?? "").trim().toLowerCase();
  const password = String(formData.get("password") ?? "");
  if (!email || !password) return { error: "Enter your email and password.", email };

  const user = await getDb().select().from(users).where(eq(users.email, email)).get();
  if (!user || user.status !== "active" || !verifyPassword(password, user.passwordHash)) {
    return { error: "That email and password don't match.", email };
  }

  const session = await createSession(user.id);
  const store = await cookies();
  store.set(SESSION_COOKIE, session.id, sessionCookieOptions(session.expiresAt));
  redirect("/dashboard");
}

export async function logoutAction() {
  const store = await cookies();
  const token = store.get(SESSION_COOKIE)?.value;
  if (token) await deleteSession(token);
  store.delete(SESSION_COOKIE);
  redirect("/login");
}
