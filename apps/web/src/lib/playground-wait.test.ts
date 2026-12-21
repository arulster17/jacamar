import { describe, expect, it } from "vitest";

import {
  abortableSleep,
  afterResend,
  chatWithColdWait,
  COLD_POLLS_BEFORE_RESEND,
  extendDeadline,
  nextWaitStep,
  readWaitStatus,
  retryAfterSeconds,
  startWait,
  STATUS_NOT_KNOWN,
  WAIT_MAX_S,
  WAIT_MIN_S,
  WAIT_POLL_MS,
  WAKING_LABEL,
  wakingCounter,
  wakingText,
  type StatusAnswer,
} from "./playground-wait";

function unavailable503(retryAfter: string | null = "240"): Response {
  const headers = retryAfter === null ? undefined : { "retry-after": retryAfter };
  return new Response(JSON.stringify({ error: { code: "model_unavailable", message: "starting" } }), { status: 503, headers });
}

function ok200(): Response {
  return new Response("data: [DONE]\n\n", { status: 200, headers: { "content-type": "text/event-stream" } });
}

function st(state: StatusAnswer["state"], retryAfterS: number | null = null, gatewayReached = true): StatusAnswer {
  return { state, retryAfterS, gatewayReached };
}

/**
 * A fake page: a clock that only the sleeps move, a queue of chat answers and a queue of
 * status answers (the last status repeats). It records each call in order.
 */
function fakePage(chats: Response[], statuses: StatusAnswer[], opts: { controller?: AbortController } = {}) {
  let now = 1_000_000;
  const calls: string[] = [];
  let waitStart: number | null = null;
  const signal = opts.controller?.signal;
  const deps = {
    send: async () => {
      if (signal?.aborted) throw new DOMException("stopped", "AbortError");
      calls.push(`send@${(now - 1_000_000) / 1000}`);
      const next = chats.shift();
      if (!next) throw new Error("no more chat answers");
      return next;
    },
    status: async () => {
      calls.push(`status@${(now - 1_000_000) / 1000}`);
      return statuses.length > 1 ? statuses.shift()! : statuses[0];
    },
    sleep: async (ms: number) => {
      if (signal?.aborted) throw new DOMException("stopped", "AbortError");
      now += ms;
    },
    now: () => now,
    onWaitStart: (t: number) => {
      waitStart = t;
    },
  };
  return { deps, calls, elapsedS: () => (now - 1_000_000) / 1000, waitStarted: () => waitStart !== null };
}

