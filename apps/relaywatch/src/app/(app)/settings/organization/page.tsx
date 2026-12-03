import type { Metadata } from "next";
import { Card } from "@/components/ui";
import { canManageOrganization, requireSession } from "@/lib/auth";
import { OrganizationForm } from "./organization-form";

export const metadata: Metadata = { title: "Organization settings" };

export default async function OrganizationSettingsPage() {
  const session = await requireSession();
  const org = session.organization;

  return (
    <div className="grid gap-8 lg:grid-cols-3">
      <div>
        <h2 className="text-sm font-semibold text-zinc-900">Company profile</h2>
        <p className="mt-1 text-sm text-zinc-500">
          Your organization&apos;s name and company address. The name appears across the dashboard and in alert
          emails.
        </p>
      </div>
      <Card className="p-6 lg:col-span-2">
        <OrganizationForm
          canEdit={canManageOrganization(session)}
          defaults={{
            name: org.name,
            addressLine1: org.addressLine1 ?? "",
            addressLine2: org.addressLine2 ?? "",
            city: org.city ?? "",
            state: org.state ?? "",
            postalCode: org.postalCode ?? "",
            country: org.country,
          }}
        />
      </Card>
    </div>
  );
}
