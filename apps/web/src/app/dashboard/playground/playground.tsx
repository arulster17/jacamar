"use client";

import { useEffect, useRef, useState } from "react";

import { focusRing } from "@/app/_home/styles";
import { btn, btnSecondary, codeBlock, input, label } from "@/components/ui";
import { pickerLabel, type PoolState } from "@/lib/model-catalog";
import { formatUsdExact } from "@/lib/money";
import {
  askServedByMock,
  curlSnippet,
  DEMO_NOTE,
  markDemo,
  MAX_TOKENS_CAP,
  parseSse,
  playgroundErrorText,
  pythonSnippet,
  replyRequestId,
  tagLastTurn,
  type ChatMessage,
  type StreamEvent,
} from "@/lib/playground";
import { withPoolEvent, type PoolEvent } from "@/lib/playground-label";
import {
  abortableSleep,
  chatWithColdWait,
  readWaitStatus,
  WAIT_TIMEOUT_TEXT,
  WAIT_UNAVAILABLE_TEXT,
  WAKING_LABEL,
  wakingCounter,
} from "@/lib/playground-wait";

export interface PlaygroundModel {
  id: string;
  displayName: string;
  /** The pool state read at page load; the page moves it later (src/lib/playground-label.ts). */
  poolState: PoolState;
  maxContext: number;
  note: string | null;
}

type Usage = NonNullable<StreamEvent["usage"]>;

/** A turn as shown: the request id and demo flag stay on the page, never sent upstream. */
type Turn = ChatMessage & { requestId?: string; demo?: boolean };

async function errorText(res: Response): Promise<string> {
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    // keep the generic message
  }
  return playgroundErrorText(res.status, body, res.headers.get("retry-after"));
}

// How long the page waits for billing to store a reply's usage event before it gives up
// on the demo note (display only: no note is shown when the event is not found).
const SERVED_TRIES = 10;
const SERVED_WAIT_MS = 500;

/** True only when the gateway's usage event for this request says a mock pod served it. */
function servedByMockPod(requestId: string): Promise<boolean> {
  return askServedByMock(requestId, {
    fetch: (url) => fetch(url, { cache: "no-store" }),
    wait: (ms) => new Promise((r) => setTimeout(r, ms)),
    tries: SERVED_TRIES,
    waitMs: SERVED_WAIT_MS,
  });
}

export function DemoNote({ show }: { show: boolean }) {
  return show ? <p className="mt-1 text-xs text-home-muted">{DEMO_NOTE}</p> : null;
}