describe("the wait's pieces", () => {
  it("shows the time so far and no estimate", () => {
    expect(wakingText(12.7)).toBe("Waking the model (12 s so far)");
    expect(wakingText(-1)).toBe("Waking the model (0 s so far)");
    expect(`${WAKING_LABEL} ${wakingCounter(12.7)}`).toBe(wakingText(12.7));
  });

  it("reads Retry-After only as a positive whole number of seconds", () => {
    expect(retryAfterSeconds("240")).toBe(240);
    expect(retryAfterSeconds(" 15 ")).toBe(15);
    for (const bad of [null, "", "0", "-5", "1.5", "Wed, 21 Oct 2026 07:28:00 GMT"]) expect(retryAfterSeconds(bad)).toBeNull();
  });

  it("computes the limit from an estimate: twice it, from the given time, at least 60 s, at most 20 min", () => {
    const t0 = 0;
    expect(startWait(t0, 240).deadlineMs).toBe(480_000);
    expect(startWait(t0, null).deadlineMs).toBe(WAIT_MIN_S * 1000);
    expect(startWait(t0, 15).deadlineMs).toBe(WAIT_MIN_S * 1000); // warming floor or adopting
    expect(startWait(t0, 450).deadlineMs).toBe(900_000); // the 70B's m3 estimate
    expect(startWait(t0, 5000).deadlineMs).toBe(WAIT_MAX_S * 1000);
    // A later, larger estimate moves the limit out, counted from when it was seen.
    const w = startWait(t0, 15);
    expect(extendDeadline(w, 240, 50_000).deadlineMs).toBe(50_000 + 480_000);
    // A falling countdown never moves it in.
    const w2 = startWait(t0, 240);
    expect(extendDeadline(w2, 15, 225_000).deadlineMs).toBe(480_000);
    // A 15 s estimate seen again and again (a pod still adopting) keeps a minute ahead.
    expect(extendDeadline(w2, 15, 470_000).deadlineMs).toBe(530_000);
    // Never past 20 minutes after the start of the wait.
    expect(extendDeadline(w2, 900, 1_000_000).deadlineMs).toBe(WAIT_MAX_S * 1000);
  });

  it("counts a cold estimate from the start of the wait and a warming one from when it was seen", () => {
    const w = startWait(0, 240); // limit 480 s
    // cold 240 at 300 s: still 480 s (from the start), not 300 + 480.
    expect(nextWaitStep(w, st("cold", 240), 300_000).wait.deadlineMs).toBe(480_000);
    // warming 240 at 300 s: 300 + 480 s.
    expect(nextWaitStep(w, st("warming", 240), 300_000).wait.deadlineMs).toBe(780_000);
    // A larger cold estimate moves the limit, still from the start.
    expect(nextWaitStep(w, st("cold", 450), 300_000).wait.deadlineMs).toBe(900_000);
    // A re-send's Retry-After also counts from the start.
    expect(afterResend(w, 240).deadlineMs).toBe(480_000);
    expect(nextWaitStep(w, st("cold", 240), 480_000).step).toBe("timeout");
  });

  it("does not move the limit on an answer from a gateway it did not reach", () => {
    const w = startWait(0, 15);
    const { step, wait } = nextWaitStep(w, STATUS_NOT_KNOWN, 30_000);
    expect(step).toBe("wait");
    expect(wait.deadlineMs).toBe(60_000);
    expect(nextWaitStep(w, STATUS_NOT_KNOWN, 60_000).step).toBe("timeout");
  });
});

