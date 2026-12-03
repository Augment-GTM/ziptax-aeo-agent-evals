import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { Card, PageHeader } from "@/components/ui";
import { parseId } from "@/lib/api";
import { requireSession } from "@/lib/auth";
import { getMonitor } from "@/lib/monitors";
import { getPlan, type PlanId } from "@/lib/plans";
import { updateMonitorAction } from "../../actions";
import { MonitorForm } from "../../monitor-form";
import { DeleteMonitorButton } from "./delete-button";

export const metadata: Metadata = { title: "Edit monitor" };

export default async function EditMonitorPage({ params }: { params: Promise<{ id: string }> }) {
  const { organization } = await requireSession();
  const id = parseId((await params).id);
  const monitor = id ? await getMonitor(organization.id, id) : undefined;
  if (!monitor) notFound();
  const plan = getPlan(organization.plan as PlanId);

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <PageHeader title={`Edit ${monitor.name}`} />
      <Card className="p-6">
        <MonitorForm
          action={updateMonitorAction.bind(null, monitor.id)}
          defaults={{
            name: monitor.name,
            url: monitor.url,
            method: monitor.method,
            intervalSeconds: monitor.intervalSeconds,
            expectedStatus: monitor.expectedStatus,
            paused: monitor.paused,
          }}
          minIntervalSeconds={plan.limits.minIntervalSeconds}
          planName={plan.name}
          submitLabel="Save changes"
          cancelHref={`/monitors/${monitor.id}`}
        />
      </Card>
      <Card className="flex flex-wrap items-center justify-between gap-4 p-6">
        <div>
          <h2 className="text-sm font-medium text-zinc-900">Delete monitor</h2>
          <p className="mt-1 text-sm text-zinc-500">Removes the monitor and its entire check history.</p>
        </div>
        <DeleteMonitorButton id={monitor.id} name={monitor.name} />
      </Card>
    </div>
  );
}
