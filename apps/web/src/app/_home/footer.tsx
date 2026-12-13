import { PixelBird } from "@/components/pixel-bird";

import { DOCS_URL, REPO_URL } from "./content";
import { container, navLink } from "./styles";

export function HomeFooter({ brand }: { brand?: string }) {
  return (
    <footer>
      <div className={`${container} flex flex-wrap items-center justify-between gap-x-8 gap-y-4 pt-9 pb-11`}>
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2.5">
          <PixelBird size={16} />
          {brand ? <span className="font-display text-[18px] font-bold">{brand}</span> : null}
          <span className="text-[14px] text-home-muted">Open source, Apache 2.0</span>
        </div>
        <nav aria-label="Footer" className="flex flex-wrap items-center gap-x-7 gap-y-1 text-[15px]">
          <a href="#results" className={navLink}>
            Results
          </a>
          <a href={DOCS_URL} className={navLink}>
            Docs
          </a>
          <a href={REPO_URL} className={navLink}>
            GitHub
          </a>
        </nav>
      </div>
    </footer>
  );
}
