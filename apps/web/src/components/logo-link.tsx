import Link from "next/link";

import { focusRing } from "@/app/_home/styles";

import { PixelBird } from "./pixel-bird";

/** The header's logo: the pixel bird and, when given, a name beside it. The home page and
 * the signed-in pages share it. With no text, give `ariaLabel` so the link has a name. */
export function LogoLink({ href, text, ariaLabel }: { href: string; text?: string; ariaLabel?: string }) {
  return (
    <Link
      href={href}
      aria-label={ariaLabel}
      className={`flex min-h-11 items-center gap-2.5 text-home-text no-underline ${focusRing}`}
    >
      <PixelBird size={24} />
      {text ? <span className="font-display text-[22px] font-bold leading-none tracking-[-0.01em]">{text}</span> : null}
    </Link>
  );
}
