import { describe, expect, it } from "vitest";

import { authConfig } from "@/auth.config";

// Sign-in is by email link only (the owner dropped Google sign-in, 2026-12-20): no other
// provider is configured, whatever the environment holds.
describe("sign-in providers", () => {
  const ids = (env: Record<string, string>) =>
    authConfig(env).providers.map((p) => (typeof p === "function" ? p() : p).id);

  it("is the email link only", () => {
    expect(ids({})).toEqual(["nodemailer"]);
  });

  it("adds no other provider when old OAuth variables are still set", () => {
    expect(ids({ AUTH_GOOGLE_ID: "id", AUTH_GOOGLE_SECRET: "secret", LOOM_GOOGLE_EMAIL_LINKING: "true" })).toEqual([
      "nodemailer",
    ]);
  });
});

// F32: the session callback must not leak the raw session token or any extra fields.
describe("session callback does not leak the session token", () => {
  it("returns only user and expires, with no session token anywhere", () => {
    const config = authConfig({});
    const cb = config.callbacks!.session!;
    // Fake session object with a sessionToken field (Auth.js puts it there internally).
    const fakeSession = {
      sessionToken: "secret-token-abc",
      expires: new Date("2027-01-01").toISOString(),
      user: {
        id: "user-1",
        email: "alice@example.com",
        name: "Alice",
        image: "https://example.com/alice.png",
        extraDangerous: "should-not-appear",
      },
    };
    const fakeUser = { id: "user-1", email: "alice@example.com", role: "user" };
    // The callback signature in Auth.js: { session, user }. Cast to satisfy the type.
    const args = { session: fakeSession, user: fakeUser, token: {}, trigger: "update" as const, newSession: undefined };
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    const result = cb(args as any) as Record<string, unknown>;
    const json = JSON.stringify(result);

    // 1. The raw session token must not appear anywhere in the result.
    expect(json).not.toContain("secret-token-abc");

    // 2. Top-level keys are exactly 'user' and 'expires'.
    expect(Object.keys(result).sort()).toEqual(["expires", "user"]);

    // 3. The user keys are exactly id, email, name, image, role.
    expect(Object.keys(result.user as Record<string, unknown>).sort()).toEqual(["email", "id", "image", "name", "role"]);
  });
});
