import { describe, expect, it } from "vitest";
import { canAddSeat, canCreateMonitor, checkIntervalAllowed, usage } from "@/lib/limits";
import { formatPlanPrice, isPlanId, PLAN_ORDER, PLANS, plansAbove } from "@/lib/plans";

describe("plans config", () => {
  it("lists the three plans in price order with USD prices", () => {
    expect(PLAN_ORDER).toEqual(["free", "pro", "team"]);
    expect(PLAN_ORDER.map((id) => formatPlanPrice(PLANS[id]))).toEqual(["$0", "$29", "$99"]);
    for (const id of PLAN_ORDER) expect(PLANS[id].currency).toBe("USD");
  });

  it("gives every higher plan strictly better limits", () => {
    for (let i = 1; i < PLAN_ORDER.length; i++) {
      const lower = PLANS[PLAN_ORDER[i - 1]].limits;
      const higher = PLANS[PLAN_ORDER[i]].limits;
      expect(higher.monitors).toBeGreaterThan(lower.monitors);
      expect(higher.seats).toBeGreaterThan(lower.seats);
      expect(higher.minIntervalSeconds).toBeLessThan(lower.minIntervalSeconds);
    }
  });

  it("validates plan ids", () => {
    expect(isPlanId("pro")).toBe(true);
    expect(isPlanId("enterprise")).toBe(false);
    expect(isPlanId(undefined)).toBe(false);
    expect(plansAbove("free").map((p) => p.id)).toEqual(["pro", "team"]);
    expect(plansAbove("team")).toEqual([]);
  });
});

describe("plan limits", () => {
  it("allows Free organizations up to 3 monitors", () => {
    expect(canCreateMonitor("free", 0).ok).toBe(true);
    expect(canCreateMonitor("free", 2).ok).toBe(true);

    const blocked = canCreateMonitor("free", 3);
    expect(blocked.ok).toBe(false);
    if (!blocked.ok) {
      expect(blocked.reason).toMatch(/3 monitors/);
      expect(blocked.upgradeTo).toBe("pro");
    }
  });

  it("suggests the cheapest plan that fits", () => {
    const blocked = canCreateMonitor("pro", 25);
    expect(blocked.ok).toBe(false);
    if (!blocked.ok) expect(blocked.upgradeTo).toBe("team");

    const top = canCreateMonitor("team", 100);
    expect(top.ok).toBe(false);
    if (!top.ok) expect(top.upgradeTo).toBeUndefined();
  });

  it("enforces the minimum check interval per plan", () => {
    expect(checkIntervalAllowed("free", 300).ok).toBe(true);
    expect(checkIntervalAllowed("free", 60).ok).toBe(false);
    expect(checkIntervalAllowed("pro", 60).ok).toBe(true);

    const thirty = checkIntervalAllowed("pro", 30);
    expect(thirty.ok).toBe(false);
    if (!thirty.ok) expect(thirty.upgradeTo).toBe("team");
  });

  it("counts seats against the plan", () => {
    expect(canAddSeat("free", 0).ok).toBe(true);
    expect(canAddSeat("free", 1).ok).toBe(false);
    expect(canAddSeat("pro", 4).ok).toBe(true);
    expect(canAddSeat("pro", 5).ok).toBe(false);
  });

  it("summarizes usage", () => {
    expect(usage(2, 3)).toEqual({ used: 2, limit: 3, remaining: 1, atLimit: false, percent: 67 });
    expect(usage(4, 3)).toMatchObject({ remaining: 0, atLimit: true, percent: 100 });
  });
});
