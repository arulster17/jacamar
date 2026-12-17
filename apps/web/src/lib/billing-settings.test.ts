import { readFileSync } from "node:fs";
import path from "node:path";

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

  it("shows a sub-cent amount exactly, never rounded away from what the approval posts", () => {
    process.env.LOOM_SIGNUP_PROMO_MICROS = "2505000";
    expect(signupPromoLabel()).toBe("$2.505");
    process.env.LOOM_SIGNUP_PROMO_MICROS = "1";
    expect(signupPromoLabel()).toBe("$0.000001");
  });

  it("gives no label when the credit is 0", () => {
    process.env.LOOM_SIGNUP_PROMO_MICROS = "0";
    expect(signupPromoMicros()).toBe(0n);
    expect(signupPromoLabel()).toBeNull();
  });

  // docs/phase1-contracts.md §2, LOOM_SIGNUP_PROMO_MICROS: default 5000000 ($5). The
  // approval action (src/app/admin/actions.ts) keeps its own promoMicros(); this pins it
  // to the same variable, rule and default, so the home page cannot drift from it.
  it("reads the setting exactly as the admin approval action does", () => {
    const body = (src: string, name: string) => {
      const m = src.match(new RegExp(`function ${name}\\(\\): bigint \\{\\s*([\\s\\S]*?)\\s*\\n\\}`));
      expect(m, name).not.toBeNull();
      return m![1].replace(/\s+/g, " ");
    };
    const admin = body(readFileSync(path.resolve(__dirname, "../app/admin/actions.ts"), "utf8"), "promoMicros");
    const mine = body(readFileSync(path.resolve(__dirname, "billing-settings.ts"), "utf8"), "signupPromoMicros");
    expect(admin).toBe(mine);
    expect(mine).toContain("process.env.LOOM_SIGNUP_PROMO_MICROS");
    expect(mine).toContain(": 5_000_000n;");
  });
});
