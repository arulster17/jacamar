// The playground picker's pool state per model after the page has loaded. Pure and
// client-safe, so it is unit tested (playground-label.test.ts).
//
// The page load reads each model's pool state once (dashboard/playground/page.tsx). After
// that the page only learns more from what it already asks: a chat's answer, and the
// status checks the cold-start wait makes (src/lib/playground-wait.ts). Each of those
// moves the one model's state here; the picker text comes from model-catalog.ts
// pickerLabel. Nothing here asks the gateway: an idle page sends no request.

import type { PoolState } from "@/lib/model-catalog";
import type { StatusAnswer } from "@/lib/playground-wait";

/** Something the page learned about one model's pool. */
export type PoolEvent =
  /** A chat answered 200: a reply is streaming, so the pool is ready. */
  | { kind: "chat-ok" }
  /** A chat answered 503 `model_unavailable`: the pool is not ready (asleep or stopped). */
  | { kind: "chat-unavailable" }
  /** A status answer during the wait. */
  | { kind: "status"; answer: StatusAnswer };

/**
 * The pool state after one event. A status answer moves it only when the gateway was
 * reached and named a state; "not known" leaves the state as it was. A 503
 * `model_unavailable` reads as `cold`: the 503 does not say more, and every state but
 * `ready` and `unknown` gets the same picker text.
 */
export function poolStateAfter(state: PoolState, ev: PoolEvent): PoolState {
  switch (ev.kind) {
    case "chat-ok":
      return "ready";
    case "chat-unavailable":
      return "cold";
    case "status":
      return ev.answer.gatewayReached && ev.answer.state !== "unknown" ? ev.answer.state : state;
  }
}

/**
 * The per-model states after an event for one model. Other models stay as they were. The
 * same object comes back when nothing changed, so React does not render again.
 */
export function withPoolEvent(
  states: Readonly<Record<string, PoolState>>,
  model: string,
  ev: PoolEvent,
): Readonly<Record<string, PoolState>> {
  const before = states[model] ?? "unknown";
  const after = poolStateAfter(before, ev);
  return after === before ? states : { ...states, [model]: after };
}
