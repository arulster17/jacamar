// GET /api/playground/status: the playground's wait asks it whether a cold model has
// started. It reads only the gateway's public GET /v1/models/{id} (mocked here), needs a
// session, and takes only a model id from the catalog.

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const state = vi.hoisted(() => ({
  ctx: { userId: "u1", orgId: "o1", orgStatus: "active" } as Record<string, string> | null,
  catalogFails: false,
}));

vi.mock("@/lib/session", () => ({ currentOrgContext: vi.fn(async () => state.ctx) }));
vi.mock("@/lib/models", () => ({
  listCatalog: vi.fn(async () => {
    if (state.catalogFails) throw new Error("no models.yaml");
    return [{ id: "qwen3-8b" }, { id: "llama-3.3-70b-instruct-fp8" }];
  }),
}));

import { GET } from "./route";

const fetchMock = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>();

function entry(availability: unknown, id = "qwen3-8b") {
  return new Response(JSON.stringify({ id, object: "model", availability }), { status: 200 });
}

async function ask(model: string | null = "qwen3-8b") {
  const q = model === null ? "" : `?model=${encodeURIComponent(model)}`;
  const r = await GET(new Request(`http://app.example.test/api/playground/status${q}`));
  return { status: r.status, body: await r.json(), cache: r.headers.get("cache-control") };
}

beforeEach(() => {
  vi.stubEnv("LOOM_GATEWAY_URL", "http://gateway.internal:8080/");
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  state.ctx = { userId: "u1", orgId: "o1", orgStatus: "active" };
  state.catalogFails = false;
  fetchMock.mockReset();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("GET /api/playground/status", () => {
  it("reads the gateway's public model entry, with no key", async () => {
    fetchMock.mockResolvedValue(entry({ state: "warming", ready_replicas: 0, retry_after_s: 200 }));
    expect(await ask()).toEqual({
      status: 200,
      body: { state: "warming", retryAfterS: 200, gatewayReached: true },
      cache: "no-store",
    });
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://gateway.internal:8080/v1/models/qwen3-8b");
    expect(new Headers(init?.headers).has("authorization")).toBe(false);
    expect(init?.method ?? "GET").toBe("GET");
  });

  it("says ready with no estimate when the pool can serve", async () => {
    fetchMock.mockResolvedValue(entry({ state: "ready", ready_replicas: 1, retry_after_s: null }));
    expect((await ask()).body).toEqual({ state: "ready", retryAfterS: null, gatewayReached: true });
  });

  it("says the gateway was not reached when the fetch fails, answers badly or is about another model", async () => {
    const notKnown = { state: "unknown", retryAfterS: null, gatewayReached: false };
    fetchMock.mockRejectedValueOnce(new TypeError("fetch failed"));
    expect(await ask()).toMatchObject({ status: 200, body: notKnown });
    fetchMock.mockResolvedValueOnce(new Response("{}", { status: 502 }));
    expect((await ask()).body).toEqual(notKnown);
    fetchMock.mockResolvedValueOnce(new Response("not json", { status: 200 }));
    expect((await ask()).body).toEqual(notKnown);
    fetchMock.mockResolvedValueOnce(entry({ state: "ready" }, "other-model"));
    expect((await ask()).body).toEqual(notKnown);
    // A state the contract does not name, or none, is no usable answer either.
    fetchMock.mockResolvedValueOnce(entry({ state: "starting", retry_after_s: 60 }));
    expect((await ask()).body).toEqual(notKnown);
    fetchMock.mockResolvedValueOnce(entry(null));
    expect((await ask()).body).toEqual(notKnown);
  });

  it("takes only a catalog model id, so it cannot be used to ask the gateway for another path", async () => {
    for (const bad of [null, "", "..", "../health", "qwen3-8b/../../health", "http://evil.example/x", "unknown-model"]) {
      const r = await ask(bad);
      expect(r.status, String(bad)).toBe(400);
    }
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("refuses when the catalog cannot be read, without asking the gateway", async () => {
    state.catalogFails = true;
    expect((await ask()).status).toBe(503);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("refuses a signed-out caller and an inactive org", async () => {
    state.ctx = null;
    expect((await ask()).status).toBe(401);
    state.ctx = { userId: "u1", orgId: "o1", orgStatus: "suspended" };
    expect((await ask()).status).toBe(403);
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
