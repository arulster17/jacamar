import type { Metadata } from "next";
import Link from "next/link";

import { AppFrame, AppHeader } from "@/components/app-frame";
import { link } from "@/components/ui";
import { brandName } from "@/lib/brand";

export const metadata: Metadata = { title: "Check your email" };

export default function CheckEmailPage() {
  const brand = brandName();
  return (
    <AppFrame>
      <AppHeader logoHref="/" logoText={brand} logoLabel={brand ? undefined : "Home"} />
      <main className="mx-auto flex min-h-[calc(100vh-73px)] w-full max-w-[26.5rem] flex-col justify-center px-5 py-12">
        <h1 className="font-display text-[32px] font-bold leading-tight tracking-[-0.02em]">Check your email</h1>
        <p className="mt-2 text-sm text-home-muted">
          We sent you a sign-in link. It works once and expires in 15 minutes. You can close this tab.
        </p>
        <Link href="/signin" className={`mt-6 self-start text-sm ${link}`}>
          Use a different email
        </Link>
      </main>
    </AppFrame>
  );
}
