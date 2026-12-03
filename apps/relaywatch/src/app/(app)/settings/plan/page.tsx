import type { Metadata } from "next";
import Link from "next/link";
import { PlanCards } from "@/components/plan-cards";
import { buttonClasses, Card } from "@/components/ui";
import { requireSession } from "@/lib/auth";
import { siteConfig } from "@/lib/config";
import { formatInterval, usage } from "@/lib/limits";
import { countMonitors } from "@/lib/monitors";
import { countSeats } from "@/lib/organizations";
import { getPlan, isPlanId, PLAN_ORDER, PLANS, type PlanId } from "@/lib/plans";

export const metadata: Metadata = { title: "Plan" };

export default async function PlanSettingsPage({
  searchParams,
}: {
  searchParams: Promise<{ plan?: string }>;
}) {
  const { organization, user } = await requireSession();
  const planId = organization.plan as PlanId;
  const plan = getPlan(planId);
  const requested = (await searchParams).plan;
  const requestedPlan = isPlanId(requested) && requested !== planId ? PLANS[requested] : null;

  const monitorUsage = usage(await countMonitors(organization.id), plan.limits.monitors);
  const seatUsage = usage(await countSeats(organization.id), plan.limits.seats);

  const mailto = (target: PlanId) =>
    `mailto:${siteConfig.salesEmail}?subject=${encodeURIComponent(
      `Plan change for ${organization.name}: ${PLANS[target].name}`,
    )}&body=${encodeURIComponent(
      `Hi Relaywatch team,\n\nWe'd like to move ${organization.name} (workspace "${organization.slug}") from ${plan.name} to ${PLANS[target].name}.\n\nThanks,\n${user.name ?? user.email}`,
    )}`;

  return (
    <div className="space-y-8">
      <Card className="p-6">
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div>
            <p className="text-xs font-medium tracking-wide text-zinc-500 uppercase">Current plan</p>
            <h2 className="mt-1 text-2xl font-semibold text-zinc-900">{plan.name}</h2>
            <p className="mt-1 text-sm text-zinc-500">{plan.tagline}</p>
          </div>
          <dl className="grid min-w-64 flex-1 gap-4 sm:max-w-md sm:grid-cols-2">
            <UsageMeter label="Monitors" {...monitorUsage} />
            <UsageMeter label="Seats" {...seatUsage} />
            <div className="text-sm sm:col-span-2">
              <dt className="text-zinc-500">Fastest check interval</dt>
              <dd className="font-medium text-zinc-900">Every {formatInterval(plan.limits.minIntervalSeconds)}</dd>
            </div>
          </dl>
        </div>
      </Card>

      {requestedPlan && (
        <Card className="border-brand-200 p-6">
          <h3 className="font-semibold text-zinc-900">Contact us to upgrade to {requestedPlan.name}</h3>
          <p className="mt-2 max-w-2xl text-sm text-zinc-600">
            Plan changes are handled by the Relaywatch team. Send us a note and we&apos;ll move{" "}
            <span className="font-medium text-zinc-900">{organization.name}</span> to {requestedPlan.name}, usually
            within one business day. Your monitors and history stay exactly as they are.
          </p>
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <a href={mailto(requestedPlan.id)} className={buttonClasses("primary")}>
              Email {siteConfig.salesEmail}
            </a>
            <Link href="/settings/plan" className={buttonClasses("ghost")}>
              Not now
            </Link>
          </div>
        </Card>
      )}

      <div>
        <h3 className="mb-6 text-sm font-semibold text-zinc-900">Compare plans</h3>
        <PlanCards
          currentPlan={planId}
          renderAction={(id) => {
            const rank = PLAN_ORDER.indexOf(id) - PLAN_ORDER.indexOf(planId);
            if (rank === 0) {
              return (
                <span className={buttonClasses("secondary", "w-full")} aria-disabled>
                  Your current plan
                </span>
              );
            }
            return (
              <Link
                href={`/settings/plan?plan=${id}`}
                className={buttonClasses(rank > 0 ? "primary" : "secondary", "w-full")}
              >
                {rank > 0 ? `Upgrade to ${PLANS[id].name}` : `Switch to ${PLANS[id].name}`}
              </Link>
            );
          }}
        />
      </div>
    </div>
  );
}

function UsageMeter({ label, used, limit, percent, atLimit }: ReturnType<typeof usage> & { label: string }) {
  return (
    <div className="text-sm">
      <dt className="flex justify-between text-zinc-500">
        <span>{label}</span>
        <span className={atLimit ? "font-medium text-amber-700" : "text-zinc-700"}>
          {used} / {limit}
        </span>
      </dt>
      <dd className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-zinc-100">
        <div
          className={atLimit ? "h-full rounded-full bg-amber-500" : "h-full rounded-full bg-brand-600"}
          style={{ width: `${percent}%` }}
        />
      </dd>
    </div>
  );
}
