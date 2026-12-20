import type { ReactNode } from "react";

import { fontVariables } from "@/app/_home/fonts";
import { container, focusRing } from "@/app/_home/styles";

import { LogoLink } from "./logo-link";

// The wrapper and header of the signed-in pages (sign-in, pending, dashboard, admin): the
// home page's ground, fonts and header bar (src/app/_home). Unit tests that import it (as
// brand-name.test.ts does, through the layouts) must mock "@/app/_home/fonts": outside the
// Next compiler the font loaders in fonts.ts are not functions.

/** A quiet text link or button in a header (Admin, Sign out): the home header's "Sign in". */
export const headerLink = `inline-flex min-h-11 items-center text-home-muted no-underline transition-colors hover:text-home-gold ${focusRing}`;

/** The header's account group (Admin, the email, Sign out). From `lg` up it stays on the
 * menu's row and does not wrap: put the email in an `accountEmail` span, which is cut with
 * an ellipsis there (the full text stays in the page for screen readers). */
export const accountGroup =
  "flex min-w-0 flex-wrap items-center gap-x-4 text-sm text-home-muted lg:flex-nowrap lg:whitespace-nowrap";

/** The email in `accountGroup`: wraps anywhere below `lg`, cut with an ellipsis from `lg` up.
 * Give it a `title` with the full address. */
export const accountEmail = "min-w-0 break-all lg:truncate lg:break-normal";

export function AppFrame({ children }: { children: ReactNode }) {
  return (
    <div
      className={`${fontVariables} min-h-screen bg-home-ground font-body text-home-text antialiased [color-scheme:dark] accent-home-emerald selection:bg-home-emerald-deep selection:text-home-text`}
    >
      {children}
    </div>
  );
}

/** The header bar: the logo and `nav` on the left, `children` (account links) on the right.
 * From `lg` up it is one row: the left group keeps its full width and `children` take the
 * rest (give them `accountGroup`); below `lg` the two groups wrap. */
export function AppHeader({
  logoHref,
  logoText,
  logoLabel,
  nav,
  children,
}: {
  logoHref: string;
  logoText?: string;
  logoLabel?: string;
  nav?: ReactNode;
  children?: ReactNode;
}) {
  return (
    <header className="border-b border-home-line">
      <div className={`${container} flex min-h-[72px] flex-wrap items-center justify-between gap-x-6 gap-y-2 py-2 lg:flex-nowrap`}>
        <div className="flex flex-wrap items-center gap-x-7 gap-y-1 lg:shrink-0 lg:flex-nowrap">
          <LogoLink href={logoHref} text={logoText} ariaLabel={logoLabel} />
          {nav}
        </div>
        {children}
      </div>
    </header>
  );
}

/** The page body under the header, at the home page's width. */
export const appMain = `${container} py-8`;
