import { cn } from "@/lib/cn";
import { formatPlanPrice, PLAN_ORDER, PLANS, type PlanId } from "@/lib/plans";

function Check() {
  return (
    <svg viewBox="0 0 20 20" className="mt-0.5 size-4 shrink-0 text-brand-600" aria-hidden>
      <path
        fill="currentColor"
        d="M16.7 5.3a1 1 0 0 1 0 1.4l-8 8a1 1 0 0 1-1.4 0l-4-4a1 1 0 1 1 1.4-1.4L8 12.6l7.3-7.3a1 1 0 0 1 1.4 0Z"
      />
    </svg>
  );
}

/**
 * Plan comparison used on the public pricing page and in Settings > Plan.
 * `renderAction` lets each page decide what the call to action does.
 */
export function PlanCards({
  currentPlan,
  renderAction,
}: {
  currentPlan?: PlanId;
  renderAction: (planId: PlanId) => React.ReactNode;
}) {
  return (
    <div className="grid gap-6 md:grid-cols-3">
      {PLAN_ORDER.map((id) => {
        const plan = PLANS[id];
        const isCurrent = currentPlan === id;
        return (
          <div
            key={id}
            className={cn(
              "relative flex flex-col rounded-xl border bg-white p-6 shadow-xs",
              plan.highlighted && !currentPlan ? "border-brand-500 ring-1 ring-brand-500" : "border-zinc-200",
              isCurrent && "border-brand-500 ring-1 ring-brand-500",
            )}
          >
            {(isCurrent || (plan.highlighted && !currentPlan)) && (
              <span className="absolute -top-3 left-6 rounded-full bg-brand-600 px-2.5 py-0.5 text-xs font-medium text-white">
                {isCurrent ? "Current plan" : "Most popular"}
              </span>
            )}
            <h3 className="text-base font-semibold text-zinc-900">{plan.name}</h3>
            <p className="mt-1 text-sm text-zinc-500">{plan.tagline}</p>
            <p className="mt-5 flex items-baseline gap-1">
              <span className="text-4xl font-semibold tracking-tight text-zinc-900">{formatPlanPrice(plan)}</span>
              <span className="text-sm text-zinc-500">/ month</span>
            </p>
            <ul className="mt-6 flex-1 space-y-2.5 text-sm text-zinc-700">
              {plan.features.map((f) => (
                <li key={f} className="flex gap-2">
                  <Check />
                  {f}
                </li>
              ))}
            </ul>
            <div className="mt-8">{renderAction(id)}</div>
          </div>
        );
      })}
    </div>
  );
}
