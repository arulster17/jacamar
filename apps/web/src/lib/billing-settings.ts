// The sign-up credit an admin's approval grants (docs/phase1-contracts.md §2, the
// LOOM_SIGNUP_PROMO_MICROS row: default 5000000, i.e. $5). Read here so the approval
// action and the home page can never disagree about the amount.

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
