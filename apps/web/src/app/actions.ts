"use server";

import { AuthError } from "next-auth";
import { redirect } from "next/navigation";

import { signIn, signOut } from "@/auth";
import { revokePlaygroundKeys } from "@/lib/data/playground";
import { sessionUserId } from "@/lib/session";
import { parseSigninEmail } from "@/lib/signin-email";
import { SigninLimitExceeded } from "@/lib/signin-send";

export type SignInState = { error?: string } | undefined;

export async function signInWithEmail(_prev: SignInState, form: FormData): Promise<SignInState> {
  // The same check as the Nodemailer provider's normalizeIdentifier (src/lib/signin-email.ts),
  // which Auth.js runs again on this address and on every direct POST to its own endpoint.
  const email = parseSigninEmail(String(form.get("email") ?? ""));
  if (email === null) return { error: "Enter a valid email address." };
  try {
    // The per-email and per-IP limit is checked where Auth.js sends (src/lib/signin-send.ts),
    // which counts this send; over the limit it throws SigninLimitExceeded and sends nothing.
    await signIn("nodemailer", { email, redirectTo: "/dashboard" });
  } catch (e) {
    // signIn ends with a redirect to the check-email page, which is thrown; let it through.
    if (e instanceof SigninLimitExceeded) return { error: "Too many sign-in emails. Try again in a few minutes." };
    if (e instanceof AuthError) return { error: "We could not send the sign-in email. Try again in a minute." };
    throw e;
  }
  return undefined;
}

/** Signing out also revokes the user's playground keys. */
export async function signOutAction(): Promise<void> {
  const userId = await sessionUserId();
  if (userId) await revokePlaygroundKeys(userId);
  await signOut({ redirect: false });
  redirect("/signin");
}
