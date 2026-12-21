// The playground's wait for a cold model. Pure and client-safe, so it is unit tested
// (playground-wait.test.ts); the page (dashboard/playground/playground.tsx) gives it the
// real fetch, clock and sleep.
//
// How it works: the chat answers 503 `model_unavailable` while the model's pool is not
// ready. That 503 already asked the pool manager to start a pod (the gateway's wake;
// docs/phase1-contracts.md §10). The page then keeps the reply bubble, shows the time so
// far, and asks GET /api/playground/status every few seconds. The status call reads only
// the gateway's public model entry: no key, no reservation, no rate-limit token. When the
// pool is ready the page sends the chat once more and streams as normal.

import type { PoolState } from "@/lib/model-catalog";

/**
 * Time between two status checks. The owner chose 5 s (2026-12-20, from the cold-start
 * proposal). Who needs it: the user, so the reply starts at most about 5 s after the pod is
 * ready. The gateway caches the pool state for 1 s, and a status check costs no rate-limit
 * token, so a shorter period would buy little.
 */
export const WAIT_POLL_MS = 5_000;

/**
 * The wait's time limit is twice the start estimate (the 503's Retry-After or the status
 * answer's retry_after_s), kept between these two bounds (the owner's choice, 2026-12-20).
 * Who needs them: the user, so the page never waits forever and never gives up before the
 * estimate. Where each estimate is counted from: see extendDeadline.
 * - 60 s at least: a late `warming` answer (the manager's 15 s floor) or an `adopting`
 *   one (15 s) would otherwise give a limit of 30 s.
 * - 20 minutes at most, counted from the start of the wait: the owner's default; it
 *   matches the 70B's "up to ~20 min" note in model-catalog.ts `startupNote`.
 */
export const WAIT_LIMIT_FACTOR = 2;
export const WAIT_MIN_S = 60;
export const WAIT_MAX_S = 20 * 60;

/**
 * How many `cold` status answers in a row before the page sends the chat once more. Status
 * checks never wake the model: the wake the first 503 sent lasts 600 s, and a failed pod
 * create puts the pool back to `cold` with nothing waking it. Sending the chat again wakes
 * it again (and costs one rate-limit token). A short `cold` right after the first 503 is
 * normal: the manager starts work at once on a wake, so `warming` usually shows within a
 * poll or two. 3 polls (15 s) leaves room for that. This is the developer's choice, not
 * the owner's; at most 4 tokens a minute of the key's default 60 while `cold` lasts.
 */
export const COLD_POLLS_BEFORE_RESEND = 3;

/** GET /api/playground/status's answer. */
export interface StatusAnswer {
  /** The pool state from the gateway; "unknown" when it gave no usable answer. */
  state: PoolState;
  /** The gateway's start estimate in seconds, when it gave one. */
  retryAfterS: number | null;
  /** False when the gateway could not be reached or gave no usable answer. */
  gatewayReached: boolean;
}

const POOL_STATES: readonly PoolState[] = ["ready", "warming", "cold", "unavailable", "unknown"];

export const STATUS_NOT_KNOWN: StatusAnswer = { state: "unknown", retryAfterS: null, gatewayReached: false };

export const WAIT_TIMEOUT_TEXT = "The model did not start in time. Try again later.";

/**
 * Shown when the pool reads `unavailable`. That state has two causes the public model
 * entry cannot tell apart: no GPU capacity (the manager keeps retrying while the wake
 * lasts, so it may still start) or a hold an admin must clear (spend cap, crash loop).
 * The page stops in both cases with a sentence that is true for both, rather than keep a
 * user waiting up to the limit for a hold that will not clear by itself.
 */
export const WAIT_UNAVAILABLE_TEXT = "This model cannot start right now. Try again later.";

/** The fixed start of the waiting line; the page lets screen readers hear only this part. */
export const WAKING_LABEL = "Waking the model";

/** The changing part of the waiting line: the time so far. */
export function wakingCounter(elapsedS: number): string {
  return `(${Math.max(0, Math.floor(elapsedS))} s so far)`;
}

/** The line in the reply bubble while waiting. */
export function wakingText(elapsedS: number): string {
  return `${WAKING_LABEL} ${wakingCounter(elapsedS)}`;
}

/** A Retry-After header in whole seconds, or null when it is missing or not a positive integer. */
export function retryAfterSeconds(header: string | null): number | null {
  if (!/^\s*\d+\s*$/.test(header ?? "")) return null;
  const s = Number(header);
  return s > 0 ? s : null;
}

