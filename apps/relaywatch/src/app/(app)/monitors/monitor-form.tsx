"use client";

import Link from "next/link";
import { useActionState } from "react";
import { SubmitButton } from "@/components/submit-button";
import { Alert, buttonClasses, Field, inputClasses } from "@/components/ui";
import { formatInterval, INTERVAL_OPTIONS } from "@/lib/limits";
import type { MonitorFormState } from "./actions";

interface MonitorFormValues {
  name: string;
  url: string;
  method: "GET" | "HEAD";
  intervalSeconds: number;
  expectedStatus: number | null;
  paused: boolean;
}

export function MonitorForm({
  action,
  defaults,
  minIntervalSeconds,
  planName,
  submitLabel,
  cancelHref,
}: {
  action: (state: MonitorFormState, formData: FormData) => Promise<MonitorFormState>;
  defaults?: Partial<MonitorFormValues>;
  minIntervalSeconds: number;
  planName: string;
  submitLabel: string;
  cancelHref: string;
}) {
  const [state, formAction] = useActionState(action, {});
  const errors = state.fieldErrors ?? {};
  const currentInterval = defaults?.intervalSeconds;
  // Keep what the user typed after a failed submit; React resets uncontrolled fields.
  const values: Partial<MonitorFormValues> | undefined = state.values ?? defaults;

  return (
    <form action={formAction} className="space-y-6">
      {state.error && (
        <Alert tone={state.code === "plan_limit" ? "warning" : "error"}>
          {state.error}{" "}
          {state.code === "plan_limit" && (
            <Link href="/settings/plan" className="font-medium underline">
              See plans
            </Link>
          )}
        </Alert>
      )}

      <Field label="Name" htmlFor="name" error={errors.name}>
        <input
          id="name"
          name="name"
          required
          maxLength={80}
          defaultValue={values?.name}
          placeholder="Public API"
          className={inputClasses}
        />
      </Field>

      <Field label="URL" htmlFor="url" error={errors.url} hint="The full address to request, including https://">
        <input
          id="url"
          name="url"
          type="url"
          required
          defaultValue={values?.url}
          placeholder="https://api.yourcompany.com/health"
          className={`${inputClasses} font-mono`}
        />
      </Field>

      <div className="grid gap-6 sm:grid-cols-3">
        <Field label="Method" htmlFor="method" error={errors.method}>
          <select id="method" name="method" defaultValue={values?.method ?? "GET"} className={inputClasses}>
            <option value="GET">GET</option>
            <option value="HEAD">HEAD</option>
          </select>
        </Field>

        <Field
          label="Check every"
          htmlFor="intervalSeconds"
          error={errors.intervalSeconds}
          hint={`${planName} plan: every ${formatInterval(minIntervalSeconds)} or slower`}
        >
          <select
            id="intervalSeconds"
            name="intervalSeconds"
            defaultValue={String(values?.intervalSeconds ?? Math.max(300, minIntervalSeconds))}
            className={inputClasses}
          >
            {INTERVAL_OPTIONS.map((seconds) => {
              const locked = seconds < minIntervalSeconds && seconds !== currentInterval;
              return (
                <option key={seconds} value={seconds} disabled={locked}>
                  {formatInterval(seconds)}
                  {locked ? " (upgrade)" : ""}
                </option>
              );
            })}
          </select>
        </Field>

        <Field
          label="Expected status"
          htmlFor="expectedStatus"
          error={errors.expectedStatus}
          hint="Leave blank to accept any 2xx or 3xx"
        >
          <input
            id="expectedStatus"
            name="expectedStatus"
            type="number"
            min={100}
            max={599}
            defaultValue={values?.expectedStatus ?? ""}
            placeholder="200"
            className={inputClasses}
          />
        </Field>
      </div>

      {defaults && "paused" in defaults && (
        <label className="flex items-center gap-2 text-sm text-zinc-700">
          <input
            type="checkbox"
            name="paused"
            defaultChecked={values?.paused}
            className="size-4 rounded border-zinc-300 text-brand-600 focus:ring-brand-600"
          />
          Pause checks for this monitor
        </label>
      )}

      <div className="flex items-center gap-3 border-t border-zinc-100 pt-6">
        <SubmitButton>{submitLabel}</SubmitButton>
        <Link href={cancelHref} className={buttonClasses("ghost")}>
          Cancel
        </Link>
      </div>
    </form>
  );
}
