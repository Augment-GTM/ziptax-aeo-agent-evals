export type PlanId = "free" | "pro" | "team";

export interface PlanLimits {
  /** Maximum number of monitors an organization can have. */
  monitors: number;
  /** Shortest allowed check interval, in seconds. */
  minIntervalSeconds: number;
  /** Seats, counting active members and pending invites. */
  seats: number;
  /** How many days of check history are kept and shown. */
  historyDays: number;
}

export interface Plan {
  id: PlanId;
  name: string;
  tagline: string;
  /** Monthly list price in US cents. */
  priceCents: number;
  currency: "USD";
  limits: PlanLimits;
  features: string[];
  highlighted?: boolean;
}

export const PLANS: Record<PlanId, Plan> = {
  free: {
    id: "free",
    name: "Free",
    tagline: "For side projects and trying Relaywatch out.",
    priceCents: 0,
    currency: "USD",
    limits: { monitors: 3, minIntervalSeconds: 300, seats: 1, historyDays: 7 },
    features: ["3 monitors", "5-minute checks", "1 seat", "7 days of history", "Email alerts"],
  },
  pro: {
    id: "pro",
    name: "Pro",
    tagline: "For production services with a small team on call.",
    priceCents: 2900,
    currency: "USD",
    limits: { monitors: 25, minIntervalSeconds: 60, seats: 5, historyDays: 90 },
    features: [
      "25 monitors",
      "1-minute checks",
      "5 seats",
      "90 days of history",
      "Email and Slack alerts",
    ],
    highlighted: true,
  },
  team: {
    id: "team",
    name: "Team",
    tagline: "For engineering orgs running many services.",
    priceCents: 9900,
    currency: "USD",
    limits: { monitors: 100, minIntervalSeconds: 30, seats: 20, historyDays: 365 },
    features: [
      "100 monitors",
      "30-second checks",
      "20 seats",
      "1 year of history",
      "Email, Slack, and webhook alerts",
      "Priority support",
    ],
  },
};

export const PLAN_ORDER: PlanId[] = ["free", "pro", "team"];

export function isPlanId(value: unknown): value is PlanId {
  return typeof value === "string" && value in PLANS;
}

export function getPlan(id: PlanId): Plan {
  return PLANS[id];
}

export function formatPlanPrice(plan: Plan): string {
  const dollars = plan.priceCents / 100;
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: plan.currency,
    minimumFractionDigits: Number.isInteger(dollars) ? 0 : 2,
  }).format(dollars);
}

/** Plans ranked above the given one, cheapest first. */
export function plansAbove(id: PlanId): Plan[] {
  const idx = PLAN_ORDER.indexOf(id);
  return PLAN_ORDER.slice(idx + 1).map((p) => PLANS[p]);
}
