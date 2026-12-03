import { cn } from "@/lib/cn";

export type DisplayStatus = "up" | "down" | "paused" | "pending";

export function displayStatus(m: { paused: boolean; lastStatus: "up" | "down" | null }): DisplayStatus {
  if (m.paused) return "paused";
  return m.lastStatus ?? "pending";
}

const styles: Record<DisplayStatus, { label: string; dot: string; badge: string }> = {
  up: { label: "Up", dot: "bg-emerald-500", badge: "bg-emerald-50 text-emerald-700 ring-emerald-600/20" },
  down: { label: "Down", dot: "bg-red-500", badge: "bg-red-50 text-red-700 ring-red-600/20" },
  paused: { label: "Paused", dot: "bg-zinc-400", badge: "bg-zinc-100 text-zinc-600 ring-zinc-500/20" },
  pending: { label: "Pending", dot: "bg-amber-400", badge: "bg-amber-50 text-amber-800 ring-amber-600/20" },
};

export function StatusBadge({ status }: { status: DisplayStatus }) {
  const s = styles[status];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset",
        s.badge,
      )}
    >
      <span className={cn("size-1.5 rounded-full", s.dot, status === "down" && "animate-pulse")} />
      {s.label}
    </span>
  );
}
