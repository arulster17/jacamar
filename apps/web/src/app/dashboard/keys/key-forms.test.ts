// The API keys page's Copy button, rendered from the real CreateKeyForm. React's two hooks
// are replaced so the test can set the form's state (the key just created) and the stored
// outcome of the last copy, and capture what a click stores. The old code kept one boolean
// for the whole form, so a second key read "Copied" before any copy, and these tests fail on it.

import { createElement, isValidElement, type ReactElement, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it, vi } from "vitest";

const hooks = vi.hoisted(() => ({
  actionState: undefined as unknown,
  stored: null as unknown,
  setStored: vi.fn(),
}));

vi.mock("react", async (importOriginal) => {
  const actual = await importOriginal<typeof import("react")>();
  return {
    ...actual,
    useActionState: () => [hooks.actionState, () => undefined, false],
    useState: () => [hooks.stored, hooks.setStored],
  };
});
// The server actions reach the database; the form only passes them to useActionState.
vi.mock("./actions", () => ({ createKeyAction: vi.fn(), revokeKeyAction: vi.fn() }));

import { CreateKeyForm } from "./key-forms";

const NEW_KEY = { ok: true, plaintext: "lm_key_two", prefix: "lm_key_t", name: "" };

function render(): string {
  return renderToStaticMarkup(createElement(CreateKeyForm));
}

type Props = { children?: ReactNode; onClick?: () => void; type?: string };

function findCopyButton(node: ReactNode): ReactElement<Props> | null {
  if (Array.isArray(node)) {
    for (const child of node) {
      const hit = findCopyButton(child as ReactNode);
      if (hit) return hit;
    }
    return null;
  }
  if (!isValidElement<Props>(node)) return null;
  if (node.type === "button" && node.props.type === "button") return node;
  return findCopyButton(node.props.children);
}

async function click(write: (s: string) => Promise<void>): Promise<void> {
  vi.stubGlobal("navigator", { clipboard: { writeText: write } });
  const button = findCopyButton(CreateKeyForm());
  expect(button).not.toBeNull();
  button!.props.onClick!();
  await vi.waitFor(() => expect(hooks.setStored).toHaveBeenCalled());
}

afterEach(() => {
  hooks.actionState = undefined;
  hooks.stored = null;
  hooks.setStored.mockReset();
  vi.unstubAllGlobals();
});

describe("CreateKeyForm's Copy button", () => {
  it("reads Copy for a new key after the earlier key was copied", () => {
    hooks.actionState = NEW_KEY;
    hooks.stored = { text: "lm_key_one", label: "Copied" };
    const html = render();
    expect(html).toContain("lm_key_two");
    expect(html).toContain(">Copy</span>");
    expect(html).not.toContain("Copied");
  });

  it("reads Copied once the shown key was copied", () => {
    hooks.actionState = NEW_KEY;
    hooks.stored = { text: "lm_key_two", label: "Copied" };
    expect(render()).toContain(">Copied</span>");
  });

  it("stores the shown key with Copied when the clipboard write succeeds", async () => {
    hooks.actionState = NEW_KEY;
    const write = vi.fn(async () => undefined);
    await click(write);
    expect(write).toHaveBeenCalledWith("lm_key_two");
    expect(hooks.setStored).toHaveBeenCalledWith({ text: "lm_key_two", label: "Copied" });
  });

  it("keeps Copy on a new key when the earlier key's write finishes late", async () => {
    // Key one is shown and its Copy button clicked; the clipboard write is still pending
    // when key two is created and the form renders again. Then key one's write finishes.
    hooks.actionState = { ...NEW_KEY, plaintext: "lm_key_one", prefix: "lm_key_o" };
    let finish: () => void = () => undefined;
    const write = vi.fn(() => new Promise<void>((resolve) => (finish = resolve)));
    vi.stubGlobal("navigator", { clipboard: { writeText: write } });
    findCopyButton(CreateKeyForm())!.props.onClick!();
    expect(write).toHaveBeenCalledWith("lm_key_one");

    hooks.actionState = NEW_KEY;
    expect(render()).toContain("lm_key_two");
    finish();
    await vi.waitFor(() => expect(hooks.setStored).toHaveBeenCalled());

    // The outcome is stored for the key that was copied, so key two still reads Copy.
    expect(hooks.setStored).toHaveBeenCalledWith({ text: "lm_key_one", label: "Copied" });
    hooks.stored = hooks.setStored.mock.calls[0][0];
    const html = render();
    expect(html).toContain(">Copy</span>");
    expect(html).not.toContain("Copied");
  });

  it("stores Copy failed, never Copied, when the clipboard write fails", async () => {
    hooks.actionState = NEW_KEY;
    await click(async () => Promise.reject(new Error("NotAllowedError")));
    expect(hooks.setStored).toHaveBeenCalledWith({ text: "lm_key_two", label: "Copy failed" });
    hooks.stored = hooks.setStored.mock.calls[0][0];
    const html = render();
    expect(html).toContain(">Copy failed</span>");
    expect(html).not.toContain("Copied");
  });
});
