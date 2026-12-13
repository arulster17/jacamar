// The sign-up credit an admin's approval grants, as the home page shows it
// (docs/phase1-contracts.md §2, the LOOM_SIGNUP_PROMO_MICROS row: default 5000000, i.e.
// $5). The approval action reads the same setting with its own promoMicros()
// (src/app/admin/actions.ts); billing-settings.test.ts checks that both read the same
// variable with the same rule and default, so the page and the approval cannot disagree.

import { formatUsd } from "@/lib/money";

export function signupPromoMicros(): bigint {
  const raw = process.env.LOOM_SIGNUP_PROMO_MICROS;
  return raw && /^\d+$/.test(raw) ? BigInt(raw) : 5_000_000n;
}

/** The promo as shown on a page: "$5" for whole dollars, "$2.50" otherwise. */
export function signupPromoLabel(): string {
  const m = signupPromoMicros();
  return formatUsd(m, m % 1_000_000n === 0n ? 0 : 2);
}
