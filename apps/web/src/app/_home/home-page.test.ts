// The home page as rendered: the brand only from LOOM_BRAND_NAME, real links, the code
// card showing exactly the copied text, model tags, and none of the claims the page must
// not make (no Google, no live or always-on wording, no bracketed placeholders).

import { readFileSync } from "node:fs";
import path from "node:path";

import yaml from "js-yaml";
import { createElement, type ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

import { catalogFromRegistry } from "@/lib/model-catalog";

import { codeText, homeModels, type HomeModel } from "./content";
import { HomePage } from "./home-page";

vi.mock("next/link", async () => {
  const { createElement: h } = await import("react");
  return {
    default: ({ href, children, ...rest }: { href: string; children?: ReactNode; [k: string]: unknown }) =>
      h("a", { href, ...rest }, children),
  };
});
vi.mock("@/app/_home/fonts", () => ({ fontVariables: "" }));

const NAME = /(?<![A-Za-z0-9_-])Loom(?![A-Za-z0-9_])/;
const API = "https://api.example.test/v1";
const doc = yaml.load(readFileSync(path.resolve(__dirname, "../../../../../config/models.yaml"), "utf8"));
const MODELS = homeModels(catalogFromRegistry(doc));

function render(brand: string | undefined, models: HomeModel[] | null = MODELS, promo = "$5"): string {
  return renderToStaticMarkup(createElement(HomePage, { brand, apiBase: API, promo, models }));
}

function decode(s: string): string {
  return s
    .replace(/&quot;/g, '"')
    .replace(/&#x27;/g, "'")
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&amp;/g, "&");
}

/** Text with tags removed and whitespace collapsed. */
function text(html: string): string {
  return decode(html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ")).trim();
}

function part(html: string, tag: string): string {
  const m = html.match(new RegExp(`<${tag}[\\s>][\\s\\S]*?</${tag}>`));
  expect(m, `no <${tag}> rendered`).not.toBeNull();
  return m![0];
}

/** The element with this id, up to its matching close tag (no nesting of the same tag inside). */
function byId(html: string, id: string): string {
  const open = html.match(new RegExp(`<(\\w+)[^>]*\\sid="${id}"[^>]*>`));
  expect(open, `no element with id="${id}"`).not.toBeNull();
  const start = open!.index!;
  const end = html.indexOf(`</${open![1]}>`, start);
  return html.slice(start, end);
}

describe("home page with a brand", () => {
  const html = render("Acme Test");

  it("names the brand in the header, beside the bird", () => {
    const header = part(html, "header");
    expect(text(header)).toContain("Acme Test");
    expect(header.match(/<svg[^>]*viewBox="0 0 4 4"[\s\S]*?<\/svg>/)?.[0].match(/<rect /g)).toHaveLength(5);
  });

  it("has one h1 with the three headline lines", () => {
    expect(html.match(/<h1[\s>]/g)).toHaveLength(1);
    expect(text(part(html, "h1"))).toBe("Open-weight models. OpenAI-compatible API. Prices set by measurement.");
  });

  it("keeps the h1 at least 1.25x every h2 on a 390 px phone", () => {
    // A heading's unprefixed (phone) size: text-[clamp(MINpx,Nvw,MAXpx)], read at 390 px.
    const sizeAt390 = (cls: string): number => {
      const m = cls.match(/(?:^|\s)text-\[clamp\(([\d.]+)px,([\d.]+)vw,([\d.]+)px\)\]/);
      expect(m, cls).not.toBeNull();
      const [min, vw, max] = [Number(m![1]), Number(m![2]), Number(m![3])];
      return Math.min(max, Math.max(min, (vw * 390) / 100));
    };
    const classes = (tag: string) => [...html.matchAll(new RegExp(`<${tag}[^>]*class="([^"]*)"`, "g"))].map((m) => m[1]);
    const h1 = sizeAt390(classes("h1")[0]);
    const h2s = classes("h2");
    expect(h2s.length).toBeGreaterThanOrEqual(4);
    for (const c of h2s) expect(h1, c).toBeGreaterThanOrEqual(1.25 * sizeAt390(c));
  });

  it("has headings in order: h2 sections, h3 only under an h2", () => {
    const levels = [...html.matchAll(/<h([1-6])[\s>]/g)].map((m) => Number(m[1]));
    expect(levels[0]).toBe(1);
    for (let i = 1; i < levels.length; i++) expect(levels[i] - levels[i - 1]).toBeLessThanOrEqual(1);
  });

  it("has the pricing and results anchors", () => {
    expect(html).toContain('id="pricing"');
    expect(html).toContain('id="results"');
    expect(html).toContain('href="#pricing"');
    expect(html).toContain('href="#results"');
  });

  it("sends Request access and Sign in to /signin", () => {
    const links = [...html.matchAll(/<a[^>]*href="([^"]*)"[^>]*>([\s\S]*?)<\/a>/g)].map((m) => ({
      href: m[1],
      label: text(m[2]),
    }));
    const access = links.filter((l) => l.label === "Request access");
    const signIn = links.filter((l) => l.label === "Sign in");
    expect(access.length).toBeGreaterThanOrEqual(2);
    expect(signIn.length).toBeGreaterThanOrEqual(2);
    for (const l of [...access, ...signIn]) expect(l.href).toBe("/signin");
  });

  it("shows exactly the text the copy button copies", () => {
    const pre = part(html, "pre");
    expect(decode(pre.replace(/<[^>]+>/g, ""))).toBe(codeText(API));
  });

  it("tags Qwen3 8B Preview and the 70B Soon", () => {
    for (const id of ["qwen3-8b", "llama-3.3-70b-instruct-fp8"]) {
      const rows = [...html.matchAll(new RegExp(`<(tr|li)[^>]*data-model="${id}"[\\s\\S]*?</\\1>`, "g"))];
      expect(rows.length, id).toBe(2); // the table row and the phone card
      for (const r of rows) expect(text(r[0])).toContain(id === "qwen3-8b" ? "Preview" : "Soon");
    }
  });

  it("shows the catalog's prices and hides the 70B's id", () => {
    const pricing = text(byId(html, "pricing"));
    for (const m of MODELS) {
      expect(pricing).toContain(m.input);
      expect(pricing).toContain(m.output);
    }
    expect(pricing).toContain("qwen3-8b");
    expect(pricing).not.toContain("llama-3.3-70b-instruct-fp8");
  });

  it("shows the sign-up credit it is given, in the hero and the closing", () => {
    const shown = text(render("Acme Test", MODELS, "$7.50"));
    expect(shown.match(/start with \$7\.50 of free credit/g)).toHaveLength(2);
    expect(shown).not.toContain("$5");
  });

  it("puts the cost header on non-streaming responses only, under the streaming sample", () => {
    const shown = text(html);
    expect(codeText(API)).toContain("stream=True");
    expect(shown).toContain("Non-streaming responses carry their cost in the X-Loom-Cost-USD header");
    expect(shown).toContain("streams carry it in the final usage chunk when you ask for usage");
  });

  it("labels the lab's verdicts Selected and Blocked, never Ships", () => {
    const results = text(byId(html, "results"));
    expect(results).toContain("Selected");
    expect(results).toContain("Blocked");
    expect(results).not.toMatch(/\bship/i);
  });

  it("captions the results table, with no scroll region, and names the section once", () => {
    expect(html).toMatch(/<caption id="results-caption"/);
    expect(html).not.toContain('role="region"');
    expect(html.match(/aria-labelledby="results-heading"/g)).toHaveLength(1);
  });

  it("labels every field of the results cards", () => {
    const cards = [...html.matchAll(/<dl class="grid grid-cols-2 gap-4 md:grid-cols-3">([\s\S]*?)<\/dl>/g)].map((m) => m[1]);
    expect(cards).toHaveLength(3);
    for (const c of cards) {
      const terms = [...c.matchAll(/<dt[^>]*>([\s\S]*?)<\/dt>/g)].map((m) => text(m[1]));
      expect(terms).toEqual(["Req/s at target", "Blended cost / 1M", "Quality gate"]);
    }
  });

  it("labels the verdict on every results card as the lab's", () => {
    // Below lg the table (and its "Lab verdict" head) is hidden: a bare "Selected" could read as a serving status.
    const cards = [...html.matchAll(/<li class="flex flex-col gap-3 p-5 [^"]*">([\s\S]*?)<\/li>/g)].map((m) => text(m[1]));
    expect(cards).toHaveLength(3);
    for (const c of cards) expect(c).toMatch(/Lab verdict (Selected|Blocked)/);
  });

  it("uses no gradient", () => {
    expect(html).not.toMatch(/linear-gradient|bg-linear-/);
  });
});

