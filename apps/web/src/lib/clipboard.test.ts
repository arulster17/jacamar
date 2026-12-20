// The helpers behind the API keys page's copy button. The component's own wiring (it shows
// copyButtonLabel(lastCopy, shownKey) and stores copyLabel's outcome with the key it copied)
// is tested in src/app/dashboard/keys/key-forms.test.ts.

import { describe, expect, it } from "vitest";

import { copyButtonLabel, copyLabel, type CopyResult } from "@/lib/clipboard";

describe("copyButtonLabel", () => {
  it("reads Copy before any copy", () => {
    expect(copyButtonLabel(null, "lm_key_one")).toBe("Copy");
  });

  it("reads Copied after the shown key was copied", async () => {
    const last: CopyResult = { text: "lm_key_one", label: await copyLabel("lm_key_one", async () => undefined) };
    expect(copyButtonLabel(last, "lm_key_one")).toBe("Copied");
  });

  it("goes back to Copy when a new key is shown", () => {
    // The old bug: one boolean for the form, so the second key read "Copied" before any copy.
    expect(copyButtonLabel({ text: "lm_key_one", label: "Copied" }, "lm_key_two")).toBe("Copy");
  });

  it("never says Copied when the clipboard write fails", async () => {
    const label = await copyLabel("lm_key_one", async () => Promise.reject(new Error("NotAllowedError")));
    expect(label).toBe("Copy failed");
    expect(copyButtonLabel({ text: "lm_key_one", label }, "lm_key_one")).toBe("Copy failed");
  });

  it("does not mark a new key copied when an earlier key's write finishes late", async () => {
    let finish: () => void = () => undefined;
    const pending = copyLabel("lm_key_one", () => new Promise<void>((resolve) => (finish = resolve)));
    let shown = "lm_key_one";
    shown = "lm_key_two"; // a new key is created while the first write is still pending
    finish();
    const last: CopyResult = { text: "lm_key_one", label: await pending };
    expect(last.label).toBe("Copied");
    expect(copyButtonLabel(last, shown)).toBe("Copy");
  });
});
