import { describe, expect, it } from "vitest";

import {
  curlSnippet,
  DEMO_NOTE,
  gatewayBody,
  isRequestId,
  markDemo,
  parseSse,
  playgroundErrorText,
  playgroundRequest,
  pythonSnippet,
  servedByMock,
  tagLastTurn,
} from "./playground";

const valid = {
  model: "qwen3-8b",
  messages: [
    { role: "system", content: "Be brief." },
    { role: "user", content: "Hi" },
  ],
  temperature: 0.7,
  top_p: 1,
  max_tokens: 256,
};

describe("playground request", () => {
  it("accepts a normal chat and always streams with usage", () => {
    const req = playgroundRequest.parse(valid);
    expect(gatewayBody(req)).toEqual({
      ...valid,
      stream: true,
      stream_options: { include_usage: true },
      metadata: { loom_mock_reply: "demo" },
    });
  });

  it("sets the mock-reply marker itself, whatever metadata the browser sends", () => {
    const req = playgroundRequest.parse({ ...valid, metadata: { loom_mock_reply: "x", other: "y" } });
    expect(req).not.toHaveProperty("metadata");
    expect(gatewayBody(req).metadata).toEqual({ loom_mock_reply: "demo" });
  });

  it("refuses out-of-range settings and extra roles", () => {
    for (const bad of [
      { ...valid, temperature: 3 },
      { ...valid, top_p: 0 },
      { ...valid, max_tokens: 16_385 },
      { ...valid, max_tokens: 1.5 },
      { ...valid, messages: [] },
      { ...valid, messages: [{ role: "tool", content: "x" }] },
      { ...valid, model: "a b" },
    ]) {
      expect(playgroundRequest.safeParse(bad).success).toBe(false);
    }
  });

  it("drops fields the client should not control", () => {
    const req = playgroundRequest.parse({ ...valid, user: "x", n: 5, stream: false });
    expect(gatewayBody(req)).not.toHaveProperty("n");
    expect(gatewayBody(req).stream).toBe(true);
  });
});

describe("SSE parsing", () => {
  it("handles chunks split across reads, usage, errors and DONE", () => {
    const first = parseSse('data: {"choices":[{"delta":{"content":"Hel"}}]}\n\ndata: {"choices":[{"delta":{"con');
    expect(first.events).toEqual([{ content: "Hel" }]);
    const second = parseSse(
      first.rest +
        'tent":"lo"}}]}\n\ndata: {"choices":[],"usage":{"prompt_tokens":3,"completion_tokens":2,"cost_micros":1}}\n\n' +
        'data: {"error":{"message":"upstream lost","code":"upstream_lost"}}\n\ndata: [DONE]\n\n',
    );
    expect(second.events).toEqual([
      { content: "lo" },
      { usage: { prompt_tokens: 3, completion_tokens: 2, cost_micros: 1 } },
      { error: "upstream lost" },
      { done: true },
    ]);
    expect(second.rest).toBe("");
  });

  it("accepts CRLF framing and ignores comments and junk", () => {
    const r = parseSse(': ping\r\n\r\ndata: not json\r\n\r\ndata: {"choices":[{"delta":{"content":"x"}}]}\r\n\r\n');
    expect(r.events).toEqual([{ content: "x" }]);
  });
});

describe("View code snippets", () => {
  const input = {
    apiBase: "http://localhost:8080/v1",
    model: "qwen3-8b",
    messages: [{ role: "user" as const, content: "It's \"quoted\"\nand multi-line" }],
    temperature: 0.5,
    top_p: 0.9,
    max_tokens: 100,
  };

  it("curl quotes the body safely for a POSIX shell and never embeds a key", () => {
    const s = curlSnippet(input);
    expect(s).toContain("$JACAMAR_API_KEY");
    expect(s).toContain("http://localhost:8080/v1/chat/completions");
    expect(s).toContain(`'\\''`); // the apostrophe in It's
    expect(s).not.toMatch(/(jac|loom)_sk_/); // neither the key tag in use nor the old one
  });

  it("Python uses the OpenAI SDK with the Loom base URL", () => {
    const s = pythonSnippet(input);
    expect(s).toContain('base_url="http://localhost:8080/v1"');
    expect(s).toContain('os.environ["JACAMAR_API_KEY"]');
    expect(s).toContain('"content": "It\'s \\"quoted\\"\\nand multi-line"');
    expect(s).toContain("temperature=0.5");
  });

  it("leaves the mock-reply marker out of both snippets", () => {
    expect(curlSnippet(input)).not.toContain("loom_mock_reply");
    expect(pythonSnippet(input)).not.toContain("loom_mock_reply");
  });
});

