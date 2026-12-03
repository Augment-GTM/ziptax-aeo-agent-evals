import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { displayStatus, StatusBadge } from "@/components/status-badge";
import { SubmitButton } from "@/components/submit-button";
import { ButtonLink, Card } from "@/components/ui";
import { UptimeBar } from "@/components/uptime-bar";
import { parseId } from "@/lib/api";
import { requireSession } from "@/lib/auth";
import { formatDateTime, formatMs, timeAgo } from "@/lib/format";
import { formatInterval } from "@/lib/limits";
import { getMonitor, getRecentChecks } from "@/lib/monitors";
import { getPlan, type PlanId } from "@/lib/plans";
import { averageResponseMs, bucketChecks, formatUptime, uptimeSince } from "@/lib/uptime";
import { runCheckNowAction } from "../actions";

export const metadata: Metadata = { title: "Monitor" };

const HOUR = 60 * 60 * 1000;
const DAY = 24 * HOUR;

export default async function MonitorPage({ params }: { params: Promise<{ id: string }> }) {
  const { organization } = await requireSession();
  const id = parseId((await params).id);
  const monitor = id ? await getMonitor(organization.id, id) : undefined;
  if (!monitor) notFound();

  const plan = getPlan(organization.plan as PlanId);
  const historyDays = Math.min(30, plan.limits.historyDays);
  const now = new Date();
  const checks = await getRecentChecks(monitor.id, new Date(now.getTime() - historyDays * DAY));

  const stats = [
    { label: "Uptime (24h)", value: formatUptime(uptimeSince(checks, new Date(now.getTime() - DAY))) },
    { label: "Uptime (7d)", value: formatUptime(uptimeSince(checks, new Date(now.getTime() - 7 * DAY))) },
    ...(historyDays > 7
      ? [{ label: `Uptime (${historyDays}d)`, value: formatUptime(uptimeSince(checks, new Date(0))) }]
      : []),
    { label: "Avg response (24h)", value: formatMs(averageResponseMs(checks.filter((c) => c.checkedAt.getTime() > now.getTime() - DAY))) },
  ];
  const buckets = bucketChecks(checks, { now, count: 48, bucketMs: HOUR });
  const recent = checks.slice(0, 25);

  return (
    <div className="space-y-6">
      <div>
        <Link href="/dashboard" className="text-sm text-zinc-500 hover:text-zinc-800">
          ← Monitors
        </Link>
        <div className="mt-3 flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex items-center gap-3">
              <h1 className="text-xl font-semibold tracking-tight text-zinc-900">{monitor.name}</h1>
              <StatusBadge status={displayStatus(monitor)} />
            </div>
            <p className="mt-1 truncate font-mono text-sm text-zinc-500">
              {monitor.method} {monitor.url}
            </p>
            <p className="mt-1 text-sm text-zinc-500">
              Every {formatInterval(monitor.intervalSeconds)} · last checked {timeAgo(monitor.lastCheckedAt, now)}
              {monitor.expectedStatus ? ` · expects ${monitor.expectedStatus}` : ""}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <form action={runCheckNowAction.bind(null, monitor.id)}>
              <SubmitButton variant="secondary" pendingLabel="Checking…">
                Run check now
              </SubmitButton>
            </form>
            <ButtonLink href={`/monitors/${monitor.id}/edit`} variant="secondary">
              Edit
            </ButtonLink>
          </div>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {stats.map((s) => (
          <Card key={s.label} className="px-5 py-4">
            <div className="text-xs font-medium text-zinc-500">{s.label}</div>
            <div className="mt-1 text-2xl font-semibold tabular-nums text-zinc-900">{s.value}</div>
          </Card>
        ))}
      </div>

      <Card className="p-5">
        <div className="mb-3 flex items-center justify-between text-xs text-zinc-500">
          <span className="font-medium text-zinc-700">Last 48 hours</span>
          <span>Each bar is one hour</span>
        </div>
        <UptimeBar buckets={buckets} />
      </Card>

      <Card>
        <div className="border-b border-zinc-200 px-5 py-3">
          <h2 className="text-sm font-medium text-zinc-900">Recent checks</h2>
        </div>
        {recent.length === 0 ? (
          <p className="px-5 py-10 text-center text-sm text-zinc-500">No checks recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs text-zinc-500">
                <tr>
                  <th className="px-5 py-2.5 font-medium">Time</th>
                  <th className="px-5 py-2.5 font-medium">Result</th>
                  <th className="px-5 py-2.5 font-medium">Status code</th>
                  <th className="px-5 py-2.5 font-medium">Response</th>
                  <th className="px-5 py-2.5 font-medium">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-100">
                {recent.map((c) => (
                  <tr key={c.id}>
                    <td className="px-5 py-2.5 whitespace-nowrap text-zinc-700">{formatDateTime(c.checkedAt)}</td>
                    <td className="px-5 py-2.5">
                      <StatusBadge status={c.ok ? "up" : "down"} />
                    </td>
                    <td className="px-5 py-2.5 font-mono text-zinc-700">{c.statusCode ?? "—"}</td>
                    <td className="px-5 py-2.5 text-zinc-700 tabular-nums">{formatMs(c.responseTimeMs)}</td>
                    <td className="px-5 py-2.5 text-zinc-500">{c.error ?? ""}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
