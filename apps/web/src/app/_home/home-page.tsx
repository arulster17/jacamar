// The home page for visitors who are not signed in (mockup D, dark). Pure composition:
// the route (src/app/page.tsx) reads the brand, the API base and the catalog and passes
// them in, so tests render this directly. Nothing here reads live pool state.

import type { HomeModel } from "./content";
import { fontVariables } from "./fonts";
import { HomeFooter } from "./footer";
import { HomeHeader } from "./header";
import { Hero } from "./hero";
import { Pricing } from "./pricing";
import { Architecture, Closing, LimitsStrip, Method, Results } from "./sections";

export interface HomePageProps {
  brand?: string;
  apiBase: string;
  /** The sign-up credit as shown, from LOOM_SIGNUP_PROMO_MICROS (signupPromoLabel()). */
  promo: string;
  models: HomeModel[] | null;
}

export function HomePage({ brand, apiBase, promo, models }: HomePageProps) {
  return (
    <div
      data-landing
      className={`${fontVariables} min-h-screen overflow-x-clip bg-home-ground font-body text-[16px] leading-[1.6] text-home-text antialiased selection:bg-home-emerald-deep selection:text-home-text`}
    >
      <HomeHeader brand={brand} />
      <main>
        <Hero apiBase={apiBase} promo={promo} />
        <LimitsStrip />
        <Pricing models={models} />
        <Method />
        <Results />
        <Architecture />
        <Closing promo={promo} />
      </main>
      <HomeFooter brand={brand} />
    </div>
  );
}
