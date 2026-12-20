// The playground's demo note, rendered from the real component: shown under a reply only
// when the mock signal is on (the turn's `demo`, set from GET /api/playground/served).
// The second block runs the page's steps in order: the chat response's headers, the request
// id kept on the reply, the served lookup, the demo flag, the note. That the chat route
// forwards the header under the name read here is route.test.ts's (api/playground/chat).

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { askServedByMock, markDemo, REQUEST_ID_HEADER, replyRequestId, tagLastTurn, type ServedPoll } from "@/lib/playground";

import { DemoNote } from "./playground";

const NOTE = "Demo mode: replies come from a mock engine, not the model.";
const ID = "0b6f1a4e-6f3c-4a59-9a61-2f0f6f7a8b9c";

describe("DemoNote", () => {
  it("shows the owner's sentence when the mock signal is on", () => {
    expect(renderToStaticMarkup(createElement(DemoNote, { show: true }))).toContain(NOTE);
  });

  it("renders nothing when the mock signal is off", () => {
    expect(renderToStaticMarkup(createElement(DemoNote, { show: false }))).toBe("");
  });
});

type Turn = { role: string; content: string; requestId?: string; demo?: boolean };

/** A served-lookup stub answering `answers` in turn (the last one repeats); records the URLs. */
function poll(answers: (object | number)[]): ServedPoll & { urls: string[] } {
  const urls: string[] = [];
  return {
    urls,
    tries: 3,
    waitMs: 0,
    wait: async () => {},
    fetch: async (url) => {
      urls.push(url);
      const a = answers[Math.min(urls.length - 1, answers.length - 1)];
      return typeof a === "number" ? new Response("{}", { status: a }) : Response.json(a);
    },
  };
}

/** The page's steps after a reply's stream ends, from the chat response's headers. */
async function replyNotes(headers: Headers, p: ServedPoll): Promise<string[]> {
  let turns: Turn[] = [
    { role: "user", content: "hi" },
    { role: "assistant", content: "" },
  ];
  const id = replyRequestId(headers);
  if (id) {
    turns = tagLastTurn(turns, id);
    if (await askServedByMock(id, p)) turns = markDemo(turns, id);
  }
  return turns.map((t) => renderToStaticMarkup(createElement(DemoNote, { show: t.demo === true })));
}

describe("demo note wiring", () => {
  it("shows the note under the reply a mock pod served, once billing has the event", async () => {
    const p = poll([{ found: false, mock: false }, { found: true, mock: true }]);
    const notes = await replyNotes(new Headers({ [REQUEST_ID_HEADER]: ID }), p);
    expect(notes[0]).toBe("");
    expect(notes[1]).toContain(NOTE);
    expect(p.urls).toEqual([`/api/playground/served?id=${ID}`, `/api/playground/served?id=${ID}`]);
  });

  it("shows no note when a real pod served the reply", async () => {
    const notes = await replyNotes(new Headers({ [REQUEST_ID_HEADER]: ID }), poll([{ found: true, mock: false }]));
    expect(notes).toEqual(["", ""]);
  });

  it("shows no note when the event never arrives, the lookup fails, or there is no usable id", async () => {
    const withId = new Headers({ [REQUEST_ID_HEADER]: ID });
    const never = poll([{ found: false, mock: false }]);
    expect(await replyNotes(withId, never)).toEqual(["", ""]);
    expect(never.urls).toHaveLength(3);
    expect(await replyNotes(withId, poll([500]))).toEqual(["", ""]);
    const noId = poll([{ found: true, mock: true }]);
    expect(await replyNotes(new Headers(), noId)).toEqual(["", ""]);
    expect(await replyNotes(new Headers({ [REQUEST_ID_HEADER]: "not-a-uuid" }), noId)).toEqual(["", ""]);
    expect(noId.urls).toHaveLength(0);
  });
});
