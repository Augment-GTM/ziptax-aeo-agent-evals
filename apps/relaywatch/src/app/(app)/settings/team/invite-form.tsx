"use client";

import { useActionState, useEffect, useRef } from "react";
import { SubmitButton } from "@/components/submit-button";
import { Alert, Card, inputClasses } from "@/components/ui";
import { inviteMemberAction, type SettingsFormState } from "../actions";

export function InviteForm() {
  const [state, action] = useActionState<SettingsFormState, FormData>(inviteMemberAction, {});
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    if (state.ok) formRef.current?.reset();
  }, [state]);

  return (
    <Card className="p-5">
      <form ref={formRef} action={action} className="space-y-3">
        <label htmlFor="invite-email" className="block text-sm font-medium text-zinc-800">
          Invite a teammate
        </label>
        <div className="flex flex-wrap gap-3">
          <input
            id="invite-email"
            name="email"
            type="email"
            required
            placeholder="name@company.com"
            className={`${inputClasses} min-w-56 flex-1`}
          />
          <select name="role" defaultValue="member" aria-label="Role" className={`${inputClasses} w-32`}>
            <option value="member">Member</option>
            <option value="admin">Admin</option>
          </select>
          <SubmitButton pendingLabel="Inviting…">Send invite</SubmitButton>
        </div>
        {state.error && <Alert tone="error">{state.error}</Alert>}
        {state.ok && (
          <Alert tone="success">Invite created. They&apos;ll show as pending until they accept.</Alert>
        )}
      </form>
    </Card>
  );
}
