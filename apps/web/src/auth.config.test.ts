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
