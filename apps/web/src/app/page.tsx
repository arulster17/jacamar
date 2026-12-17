import type { Metadata, Viewport } from "next";
import { redirect } from "next/navigation";
import { connection } from "next/server";

import { auth } from "@/auth";
import { signupPromoLabel } from "@/lib/billing-settings";
import { brandName } from "@/lib/brand";
import { listCatalog } from "@/lib/models";
import { publicApiBase } from "@/lib/services";

import { homeModels, type HomeModel } from "./_home/content";
import { HomePage } from "./_home/home-page";

export async function generateMetadata(): Promise<Metadata> {
  await connection();
  const brand = brandName();
  const tagline = "Open-weight models, OpenAI-compatible API";
  return {
    title: { absolute: brand ? `${brand} · ${tagline}` : tagline },
    description: "An OpenAI-compatible API for open-weight LLMs. Every price starts from measured cost.",
  };
}

export const viewport: Viewport = { themeColor: "#0A1411" };

// Signed-in users go to the dashboard (which sends a pending account on to /pending), as
// before. Everyone else gets the home page. A visitor with no session cookie never
// reaches the database: Auth.js returns before any adapter call without a token.
export default async function Home() {
  if ((await auth())?.user) redirect("/dashboard");
  // Prices from the registry file only (the same rows the dashboard and the gateway
  // read), never the gateway or Redis: no live pool state on a public page.
  let models: HomeModel[] | null;
  try {
    models = homeModels(await listCatalog());
  } catch (e) {
    console.error("home: model registry unreadable", e);
    models = null;
  }
  return <HomePage brand={brandName()} apiBase={publicApiBase()} promo={signupPromoLabel()} models={models} />;
}
