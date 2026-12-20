"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { focusRing } from "@/app/_home/styles";

export function NavLinks({ links }: { links: { href: string; label: string }[] }) {
  const path = usePathname();
  return (
    <nav aria-label="Dashboard" className="flex flex-wrap gap-x-1 text-[15px] lg:flex-nowrap">
      {links.map((l) => {
        const active = l.href === "/dashboard" ? path === l.href : path.startsWith(l.href);
        return (
          <Link
            key={l.href}
            href={l.href}
            aria-current={active ? "page" : undefined}
            className={`inline-flex min-h-11 items-center rounded-[3px] px-2.5 no-underline transition-colors ${focusRing} ${active ? "bg-home-raised text-home-gold" : "text-home-text hover:text-home-gold"}`}
          >
            {l.label}
          </Link>
        );
      })}
    </nav>
  );
}
