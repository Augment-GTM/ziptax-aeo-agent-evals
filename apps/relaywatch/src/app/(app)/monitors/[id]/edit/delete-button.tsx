"use client";

import { SubmitButton } from "@/components/submit-button";
import { deleteMonitorAction } from "../../actions";

export function DeleteMonitorButton({ id, name }: { id: number; name: string }) {
  return (
    <form
      action={deleteMonitorAction.bind(null, id)}
      onSubmit={(e) => {
        if (!confirm(`Delete "${name}" and all of its check history?`)) e.preventDefault();
      }}
    >
      <SubmitButton variant="danger" pendingLabel="Deleting…">
        Delete monitor
      </SubmitButton>
    </form>
  );
}
