import { describe, expect, it } from "vitest";

import { pickerLabel, type PoolState } from "./model-catalog";
import { poolStateAfter, withPoolEvent, type PoolEvent } from "./playground-label";
import { STATUS_NOT_KNOWN, type StatusAnswer } from "./playground-wait";

const names: Record<string, string> = { "qwen3-8b": "Qwen3 8B", "llama-3.3-70b": "Llama 3.3 70B" };

function st(state: PoolState, gatewayReached = true): PoolEvent {
  const answer: StatusAnswer = { state, retryAfterS: null, gatewayReached };
  return { kind: "status", answer };
}

function labels(states: Readonly<Record<string, PoolState>>): Record<string, string> {
  return Object.fromEntries(Object.entries(states).map(([id, s]) => [id, pickerLabel(names[id], s)]));
}

describe("pickerLabel", () => {
  it("shows the plain name for ready and unknown, and (not running) for the rest", () => {
    expect(pickerLabel("Qwen3 8B", "ready")).toBe("Qwen3 8B");
    expect(pickerLabel("Qwen3 8B", "unknown")).toBe("Qwen3 8B");
    for (const s of ["cold", "warming", "unavailable"] as const) expect(pickerLabel("Qwen3 8B", s)).toBe("Qwen3 8B (not running)");
  });
});

describe("the picker's label after the page load", () => {
  it("cold at load, then a chat answers 200: ready", () => {
    const load = { "qwen3-8b": "cold" } as const;
    expect(labels(load)["qwen3-8b"]).toBe("Qwen3 8B (not running)");
    const after = withPoolEvent(load, "qwen3-8b", { kind: "chat-ok" });
    expect(after["qwen3-8b"]).toBe("ready");
    expect(labels(after)["qwen3-8b"]).toBe("Qwen3 8B");
  });

  it("follows the wait's status answers", () => {
    let s: Readonly<Record<string, PoolState>> = { "qwen3-8b": "cold" };
    s = withPoolEvent(s, "qwen3-8b", { kind: "chat-unavailable" });
    expect(s["qwen3-8b"]).toBe("cold");
    s = withPoolEvent(s, "qwen3-8b", st("warming"));
    expect(s["qwen3-8b"]).toBe("warming");
    expect(labels(s)["qwen3-8b"]).toBe("Qwen3 8B (not running)");
    s = withPoolEvent(s, "qwen3-8b", st("ready"));
    expect(labels(s)["qwen3-8b"]).toBe("Qwen3 8B");
    s = withPoolEvent(s, "qwen3-8b", st("unavailable"));
    expect(labels(s)["qwen3-8b"]).toBe("Qwen3 8B (not running)");
    s = withPoolEvent(s, "qwen3-8b", st("cold"));
    expect(s["qwen3-8b"]).toBe("cold");
  });

  it("a 503 model_unavailable after ready puts the label back", () => {
    const ready = withPoolEvent({ "qwen3-8b": "cold" }, "qwen3-8b", { kind: "chat-ok" });
    const after = withPoolEvent(ready, "qwen3-8b", { kind: "chat-unavailable" });
    expect(after["qwen3-8b"]).toBe("cold");
    expect(labels(after)["qwen3-8b"]).toBe("Qwen3 8B (not running)");
  });

  it("leaves other models' labels as they were", () => {
    const load = { "qwen3-8b": "cold", "llama-3.3-70b": "cold" } as const;
    for (const ev of [{ kind: "chat-ok" }, { kind: "chat-unavailable" }, st("ready"), st("warming")] as PoolEvent[]) {
      const after = withPoolEvent(load, "qwen3-8b", ev);
      expect(after["llama-3.3-70b"]).toBe("cold");
      expect(labels(after)["llama-3.3-70b"]).toBe("Llama 3.3 70B (not running)");
    }
    const warm = withPoolEvent({ "qwen3-8b": "ready", "llama-3.3-70b": "ready" }, "llama-3.3-70b", { kind: "chat-unavailable" });
    expect(labels(warm)).toEqual({ "qwen3-8b": "Qwen3 8B", "llama-3.3-70b": "Llama 3.3 70B (not running)" });
  });

  it("does not change on an unknown answer or one from a gateway it did not reach", () => {
    for (const before of ["cold", "warming", "ready", "unavailable"] as const) {
      const states = { "qwen3-8b": before };
      for (const ev of [{ kind: "status", answer: STATUS_NOT_KNOWN } as PoolEvent, st("unknown"), st("ready", false), st("cold", false)]) {
        expect(poolStateAfter(before, ev)).toBe(before);
        expect(withPoolEvent(states, "qwen3-8b", ev)).toBe(states); // same object: no new render
      }
    }
  });
});
