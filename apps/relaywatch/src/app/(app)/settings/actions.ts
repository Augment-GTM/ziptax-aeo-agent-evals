"use server";

import { revalidatePath } from "next/cache";
import { canManageOrganization, requireSession } from "@/lib/auth";
import { inviteMember, updateOrganizationProfile } from "@/lib/organizations";
import type { PlanId } from "@/lib/plans";

export interface SettingsFormState {
  ok?: boolean;
  error?: string;
  code?: string;
  fieldErrors?: Record<string, string[]>;
  values?: Record<string, string>;
}

const NOT_ALLOWED = { error: "Only owners and admins can change organization settings." };

export async function updateOrganizationAction(_prev: SettingsFormState, formData: FormData): Promise<SettingsFormState> {
  const session = await requireSession();
  if (!canManageOrganization(session)) return NOT_ALLOWED;

  const fields = ["name", "addressLine1", "addressLine2", "city", "state", "postalCode", "country"] as const;
  const values = Object.fromEntries(fields.map((f) => [f, String(formData.get(f) ?? "")]));
  const result = await updateOrganizationProfile(session.organization.id, {
    ...values,
    country: values.country || "US",
  });
  if (!result.ok) {
    return { error: "Please fix the highlighted fields.", fieldErrors: result.fieldErrors, values };
  }

  revalidatePath("/", "layout");
  return { ok: true };
}

export async function inviteMemberAction(_prev: SettingsFormState, formData: FormData): Promise<SettingsFormState> {
  const session = await requireSession();
  if (!canManageOrganization(session)) return NOT_ALLOWED;

  const result = await inviteMember(
    { id: session.organization.id, plan: session.organization.plan as PlanId },
    { email: formData.get("email"), role: formData.get("role") ?? "member" },
  );
  if (!result.ok) return { error: result.error, code: result.code };

  revalidatePath("/settings/team");
  return { ok: true };
}
