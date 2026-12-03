import { NavLink } from "@/components/nav-link";
import { PageHeader } from "@/components/ui";

export default function SettingsLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <PageHeader title="Settings" description="Manage your workspace, plan and team." />
      <nav className="mb-8 flex gap-6 border-b border-zinc-200">
        <NavLink href="/settings/organization" variant="tab">
          Organization
        </NavLink>
        <NavLink href="/settings/plan" variant="tab">
          Plan
        </NavLink>
        <NavLink href="/settings/team" variant="tab">
          Team
        </NavLink>
      </nav>
      {children}
    </>
  );
}
