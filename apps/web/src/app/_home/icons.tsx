// Small decorative marks from mockup D. All aria-hidden.

export function ArrowShort() {
  return (
    <svg width="18" height="10" viewBox="0 0 18 10" aria-hidden="true" focusable="false">
      <line x1="0" y1="5" x2="16" y2="5" stroke="currentColor" strokeWidth="1.5" />
      <polyline points="12,1 16,5 12,9" fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

export function ArrowLong() {
  return (
    <svg width="40" height="10" viewBox="0 0 40 10" aria-hidden="true" focusable="false">
      <line x1="0" y1="5" x2="38" y2="5" stroke="currentColor" strokeWidth="1.5" />
      <polyline points="34,1 38,5 34,9" fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

export function CheckMark() {
  return (
    <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true" focusable="false">
      <polyline
        points="1.5,5.5 4,8 8.5,2"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function DashMark() {
  return (
    <svg width="10" height="10" viewBox="0 0 10 10" aria-hidden="true" focusable="false">
      <line x1="1.5" y1="5" x2="8.5" y2="5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

export function BracketMark() {
  return (
    <svg width="14" height="8" viewBox="0 0 14 8" aria-hidden="true" focusable="false">
      <line x1="1" y1="4" x2="13" y2="4" stroke="currentColor" strokeWidth="1.4" />
      <line x1="1" y1="1" x2="1" y2="7" stroke="currentColor" strokeWidth="1.4" />
      <line x1="13" y1="1" x2="13" y2="7" stroke="currentColor" strokeWidth="1.4" />
    </svg>
  );
}

/** A 4 x 4 px square: the page's end mark (no round dots anywhere). */
export function Square({ className = "bg-home-muted" }: { className?: string }) {
  return <span aria-hidden="true" className={`block size-1 shrink-0 ${className}`} />;
}
