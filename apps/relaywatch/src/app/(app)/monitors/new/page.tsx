import type { Metadata } from "next";
import { Card, PageHeader } from "@/components/ui";
import { UpgradePrompt } from "@/components/upgrade-prompt";
import { requireSession } from "@/lib/auth";
import { canCreateMonitor } from "@/lib/limits";
import { countMonitors } from "@/lib/monitors";
import { getPlan, type PlanId } from "@/lib/plans";
import { createMonitorAction } from "../actions";
import { MonitorForm } from "../monitor-form";

export const metadata: Metadata = { title: "New monitor" };

export default async function NewMonitorPage() {
  const { organization } = await requireSession();
  const planId = organization.plan as PlanId;
  const plan = getPlan(planId);
  const limit = canCreateMonitor(planId, await countMonitors(organization.id));

  return (
    <div className="mx-auto max-w-2xl">
      <PageHeader title="New monitor" description="Relaywatch will request this URL on the schedule you choose." />
      {limit.ok ? (
        <Card className="p-6">
          <MonitorForm
            action={createMonitorAction}
            minIntervalSeconds={plan.limits.minIntervalSeconds}
            planName={plan.name}
            submitLabel="Create monitor"
            cancelHref="/dashboard"
          />
        </Card>
      ) : (
        <UpgradePrompt reason={limit.reason} upgradeTo={limit.upgradeTo} />
      )}
    </div>
  );
}
