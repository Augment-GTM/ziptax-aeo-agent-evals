import type { Metadata } from "next";
import Link from "next/link";
import { displayStatus, StatusBadge } from "@/components/status-badge";
import { ButtonLink, Card, PageHeader } from "@/components/ui";
import { UpgradePrompt } from "@/components/upgrade-prompt";
import { requireSession } from "@/lib/auth";
import { formatMs, timeAgo } from "@/lib/format";
import { canCreateMonitor, shortInterval, usage } from "@/lib/limits";
import { listMonitors } from "@/lib/monitors";
import { getPlan, type PlanId } from "@/lib/plans";

export const metadata: Metadata = { title: "Monitors" };

export default async function DashboardPage() {
  const { organization } = await requireSession();
  const planId = organization.plan as PlanId;
  const plan = getPlan(planId);
  const rows = await listMonitors(organization.id);
  const monitorUsage = usage(rows.length, plan.limits.monitors);
  const createCheck = canCreateMonitor(planId, rows.length);

  const statuses = rows.map(displayStatus);
  const upCount = statuses.filter((s) => s === "up").length;
  const downCount = statuses.filter((s) => s === "down").length;

  return (
    <>
      <PageHeader
        title="Monitors"
        description={`${monitorUsage.used} of ${monitorUsage.limit} monitors used on the ${plan.name} plan`}
        actions={
          createCheck.ok ? (
            <ButtonLink href="/monitors/new">New monitor</ButtonLink>
          ) : (
            <ButtonLink href="/settings/plan" variant="secondary">
              Upgrade for more monitors
            </ButtonLink>
          )
        }
      />

      {!createCheck.ok && (
        <div className="mb-6">
          <UpgradePrompt reason={createCheck.reason} upgradeTo={createCheck.upgradeTo} />
        </div>
      )}

      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <Stat label="Up" value={upCount} tone="text-emerald-600" />
        <Stat label="Down" value={downCount} tone={downCount > 0 ? "text-red-600" : "text-zinc-900"} />
        <Stat label="Total monitors" value={`${rows.length} / ${plan.limits.monitors}`} />
      </div>

      <Card>
        {rows.length === 0 ? (
          <div className="px-6 py-16 text-center">
            <h2 className="font-medium text-zinc-900">No monitors yet</h2>
            <p className="mt-1 text-sm text-zinc-500">Add your first URL and Relaywatch will start checking it.</p>
            <ButtonLink href="/monitors/new" className="mt-5">
              New monitor
            </ButtonLink>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-zinc-200 text-xs text-zinc-500">
                <tr>
                  <th className="px-5 py-3 font-medium">Name</th>
                  <th className="px-5 py-3 font-medium">Status</th>
                  <th className="px-5 py-3 font-medium">Interval</th>
                  <th className="px-5 py-3 font-medium">Response</th>
                  <th className="px-5 py-3 font-medium">Last checked</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {rows.map((m, i) => (
                  <tr key={m.id} className="hover:bg-zinc-50">
                    <td className="max-w-xs px-5 py-3">
                      <Link href={`/monitors/${m.id}`} className="font-medium text-zinc-900 hover:text-brand-700">
                        {m.name}
                      </Link>
                      <div className="truncate text-xs text-zinc-500">{m.url}</div>
                    </td>
                    <td className="px-5 py-3">
                      <StatusBadge status={statuses[i]} />
                    </td>
                    <td className="px-5 py-3 text-zinc-700 tabular-nums">{shortInterval(m.intervalSeconds)}</td>
                    <td className="px-5 py-3 text-zinc-700 tabular-nums">{formatMs(m.lastResponseMs)}</td>
                    <td className="px-5 py-3 text-zinc-500">{timeAgo(m.lastCheckedAt)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </>
  );
}

function Stat({ label, value, tone = "text-zinc-900" }: { label: string; value: React.ReactNode; tone?: string }) {
  return (
    <Card className="px-5 py-4">
      <div className="text-xs font-medium text-zinc-500">{label}</div>
      <div className={`mt-1 text-2xl font-semibold tabular-nums ${tone}`}>{value}</div>
    </Card>
  );
}