export interface WaitState {
  startMs: number;
  deadlineMs: number;
  /** `cold` answers in a row since the last send. */
  coldPolls: number;
  /** A `warming` answer was seen since the last send. */
  sawWarming: boolean;
}

/**
 * Moves the deadline out to `fromMs + 2 × retryAfterS` (at least 60 s) when that is later.
 * It never moves the deadline in, so a falling countdown cannot cut the wait short, and
 * never past 20 minutes after the start of the wait. Callers pick `fromMs`:
 * - the start of the wait, for the 503's Retry-After (the first one and each re-send's)
 *   and for a `cold` answer. While the pool stays cold, the gateway gives the full start
 *   estimate every time; counted from now, each one would push the limit out again, and a
 *   pool that never starts (a failed create, the manager down) would always wait the full
 *   20 minutes and spend a rate-limit token on each re-send.
 * - now, for a `warming` answer: a pod is starting, and its estimate counts down to the
 *   manager's 15 s floor (or stays at 15 s while a restarted manager adopts a pod). The
 *   wait keeps at least a minute ahead of it. This cannot keep the wait going by itself:
 *   the manager stops a start that runs past its limit, and the pool goes back to `cold`.
 */
export function extendDeadline(w: WaitState, retryAfterS: number | null, fromMs: number): WaitState {
  const s = Math.max(WAIT_MIN_S, WAIT_LIMIT_FACTOR * (retryAfterS ?? 0));
  const deadlineMs = Math.min(w.startMs + WAIT_MAX_S * 1000, Math.max(w.deadlineMs, fromMs + s * 1000));
  return { ...w, deadlineMs };
}

/** The wait's state after the first 503, with its Retry-After. */
export function startWait(nowMs: number, retryAfterS: number | null): WaitState {
  return extendDeadline({ startMs: nowMs, deadlineMs: nowMs, coldPolls: 0, sawWarming: false }, retryAfterS, nowMs);
}

/**
 * After the chat was sent again and answered 503 `model_unavailable` once more. Its
 * Retry-After counts from the start of the wait (extendDeadline).
 */
export function afterResend(w: WaitState, retryAfterS: number | null): WaitState {
  return extendDeadline({ ...w, coldPolls: 0, sawWarming: false }, retryAfterS, w.startMs);
}

export type WaitStep = "send" | "wait" | "unavailable" | "timeout";

/**
 * What to do after one status answer:
 * - ready: send the chat once more;
 * - unavailable: stop (WAIT_UNAVAILABLE_TEXT);
 * - past the deadline: stop (WAIT_TIMEOUT_TEXT);
 * - cold after warming, or cold for COLD_POLLS_BEFORE_RESEND answers in a row: send the
 *   chat once more, which wakes the model again;
 * - anything else (warming, a short cold, or the gateway not reached): keep waiting.
 */
export function nextWaitStep(w: WaitState, status: StatusAnswer, nowMs: number): { step: WaitStep; wait: WaitState } {
  // Only a reached gateway's `warming` (from now) or `cold` (from the start) moves the limit.
  let next = w;
  if (status.gatewayReached && status.state === "warming") next = extendDeadline(w, status.retryAfterS, nowMs);
  if (status.gatewayReached && status.state === "cold") next = extendDeadline(w, status.retryAfterS, w.startMs);
  if (status.state === "ready") return { step: "send", wait: next };
  if (status.state === "unavailable") return { step: "unavailable", wait: next };
  if (nowMs >= next.deadlineMs) return { step: "timeout", wait: next };
  if (status.state === "warming") return { step: "wait", wait: { ...next, coldPolls: 0, sawWarming: true } };
  if (status.state === "cold") {
    next = { ...next, coldPolls: next.coldPolls + 1 };
    if (next.sawWarming || next.coldPolls >= COLD_POLLS_BEFORE_RESEND) return { step: "send", wait: next };
    return { step: "wait", wait: next };
  }
  return { step: "wait", wait: next }; // "unknown": the gateway was not reached; wait until the limit
}

/** A failed chat answer, read once. */
export interface ChatFailure {
  status: number;
  body: unknown;
  retryAfter: string | null;
}

export async function readFailure(res: Response): Promise<ChatFailure> {
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    // keep null: the page shows a generic line
  }
  return { status: res.status, body, retryAfter: res.headers.get("retry-after") };
}

