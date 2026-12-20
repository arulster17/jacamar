// Playground request validation and the "View code" snippets. Pure: shared by the
// route handler (server) and the playground page (client).

import { z } from "zod";

export const MAX_TOKENS_CAP = 16_384; // LOOM_MAX_TOKENS_CAP default

export const chatMessage = z.object({
  role: z.enum(["system", "user", "assistant"]),
  content: z.string().max(100_000),
});

export const playgroundRequest = z.object({
  model: z.string().min(1).max(200).regex(/^[A-Za-z0-9._:/-]+$/),
  messages: z.array(chatMessage).min(1).max(200),
  temperature: z.number().min(0).max(2),
  top_p: z.number().gt(0).max(1),
  max_tokens: z.number().int().min(1).max(MAX_TOKENS_CAP),
});

export type PlaygroundRequest = z.infer<typeof playgroundRequest>;
export type ChatMessage = z.infer<typeof chatMessage>;

/** The exact body sent to the gateway: always streaming, always with a usage chunk. */
export function gatewayBody(req: PlaygroundRequest) {
  return {
    model: req.model,
    messages: req.messages,
    temperature: req.temperature,
    top_p: req.top_p,
    max_tokens: req.max_tokens,
    stream: true,
    stream_options: { include_usage: true },
  };
}

export interface SnippetInput {
  apiBase: string; // e.g. http://localhost:8080/v1
  model: string;
  messages: ChatMessage[];
  temperature: number;
  top_p: number;
  max_tokens: number;
}

function shellSingleQuote(s: string): string {
  return `'${s.replace(/'/g, `'\\''`)}'`;
}

export function curlSnippet(i: SnippetInput): string {
  const body = JSON.stringify(
    {
      model: i.model,
      messages: i.messages,
      temperature: i.temperature,
      top_p: i.top_p,
      max_tokens: i.max_tokens,
      stream: true,
    },
    null,
    2,
  );
  return [
    `curl ${i.apiBase}/chat/completions \\`,
    `  -H "Authorization: Bearer $LOOM_API_KEY" \\`,
    `  -H "Content-Type: application/json" \\`,
    `  -d ${shellSingleQuote(body)}`,
  ].join("\n");
}

/** JSON string literals are valid Python string literals. */
function py(s: string): string {
  return JSON.stringify(s);
}

export function pythonSnippet(i: SnippetInput): string {
  const msgs = i.messages.map((m) => `        {"role": ${py(m.role)}, "content": ${py(m.content)}},`).join("\n");
  return `import os
from openai import OpenAI

client = OpenAI(
    base_url=${py(i.apiBase)},
    api_key=os.environ["LOOM_API_KEY"],
)

stream = client.chat.completions.create(
    model=${py(i.model)},
    messages=[
${msgs}
    ],
    temperature=${i.temperature},
    top_p=${i.top_p},
    max_tokens=${i.max_tokens},
    stream=True,
)
for chunk in stream:
    if chunk.choices and chunk.choices[0].delta.content:
        print(chunk.choices[0].delta.content, end="", flush=True)
print()`;
}

/**
 * The playground's line for a failed request. A 503 `model_unavailable` (the pool is cold,
 * warming or has no capacity; docs/phase1-contracts.md §10) becomes one sentence built
 * from Retry-After alone: the gateway's own text says the same thing again with the model
 * id, so it is left out here (API users still get it). Any other error keeps the
 * gateway's message.
 */
export function playgroundErrorText(status: number, body: unknown, retryAfter: string | null): string {
  const err = (body as { error?: { message?: unknown; code?: unknown } } | null)?.error;
  if (err?.code === "model_unavailable") return `This model is not running right now; try again ${retryWhen(retryAfter)}.`;
  if (typeof err?.message === "string" && err.message) return err.message;
  return `Request failed (HTTP ${status}).`;
}

function retryWhen(retryAfter: string | null): string {
  const s = /^\s*\d+\s*$/.test(retryAfter ?? "") ? Number(retryAfter) : 0;
  if (s <= 0) return "later";
  if (s < 60) return `in about ${s} ${s === 1 ? "second" : "seconds"}`;
  const min = Math.ceil(s / 60);
  return `in about ${min} ${min === 1 ? "minute" : "minutes"}`;
}

/** Shown under a reply that a mock pod served (the owner's wording). */
export const DEMO_NOTE = "Demo mode: replies come from a mock engine, not the model.";

/**
 * True when a request's usage event says a mock pod served it. `usage_events.cloud` is the
 * gateway's `LOOM_CLOUD` (default `local`): `local` with the `local` provider, whose pods are
 * always the bench mock engine (services/poolmgr/src/loom_poolmgr/local.py); `runpod` in
 * every M4 mode (loom-deploy's `serving_env`). Anything else, or no event, is not a mock.
 */
export function servedByMock(cloud: string | null | undefined): boolean {
  return cloud === "local";
}

/** GET /api/playground/served's answer. */
export type ServedAnswer = { found: boolean; mock: boolean };

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function isRequestId(s: string | null | undefined): s is string {
  return typeof s === "string" && UUID.test(s);
}

export interface StreamEvent {
  content?: string;
  usage?: { prompt_tokens?: number; completion_tokens?: number; cost_micros?: number };
  error?: string;
  done?: boolean;
}

/**
 * Splits an SSE buffer into complete events. Returns the parsed events and the
 * unconsumed remainder (a partial event still arriving).
 */
export function parseSse(buffer: string): { events: StreamEvent[]; rest: string } {
  const events: StreamEvent[] = [];
  const normalized = buffer.replace(/\r\n/g, "\n");
  const parts = normalized.split("\n\n");
  const rest = parts.pop() ?? "";
  for (const part of parts) {
    for (const line of part.split("\n")) {
      if (!line.startsWith("data:")) continue;
      const data = line.slice(5).trim();
      if (data === "[DONE]") {
        events.push({ done: true });
        continue;
      }
      try {
        const obj = JSON.parse(data) as {
          choices?: { delta?: { content?: string | null } }[];
          usage?: StreamEvent["usage"] | null;
          error?: { message?: string };
        };
        if (obj.error) events.push({ error: obj.error.message ?? "The stream failed." });
        const content = obj.choices?.[0]?.delta?.content;
        if (content) events.push({ content });
        if (obj.usage) events.push({ usage: obj.usage });
      } catch {
        // ignore a malformed line
      }
    }
  }
  return { events, rest };
}
