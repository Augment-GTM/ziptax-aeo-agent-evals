import { Logo } from "@/components/logo";
import { NavLink } from "@/components/nav-link";
import { requireSession } from "@/lib/auth";
import { getPlan, type PlanId } from "@/lib/plans";
import { logoutAction } from "../login/actions";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  const { user, organization } = await requireSession();
  const plan = getPlan(organization.plan as PlanId);

  return (
    <div className="min-h-screen">
      <header className="border-b border-zinc-200 bg-white">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between gap-4 px-6">
          <div className="flex items-center gap-6">
            <Logo href="/dashboard" />
            <nav className="flex items-center gap-1 text-sm">
              <NavLink href="/dashboard" match={["/dashboard", "/monitors"]}>
                Monitors
              </NavLink>
              <NavLink href="/settings/organization" match={["/settings"]}>
                Settings
              </NavLink>
            </nav>
          </div>
          <div className="flex items-center gap-4 text-sm">
            <div className="hidden text-right sm:block">
              <div className="font-medium text-zinc-900">{organization.name}</div>
              <div className="text-xs text-zinc-500">
                {user.name ?? user.email} · {plan.name} plan
              </div>
            </div>
            <form action={logoutAction}>
              <button type="submit" className="rounded-md px-2.5 py-1.5 text-zinc-600 hover:bg-zinc-100 hover:text-zinc-900">
                Sign out
              </button>
            </form>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-6 py-8">{children}</main>
    </div>
  );
}
