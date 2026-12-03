import { getPlan, plansAbove, type PlanId } from "./plans";

export type LimitCheck = { ok: true } | { ok: false; reason: string; upgradeTo?: PlanId };

/** Interval choices offered in the UI, in seconds. */
export const INTERVAL_OPTIONS = [30, 60, 120, 300, 600, 900, 1800, 3600] as const;

function nextPlanWith(planId: PlanId, predicate: (limits: ReturnType<typeof getPlan>["limits"]) => boolean) {
  return plansAbove(planId).find((p) => predicate(p.limits))?.id;
}

export function canCreateMonitor(planId: PlanId, currentMonitorCount: number): LimitCheck {
  const { limits, name } = getPlan(planId);
  if (currentMonitorCount < limits.monitors) return { ok: true };
  return {
    ok: false,
    reason: `The ${name} plan includes up to ${limits.monitors} monitors.`,
    upgradeTo: nextPlanWith(planId, (l) => l.monitors > currentMonitorCount),
  };
}

export function checkIntervalAllowed(planId: PlanId, intervalSeconds: number): LimitCheck {
  const { limits, name } = getPlan(planId);
  if (intervalSeconds >= limits.minIntervalSeconds) return { ok: true };
  return {
    ok: false,
    reason: `The ${name} plan checks at most every ${formatInterval(limits.minIntervalSeconds)}.`,
    upgradeTo: nextPlanWith(planId, (l) => l.minIntervalSeconds <= intervalSeconds),
  };
}

export function canAddSeat(planId: PlanId, seatsUsed: number): LimitCheck {
  const { limits, name } = getPlan(planId);
  if (seatsUsed < limits.seats) return { ok: true };
  return {
    ok: false,
    reason: `The ${name} plan includes ${limits.seats} ${limits.seats === 1 ? "seat" : "seats"}.`,
    upgradeTo: nextPlanWith(planId, (l) => l.seats > seatsUsed),
  };
}

export function usage(used: number, limit: number) {
  return {
    used,
    limit,
    remaining: Math.max(0, limit - used),
    atLimit: used >= limit,
    percent: limit === 0 ? 100 : Math.min(100, Math.round((used / limit) * 100)),
  };
}

export function formatInterval(seconds: number): string {
  if (seconds < 60) return `${seconds} seconds`;
  if (seconds < 3600) {
    const m = seconds / 60;
    return m === 1 ? "1 minute" : `${m} minutes`;
  }
  const h = seconds / 3600;
  return h === 1 ? "1 hour" : `${h} hours`;
}

export function shortInterval(seconds: number): string {
  if (seconds < 60) return `${seconds}s`;
  if (seconds < 3600) return `${seconds / 60}m`;
  return `${seconds / 3600}h`;
}
