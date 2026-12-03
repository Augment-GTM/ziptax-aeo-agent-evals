import type { Metadata } from "next";
import { PlanCards } from "@/components/plan-cards";
import { buttonClasses, ButtonLink } from "@/components/ui";
import { siteConfig } from "@/lib/config";
import { shortInterval } from "@/lib/limits";
import { PLAN_ORDER, PLANS } from "@/lib/plans";

export const metadata: Metadata = { title: "Pricing" };

const faqs = [
  {
    q: "What counts as a monitor?",
    a: "One URL checked on a schedule. Paused monitors still count toward your plan limit.",
  },
  {
    q: "What happens when I hit a limit?",
    a: "Existing monitors keep running. You just won't be able to add more until you remove one or move up a plan.",
  },
  {
    q: "Can I change plans later?",
    a: "Yes. Get in touch and we'll move your workspace to a different plan, usually within one business day.",
  },
];

export default function PricingPage() {
  return (
    <div className="mx-auto max-w-6xl px-6 py-20">
      <div className="mx-auto max-w-2xl text-center">
        <h1 className="text-4xl font-semibold tracking-tight text-zinc-900">Pricing</h1>
        <p className="mt-4 text-lg text-zinc-600">
          Straightforward monthly plans, priced in US dollars. Start free and upgrade when you outgrow it.
        </p>
      </div>

      <div className="mt-14">
        <PlanCards
          renderAction={(id) =>
            id === "free" ? (
              <ButtonLink href="/login" variant="secondary" className="w-full">
                Get started
              </ButtonLink>
            ) : (
              <a
                href={`mailto:${siteConfig.salesEmail}?subject=${encodeURIComponent(`Relaywatch ${PLANS[id].name} plan`)}`}
                className={buttonClasses(PLANS[id].highlighted ? "primary" : "secondary", "w-full")}
              >
                Talk to us
              </a>
            )
          }
        />
      </div>

      <div className="mt-20 overflow-x-auto">
        <table className="w-full min-w-[520px] text-left text-sm">
          <thead>
            <tr className="border-b border-zinc-200 text-zinc-500">
              <th className="py-3 pr-4 font-medium">Limits</th>
              {PLAN_ORDER.map((id) => (
                <th key={id} className="px-4 py-3 font-medium text-zinc-900">
                  {PLANS[id].name}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-zinc-100 text-zinc-700">
            <LimitRow label="Monitors" values={PLAN_ORDER.map((id) => PLANS[id].limits.monitors)} />
            <LimitRow
              label="Fastest check interval"
              values={PLAN_ORDER.map((id) => shortInterval(PLANS[id].limits.minIntervalSeconds))}
            />
            <LimitRow label="Seats" values={PLAN_ORDER.map((id) => PLANS[id].limits.seats)} />
            <LimitRow label="Check history" values={PLAN_ORDER.map((id) => `${PLANS[id].limits.historyDays} days`)} />
          </tbody>
        </table>
      </div>

      <div className="mx-auto mt-20 max-w-3xl">
        <h2 className="text-xl font-semibold text-zinc-900">Questions</h2>
        <dl className="mt-6 space-y-6">
          {faqs.map((f) => (
            <div key={f.q}>
              <dt className="font-medium text-zinc-900">{f.q}</dt>
              <dd className="mt-1 text-sm text-zinc-600">{f.a}</dd>
            </div>
          ))}
        </dl>
      </div>
    </div>
  );
}

function LimitRow({ label, values }: { label: string; values: (string | number)[] }) {
  return (
    <tr>
      <td className="py-3 pr-4 text-zinc-500">{label}</td>
      {values.map((v, i) => (
        <td key={i} className="px-4 py-3 tabular-nums">
          {v}
        </td>
      ))}
    </tr>
  );
}
