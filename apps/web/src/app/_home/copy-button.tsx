"use client";

import { useEffect, useRef, useState } from "react";

import { focusRingInset } from "./styles";

/** Copies `text` (the code sample's exact text) and says "Copied" for 2 s. */
export function CopyButton({ text }: { text: string }) {
  const [label, setLabel] = useState<"Copy" | "Copied" | "Copy failed">("Copy");
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  useEffect(() => () => clearTimeout(timer.current), []);

  async function copy() {
    let next: "Copied" | "Copy failed";
    try {
      await navigator.clipboard.writeText(text);
      next = "Copied";
    } catch {
      next = "Copy failed";
    }
    setLabel(next);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setLabel("Copy"), 2000);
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
