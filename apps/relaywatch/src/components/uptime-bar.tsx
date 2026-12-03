import { cn } from "@/lib/cn";
import { formatDateTime } from "@/lib/format";
import { formatUptime, type UptimeBucket } from "@/lib/uptime";

function barColor(uptime: number | null) {
  if (uptime === null) return "bg-zinc-200";
  if (uptime >= 99.5) return "bg-emerald-500";
  if (uptime >= 95) return "bg-amber-400";
  return "bg-red-500";
}

export function UptimeBar({ buckets }: { buckets: UptimeBucket[] }) {
  return (
    <div className="flex h-10 items-stretch gap-0.5" role="img" aria-label="Uptime by hour">
      {buckets.map((b) => (
        <div
          key={b.start.getTime()}
          title={`${formatDateTime(b.start)}: ${b.total === 0 ? "no data" : `${formatUptime(b.uptime)} (${b.failed} failed of ${b.total})`}`}
          className={cn("flex-1 rounded-[2px]", barColor(b.uptime))}
        />
      ))}
    </div>
  );
}
