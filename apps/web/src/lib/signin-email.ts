// The one check of a sign-in email address, shared by both ways in to a magic-link send:
// the sign-in form's server action (signInWithEmail, src/app/actions.ts) and Auth.js's own
// endpoint, POST /api/auth/signin/nodemailer, through the Nodemailer provider's
// `normalizeIdentifier` (src/auth.config.ts). Without the second, that endpoint ran only
// @auth/core's defaultNormalizer, which has no length limit and lets spaces, commas,
// parentheses and angle brackets through to nodemailer's address parser: slow, quadratic
// parsing of long strings (GHSA-v53p-9fqp-m79j, GHSA-2x7j-588g-ccc2) and outsider text in
// the To header's display name.
//
// `@auth/core/errors` rather than "next-auth" for the error class: next-auth's entry needs
// the Next.js bundler, and this module is part of the Auth.js config (as signin-send.ts).
import { AccessDenied } from "@auth/core/errors";
import { z } from "zod";

/**
 * 254: the longest address that fits SMTP's forward-path (RFC 5321 §4.5.3.1.3, 256
 * octets including the angle brackets). It was already the sign-in form's limit; it is
 * also the bound that keeps outsider strings away from nodemailer's parser.
 */
export const MAX_SIGNIN_EMAIL_LENGTH = 254;

/** zod's own address format (ASCII only) plus the length limit. */
export const signinEmailSchema = z.email().max(MAX_SIGNIN_EMAIL_LENGTH);

/**
 * The address as the sign-in form accepts it: trimmed, then checked with
 * `signinEmailSchema`; null for anything else (a non-string included). The length is
 * checked before the schema's regex runs, so a huge string costs one trim and one
 * comparison. The case is left as typed (Auth.js lowercases it; see
 * `normalizeSigninIdentifier`).
 */
export function parseSigninEmail(input: unknown): string | null {
  if (typeof input !== "string") return null;
  const trimmed = input.trim();
  if (trimmed.length > MAX_SIGNIN_EMAIL_LENGTH) return null;
  const parsed = signinEmailSchema.safeParse(trimmed);
  return parsed.success ? parsed.data : null;
}

/**
 * A sign-in address that is not one the sign-in form accepts. An AccessDenied, so Auth.js
 * treats it as client-safe: its own endpoint redirects to the sign-in page with
 * `?error=AccessDenied`, not `?error=Configuration`. The message never holds the address.
 */
export class InvalidSigninEmail extends AccessDenied {}

/**
 * The Nodemailer provider's `normalizeIdentifier`. @auth/core's sendToken
 * (lib/actions/signin/send-token.js, 0.41.x) calls it first, before the user lookup, the
 * signIn callback, the per-email and per-IP limit and nodemailer. A valid address comes
 * back trimmed and lowercased, as @auth/core's defaultNormalizer returned it (its NFKC
 * step changes nothing on the ASCII-only addresses the schema accepts). Anything else
 * throws InvalidSigninEmail.
 */
export function normalizeSigninIdentifier(identifier: unknown): string {
  const email = parseSigninEmail(identifier);
  if (email === null) throw new InvalidSigninEmail("invalid sign-in email address");
  return email.toLowerCase();
}
