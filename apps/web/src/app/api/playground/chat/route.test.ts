// The playground's token stream must not be compressed by the self-hosted Next.js server,
// whose router server sends responses through its bundled compression middleware
// (node_modules/next/dist/server/lib/router-server.js, `compress`). Measured by hand on
// standalone builds with a probe route returning a stub gateway's event stream as this
// route does: on 16.4.3 nothing was gzipped; on 16.5.3 `Cache-Control: no-store` went out
// gzipped (each chunk still flushed on time) and `no-store, no-transform` went out as
// sent. Why 16.4.3 did not gzip is not known. This test checks the route's real response
// against that bundled middleware only; it does not start a Next.js server, and it does
// not time the chunks (that was measured by hand only).

import http from "node:http";
import type { AddressInfo } from "node:net";
import { Readable } from "node:stream";

import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";

import { REQUEST_ID_HEADER, replyRequestId } from "@/lib/playground";

vi.mock("@/lib/session", () => ({
  currentOrgContext: vi.fn(async () => ({ userId: "u1", orgId: "o1", orgStatus: "active" })),
}));
vi.mock("@/lib/data/playground", () => ({ getPlaygroundKey: vi.fn(async () => "lm_test_key") }));

const CHUNKS = ['data: {"choices":[{"delta":{"content":"a"}}]}\n\n', "data: [DONE]\n\n"];

const REQUEST_ID = "0b6f1a4e-6f3c-4a59-9a61-2f0f6f7a8b9c";

/**
 * The gateway's client headers on a stream start (the cost headers come only on non-streaming
 * answers). The names are written out as the gateway sends them (contracts §12), not through
 * REQUEST_ID_HEADER: if the page's name and the gateway's ever differ, the tests below fail
 * instead of the demo note silently never showing.
 */
const GATEWAY_HEADERS = {
  "x-jacamar-request-id": REQUEST_ID,
  "x-jacamar-price-version": "7",
  "x-jacamar-max-cost-micros": "1234",
};

/** The JSON body of the last request the stub gateway received. */
let lastGatewayBody: unknown = null;

/** A stub gateway that reads the request body, then streams CHUNKS as server-sent events. */
function stubGateway(): http.Server {
  return http.createServer((req, res) => {
    const parts: Buffer[] = [];
    req.on("data", (b: Buffer) => parts.push(b));
    req.on("end", () => {
      lastGatewayBody = JSON.parse(Buffer.concat(parts).toString("utf8"));
      // x-loom-request-id: an old-name header the route must not pass on.
      res.writeHead(200, { "content-type": "text/event-stream", ...GATEWAY_HEADERS, "x-loom-request-id": "old" });
      let i = 0;
      const next = () => {
        if (i < CHUNKS.length) {
          res.write(CHUNKS[i++]);
          setTimeout(next, 20);
        } else res.end();
      };
      next();
    });
  });
}

async function listen(server: http.Server): Promise<string> {
  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  return `http://127.0.0.1:${(server.address() as AddressInfo).port}`;
}

async function playgroundResponse(): Promise<Response> {
  const { POST } = await import("./route");
  return POST(
    new Request("http://app.example.test/api/playground/chat", {
      method: "POST",
      headers: { origin: "http://app.example.test", host: "app.example.test", "content-type": "application/json" },
      body: JSON.stringify({
        model: "qwen3-8b",
        messages: [{ role: "user", content: "hi" }],
        temperature: 0.7,
        top_p: 1,
        max_tokens: 16,
      }),
    }),
  );
}

/**
 * Serves `make()`'s response through Next.js's own compression middleware, as its router
 * server does, and reads it back with Accept-Encoding: gzip, undecoded.
 */
async function throughNextCompression(make: () => Promise<Response>) {
  const { default: compression } = (await import("next/dist/compiled/compression" as string)) as {
    default: () => (req: http.IncomingMessage, res: http.ServerResponse, next: () => void) => void;
  };
  const compress = compression();
  const server = http.createServer((req, res) => {
    compress(req, res, () => {});
    void make().then((r) => {
      res.statusCode = r.status;
      r.headers.forEach((v, k) => res.setHeader(k, v));
      Readable.fromWeb(r.body as import("node:stream/web").ReadableStream).pipe(res);
    });
  });
  const base = await listen(server);
  try {
    return await new Promise<{ encoding: string | undefined; body: string }>((resolve, reject) => {
      http
        .get(base, { headers: { "accept-encoding": "gzip" } }, (res) => {
          const parts: Buffer[] = [];
          res.on("data", (b: Buffer) => parts.push(b));
          res.on("end", () =>
            resolve({ encoding: res.headers["content-encoding"], body: Buffer.concat(parts).toString("latin1") }),
          );
        })
        .on("error", reject);
    });
  } finally {
    server.close();
  }
}

describe("POST /api/playground/chat streaming", () => {
  const gateway = stubGateway();

  beforeAll(async () => {
    vi.stubEnv("LOOM_GATEWAY_URL", await listen(gateway));
  });
  afterAll(() => {
    vi.unstubAllEnvs();
    gateway.close();
  });

  it("marks the stream no-store and no-transform", async () => {
    const r = await playgroundResponse();
    expect(r.status).toBe(200);
    expect(r.headers.get("content-type")).toBe("text/event-stream");
    expect(r.headers.get("cache-control")).toBe("no-store, no-transform");
    expect(await r.text()).toBe(CHUNKS.join(""));
  });

  it("passes the gateway's request id, price version and max cost through, under their X-Jacamar- names", async () => {
    const r = await playgroundResponse();
    for (const [name, value] of Object.entries(GATEWAY_HEADERS)) {
      expect(r.headers.get(name)).toBe(value);
    }
    expect(r.headers.get("x-loom-request-id")).toBeNull();
    await r.text();
  });

  it("forwards the gateway's request id under the name the page reads", async () => {
    const r = await playgroundResponse();
    expect(r.headers.get(REQUEST_ID_HEADER)).toBe(REQUEST_ID);
    expect(replyRequestId(r.headers)).toBe(REQUEST_ID);
    await r.text();
  });

  it("sends the browser's fields and the server's mock-reply marker to the gateway", async () => {
    const r = await playgroundResponse();
    await r.text();
    expect(lastGatewayBody).toEqual({
      model: "qwen3-8b",
      messages: [{ role: "user", content: "hi" }],
      temperature: 0.7,
      top_p: 1,
      max_tokens: 16,
      stream: true,
      stream_options: { include_usage: true },
      metadata: { loom_mock_reply: "demo" },
    });
  });

  it("is not gzipped by Next.js's compression middleware", async () => {
    const out = await throughNextCompression(playgroundResponse);
    expect(out.encoding).toBeUndefined();
    expect(out.body).toBe(CHUNKS.join(""));
  });

  it("control: the same middleware gzips that stream without no-transform", async () => {
    // Checks only that Next.js's bundled compression middleware gzips this response when
    // no-transform is missing, so the test above shows no-transform is what stops it. It
    // does not show whether the server applies the middleware to route handlers.
    const out = await throughNextCompression(async () => {
      const r = await playgroundResponse();
      const headers = new Headers(r.headers);
      headers.set("cache-control", "no-store");
      return new Response(r.body, { status: r.status, headers });
    });
    expect(out.encoding).toBe("gzip");
  });
});
