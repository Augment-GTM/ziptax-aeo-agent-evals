"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireSession } from "@/lib/auth";
import { runCheck } from "@/lib/checks/runner";
import { createMonitor, deleteMonitor, getMonitor, updateMonitor } from "@/lib/monitors";

export interface MonitorFormState {
  error?: string;
  code?: string;
  fieldErrors?: Record<string, string[]>;
  values?: {
    name: string;
    url: string;
    method: "GET" | "HEAD";
    intervalSeconds: number;
    expectedStatus: number | null;
    paused: boolean;
  };
}

function formToInput(formData: FormData) {
  return {
    name: String(formData.get("name") ?? ""),
    url: String(formData.get("url") ?? ""),
    method: formData.get("method") === "HEAD" ? ("HEAD" as const) : ("GET" as const),
    intervalSeconds: String(formData.get("intervalSeconds") ?? ""),
    expectedStatus: String(formData.get("expectedStatus") ?? ""),
    paused: formData.get("paused") === "on",
  };
}

function failure(
  result: { error: string; code: string; fieldErrors?: Record<string, string[]> },
  input: ReturnType<typeof formToInput>,
): MonitorFormState {
  return {
    error: result.error,
    code: result.code,
    fieldErrors: result.fieldErrors,
    values: {
      ...input,
      intervalSeconds: Number(input.intervalSeconds),
      expectedStatus: input.expectedStatus ? Number(input.expectedStatus) : null,
    },
  };
}

export async function createMonitorAction(_prev: MonitorFormState, formData: FormData): Promise<MonitorFormState> {
  const { organization } = await requireSession();
  const input = formToInput(formData);
  const result = await createMonitor(organization, input);
  if (!result.ok) return failure(result, input);

  // Run the first check right away so the monitor doesn't sit in "pending".
  await runCheck(result.data);
  revalidatePath("/dashboard");
  redirect(`/monitors/${result.data.id}`);
}

export async function updateMonitorAction(
  id: number,
  _prev: MonitorFormState,
  formData: FormData,
): Promise<MonitorFormState> {
  const { organization } = await requireSession();
  const input = formToInput(formData);
  const result = await updateMonitor(organization, id, input);
  if (!result.ok) return failure(result, input);

  revalidatePath("/dashboard");
  revalidatePath(`/monitors/${id}`);
  redirect(`/monitors/${id}`);
}

export async function deleteMonitorAction(id: number) {
  const { organization } = await requireSession();
  await deleteMonitor(organization.id, id);
  revalidatePath("/dashboard");
  redirect("/dashboard");
}

export async function runCheckNowAction(id: number) {
  const { organization } = await requireSession();
  const monitor = await getMonitor(organization.id, id);
  if (!monitor) redirect("/dashboard");
  await runCheck(monitor);
  revalidatePath(`/monitors/${id}`);
}
