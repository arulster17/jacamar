// The copy button's outcome: "Copied" when the clipboard write works, "Copy failed" when
// it rejects or throws (no clipboard API in an insecure context). The prop it is given is
// checked against the shown code in home-page.test.ts. The 2 s reset needs a DOM and is
// not tested here.

import { describe, expect, it, vi } from "vitest";

import { copyLabel } from "./copy-button";

describe("copyLabel", () => {
  it("writes the exact text and says Copied", async () => {
    const write = vi.fn(async () => undefined);
    expect(await copyLabel("line 1\nline 2", write)).toBe("Copied");
    expect(write).toHaveBeenCalledExactlyOnceWith("line 1\nline 2");
  });

  it("says Copy failed when the write rejects", async () => {
    expect(await copyLabel("x", async () => Promise.reject(new Error("NotAllowedError")))).toBe("Copy failed");
  });

  it("says Copy failed when there is no clipboard to write to", async () => {
    const nav: { clipboard?: { writeText(s: string): Promise<void> } } = {};
    expect(await copyLabel("x", (s) => nav.clipboard!.writeText(s))).toBe("Copy failed");
  });
});
