// The home page's fonts, self-hosted by next/font at build time (the CSP's font-src
// 'self' allows them; no request goes to Google from the browser). The one font
// definitions file: imported by home-page.tsx and src/components/app-frame.tsx (the
// signed-in pages), never by the root layout. Outside the Next compiler (vitest) these
// loaders are not functions, so a test that renders those modules mocks this one.
// Variable fonts, so no weight option.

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
