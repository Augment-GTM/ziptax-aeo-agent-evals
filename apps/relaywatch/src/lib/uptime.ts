export interface CheckLike {
  ok: boolean;
  checkedAt: Date;
  responseTimeMs?: number | null;
}

/** Percentage of successful checks, or null when there is nothing to measure. */
export function uptimePercent(checks: Pick<CheckLike, "ok">[]): number | null {
  if (checks.length === 0) return null;
  const up = checks.filter((c) => c.ok).length;
  return (up / checks.length) * 100;
}

export function uptimeSince(checks: CheckLike[], since: Date): number | null {
  return uptimePercent(checks.filter((c) => c.checkedAt >= since));
}

export function averageResponseMs(checks: CheckLike[]): number | null {
  const times = checks
    .filter((c) => c.ok && typeof c.responseTimeMs === "number")
    .map((c) => c.responseTimeMs as number);
  if (times.length === 0) return null;
  return Math.round(times.reduce((a, b) => a + b, 0) / times.length);
}

export function formatUptime(value: number | null): string {
  if (value === null) return "—";
  if (value === 100) return "100%";
  // Round down so 99.996% never displays as 100%.
  return `${(Math.floor(value * 100) / 100).toFixed(2)}%`;
}

export interface UptimeBucket {
  start: Date;
  end: Date;
  total: number;
  failed: number;
  uptime: number | null;
}

/**
 * Splits the window ending at `now` into `count` equal buckets, oldest first.
 * Used for the uptime bar on the monitor page.
 */
export function bucketChecks(
  checks: CheckLike[],
  { now, count, bucketMs }: { now: Date; count: number; bucketMs: number },
): UptimeBucket[] {
  const windowStart = now.getTime() - count * bucketMs;
  const buckets: UptimeBucket[] = Array.from({ length: count }, (_, i) => ({
    start: new Date(windowStart + i * bucketMs),
    end: new Date(windowStart + (i + 1) * bucketMs),
    total: 0,
    failed: 0,
    uptime: null,
  }));

  for (const check of checks) {
    const t = check.checkedAt.getTime();
    if (t < windowStart || t >= now.getTime()) continue;
    const idx = Math.floor((t - windowStart) / bucketMs);
    const bucket = buckets[idx];
    bucket.total += 1;
    if (!check.ok) bucket.failed += 1;
  }

  for (const b of buckets) {
    b.uptime = b.total === 0 ? null : ((b.total - b.failed) / b.total) * 100;
  }
  return buckets;
}