describe("chatWithColdWait", () => {
  it("streams at once when the model is ready, with no wait and no status check", async () => {
    const page = fakePage([ok200()], [st("ready")]);
    const out = await chatWithColdWait(page.deps);
    expect(out.kind).toBe("ok");
    expect(page.calls).toEqual(["send@0"]);
    expect(page.waitStarted()).toBe(false);
  });

  it("waits on warming, then sends once more when the status says ready", async () => {
    const page = fakePage([unavailable503(), ok200()], [st("cold", 240), st("warming", 230), st("warming", 225), st("ready")]);
    const out = await chatWithColdWait(page.deps);
    expect(out.kind).toBe("ok");
    expect(page.waitStarted()).toBe(true);
    expect(page.calls).toEqual(["send@0", "status@5", "status@10", "status@15", "status@20", "send@20"]);
  });

  it("sends once more when cold lasts, then keeps waiting on another 503", async () => {
    const page = fakePage([unavailable503(), unavailable503(), ok200()], [st("cold", 240), st("cold", 240), st("cold", 240), st("warming", 200), st("ready")]);
    const out = await chatWithColdWait(page.deps);
    expect(out.kind).toBe("ok");
    const resendAt = WAIT_POLL_MS * COLD_POLLS_BEFORE_RESEND / 1000;
    expect(page.calls).toEqual([
      "send@0",
      "status@5",
      "status@10",
      "status@15",
      `send@${resendAt}`, // the re-send wakes the model again
      "status@20",
      "status@25",
      "send@25",
    ]);
  });

  it("tells the page about each 503 model_unavailable, the first one and each re-send's", async () => {
    const page = fakePage([unavailable503(), unavailable503(), ok200()], [st("cold", 240), st("cold", 240), st("cold", 240), st("ready")]);
    const seen: string[] = [];
    const out = await chatWithColdWait({ ...page.deps, onModelUnavailable: () => seen.push(page.calls.at(-1)!) });
    expect(out.kind).toBe("ok");
    expect(seen).toEqual(["send@0", `send@${(WAIT_POLL_MS * COLD_POLLS_BEFORE_RESEND) / 1000}`]);
  });

  it("does not call onModelUnavailable for a ready model or another failure", async () => {
    let calls = 0;
    const onModelUnavailable = () => calls++;
    await chatWithColdWait({ ...fakePage([ok200()], [st("ready")]).deps, onModelUnavailable });
    const other503 = new Response(JSON.stringify({ error: { code: "upstream_error" } }), { status: 503 });
    await chatWithColdWait({ ...fakePage([other503], [st("ready")]).deps, onModelUnavailable });
    expect(calls).toBe(0);
  });

  it("sends once more when cold comes back after warming", async () => {
    const page = fakePage([unavailable503(), unavailable503(), ok200()], [st("warming", 200), st("cold", 240), st("warming", 200), st("ready")]);
    const out = await chatWithColdWait(page.deps);
    expect(out.kind).toBe("ok");
    expect(page.calls).toEqual(["send@0", "status@5", "status@10", "send@10", "status@15", "status@20", "send@20"]);
  });

  it("stops on unavailable (no capacity or a hold) without sending again", async () => {
    const page = fakePage([unavailable503("300")], [st("unavailable", 300)]);
    expect(await chatWithColdWait(page.deps)).toEqual({ kind: "unavailable" });
    expect(page.calls).toEqual(["send@0", "status@5"]);
  });

  it("stops at the limit with the timeout outcome", async () => {
    // Retry-After 15 and then a gateway that is never reached: the limit is 60 s.
    const page = fakePage([unavailable503("15")], [STATUS_NOT_KNOWN]);
    expect(await chatWithColdWait(page.deps)).toEqual({ kind: "timeout" });
    expect(page.elapsedS()).toBe(60);
    expect(page.calls.filter((c) => c.startsWith("send"))).toEqual(["send@0"]);
  });

  it("gives up at twice the estimate when the pool stays cold, re-sending at most every 3 checks", async () => {
    // A failed create or the manager down: every status says cold 240 and every send 503
    // with Retry-After 240. The limit stays 480 s after the start (not 20 minutes).
    const chats = Array.from({ length: 100 }, () => unavailable503("240"));
    const page = fakePage(chats, [st("cold", 240)]);
    expect(await chatWithColdWait(page.deps)).toEqual({ kind: "timeout" });
    expect(page.elapsedS()).toBe(480);
    const sends = page.calls.filter((c) => c.startsWith("send"));
    // The first send, then one re-send each 15 s up to 465 s: 32 sends, 4 a minute.
    expect(sends.length).toBe(32);
    expect(sends[1]).toBe("send@15");
    expect(sends[sends.length - 1]).toBe("send@465");
  });

  it("keeps waiting while the gateway cannot be reached, and streams once it says ready", async () => {
    const page = fakePage([unavailable503(), ok200()], [STATUS_NOT_KNOWN, STATUS_NOT_KNOWN, STATUS_NOT_KNOWN, st("ready")]);
    expect((await chatWithColdWait(page.deps)).kind).toBe("ok");
    expect(page.calls).toEqual(["send@0", "status@5", "status@10", "status@15", "status@20", "send@20"]);
  });

  it("takes the limit from the latest estimate, not the first one", async () => {
    // The first 503 says 15 s (a 60 s limit); the status then says warming 240 (a limit
    // 480 s after it was seen). Ready comes at 300 s, past the first limit.
    const statuses = [st("warming", 240), ...Array.from({ length: 58 }, () => st("warming", 15)), st("ready")];
    const page = fakePage([unavailable503("15"), ok200()], statuses);
    expect((await chatWithColdWait(page.deps)).kind).toBe("ok");
    expect(page.elapsedS()).toBe(300);
  });

  it("gives back any other failure as before: 401, 402, 429, another 503", async () => {
    for (const res of [
      new Response(JSON.stringify({ error: { code: "invalid_api_key" } }), { status: 401 }),
      new Response(JSON.stringify({ error: { code: "insufficient_balance" } }), { status: 402 }),
      new Response(JSON.stringify({ error: { code: "rate_limit_exceeded" } }), { status: 429, headers: { "retry-after": "3" } }),
      new Response(JSON.stringify({ error: { code: "internal_error" } }), { status: 503 }),
    ]) {
      const status = res.status;
      const page = fakePage([res], [st("ready")]);
      const out = await chatWithColdWait(page.deps);
      expect(out.kind).toBe("failed");
      expect(out.kind === "failed" && out.failure.status).toBe(status);
      expect(page.calls).toEqual(["send@0"]);
    }
  });

  it("shows a 429 on a re-send as today, without waiting on its Retry-After", async () => {
    const r429 = new Response(JSON.stringify({ error: { code: "rate_limit_exceeded", message: "slow down" } }), {
      status: 429,
      headers: { "retry-after": "20" },
    });
    const page = fakePage([unavailable503(), r429], [st("ready")]);
    const out = await chatWithColdWait(page.deps);
    expect(out).toMatchObject({ kind: "failed", failure: { status: 429, retryAfter: "20" } });
  });

  it("stops at once when the user presses Stop during the wait", async () => {
    const controller = new AbortController();
    const page = fakePage([unavailable503()], [st("warming", 200)], { controller });
    const statusThenStop = page.deps.status;
    page.deps.status = async () => {
      const s = await statusThenStop();
      controller.abort();
      return s;
    };
    await expect(chatWithColdWait(page.deps)).rejects.toMatchObject({ name: "AbortError" });
    expect(page.calls).toEqual(["send@0", "status@5"]);
  });
});

