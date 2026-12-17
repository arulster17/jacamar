"use client";

import { useEffect, useRef, useState } from "react";

import { focusRingInset } from "./styles";

export type CopyLabel = "Copy" | "Copied" | "Copy failed";

/** How long "Copied" or "Copy failed" stays before the label goes back to "Copy". */
export const RESET_MS = 2000;

/**
 * Writes `text` with `write` and gives the label to show: "Copied", or "Copy failed" when
 * the write rejects or throws (no clipboard in an insecure context, permission denied).
 */
export async function copyLabel(text: string, write: (s: string) => Promise<void>): Promise<CopyLabel> {
  try {
    await write(text);
    return "Copied";
  } catch {
    return "Copy failed";
  }
}

/** Copies `text` (the code sample's exact text) and says "Copied" for 2 s. */
export function CopyButton({ text }: { text: string }) {
  const [label, setLabel] = useState<CopyLabel>("Copy");
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  useEffect(() => () => clearTimeout(timer.current), []);

  async function copy() {
    setLabel(await copyLabel(text, (s) => navigator.clipboard.writeText(s)));
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setLabel("Copy"), RESET_MS);
  }

  return (
    <button
      type="button"
      onClick={copy}
      className={`inline-flex h-11 cursor-pointer items-center px-4 text-home-muted transition-colors hover:text-home-gold ${focusRingInset}`}
    >
      <span aria-live="polite">{label}</span>
    </button>
  );
}
