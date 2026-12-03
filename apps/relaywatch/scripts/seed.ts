import { eq } from "drizzle-orm";
import { getDb } from "@/lib/db";
import { runMigrations } from "@/lib/db/migrate";
import { checkResults, monitors, organizations, sessions, users } from "@/lib/db/schema";
import { hashPassword } from "@/lib/auth/password";

const PASSWORD = "relaywatch";
const HISTORY_DAYS = 7;
const SEED_SPACING_MS = 10 * 60 * 1000;

/** Small deterministic PRNG so the seeded history looks the same on every machine. */
function mulberry32(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

interface MonitorSeed {
  name: string;
  url: string;
  intervalSeconds: number;
  method?: "GET" | "HEAD";
  expectedStatus?: number;
  paused?: boolean;
  baseLatency: number;
  failureRate: number;
  /** Hours ago that an outage started, and how long it lasted. */
  outage?: { startHoursAgo: number; durationMinutes: number };
  /** Currently failing. */
  downNow?: boolean;
}

const orgs: {
  name: string;
  slug: string;
  plan: "free" | "pro" | "team";
  address: Partial<typeof organizations.$inferInsert>;
  members: { name: string | null; email: string; role: "owner" | "admin" | "member"; pending?: boolean }[];
  monitors: MonitorSeed[];
}[] = [
  {
    name: "Northwind Labs",
    slug: "northwind-labs",
    plan: "pro",
    address: {
      addressLine1: "1200 Congress Ave",
      addressLine2: "Suite 400",
      city: "Austin",
      state: "TX",
      postalCode: "78701",
      country: "US",
    },
    members: [
      { name: "Maya Chen", email: "maya@northwindlabs.com", role: "owner" },
      { name: "Jordan Patel", email: "jordan@northwindlabs.com", role: "admin" },
      { name: "Sam Rivera", email: "sam@northwindlabs.com", role: "member" },
      { name: null, email: "alex@northwindlabs.com", role: "member", pending: true },
    ],
    monitors: [
      { name: "Marketing site", url: "https://northwindlabs.com", intervalSeconds: 300, baseLatency: 180, failureRate: 0.002 },
      { name: "Public API", url: "https://api.northwindlabs.com/v1/health", intervalSeconds: 60, baseLatency: 95, failureRate: 0.004, outage: { startHoursAgo: 38, durationMinutes: 40 } },
      { name: "Auth service", url: "https://auth.northwindlabs.com/healthz", intervalSeconds: 60, baseLatency: 70, failureRate: 0.001 },
      { name: "Webhook ingest", url: "https://hooks.northwindlabs.com/ping", intervalSeconds: 120, method: "HEAD", baseLatency: 140, failureRate: 0.01, downNow: true },
      { name: "Customer dashboard", url: "https://app.northwindlabs.com", intervalSeconds: 300, baseLatency: 260, failureRate: 0.003 },
      { name: "Docs", url: "https://docs.northwindlabs.com", intervalSeconds: 600, baseLatency: 120, failureRate: 0.001, paused: true },
    ],
  },
  {
    name: "Fernleaf Software",
    slug: "fernleaf",
    plan: "free",
    address: {
      addressLine1: "811 SE Stark St",
      city: "Portland",
      state: "OR",
      postalCode: "97214",
      country: "US",
    },
    members: [{ name: "Dana Okafor", email: "dana@fernleaf.io", role: "owner" }],
    monitors: [
      { name: "fernleaf.io", url: "https://fernleaf.io", intervalSeconds: 300, baseLatency: 210, failureRate: 0.003 },
      { name: "API", url: "https://api.fernleaf.io/status", intervalSeconds: 300, baseLatency: 130, failureRate: 0.006, outage: { startHoursAgo: 90, durationMinutes: 90 } },
      { name: "Background jobs", url: "https://jobs.fernleaf.io/health", intervalSeconds: 900, expectedStatus: 204, baseLatency: 90, failureRate: 0.002 },
    ],
  },
];

function main() {
  runMigrations();
  const db = getDb();
  const now = Date.now();
  const passwordHash = hashPassword(PASSWORD);

  db.transaction((tx) => {
    tx.delete(checkResults).run();
    tx.delete(monitors).run();
    tx.delete(sessions).run();
    tx.delete(users).run();
    tx.delete(organizations).run();

    let seed = 1;
    for (const org of orgs) {
      const createdAt = new Date(now - 60 * 24 * 60 * 60 * 1000);
      const { id: organizationId } = tx
        .insert(organizations)
        .values({ name: org.name, slug: org.slug, plan: org.plan, ...org.address, createdAt })
        .returning({ id: organizations.id })
        .get();

      org.members.forEach((m, i) => {
        tx.insert(users)
          .values({
            organizationId,
            name: m.name,
            email: m.email,
            role: m.role,
            status: m.pending ? "pending" : "active",
            passwordHash: m.pending ? null : passwordHash,
            invitedAt: m.pending ? new Date(now - 2 * 24 * 60 * 60 * 1000) : null,
            createdAt: new Date(createdAt.getTime() + i * 24 * 60 * 60 * 1000),
          })
          .run();
      });

      for (const m of org.monitors) {
        const random = mulberry32(seed++);
        const { id: monitorId } = tx
          .insert(monitors)
          .values({
            organizationId,
            name: m.name,
            url: m.url,
            method: m.method ?? "GET",
            intervalSeconds: m.intervalSeconds,
            expectedStatus: m.expectedStatus ?? null,
            paused: m.paused ?? false,
            createdAt,
            updatedAt: createdAt,
          })
          .returning({ id: monitors.id })
          .get();

        const spacing = Math.max(m.intervalSeconds * 1000, SEED_SPACING_MS);
        const end = m.paused ? now - 3 * 24 * 60 * 60 * 1000 : now - 30 * 1000;
        const rows: (typeof checkResults.$inferInsert)[] = [];
        for (let t = now - HISTORY_DAYS * 24 * 60 * 60 * 1000; t <= end; t += spacing) {
          const inOutage =
            m.outage &&
            t >= now - m.outage.startHoursAgo * 3600_000 &&
            t < now - m.outage.startHoursAgo * 3600_000 + m.outage.durationMinutes * 60_000;
          const downNow = m.downNow && t > now - 25 * 60_000;
          const failed = inOutage || downNow || random() < m.failureRate;
          const latency = Math.round(m.baseLatency * (0.7 + random() * 0.8));
          rows.push({
            monitorId,
            checkedAt: new Date(t),
            ok: !failed,
            statusCode: failed ? (downNow ? null : 502) : (m.expectedStatus ?? 200),
            responseTimeMs: failed && downNow ? 10_000 : latency,
            error: failed ? (downNow ? "Timed out after 10000ms" : "Unexpected status 502") : null,
          });
        }
        for (let i = 0; i < rows.length; i += 500) {
          tx.insert(checkResults).values(rows.slice(i, i + 500)).run();
        }

        const last = rows[rows.length - 1];
        tx.update(monitors)
          .set({
            lastStatus: last.ok ? "up" : "down",
            lastCheckedAt: last.checkedAt,
            lastResponseMs: last.responseTimeMs,
          })
          .where(eq(monitors.id, monitorId))
          .run();
      }
    }
  });

  console.log("Seeded organizations, users, monitors and check history.");
  console.log(`Sign in with any seeded user and the password "${PASSWORD}":`);
  for (const org of orgs) {
    for (const m of org.members.filter((x) => !x.pending)) {
      console.log(`  ${m.email.padEnd(28)} ${org.name} (${org.plan}, ${m.role})`);
    }
  }
}

main();