export function Playground({ models, apiBase, gatewayDown }: { models: PlaygroundModel[]; apiBase: string; gatewayDown: boolean }) {
  const [model, setModel] = useState(models[0]?.id ?? "");
  const [system, setSystem] = useState("You are a helpful assistant.");
  const [temperature, setTemperature] = useState(0.7);
  const [topP, setTopP] = useState(1);
  const [maxTokens, setMaxTokens] = useState(512);
  const [messages, setMessages] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [usage, setUsage] = useState<Usage | null>(null);
  const [showCode, setShowCode] = useState<"curl" | "python" | null>(null);
  const abortRef = useRef<AbortController | null>(null);
  // Each model's pool state for the picker's text: the page load's, then what this page's
  // own chats and status checks show (src/lib/playground-label.ts). No extra requests.
  const [poolStates, setPoolStates] = useState<Readonly<Record<string, PoolState>>>(() =>
    Object.fromEntries(models.map((m) => [m.id, m.poolState])),
  );
  const notePool = (id: string, ev: PoolEvent) => setPoolStates((s) => withPoolEvent(s, id, ev));
  // Leaving the page stops a wait or a stream: without this, a wait could go on polling and
  // later send a paid chat that no one sees.
  useEffect(() => () => abortRef.current?.abort(), []);
  // While the model starts (src/lib/playground-wait.ts): when the wait began, and a clock
  // that ticks each second so the reply bubble can show the time so far.
  const [waitStart, setWaitStart] = useState<number | null>(null);
  const [clock, setClock] = useState(0);
  useEffect(() => {
    if (waitStart === null) return;
    const id = setInterval(() => setClock(Date.now()), 1000);
    return () => clearInterval(id);
  }, [waitStart]);

  const current = models.find((m) => m.id === model);
  const fullMessages = (extra: ChatMessage[]): ChatMessage[] => [
    ...(system.trim() ? [{ role: "system" as const, content: system }] : []),
    ...messages.map(({ role, content }) => ({ role, content })),
    ...extra,
  ];

  async function send() {
    const text = draft.trim();
    if (!text || streaming || !model) return;
    const sentModel = model; // the picker may change during the wait or the stream
    const userMsg: ChatMessage = { role: "user", content: text };
    const convo = fullMessages([userMsg]);
    setMessages((m) => [...m, userMsg, { role: "assistant", content: "" }]);
    setDraft("");
    setError(null);
    setUsage(null);
    setStreaming(true);
    const ctrl = new AbortController();
    abortRef.current = ctrl;
    let requestId: string | null = null;
    let waiting = false;
    const dropEmptyReply = () => setMessages((m) => m.slice(0, -1)); // drop the empty assistant turn
    const payload = JSON.stringify({ model, messages: convo, temperature, top_p: topP, max_tokens: maxTokens });
    const append = (s: string) =>
      setMessages((m) => {
        const copy = m.slice();
        const last = copy[copy.length - 1];
        copy[copy.length - 1] = { ...last, content: last.content + s };
        return copy;
      });
    try {
      // A 503 model_unavailable starts the wait: the bubble stays and shows the time so
      // far until the model is ready; Stop ends it at once (every step uses ctrl.signal).
      const outcome = await chatWithColdWait({
        send: () =>
          fetch("/api/playground/chat", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: payload,
            signal: ctrl.signal,
          }),
        status: async () => {
          const answer = await readWaitStatus((url, init) => fetch(url, init), sentModel, ctrl.signal);
          notePool(sentModel, { kind: "status", answer });
          return answer;
        },
        sleep: (ms) => abortableSleep(ms, ctrl.signal),
        now: () => Date.now(),
        onWaitStart: (t) => {
          waiting = true;
          setClock(t);
          setWaitStart(t);
        },
        onModelUnavailable: () => notePool(sentModel, { kind: "chat-unavailable" }),
      });
      waiting = false;
      setWaitStart(null);
      if (outcome.kind !== "ok") {
        if (outcome.kind === "failed") {
          const f = outcome.failure;
          setError(playgroundErrorText(f.status, f.body, f.retryAfter));
        } else {
          setError(outcome.kind === "timeout" ? WAIT_TIMEOUT_TEXT : WAIT_UNAVAILABLE_TEXT);
        }
        dropEmptyReply();
        return;
      }
      const res = outcome.res;
      notePool(sentModel, { kind: "chat-ok" }); // a 200: the model is serving
      if (!res.body) {
        setError(await errorText(res));
        dropEmptyReply();
        return;
      }
      const id = replyRequestId(res.headers);
      if (id) {
        requestId = id;
        setMessages((m) => tagLastTurn(m, id));
      }
      const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        const { events, rest } = parseSse(buffer + value);
        buffer = rest;
        for (const ev of events) {
          if (ev.content) append(ev.content);
          if (ev.usage) setUsage(ev.usage);
          if (ev.error) setError(ev.error);
        }
      }
    } catch (e) {
      if ((e as Error).name !== "AbortError") setError("The connection was lost.");
      if (waiting) dropEmptyReply(); // stopped or lost while waiting: no reply came
    } finally {
      setWaitStart(null);
      setStreaming(false);
      abortRef.current = null;
    }
    const served = requestId;
    if (served) void servedByMockPod(served).then((mock) => mock && setMessages((m) => markDemo(m, served)));
  }

  const snippetInput = {
    apiBase,
    model: model || "qwen3-8b",
    messages: fullMessages(draft.trim() ? [{ role: "user", content: draft.trim() }] : messages.length ? [] : [{ role: "user", content: "Hello!" }]),
    temperature,
    top_p: topP,
    max_tokens: maxTokens,
  };

  return (
    <div className="grid gap-6 lg:grid-cols-[18rem_1fr]">
      <aside className="space-y-4">
        {gatewayDown ? (
          <p className="rounded-[3px] bg-home-gold/10 px-3 py-2 text-xs text-home-gold ring-1 ring-home-gold/40 ring-inset">
            The API is not reachable right now, so this list comes from the catalog and requests may fail.
          </p>
        ) : null}
        <div>
          <label htmlFor="model" className={label}>
            Model
          </label>
          <select id="model" value={model} onChange={(e) => setModel(e.target.value)} className={`${input} mt-1`}>
            {models.map((m) => (
              <option key={m.id} value={m.id}>
                {pickerLabel(m.displayName, poolStates[m.id] ?? m.poolState)}
              </option>
            ))}
          </select>
          {current?.note ? <p className="mt-1 text-xs text-home-muted">{current.note}</p> : null}
        </div>
        <div>
          <label htmlFor="system" className={label}>
            System prompt
          </label>
          <textarea id="system" rows={4} value={system} onChange={(e) => setSystem(e.target.value)} className={`${input} mt-1`} />
        </div>
        <Slider id="temperature" label="Temperature" value={temperature} min={0} max={2} step={0.05} onChange={setTemperature} />
        <Slider id="top_p" label="Top P" value={topP} min={0.05} max={1} step={0.05} onChange={setTopP} />
        <div>
          <label htmlFor="max_tokens" className={label}>
            Max tokens
          </label>
          <input
            id="max_tokens"
            type="number"
            min={1}
            max={Math.min(MAX_TOKENS_CAP, current?.maxContext ?? MAX_TOKENS_CAP)}
            value={maxTokens}
            onChange={(e) => setMaxTokens(Math.max(1, Math.min(MAX_TOKENS_CAP, Number(e.target.value) || 1)))}
            className={`${input} mt-1`}
          />
        </div>
        <div className="flex gap-2">
          <button type="button" className={btnSecondary} onClick={() => setShowCode(showCode ? null : "curl")}>
            {showCode ? "Hide code" : "View code"}
          </button>
          <button
            type="button"
            className={btnSecondary}
            disabled={streaming}
            onClick={() => {
              setMessages([]);
              setUsage(null);
              setError(null);
            }}
          >
            Clear
          </button>
        </div>
      </aside>

      <section className="flex min-h-[28rem] min-w-0 flex-col rounded-[3px] border border-home-line bg-home-surface">
        {showCode ? (
          <div className="border-b border-home-line p-4">
            <div className="mb-2 flex gap-2 text-sm">
              {(["curl", "python"] as const).map((t) => (
                <button
                  key={t}
                  type="button"
                  onClick={() => setShowCode(t)}
                  className={`cursor-pointer rounded-[3px] px-2 py-1 transition-colors ${focusRing} ${showCode === t ? "bg-home-raised text-home-gold" : "text-home-text hover:text-home-gold"}`}
                >
                  {t === "curl" ? "curl" : "Python (OpenAI SDK)"}
                </button>
              ))}
            </div>
            <pre className={`max-h-80 overflow-y-auto ${codeBlock}`}>
              {showCode === "curl" ? curlSnippet(snippetInput) : pythonSnippet(snippetInput)}
            </pre>
            <p className="mt-2 text-xs text-home-muted">Set JACAMAR_API_KEY to a key from the API keys page.</p>
          </div>
        ) : null}
        <div className="flex-1 space-y-4 overflow-y-auto p-4" aria-live="polite">
          {messages.length === 0 ? <p className="text-sm text-home-muted">Send a message to start.</p> : null}
          {messages.map((m, i) => (
            <div key={i} className={m.role === "user" ? "ml-auto max-w-[85%]" : "max-w-[85%]"}>
              <div className="mb-1 text-xs text-home-muted">{m.role === "user" ? "You" : model}</div>
              <div
                className={`whitespace-pre-wrap rounded-[3px] px-3 py-2 text-sm ${m.role === "user" ? "bg-home-emerald/15 text-home-text ring-1 ring-home-emerald/40 ring-inset" : "border border-home-line bg-home-raised text-home-text"}`}
              >
                {m.content ||
                  (streaming && i === messages.length - 1
                    ? waitStart !== null
                      ? (
                          // The list is a polite live region: screen readers hear "Waking the
                          // model" once, not the time so far each second.
                          <>
                            {WAKING_LABEL} <span aria-hidden="true">{wakingCounter((clock - waitStart) / 1000)}</span>
                          </>
                        )
                      : "…"
                    : "")}
              </div>
              <DemoNote show={m.demo === true} />
            </div>
          ))}
          {error ? <p className="text-sm text-red-700">{error}</p> : null}
          {usage ? (
            <p className="text-xs text-home-muted">
              {usage.prompt_tokens ?? 0} input + {usage.completion_tokens ?? 0} output tokens
              {typeof usage.cost_micros === "number" ? `, cost ${formatUsdExact(usage.cost_micros)}` : ""}
            </p>
          ) : null}
        </div>
        <form
          className="flex gap-2 border-t border-home-line p-3"
          onSubmit={(e) => {
            e.preventDefault();
            void send();
          }}
        >
          <textarea
            rows={2}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void send();
              }
            }}
            placeholder="Message (Enter to send, Shift+Enter for a new line)"
            className={`${input} flex-1 resize-none`}
          />
          {streaming ? (
            <button type="button" className={btnSecondary} onClick={() => abortRef.current?.abort()}>
              Stop
            </button>
          ) : (
            <button type="submit" className={btn} disabled={!draft.trim() || !model}>
              Send
            </button>
          )}
        </form>
      </section>
    </div>
  );
}

function Slider(props: { id: string; label: string; value: number; min: number; max: number; step: number; onChange: (v: number) => void }) {
  return (
    <div>
      <div className="flex justify-between">
        <label htmlFor={props.id} className={label}>
          {props.label}
        </label>
        <span className="font-code text-sm tabular-nums text-home-muted">{props.value.toFixed(2)}</span>
      </div>
      <input
        id={props.id}
        type="range"
        min={props.min}
        max={props.max}
        step={props.step}
        value={props.value}
        onChange={(e) => props.onChange(Number(e.target.value))}
        className="mt-1 w-full"
      />
    </div>
  );
}
