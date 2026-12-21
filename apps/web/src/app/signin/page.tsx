import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { auth } from "@/auth";
import { AppFrame, AppHeader } from "@/components/app-frame";
import { Card } from "@/components/ui";
import { brandName } from "@/lib/brand";

import { EmailForm } from "./email-form";

export const metadata: Metadata = { title: "Sign in" };

const ERRORS: Record<string, string> = {
  Verification: "That sign-in link has expired or was already used. Ask for a new one.",
  AccessDenied: "Sign-in was refused.",
  Configuration: "Sign-in is not configured correctly. Tell an administrator.",
};

export default async function SignInPage(props: PageProps<"/signin">) {
  if ((await auth())?.user) redirect("/dashboard");
  const { error } = await props.searchParams;
  const message = typeof error === "string" ? (ERRORS[error] ?? "Sign-in failed. Try again.") : null;

  const brand = brandName();
  return (
    <AppFrame>
      <AppHeader logoHref="/" logoText={brand} logoLabel={brand ? undefined : "Home"} />
      <main className="mx-auto flex min-h-[calc(100vh-73px)] w-full max-w-[26.5rem] flex-col justify-center px-5 py-12">
        <h1 className="font-display text-[32px] font-bold leading-tight tracking-[-0.02em]">{brand ?? "Sign in"}</h1>
        <p className="mt-2 text-sm text-home-muted">
          Sign in or create an account. New accounts are reviewed by a person before they can make API calls; approved
          accounts start with $5 of free credit.
        </p>
        <Card className="mt-6 space-y-4">
          {message ? (
            <p className="rounded-[3px] bg-home-danger/10 px-3 py-2 text-sm text-home-danger ring-1 ring-home-danger/40 ring-inset">
              {message}
            </p>
          ) : null}
          <EmailForm />
        </Card>
      </main>
    </AppFrame>
  );
}
