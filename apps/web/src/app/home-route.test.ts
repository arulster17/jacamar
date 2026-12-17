// The "/" route: signed-in users still go to the dashboard (before any catalog read);
// everyone else gets the home page, with the API base from LOOM_PUBLIC_API_URL, and the
// page still renders when the registry cannot be read. The title and the page header follow
// LOOM_BRAND_NAME.

import { createElement, type ReactElement, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  auth: vi.fn(),
  listCatalog: vi.fn(),
  redirect: vi.fn((to: string) => {
    throw new Error(`NEXT_REDIRECT ${to}`);
  }),
}));

vi.mock("@/auth", () => ({ auth: mocks.auth }));
vi.mock("next/navigation", () => ({ redirect: mocks.redirect }));
vi.mock("next/server", () => ({ connection: vi.fn(async () => undefined) }));
vi.mock("@/lib/models", () => ({ listCatalog: mocks.listCatalog }));
vi.mock("@/app/_home/fonts", () => ({ fontVariables: "" }));
vi.mock("next/link", async () => {
  const { createElement: h } = await import("react");
  return {
    default: ({ href, children, ...rest }: { href: string; children?: ReactNode; [k: string]: unknown }) =>
      h("a", { href, ...rest }, children),
  };
});

import Home, { generateMetadata } from "./page";

const NAME = /(?<![A-Za-z0-9_-])Loom(?![A-Za-z0-9_])/;
const CATALOG = [
  {
    id: "qwen3-8b",
    displayName: "Qwen3 8B",
    maxContext: 32768,
    inputPerMtokMicros: 77_000,
    cachedInputPerMtokMicros: 77_000,
    outputPerMtokMicros: 368_000,
    status: "preview",
    startupNote: null,
  },
];

const saved: Record<string, string | undefined> = {};
const VARS = ["LOOM_BRAND_NAME", "LOOM_PUBLIC_API_URL", "LOOM_SIGNUP_PROMO_MICROS"];

beforeEach(() => {
  for (const v of VARS) saved[v] = process.env[v];
  mocks.auth.mockReset();
  mocks.listCatalog.mockReset();
  mocks.redirect.mockClear();
});

afterEach(() => {
  for (const v of VARS) {
    if (saved[v] === undefined) delete process.env[v];
    else process.env[v] = saved[v];
  }
});

async function renderHome(): Promise<string> {
  const node = (await Home()) as ReactElement;
  return renderToStaticMarkup(createElement("div", null, node));
}

describe("home route", () => {
  it("sends a signed-in user to /dashboard without reading the catalog", async () => {
    mocks.auth.mockResolvedValue({ user: { id: "u1", email: "user@example.test" } });
    await expect(Home()).rejects.toThrow("NEXT_REDIRECT");
    expect(mocks.redirect).toHaveBeenCalledWith("/dashboard");
    expect(mocks.listCatalog).not.toHaveBeenCalled();
  });

  it("renders the home page for a visitor, with the configured API base", async () => {
    mocks.auth.mockResolvedValue(null);
    mocks.listCatalog.mockResolvedValue(CATALOG);
    process.env.LOOM_PUBLIC_API_URL = "https://api.route-test.example/v1/";
    const html = await renderHome();
    expect(mocks.redirect).not.toHaveBeenCalled();
    const shown = html.replace(/<[^>]+>/g, "").replace(/&quot;/g, '"');
    expect(shown).toContain('base_url="https://api.route-test.example/v1"');
    expect(html).toContain("$0.077");
  });

  it("shows the sign-up credit the approval grants (LOOM_SIGNUP_PROMO_MICROS)", async () => {
    mocks.auth.mockResolvedValue(null);
    mocks.listCatalog.mockResolvedValue(CATALOG);
    process.env.LOOM_SIGNUP_PROMO_MICROS = "7500000";
    const shown = (await renderHome()).replace(/<[^>]+>/g, "");
    expect(shown.match(/start with \$7\.50 of free credit/g)).toHaveLength(2);
    expect(shown).not.toContain("$5 of free credit");
  });

  it("names LOOM_BRAND_NAME in the page header", async () => {
    mocks.auth.mockResolvedValue(null);
    mocks.listCatalog.mockResolvedValue(CATALOG);
    process.env.LOOM_BRAND_NAME = "Acme Route Brand";
    const header = (await renderHome()).match(/<header[\s>][\s\S]*?<\/header>/)?.[0] ?? "";
    expect(header.replace(/<[^>]+>/g, " ")).toContain("Acme Route Brand");
  });

  it("names no product in the page when LOOM_BRAND_NAME is unset, and labels the home link", async () => {
    mocks.auth.mockResolvedValue(null);
    mocks.listCatalog.mockResolvedValue(CATALOG);
    delete process.env.LOOM_BRAND_NAME;
    const html = await renderHome();
    expect(html).not.toMatch(NAME);
    expect(html).not.toContain("Acme Route Brand");
    expect(html.match(/<header[\s>][\s\S]*?<\/header>/)?.[0]).toContain('aria-label="Home"');
  });

  it("still renders when the registry cannot be read", async () => {
    mocks.auth.mockResolvedValue(null);
    mocks.listCatalog.mockRejectedValue(new Error("ENOENT"));
    const err = vi.spyOn(console, "error").mockImplementation(() => undefined);
    try {
      const html = await renderHome();
      expect(html).toContain("Prices could not be loaded.");
      expect(err).toHaveBeenCalled();
    } finally {
      err.mockRestore();
    }
  });
});

describe("home metadata", () => {
  async function title(): Promise<string> {
    const meta = await generateMetadata();
    const t = meta.title as { absolute?: string };
    expect(typeof t.absolute).toBe("string");
    return t.absolute!;
  }

  it("names the brand when LOOM_BRAND_NAME is set", async () => {
    process.env.LOOM_BRAND_NAME = "Acme Test";
    expect(await title()).toContain("Acme Test");
  });

  it("names no product when it is unset", async () => {
    delete process.env.LOOM_BRAND_NAME;
    const t = await title();
    expect(t).not.toMatch(NAME);
    expect(t.length).toBeGreaterThan(0);
  });
});
