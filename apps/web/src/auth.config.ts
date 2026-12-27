import PostgresAdapter from "@auth/pg-adapter";
import type { NextAuthConfig } from "next-auth";
import type { Adapter, AdapterSession } from "next-auth/adapters";
import type { Provider } from "next-auth/providers";
import Nodemailer from "next-auth/providers/nodemailer";

import type { UserRole } from "@/lib/authz";
import { getPool } from "@/lib/db";
import { ensureUserOrg, syncBootstrapAdmin } from "@/lib/data/orgs";
import { revokePlaygroundKeys } from "@/lib/data/playground";
import { normalizeSigninIdentifier } from "@/lib/signin-email";
import { enforceSigninLimit, handledNow } from "@/lib/signin-send";

// The Auth.js configuration, apart from `NextAuth(...)` itself (src/auth.ts), so tests can
// build it without the Next.js runtime.

type Env = Record<string, string | undefined>;

function magicLink(env: Env): Provider {
  // Local dev: EMAIL_SERVER=smtp://localhost:1025 (Mailpit).
  const mail = {
    server: env.EMAIL_SERVER ?? "smtp://localhost:1025",
    // No default name: the sender is EMAIL_FROM (`<name> <no-reply@<domain>>` in production).
    from: env.EMAIL_FROM ?? "no-reply@localhost",
    maxAge: 15 * 60,
  };
  const send = Nodemailer(mail).sendVerificationRequest;
  return Nodemailer({
    ...mail,
    // Accepts only what the sign-in form accepts (src/lib/signin-email.ts), and throws on
    // anything else before Auth.js reads the database, counts the limit or calls
    // nodemailer. In place of @auth/core's defaultNormalizer, which has no length limit and
    // passes strings that nodemailer's address parser handles slowly or reads as a display
    // name.
    normalizeIdentifier: normalizeSigninIdentifier,
    // Every magic-link email Auth.js sends passes the per-email and per-IP limit first
    // (src/lib/signin-send.ts): the sign-in form and POST /api/auth/signin/nodemailer.
    sendVerificationRequest(params) {
      return handledNow(
        (async () => {
          await enforceSigninLimit(params.identifier, params.request.headers);
          await send(params);
        })(),
      );
    },
  });
}

/**
 * @auth/pg-adapter, except that deleteSession returns the deleted session (pg-adapter's
 * returns nothing), so Auth.js's `events.signOut` knows whose session ended.
 */
function adapter(): Adapter {
  const pool = getPool();
  return {
    ...PostgresAdapter(pool),
    async deleteSession(sessionToken) {
      const r = await pool.query<AdapterSession>(
        `DELETE FROM sessions WHERE "sessionToken" = $1 RETURNING "sessionToken", "userId", expires`,
        [sessionToken],
      );
      return r.rows[0] ?? null;
    },
  };
}

/** The only sign-in method is the email link (magic link). */
function providers(env: Env): Provider[] {
  return [magicLink(env)];
}

export function authConfig(env: Env = process.env): NextAuthConfig {
  return {
    adapter: adapter(),
    providers: providers(env),
    session: { strategy: "database", maxAge: 30 * 24 * 3600, updateAge: 24 * 3600 },
    trustHost: true,
    pages: { signIn: "/signin", verifyRequest: "/signin/check-email", error: "/signin" },
    callbacks: {
      session({ session, user }) {
        // Only the id is trusted from here; role and org are re-read per request
        // (src/lib/session.ts). Role is exposed for display.
        // F32: return only the fields clients need. Do NOT spread session (which
        // includes sessionToken) or session.user (which may include extra DB columns).
        const role: UserRole = (user as { role?: string }).role === "admin" ? "admin" : "user";
        return {
          expires: session.expires,
          user: { id: user.id, email: user.email, name: session.user?.name, image: session.user?.image, role },
        };
      },
    },
    events: {
      // First sign-in: the user's org, pending approval (contracts §4).
      async createUser({ user }) {
        if (user.id) await ensureUserOrg(user.id);
      },
      async signIn({ user }) {
        if (!user.id) return;
        await ensureUserOrg(user.id); // also repairs a user whose createUser event failed
        await syncBootstrapAdmin(user.id); // LOOM_ADMIN_EMAILS: only with LOOM_ENV=dev
      },
      // Every sign-out (the app's button and Auth.js's own POST /api/auth/signout) revokes
      // the user's playground keys.
      async signOut(message) {
        const userId = "session" in message ? message.session?.userId : undefined;
        if (userId) await revokePlaygroundKeys(userId);
      },
    },
  };
}
