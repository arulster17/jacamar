// The sign-in address check shared by the sign-in form and the Nodemailer provider's
// normalizeIdentifier (src/lib/signin-email.ts). The attack strings are the ones measured
// against nodemailer 8.0.11's address parser (GHSA-v53p-9fqp-m79j, GHSA-2x7j-588g-ccc2)
// and the display-name and misrouting shapes that @auth/core's defaultNormalizer lets
// through. That the provider really carries this normalizer, and that Auth.js runs it
// before anything else: src/auth-signin-identifier.test.ts.

import { afterEach, describe, expect, it, vi } from "vitest";
import { z } from "zod";

import {
  InvalidSigninEmail,
  MAX_SIGNIN_EMAIL_LENGTH,
  normalizeSigninIdentifier,
  parseSigninEmail,
  signinEmailSchema,
} from "@/lib/signin-email";

/** The sign-in form's check before this change (src/app/actions.ts), rebuilt here: the
 * shared function must accept exactly what it accepted. */
const formCheckBefore = z.email().max(254);
const acceptedBefore = (s: string) => formCheckBefore.safeParse(s.trim()).success;

const DOMAIN = "@example.com";
const ofLength = (n: number) => "a".repeat(n - DOMAIN.length) + DOMAIN;

const VALID = [
  "alice@example.com",
  "first.last+tag@sub.example.co.uk",
  "o'brien@example.com",
  "user_1-x@example.io",
  // The shapes the test suites and acceptance drivers sign in with.
  "user-1a2b3c4d@example.com",
  "admin@m1.test",
  "member-a1b2c3@m3-acceptance.test",
  "m4-8b@m4-acceptance.test",
];

const ATTACKS: Record<string, string> = {
  "GHSA-v53p shape, 80 KB": "a.".repeat(40000) + " b@x y",
  "GHSA-2x7j shape, a long comma list before the @": "a,".repeat(80000) + "b@x.com",
  "the same with semicolons": "a;".repeat(80000) + "b@x.com",
  "free text in the To display name": "free prize at evil.example <victim@victim.com>",
  "a comment glued onto the domain": "u@a.com(x)b.com",
  "a comment before the local part": "(a)victim@victim.com",
  "angle brackets": "<attacker@evil.com>victim",
  "a group": "g: attacker@evil.com;",
  "a comma before the @": "a,b@victim.com",
  "a quoted local part": '"attacker@evil.com"@victim.com',
  "a quoted local part with a space": '"a b"@example.com',
  "two @": "attacker@evil.com@victim.com",
  "two @, short": "a@b@c.com",
  "CR/LF and a header": "victim@victim.com\r\nbcc: x@evil.com",
  "a space inside": "al ice@example.com",
  "a fullwidth @ (NFKC folds it to @)": "alice\uFF20example.com",
  "fullwidth letters (NFKC folds them)": "\uFF41lice@example.com",
  "a soft hyphen in the domain": "alice@exa\u00ADmple.com",
  "no top-level domain": "alice@localhost",
  "no @": "not-an-email",
  "empty": "",
  "spaces only": "   ",
  "255 characters": ofLength(255),
};

afterEach(() => {
  vi.restoreAllMocks();
});

describe("parseSigninEmail and normalizeSigninIdentifier", () => {
  it("keeps 254 as the limit, the form's limit before this change", () => {
    expect(MAX_SIGNIN_EMAIL_LENGTH).toBe(254);
  });

  it.each(VALID)("accepts %s, trimmed and lowercased as Auth.js's default did", (addr) => {
    expect(parseSigninEmail(addr)).toBe(addr);
    expect(normalizeSigninIdentifier(addr)).toBe(addr.toLowerCase());
    // The default normalizer's NFKC step changes nothing on an accepted address.
    expect(normalizeSigninIdentifier(addr)).toBe(addr.normalize("NFKC").toLowerCase().trim());
  });

  it("trims surrounding spaces and lowercases upper case, as the form and the default did", () => {
    expect(parseSigninEmail("  Alice@Example.COM \t\n")).toBe("Alice@Example.COM");
    expect(normalizeSigninIdentifier("  Alice@Example.COM \t\n")).toBe("alice@example.com");
  });

  it("accepts 254 characters, also with spaces around them, and rejects 255", () => {
    const max = ofLength(254);
    expect(max).toHaveLength(254);
    expect(normalizeSigninIdentifier(max)).toBe(max);
    expect(normalizeSigninIdentifier(`   ${max}   `)).toBe(max);
    expect(parseSigninEmail(ofLength(255))).toBeNull();
    expect(() => normalizeSigninIdentifier(ofLength(255))).toThrow(InvalidSigninEmail);
  });

  it.each(Object.entries(ATTACKS))("rejects %s", (_name, s) => {
    expect(parseSigninEmail(s)).toBeNull();
    expect(() => normalizeSigninIdentifier(s)).toThrow(InvalidSigninEmail);
  });

  it.each([undefined, null, 0, 123, true, ["alice@example.com"], { email: "alice@example.com" }])(
    "rejects the non-string %j",
    (v) => {
      expect(parseSigninEmail(v)).toBeNull();
      expect(() => normalizeSigninIdentifier(v)).toThrow(InvalidSigninEmail);
    },
  );

  it("accepts exactly what the form's check accepted before this change", () => {
    const cases = [...VALID, ...Object.values(ATTACKS), "  Alice@Example.COM  ", ofLength(254), ` ${ofLength(254)} `];
    for (const s of cases) expect(parseSigninEmail(s) !== null, JSON.stringify(s.slice(0, 60))).toBe(acceptedBefore(s));
  });

  it("throws an error that names no address", () => {
    const s = ATTACKS["free text in the To display name"];
    let err: unknown;
    try {
      normalizeSigninIdentifier(s);
    } catch (e) {
      err = e;
    }
    expect(err).toBeInstanceOf(InvalidSigninEmail);
    expect(String((err as Error).message)).not.toContain("victim");
    expect(String((err as Error).message)).not.toContain("prize");
  });
});

describe("the length check runs before the schema's regex", () => {
  it.each([
    ["GHSA-v53p shape, 80 KB", ATTACKS["GHSA-v53p shape, 80 KB"]],
    ["GHSA-2x7j shape, 160 KB", ATTACKS["GHSA-2x7j shape, a long comma list before the @"]],
    ["10 MB of commas", "a,".repeat(5 * 1024 * 1024) + "b@x.com"],
    ["255 characters", ofLength(255)],
  ])("never hands %s to the schema", (_name, s) => {
    const spy = vi.spyOn(signinEmailSchema, "safeParse");
    expect(() => normalizeSigninIdentifier(s)).toThrow(InvalidSigninEmail);
    expect(spy).not.toHaveBeenCalled();
  });

  it("hands an address of 254 characters to the schema once (the control)", () => {
    const spy = vi.spyOn(signinEmailSchema, "safeParse");
    expect(normalizeSigninIdentifier(ofLength(254))).toBe(ofLength(254));
    expect(spy).toHaveBeenCalledTimes(1);
  });
});
