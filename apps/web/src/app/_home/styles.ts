// Shared class strings for the home page (Tailwind utilities on the home-* tokens in
// globals.css). Rufous is the main action only; gold is hover and focus.

export const focusRing =
  "focus-visible:outline-2 focus-visible:outline-offset-3 focus-visible:outline-home-gold focus-visible:outline-solid";

/** The same ring drawn inside: for a control at the edge of a box that clips (the code card). */
export const focusRingInset =
  "focus-visible:outline-2 focus-visible:-outline-offset-3 focus-visible:outline-home-gold focus-visible:outline-solid";

export const container = "mx-auto w-full max-w-[1120px] px-5 sm:px-8";

export const mono = "font-code tabular-nums";

export const h2 =
  "font-display text-[clamp(30px,6vw,44px)] font-bold leading-[1.05] tracking-[-0.02em] text-balance";

/** A quieter h2, for a section that sits beside its content (Architecture). */
export const h2Small =
  "font-display text-[clamp(24px,4vw,32px)] font-bold leading-[1.1] tracking-[-0.02em] text-balance";

export const btnMain = `inline-flex items-center justify-center gap-2.5 rounded-[3px] bg-home-rufous font-semibold text-home-ink no-underline transition-colors hover:bg-home-rufous-hover hover:text-home-ink ${focusRing}`;

export const btnGhost = `inline-flex items-center justify-center rounded-[3px] border border-home-line font-semibold text-home-text no-underline transition-colors hover:border-home-gold hover:text-home-gold ${focusRing}`;

export const textLink = `text-home-emerald underline-offset-4 transition-colors hover:text-home-gold ${focusRing}`;

export const navLink = `inline-flex min-h-11 items-center text-home-text no-underline transition-colors hover:text-home-gold ${focusRing}`;

/** A table head's type, with no side padding: each table adds the same px as its cells. */
export const tableHeadText = `${mono} py-3.5 text-[12px] font-medium uppercase tracking-[0.06em] text-home-muted`;

/** The price table's head (its cells use px-6). */
export const tableHead = `${tableHeadText} px-6`;

/** A field's label on a card (the price and results cards). */
export const fieldLabel = `${mono} text-[11px] tracking-[0.06em] text-home-muted uppercase`;
