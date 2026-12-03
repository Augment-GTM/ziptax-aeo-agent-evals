import { describe, expect, it } from "vitest";
import { averageResponseMs, bucketChecks, formatUptime, uptimePercent, uptimeSince } from "@/lib/uptime";

const at = (iso: string, ok: boolean, responseTimeMs: number | null = 100) => ({
  checkedAt: new Date(iso),
  ok,
  responseTimeMs,
});

describe("uptimePercent", () => {
  it("returns null with no checks", () => {
    expect(uptimePercent([])).toBeNull();
  });

  it("is the share of successful checks", () => {
    expect(uptimePercent([{ ok: true }, { ok: true }, { ok: true }, { ok: false }])).toBe(75);
    expect(uptimePercent([{ ok: true }])).toBe(100);
    expect(uptimePercent([{ ok: false }])).toBe(0);
  });
});

describe("uptimeSince", () => {
  it("only counts checks inside the window", () => {
    const checks = [
      at("2026-03-01T00:00:00Z", false),
      at("2026-03-02T00:00:00Z", true),
      at("2026-03-02T12:00:00Z", true),
    ];
    expect(uptimeSince(checks, new Date("2026-03-01T12:00:00Z"))).toBe(100);
    expect(uptimeSince(checks, new Date("2026-02-01T00:00:00Z"))).toBeCloseTo(66.666, 2);
    expect(uptimeSince(checks, new Date("2026-04-01T00:00:00Z"))).toBeNull();
  });
});

describe("averageResponseMs", () => {
  it("averages successful checks only", () => {
    const checks = [at("2026-03-01T00:00:00Z", true, 100), at("2026-03-01T00:01:00Z", true, 201), at("2026-03-01T00:02:00Z", false, 10_000)];
    expect(averageResponseMs(checks)).toBe(151);
    expect(averageResponseMs([at("2026-03-01T00:00:00Z", false, null)])).toBeNull();
  });
});

describe("formatUptime", () => {
  it("never rounds up to 100%", () => {
    expect(formatUptime(99.996)).toBe("99.99%");
    expect(formatUptime(100)).toBe("100%");
    expect(formatUptime(87.5)).toBe("87.50%");
    expect(formatUptime(null)).toBe("—");
  });
});

describe("bucketChecks", () => {
  it("groups checks into equal windows ending now", () => {
    const now = new Date("2026-03-01T03:00:00Z");
    const checks = [
      at("2026-03-01T00:10:00Z", true),
      at("2026-03-01T00:40:00Z", false),
      at("2026-03-01T02:59:00Z", true),
      at("2026-02-28T23:00:00Z", false), // before the window
    ];
    const buckets = bucketChecks(checks, { now, count: 3, bucketMs: 60 * 60 * 1000 });
    expect(buckets.map((b) => [b.total, b.failed, b.uptime])).toEqual([
      [2, 1, 50],
      [0, 0, null],
      [1, 0, 100],
    ]);
    expect(buckets[0].start.toISOString()).toBe("2026-03-01T00:00:00.000Z");
  });
});
