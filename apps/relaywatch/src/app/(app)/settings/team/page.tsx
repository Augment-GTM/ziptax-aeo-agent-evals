import type { Metadata } from "next";
import { Card } from "@/components/ui";
import { UpgradePrompt } from "@/components/upgrade-prompt";
import { canManageOrganization, requireSession } from "@/lib/auth";
import { formatDateTime } from "@/lib/format";
import { canAddSeat } from "@/lib/limits";
import { listMembers } from "@/lib/organizations";
import { getPlan, type PlanId } from "@/lib/plans";
import { InviteForm } from "./invite-form";

export const metadata: Metadata = { title: "Team" };

const roleLabels = { owner: "Owner", admin: "Admin", member: "Member" } as const;

export default async function TeamSettingsPage() {
  const session = await requireSession();
  const planId = session.organization.plan as PlanId;
  const plan = getPlan(planId);
  const members = await listMembers(session.organization.id);
  const seat = canAddSeat(planId, members.length);
  const canManage = canManageOrganization(session);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 className="text-sm font-semibold text-zinc-900">Members</h2>
          <p className="mt-1 text-sm text-zinc-500">
            {members.length} of {plan.limits.seats} seats used. Pending invites count toward your seats.
          </p>
        </div>
      </div>

      {canManage && (seat.ok ? <InviteForm /> : <UpgradePrompt reason={seat.reason} upgradeTo={seat.upgradeTo} />)}

      <Card>
        <ul className="divide-y divide-zinc-100">
          {members.map((m) => (
            <li key={m.id} className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
              <div className="flex min-w-0 items-center gap-3">
                <div className="flex size-9 shrink-0 items-center justify-center rounded-full bg-zinc-100 text-sm font-medium text-zinc-600">
                  {(m.name ?? m.email).slice(0, 1).toUpperCase()}
                </div>
                <div className="min-w-0">
                  <div className="truncate text-sm font-medium text-zinc-900">
                    {m.name ?? m.email}
                    {m.id === session.user.id && <span className="ml-2 text-xs font-normal text-zinc-500">(you)</span>}
                  </div>
                  {m.name && <div className="truncate text-xs text-zinc-500">{m.email}</div>}
                </div>
              </div>
              <div className="flex items-center gap-3 text-sm">
                {m.status === "pending" ? (
                  <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800 ring-1 ring-amber-600/20 ring-inset">
                    Invited {m.invitedAt ? formatDateTime(m.invitedAt) : ""}
                  </span>
                ) : null}
                <span className="text-zinc-600">{roleLabels[m.role]}</span>
              </div>
            </li>
          ))}
        </ul>
      </Card>
    </div>
  );
}
