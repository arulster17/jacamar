// GET /api/playground/served: the demo note's signal. It reads the gateway's usage event
// for the request (mocked here; the SQL is tested against Postgres in
// tests/integration/playground.test.ts) and says mock only for cloud `local`.

import { afterEach, describe, expect, it, vi } from "vitest";

const state = vi.hoisted(() => ({
  ctx: { userId: "u1", orgId: "o1", orgStatus: "active" } as Record<string, string> | null,
  cloud: null as string | null,
  asked: [] as string[],
}));

vi.mock("@/lib/session", () => ({ currentOrgContext: vi.fn(async () => state.ctx) }));
vi.mock("@/lib/data/playground", () => ({
  playgroundRequestCloud: vi.fn(async (_ctx: unknown, id: string) => {
    state.asked.push(id);
    return state.cloud;
  }),
}));

import { GET } from "./route";

const ID = "0b6f1a4e-6f3c-4a59-9a61-2f0f6f7a8b9c";

async function ask(id: string = ID) {
  const r = await GET(new Request(`http://app.example.test/api/playground/served?id=${encodeURIComponent(id)}`));
  return { status: r.status, body: await r.json() };
}

afterEach(() => {
  state.ctx = { userId: "u1", orgId: "o1", orgStatus: "active" };
  state.cloud = null;
  state.asked = [];
});

describe("GET /api/playground/served", () => {
  it("says mock when the request's event has cloud local", async () => {
    state.cloud = "local";
    expect(await ask()).toEqual({ status: 200, body: { found: true, mock: true } });
    expect(state.asked).toEqual([ID]);
  });

  it("never says mock when a real pod served (cloud runpod)", async () => {
    state.cloud = "runpod";
    expect(await ask()).toEqual({ status: 200, body: { found: true, mock: false } });
  });

  it("says not found, not mock, while the event is not stored", async () => {
    expect(await ask()).toEqual({ status: 200, body: { found: false, mock: false } });
  });

  it("refuses a request id that is not a uuid without reading the database", async () => {
    expect((await ask("1 OR 1=1")).status).toBe(400);
    expect(state.asked).toEqual([]);
  });

  it("refuses a signed-out caller and an inactive org", async () => {
    state.ctx = null;
    expect((await ask()).status).toBe(401);
    state.ctx = { userId: "u1", orgId: "o1", orgStatus: "suspended" };
    expect((await ask()).status).toBe(403);
    expect(state.asked).toEqual([]);
  });
});
