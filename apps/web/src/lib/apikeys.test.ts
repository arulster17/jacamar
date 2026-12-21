import { describe, expect, it } from "vitest";

import { assembleApiKey, generateApiKey, hashApiKey, InvalidApiKey, isWellFormed, KEY_LEN, keyPrefix } from "./apikeys";
import { derivePlaygroundSecret, playgroundServerSecret } from "./playground-key";

// The SHA-256 of each ASCII key, as services/platform_common's loom_platform.apikeys.hash_api_key
// computes it (hashlib.sha256(key.encode("ascii"))); computed with
// python3 -c 'import hashlib; print(hashlib.sha256(b"<key>").hexdigest())'.
const VECTORS = [
  {
    key: "jac_sk_AbCdEf012345_0123456789abcdefghijABCDEFGHIJklmnopqrst",
    prefix: "jac_sk_AbCdEf012345",
    sha256: "81fa3541d80d83e026a6e3d030c62b5fc366b366621b737443fdb39aa4216245",
  },
  {
    key: "jac_sk_000000000000_zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz",
    prefix: "jac_sk_000000000000",
    sha256: "835c1908bf506c3da2900c00aa1a0c76fae01f28c5d2f3cf1a39565957864243",
  },
];

describe("API key hashing matches the Python implementation", () => {
  it.each(VECTORS)("$prefix", ({ key, prefix, sha256 }) => {
    expect(hashApiKey(key).toString("hex")).toBe(sha256);
    expect(keyPrefix(key)).toBe(prefix);
  });
});

describe("API key format", () => {
  it("generates 60-character base62 keys with a 19-character prefix", () => {
    expect(KEY_LEN).toBe(60);
    const seen = new Set<string>();
    for (let i = 0; i < 200; i++) {
      const k = generateApiKey();
      expect(k.plaintext).toHaveLength(KEY_LEN);
      expect(isWellFormed(k.plaintext)).toBe(true);
      expect(k.plaintext.startsWith("jac_sk_")).toBe(true);
      expect(k.prefix).toBe(k.plaintext.slice(0, 19));
      expect(k.keyHash).toHaveLength(32);
      seen.add(k.plaintext);
    }
    expect(seen.size).toBe(200);
  });

  it("refuses malformed keys before hashing", () => {
    for (const bad of [
      "",
      "jac_sk_short_x",
      "sk-0123456789",
      "jac_sk_AbCdEf012345_0123456789abcdefghijABCDEFGHIJklmnopqrs!",
      "jac_sk_AbCdEf012345_0123456789abcdefghijABCDEFGHIJklmnopqrst ",
      "JAC_SK_AbCdEf012345_0123456789abcdefghijABCDEFGHIJklmnopqrst",
      // The old tag is not accepted: a well-formed loom_sk_ key is refused (owner, 2026-12-20).
      "loom_sk_AbCdEf012345_0123456789abcdefghijABCDEFGHIJklmnopqrst",
    ]) {
      expect(isWellFormed(bad)).toBe(false);
      expect(() => hashApiKey(bad)).toThrow(InvalidApiKey);
    }
  });
});

describe("playground key derivation", () => {
  const secret = Buffer.from("test-secret");

  it("is deterministic per prefix and yields a valid key", () => {
    const prefix = "jac_sk_AbCdEf012345";
    const s1 = derivePlaygroundSecret(secret, prefix);
    expect(s1).toBe(derivePlaygroundSecret(secret, prefix));
    expect(s1).toMatch(/^[0-9A-Za-z]{40}$/);
    expect(isWellFormed(assembleApiKey(prefix, s1).plaintext)).toBe(true);
  });

  it("differs per prefix and per server secret", () => {
    const a = derivePlaygroundSecret(secret, "jac_sk_AAAAAAAAAAAA");
    expect(derivePlaygroundSecret(secret, "jac_sk_AAAAAAAAAAAB")).not.toBe(a);
    expect(derivePlaygroundSecret(Buffer.from("other"), "jac_sk_AAAAAAAAAAAA")).not.toBe(a);
  });

  it("needs a configured secret, and separates it from AUTH_SECRET", () => {
    expect(() => playgroundServerSecret({} as NodeJS.ProcessEnv)).toThrow();
    const derived = playgroundServerSecret({ AUTH_SECRET: "abc" } as unknown as NodeJS.ProcessEnv);
    expect(derived.toString("utf8")).not.toBe("abc");
    expect(playgroundServerSecret({ LOOM_PLAYGROUND_KEY_SECRET: "x", AUTH_SECRET: "abc" } as unknown as NodeJS.ProcessEnv).toString()).toBe("x");
  });
});
