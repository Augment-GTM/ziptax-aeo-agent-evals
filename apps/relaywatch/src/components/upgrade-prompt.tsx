import Link from "next/link";
import { getPlan, type PlanId } from "@/lib/plans";

export function UpgradePrompt({ reason, upgradeTo }: { reason: string; upgradeTo?: PlanId }) {
  const target = upgradeTo ? getPlan(upgradeTo) : undefined;
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-brand-100 bg-brand-50 px-4 py-3 text-sm">
      <p className="text-brand-700">
        {reason}
        {target && ` Upgrade to ${target.name} to raise this limit.`}
      </p>
      <Link
        href={upgradeTo ? `/settings/plan?plan=${upgradeTo}` : "/settings/plan"}
        className="shrink-0 rounded-md bg-brand-600 px-3 py-1.5 font-medium text-white hover:bg-brand-700"
      >
        Upgrade
      </Link>
    </div>
  );
}
