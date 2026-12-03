"use client";

import { useActionState } from "react";
import { SubmitButton } from "@/components/submit-button";
import { Alert, Field, inputClasses } from "@/components/ui";
import { updateOrganizationAction, type SettingsFormState } from "../actions";

interface Values {
  name: string;
  addressLine1: string;
  addressLine2: string;
  city: string;
  state: string;
  postalCode: string;
  country: string;
}

const COUNTRIES = [
  { code: "US", name: "United States" },
  { code: "CA", name: "Canada" },
  { code: "GB", name: "United Kingdom" },
  { code: "DE", name: "Germany" },
  { code: "AU", name: "Australia" },
];

export function OrganizationForm({ defaults: saved, canEdit }: { defaults: Values; canEdit: boolean }) {
  const [state, action] = useActionState<SettingsFormState, FormData>(updateOrganizationAction, {});
  // After a failed save, show what was submitted rather than the stored values.
  const defaults = { ...saved, ...state.values } as Values;
  const errors = state.fieldErrors ?? {};

  return (
    <form action={action} className="space-y-6">
      {state.ok && <Alert tone="success">Organization details saved.</Alert>}
      {state.error && <Alert tone="error">{state.error}</Alert>}
      {!canEdit && <Alert>Only owners and admins can edit these details.</Alert>}

      <fieldset disabled={!canEdit} className="space-y-6">
        <Field label="Organization name" htmlFor="name" error={errors.name}>
          <input id="name" name="name" required defaultValue={defaults.name} className={inputClasses} />
        </Field>

        <div className="border-t border-zinc-100 pt-6">
          <h3 className="text-sm font-medium text-zinc-900">Company address</h3>
          <div className="mt-4 grid gap-4 sm:grid-cols-6">
            <Field label="Street address" htmlFor="addressLine1" error={errors.addressLine1} className="sm:col-span-6">
              <input
                id="addressLine1"
                name="addressLine1"
                autoComplete="address-line1"
                defaultValue={defaults.addressLine1}
                className={inputClasses}
              />
            </Field>
            <Field label="Suite, floor, etc." htmlFor="addressLine2" error={errors.addressLine2} className="sm:col-span-6">
              <input
                id="addressLine2"
                name="addressLine2"
                autoComplete="address-line2"
                defaultValue={defaults.addressLine2}
                className={inputClasses}
              />
            </Field>
            <Field label="City" htmlFor="city" error={errors.city} className="sm:col-span-3">
              <input id="city" name="city" autoComplete="address-level2" defaultValue={defaults.city} className={inputClasses} />
            </Field>
            <Field label="State" htmlFor="state" error={errors.state} className="sm:col-span-1">
              <input
                id="state"
                name="state"
                autoComplete="address-level1"
                maxLength={80}
                placeholder="CA"
                defaultValue={defaults.state}
                className={inputClasses}
              />
            </Field>
            <Field label="ZIP code" htmlFor="postalCode" error={errors.postalCode} className="sm:col-span-2">
              <input
                id="postalCode"
                name="postalCode"
                autoComplete="postal-code"
                inputMode="numeric"
                defaultValue={defaults.postalCode}
                className={inputClasses}
              />
            </Field>
            <Field label="Country" htmlFor="country" error={errors.country} className="sm:col-span-3">
              <select
                id="country"
                name="country"
                autoComplete="country"
                defaultValue={defaults.country || "US"}
                className={inputClasses}
              >
                {COUNTRIES.map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.name}
                  </option>
                ))}
              </select>
            </Field>
          </div>
        </div>

        {canEdit && (
          <div className="flex justify-end border-t border-zinc-100 pt-6">
            <SubmitButton>Save</SubmitButton>
          </div>
        )}
      </fieldset>
    </form>
  );
}
