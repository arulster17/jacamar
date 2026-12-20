import Link from "next/link";

import { LogoLink } from "@/components/logo-link";

import { DOCS_URL } from "./content";
import { btnMain, container, focusRing, navLink } from "./styles";

export function HomeHeader({ brand }: { brand?: string }) {
  return (
    <header className="border-b border-home-line">
      <div className={`${container} flex min-h-[72px] items-center justify-between gap-4`}>
        <LogoLink href="/" text={brand} ariaLabel={brand ? undefined : "Home"} />
        <nav aria-label="Main" className="hidden items-center gap-7 text-[15px] md:flex">
          <a href="#pricing" className={navLink}>
            Pricing
          </a>
          <a href="#results" className={navLink}>
            Results
          </a>
          <a href={DOCS_URL} className={navLink}>
            Docs
          </a>
        </nav>
        <div className="flex items-center gap-4">
          <Link
            href="/signin"
            className={`hidden min-h-11 items-center px-1 text-[15px] text-home-muted no-underline transition-colors hover:text-home-gold md:inline-flex ${focusRing}`}
          >
            Sign in
          </Link>
          <Link href="/signin" className={`${btnMain} min-h-11 px-4 text-[15px] whitespace-nowrap sm:px-5`}>
            Request access
          </Link>
        </div>
      </div>
    </header>
  );
}
