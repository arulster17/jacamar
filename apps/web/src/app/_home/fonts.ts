// The home page's fonts, self-hosted by next/font at build time (the CSP's font-src
// 'self' allows them; no request goes to Google from the browser). Imported only by
// home-page.tsx: outside the Next compiler (vitest) these loaders are not functions, and
// the root layout is imported by tests. Variable fonts, so no weight option.

import { Bricolage_Grotesque, Instrument_Sans, JetBrains_Mono } from "next/font/google";

const display = Bricolage_Grotesque({
  subsets: ["latin"],
  axes: ["opsz"],
  variable: "--font-home-display",
  display: "swap",
});

const body = Instrument_Sans({ subsets: ["latin"], variable: "--font-home-body", display: "swap" });

const code = JetBrains_Mono({ subsets: ["latin"], variable: "--font-home-code", display: "swap" });

/** Class names that define the three CSS variables; put them on the page's wrapper. */
export const fontVariables = `${display.variable} ${body.variable} ${code.variable}`;
