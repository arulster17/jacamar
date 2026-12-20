// The playground's demo note, rendered from the real component: shown under a reply only
// when the mock signal is on (the turn's `demo`, set from GET /api/playground/served).

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it } from "vitest";

import { DemoNote } from "./playground";

describe("DemoNote", () => {
  it("shows the owner's sentence when the mock signal is on", () => {
    expect(renderToStaticMarkup(createElement(DemoNote, { show: true }))).toContain(
      "Demo mode: replies come from a mock engine, not the model.",
    );
  });

  it("renders nothing when the mock signal is off", () => {
    expect(renderToStaticMarkup(createElement(DemoNote, { show: false }))).toBe("");
  });
});
