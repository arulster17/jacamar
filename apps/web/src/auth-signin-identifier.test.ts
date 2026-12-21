// Auth.js's own endpoint, POST /api/auth/signin/nodemailer, with the app's real provider
// config (src/auth.config.ts) driven through @auth/core's `Auth`, as next-auth's route
// handler reaches it. The database pool and the send limit are fakes: a rejected address
// must reach neither, nor nodemailer. The checks of the address itself:
// src/lib/signin-email.test.ts.

import { Auth, setEnvDefaults, skipCSRFCheck, type AuthConfig } from "@auth/core";
import { beforeEach, describe, expect, it, vi } from "vitest";

const db = vi.hoisted(() => ({ query: vi.fn() }));
const limit = vi.hoisted(() => ({ enforce: vi.fn() }));

vi.mock("@/lib/db", () => ({ getPool: () => db }));
vi.mock("@/lib/signin-send", async (orig) => ({
  ...(await orig<typeof import("@/lib/signin-send")>()),
  enforceSigninLimit: limit.enforce,
}));

const { authConfig } = await import("@/auth.config");
const { InvalidSigninEmail, normalizeSigninIdentifier } = await import("@/lib/signin-email");

const ORIGIN = "http://localhost:3000";
/** Stops a request that got past the normalizer at its first database read. */
const REACHED_DB = new Error("the test's database was reached");

function nodemailerOptions() {
  const p = authConfig({}).providers[0];
  const provider = typeof p === "function" ? p() : p;
  return { provider, options: (provider as { options?: Record<string, unknown> }).options ?? {} };
}

async function postSignin(email: string) {
  const logged: unknown[] = [];
  const config = {
    ...(authConfig({}) as unknown as AuthConfig),
    secret: "test-secret-for-the-identifier-check",
    basePath: "/api/auth",
    logger: { error: (e: unknown) => logged.push(e), warn: () => {}, debug: () => {} },
  };
  setEnvDefaults({}, config, true);
  const res = await Auth(
    new Request(`${ORIGIN}/api/auth/signin/nodemailer`, {
      method: "POST",
      headers: { "content-type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({ email, callbackUrl: `${ORIGIN}/dashboard` }),
    }),
    { ...config, skipCSRFCheck },
  );
  return { location: res.headers.get("location") ?? "", logged };
}

describe("the Nodemailer provider's normalizeIdentifier", () => {
  beforeEach(() => {
    db.query.mockReset().mockRejectedValue(REACHED_DB);
    limit.enforce.mockReset();
  });

  it("is the shared sign-in address check (removing it fails here)", () => {
    const { provider, options } = nodemailerOptions();
    expect(provider.id).toBe("nodemailer");
    expect(options.normalizeIdentifier).toBe(normalizeSigninIdentifier);
  });

  it.each([
    "a.".repeat(40000) + " b@x y",
    "a,".repeat(80000) + "b@x.com",
    "free prize at evil.example <victim@victim.com>",
    "u@a.com(x)b.com",
    "a,b@victim.com",
    "alice@example.com\r\nbcc: x@evil.com",
  ])("refuses a bad address before the database, the limit and the send (%#)", async (email) => {
    const { location, logged } = await postSignin(email);
    expect(new URL(location).pathname).toBe("/signin");
    expect(new URL(location).searchParams.get("error")).toBe("AccessDenied");
    expect(db.query).not.toHaveBeenCalled();
    expect(limit.enforce).not.toHaveBeenCalled();
    expect(logged).toHaveLength(1);
    expect(logged[0]).toBeInstanceOf(InvalidSigninEmail);
  });

  it("lets an ordinary address through, trimmed and lowercased, to the user lookup", async () => {
    const { logged } = await postSignin("  Alice@Example.COM ");
    // The first query is the adapter's getUserByEmail, with the normalized address.
    expect(db.query).toHaveBeenCalledTimes(1);
    expect(db.query.mock.calls[0][1]).toEqual(["alice@example.com"]);
    // What stopped it is the fake database (Auth.js logs the adapter's error), not the check.
    expect(logged.some((e) => e instanceof InvalidSigninEmail)).toBe(false);
    expect(logged.some((e) => (e as { cause?: { err?: unknown } }).cause?.err === REACHED_DB)).toBe(true);
  });
});
