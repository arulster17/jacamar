import type { ReactNode } from "react";

import { btnGhost, btnMain, focusRing, mono, tableHeadText, textLink } from "@/app/_home/styles";

// Small shared building blocks for the signed-in pages. Plain Tailwind on the home page's
// dark tokens (globals.css, home-*) and its class strings (src/app/_home/styles.ts), so
// these pages share the home page's colours, type and buttons; no component library.

const disabled = "disabled:cursor-not-allowed disabled:opacity-50";

/** The main action: the home page's rufous button at the app's size. */
export const btn = `${btnMain} px-3 py-1.5 text-sm disabled:hover:bg-home-rufous ${disabled}`;
/** Other actions: the home page's outlined button. */
export const btnSecondary = `${btnGhost} px-3 py-1.5 text-sm disabled:hover:border-home-line disabled:hover:text-home-text ${disabled}`;
export const btnDanger = `inline-flex items-center justify-center gap-2 rounded-[3px] border border-home-danger/60 px-3 py-1.5 text-sm font-semibold text-home-danger transition-colors hover:border-home-danger hover:bg-home-danger/10 disabled:hover:border-home-danger/60 disabled:hover:bg-transparent ${focusRing} ${disabled}`;
// The border is muted/60 (about 3.7:1 on the surface and the ground), not home-line, so a
// field on a card of the same colour still has a visible edge (WCAG 1.4.11's 3:1).
export const input = `block w-full rounded-[3px] border border-home-muted/60 bg-home-surface px-2.5 py-1.5 text-sm text-home-text placeholder:text-home-muted/70 focus:border-home-gold focus:outline-2 focus:outline-offset-1 focus:outline-home-gold focus:outline-solid disabled:cursor-not-allowed disabled:opacity-60`;
export const label = "block text-sm font-medium text-home-text";
export const th = `${tableHeadText} px-3 text-left`;
export const td = "px-3 py-2 text-sm text-home-text";
export const tdNum = `${mono} px-3 py-2 text-right text-sm text-home-text`;
export const thNum = `${tableHeadText} px-3 text-right`;

/** A link inside the app: underlined, so it is not told apart by colour alone. */
export const link = `${textLink} underline`;
/** A code block (curl and Python snippets): the home page's code card colours. */
export const codeBlock = `${mono} overflow-x-auto rounded-[3px] border border-home-line bg-home-surface p-3 text-xs text-home-text`;

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="mb-6">
      <h1 className="font-display text-[28px] font-bold leading-tight tracking-[-0.02em] text-balance">{title}</h1>
      {children ? <div className="mt-1 max-w-[80ch] text-sm text-home-muted">{children}</div> : null}
    </div>
  );
}

export function Card({ title, children, className = "" }: { title?: string; children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-[3px] border border-home-line bg-home-surface p-5 ${className}`}>
      {title ? <h2 className="mb-3 text-sm font-semibold text-home-text">{title}</h2> : null}
      {children}
    </section>
  );
}

const tones = {
  ok: "bg-home-emerald/10 text-home-emerald ring-home-emerald/40",
  wait: "bg-home-gold/10 text-home-gold ring-home-gold/40",
  bad: "bg-home-danger/10 text-home-danger ring-home-danger/40",
  muted: "bg-home-raised text-home-muted ring-home-line",
} as const;

export function Badge({ tone = "muted", children }: { tone?: keyof typeof tones; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${tones[tone]}`}>
      {children}
    </span>
  );
}

export function Notice({ tone = "muted", children }: { tone?: keyof typeof tones; children: ReactNode }) {
  return <div className={`rounded-[3px] px-3 py-2 text-sm ring-1 ring-inset ${tones[tone]}`}>{children}</div>;
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="py-6 text-center text-sm text-home-muted">{children}</p>;
}

export function formatDate(d: Date | null | undefined): string {
  if (!d) return "—";
  return d.toISOString().slice(0, 16).replace("T", " ") + " UTC";
}

export function formatInt(n: number): string {
  return n.toLocaleString("en-US");
}

export const statusTone = {
  active: "ok",
  pending_approval: "wait",
  suspended: "bad",
  rejected: "muted",
} as const;

export function statusLabel(s: string): string {
  return s === "pending_approval" ? "pending approval" : s;
}