describe("abortableSleep", () => {
  it("rejects at once on Stop, before the timer ends", async () => {
    const c = new AbortController();
    const started = Date.now();
    const p = abortableSleep(60_000, c.signal);
    c.abort();
    await expect(p).rejects.toMatchObject({ name: "AbortError" });
    expect(Date.now() - started).toBeLessThan(1000);
    await expect(abortableSleep(10, c.signal)).rejects.toMatchObject({ name: "AbortError" });
  });

  it("resolves after the time when nothing aborts", async () => {
    await expect(abortableSleep(1, new AbortController().signal)).resolves.toBeUndefined();
  });
});

describe("readWaitStatus", () => {
  const signal = new AbortController().signal;

  it("asks the status route for the model and passes the page's signal", async () => {
    const seen: [string, RequestInit][] = [];
    const answer = await readWaitStatus(
      async (url, init) => {
        seen.push([url, init]);
        return Response.json({ state: "warming", retryAfterS: 120, gatewayReached: true });
      },
      "llama-3.3-70b-instruct-fp8",
      signal,
    );
    expect(answer).toEqual({ state: "warming", retryAfterS: 120, gatewayReached: true });
    expect(seen[0][0]).toBe("/api/playground/status?model=llama-3.3-70b-instruct-fp8");
    expect(seen[0][1].signal).toBe(signal);
  });

  it("reads a failure, a bad answer or a strange state as not known (the wait goes on)", async () => {
    expect(await readWaitStatus(async () => Promise.reject(new TypeError("offline")), "m", signal)).toEqual(STATUS_NOT_KNOWN);
    expect(await readWaitStatus(async () => new Response("{}", { status: 500 }), "m", signal)).toEqual(STATUS_NOT_KNOWN);
    expect(await readWaitStatus(async () => new Response("nope", { status: 200 }), "m", signal)).toEqual(STATUS_NOT_KNOWN);
    expect(await readWaitStatus(async () => Response.json({ state: "bogus" }), "m", signal)).toEqual(STATUS_NOT_KNOWN);
  });

  it("passes Stop on as an AbortError", async () => {
    const c = new AbortController();
    c.abort();
    await expect(
      readWaitStatus(async () => Promise.reject(new DOMException("stopped", "AbortError")), "m", c.signal),
    ).rejects.toMatchObject({ name: "AbortError" });
  });
});