describe("playground error text", () => {
  // The gateway's 503 as it reaches the page (loom_platform.errors.model_unavailable).
  const unavailable = {
    error: {
      message: "The model 'qwen3-8b' is temporarily unavailable: it is starting up. Retry in about 240 s.",
      type: "server_error",
      param: null,
      code: "model_unavailable",
    },
  };

  it("says a cold model in one sentence with one time figure and no model id", () => {
    const text = playgroundErrorText(503, unavailable, "240");
    expect(text).toBe("This model is not running right now; try again in about 4 minutes.");
    expect(text.match(/[.!?]/g)).toEqual(["."]); // one sentence
    expect(text.match(/\d+/g)).toEqual(["4"]); // one time figure
    expect(text).not.toContain("qwen3-8b");
    expect(text).not.toContain("240");
  });

  it("uses seconds under a minute, singular units, and no figure without a usable header", () => {
    expect(playgroundErrorText(503, unavailable, "15")).toBe("This model is not running right now; try again in about 15 seconds.");
    expect(playgroundErrorText(503, unavailable, "1")).toBe("This model is not running right now; try again in about 1 second.");
    expect(playgroundErrorText(503, unavailable, "60")).toBe("This model is not running right now; try again in about 1 minute.");
    expect(playgroundErrorText(503, unavailable, "61")).toBe("This model is not running right now; try again in about 2 minutes.");
    for (const h of [null, "", "0", "abc", "1.5", "-5", "Wed, 21 Oct 2026 07:28:00 GMT"]) {
      expect(playgroundErrorText(503, unavailable, h)).toBe("This model is not running right now; try again later.");
    }
  });

  it("keeps the gateway's message for other errors, and a generic one without a body", () => {
    const limited = { error: { message: "Rate limit reached.", code: "rate_limit_exceeded" } };
    expect(playgroundErrorText(429, limited, "3")).toBe("Rate limit reached.");
    expect(playgroundErrorText(502, null, null)).toBe("Request failed (HTTP 502).");
    expect(playgroundErrorText(500, "not json", null)).toBe("Request failed (HTTP 500).");
  });
});

describe("playground demo note", () => {
  it("is the owner's sentence", () => {
    expect(DEMO_NOTE).toBe("Demo mode: replies come from a mock engine, not the model.");
  });

  it("counts only cloud local (the mock backend) as a mock, never runpod or a missing event", () => {
    expect(servedByMock("local")).toBe(true);
    for (const c of ["runpod", "aws", "", "LOCAL", null, undefined]) expect(servedByMock(c)).toBe(false);
  });

  it("accepts only a uuid as a request id", () => {
    expect(isRequestId("0b6f1a4e-6f3c-4a59-9a61-2f0f6f7a8b9c")).toBe(true);
    for (const s of [null, undefined, "", "1", "0b6f1a4e-6f3c-4a59-9a61-2f0f6f7a8b9", "x' OR 1=1 --"]) expect(isRequestId(s)).toBe(false);
  });

  it("tags only the last turn with the id, and marks only that turn as demo", () => {
    expect(tagLastTurn([], "r1")).toEqual([]);
    const turns = tagLastTurn([{ content: "a" }, { content: "b", requestId: "r0" }, { content: "c" }], "r1");
    expect(turns).toEqual([{ content: "a" }, { content: "b", requestId: "r0" }, { content: "c", requestId: "r1" }]);
    expect(markDemo(turns, "r1")).toEqual([
      { content: "a" },
      { content: "b", requestId: "r0" },
      { content: "c", requestId: "r1", demo: true },
    ]);
    expect(markDemo(turns, "r9")).toEqual(turns);
  });
});