describe("home page without a brand", () => {
  const html = render(undefined);

  it("shows no product name and labels the home link", () => {
    expect(html).not.toMatch(NAME);
    expect(part(part(html, "header"), "a")).toContain('aria-label="Home"');
  });
});

describe("what the page never says", () => {
  const all = text(render("Acme Test"));

  it("does not mention Google", () => {
    expect(render("Acme Test")).not.toMatch(/google/i);
  });

  it("makes no live, always-on, uptime or unsourced claims", () => {
    for (const s of [
      "plus 20%",
      "Served",
      "count on",
      "guarantee",
      "Available now",
      "Try it now",
      "always on",
      "uptime",
      "4.454",
      "Each response carries its cost",
      "Ships",
      "two lines", // OpenAI code also changes its model name: three lines
    ]) {
      expect(all, s).not.toContain(s);
    }
    expect(all).not.toMatch(/(^|[^\d.])4x\b/); // the mockup's "4x" (the method's "2.4x" is sourced)
    expect(all).not.toMatch(/\bLive\b/);
    expect(all).not.toMatch(/\bship(s|ped|ping)?\b/i); // lab vocabulary that reads as availability
    expect(all).not.toMatch(/\[[A-Z][A-Z ]+\]/);
  });
});

describe("when the registry cannot be read", () => {
  it("says so in the pricing section and shows no price there", () => {
    const pricing = byId(render("Acme Test", null), "pricing");
    expect(text(pricing)).toContain("Prices could not be loaded.");
    expect(text(pricing)).not.toContain("$0.");
  });
});
