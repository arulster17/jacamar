import Link from "next/link";

import { accountEmail, accountGroup, AppFrame, AppHeader, appMain, headerLink } from "@/components/app-frame";
import { NavLinks } from "@/components/nav";
import { SignOutButton } from "@/components/sign-out";
import { brandName } from "@/lib/brand";
import { requireActiveOrg } from "@/lib/session";

const LINKS = [
  { href: "/dashboard", label: "Overview" },
  { href: "/dashboard/playground", label: "Playground" },
  { href: "/dashboard/keys", label: "API keys" },
  { href: "/dashboard/usage", label: "Usage" },
  { href: "/dashboard/billing", label: "Billing" },
  { href: "/dashboard/models", label: "Models" },
];

export default async function DashboardLayout({ children }: LayoutProps<"/dashboard">) {
  const ctx = await requireActiveOrg();
  return (
    <AppFrame>
      <AppHeader logoHref="/dashboard" logoText={brandName() ?? "Dashboard"} nav={<NavLinks links={LINKS} />}>
        <div className={accountGroup}>
          {ctx.userRole === "admin" ? (
            <Link href="/admin" className={headerLink}>
              Admin
            </Link>
          ) : null}
          <span title={`${ctx.email} (${ctx.orgName})`} className={accountEmail}>
            {ctx.email}
          </span>
          <SignOutButton />
        </div>
      </AppHeader>
      <main className={appMain}>{children}</main>
    </AppFrame>
  );
}