/** True for the 503 that means "the model's pool is not ready" (contracts §10). */
export function isModelUnavailable(f: ChatFailure): boolean {
  const code = (f.body as { error?: { code?: unknown } } | null)?.error?.code;
  return f.status === 503 && code === "model_unavailable";
}

export type ChatOutcome =
  | { kind: "ok"; res: Response }
  | { kind: "failed"; failure: ChatFailure }
  | { kind: "timeout" }
  | { kind: "unavailable" };

export interface ColdWaitDeps {
  /** Posts the chat; listens to the page's AbortController. */
  send: () => Promise<Response>;
  /** Asks the status route; listens to the same controller (readWaitStatus). */
  status: () => Promise<StatusAnswer>;
  /** Waits; rejects at once when the controller aborts (abortableSleep). */
  sleep: (ms: number) => Promise<void>;
  now: () => number;
  /** Called once, when the first 503 starts the wait. */
  onWaitStart: (startMs: number) => void;
  /**
   * Called on each 503 `model_unavailable` (the first one and each re-send's), before the
   * wait goes on; the page uses it for the picker's label (src/lib/playground-label.ts).
   */
  onModelUnavailable?: () => void;
}

/**
 * Sends the chat; on 503 `model_unavailable` waits for the model as described at the top
 * of this file. Any other failure (401, 402, 429, another 5xx) comes back as `failed`, as
 * before this wait existed; that includes a 429 on a send made during the wait, which the
 * page shows as today rather than wait on its Retry-After (the simpler choice: the
 * playground sends at most a few chats a minute, well inside the key's default 60).
 * Pressing Stop rejects with the AbortError of whichever step was running.
 */
export async function chatWithColdWait(deps: ColdWaitDeps): Promise<ChatOutcome> {
  const first = await deps.send();
  if (first.ok) return { kind: "ok", res: first };
  const failure = await readFailure(first);
  if (!isModelUnavailable(failure)) return { kind: "failed", failure };
  deps.onModelUnavailable?.();

  const start = deps.now();
  deps.onWaitStart(start);
  let wait = startWait(start, retryAfterSeconds(failure.retryAfter));
  for (;;) {
    await deps.sleep(WAIT_POLL_MS);
    const status = await deps.status();
    const { step, wait: next } = nextWaitStep(wait, status, deps.now());
    wait = next;
    if (step === "wait") continue;
    if (step === "timeout") return { kind: "timeout" };
    if (step === "unavailable") return { kind: "unavailable" };
    const res = await deps.send();
    if (res.ok) return { kind: "ok", res };
    const again = await readFailure(res);
    if (!isModelUnavailable(again)) return { kind: "failed", failure: again };
    deps.onModelUnavailable?.();
    wait = afterResend(wait, retryAfterSeconds(again.retryAfter));
    if (deps.now() >= wait.deadlineMs) return { kind: "timeout" };
  }
}

function abortError(): Error {
  return new DOMException("The wait was stopped.", "AbortError");
}

/** setTimeout as a promise that rejects with an AbortError as soon as `signal` aborts. */
export function abortableSleep(ms: number, signal: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    if (signal.aborted) return reject(abortError());
    const onAbort = () => {
      clearTimeout(timer);
      reject(abortError());
    };
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", onAbort);
      resolve();
    }, ms);
    signal.addEventListener("abort", onAbort, { once: true });
  });
}

/**
 * One status check. Any failure but Stop (the status route down, a non-2xx answer, a body
 * that does not parse) reads as "not known", and the wait goes on until its limit.
 */
export async function readWaitStatus(
  fetchFn: (url: string, init: RequestInit) => Promise<Response>,
  model: string,
  signal: AbortSignal,
): Promise<StatusAnswer> {
  let res: Response;
  try {
    res = await fetchFn(`/api/playground/status?model=${encodeURIComponent(model)}`, { cache: "no-store", signal });
  } catch (e) {
    if (signal.aborted) throw e;
    return STATUS_NOT_KNOWN;
  }
  if (!res.ok) return STATUS_NOT_KNOWN;
  try {
    const a = (await res.json()) as Partial<StatusAnswer> | null;
    if (!a || !POOL_STATES.includes(a.state as PoolState)) return STATUS_NOT_KNOWN;
    return {
      state: a.state as PoolState,
      retryAfterS: typeof a.retryAfterS === "number" && a.retryAfterS > 0 ? a.retryAfterS : null,
      gatewayReached: a.gatewayReached === true,
    };
  } catch (e) {
    if (signal.aborted) throw e;
    return STATUS_NOT_KNOWN;
  }
}
