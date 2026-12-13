import { afterEach, describe, expect, it } from "vitest";

import { signupPromoLabel, signupPromoMicros } from "./billing-settings";

const saved = process.env.LOOM_SIGNUP_PROMO_MICROS;
afterEach(() => {
  if (saved === undefined) delete process.env.LOOM_SIGNUP_PROMO_MICROS;
  else process.env.LOOM_SIGNUP_PROMO_MICROS = saved;
});

describe("signup promo", () => {
  it("defaults to $5 when unset or not a whole number of micros", () => {
    for (const v of [undefined, "", "abc", "-1", "1.5"]) {
      if (v === undefined) delete process.env.LOOM_SIGNUP_PROMO_MICROS;
      else process.env.LOOM_SIGNUP_PROMO_MICROS = v;
      expect(signupPromoMicros(), String(v)).toBe(5_000_000n);
      expect(signupPromoLabel(), String(v)).toBe("$5");
    }
  });

  it("follows LOOM_SIGNUP_PROMO_MICROS, with cents only when the amount has them", () => {
    process.env.LOOM_SIGNUP_PROMO_MICROS = "10000000";
    expect(signupPromoMicros()).toBe(10_000_000n);
    expect(signupPromoLabel()).toBe("$10");
    process.env.LOOM_SIGNUP_PROMO_MICROS = "2500000";
    expect(signupPromoLabel()).toBe("$2.50");
  });
});
