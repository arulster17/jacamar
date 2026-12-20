import Link from "next/link";

import { navLink } from "@/app/_home/styles";
import { accountEmail, accountGroup, AppFrame, AppHeader, appMain } from "@/components/app-frame";
import { SignOutButton } from "@/components/sign-out";
import { brandName } from "@/lib/brand";
import { requireAdmin } from "@/lib/session";

export default async function AdminLayout({ children }: LayoutProps<"/admin">) {
  const actor = await requireAdmin();
  return (
    <AppFrame>
      <AppHeader
        logoHref="/admin"
        logoText={brandName() ? `${brandName()} admin` : "Admin"}
        nav={
          <Link href="/dashboard" className={`${navLink} text-[15px]`}>
            Dashboard
          </Link>
        }
      >
        <div className={accountGroup}>
          <span title={actor.email} className={accountEmail}>
            {actor.email}
          </span>
          <SignOutButton />
        </div>
      </AppHeader>
      <main className={appMain}>{children}</main>
    </AppFrame>
  );
}
