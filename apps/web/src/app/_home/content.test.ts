// The home page's content: model tags joined with the registry catalog (prices always
// the dashboard's), and the code sample that is both shown and copied.

import { existsSync, readFileSync } from "node:fs";
import path from "node:path";

import yaml from "js-yaml";
import { describe, expect, it } from "vitest";

import { catalogFromRegistry, type ModelInfo } from "@/lib/model-catalog";
import { formatPricePerMillion } from "@/lib/money";

import {
  CODE_LINES,
  COST_MODEL_URL,
  DOCS_URL,
  HOME_MODELS,
  REPO_URL,
  RESULTS_URL,
  SAMPLE_MODEL_ID,
  codeText,
  heroStatusLine,
  homeModels,
} from "./content";

const REPO_ROOT = path.resolve(__dirname, "../../../../..");
const doc = yaml.load(readFileSync(path.join(REPO_ROOT, "config/models.yaml"), "utf8"));
const catalog = catalogFromRegistry(doc);

describe("HOME_MODELS", () => {
  it("lists only servable registry rows", () => {
    const servable = new Set(catalog.map((m) => m.id));
    for (const spec of HOME_MODELS) expect(servable.has(spec.id), spec.id).toBe(true);
  });
});

describe("homeModels", () => {
  it("puts Qwen3 8B first, tagged Preview, at the catalog's own prices", () => {
    const [first] = homeModels(catalog);
    const qwen = catalog.find((m) => m.id === "qwen3-8b")!;
    expect(first).toMatchObject({
      id: "qwen3-8b",
      tag: "Preview",
      showId: true,
      name: qwen.displayName,
      input: formatPricePerMillion(qwen.inputPerMtokMicros),
      output: formatPricePerMillion(qwen.outputPerMtokMicros),
      contextLabel: `${Math.round(qwen.maxContext / 1024)}K context`,
    });
  });

  it("tags the 70B Soon and does not show its id", () => {
    const llama = homeModels(catalog).find((m) => m.id === "llama-3.3-70b-instruct-fp8");
    expect(llama).toMatchObject({ tag: "Soon", showId: false });
  });

  it("drops a catalog row nobody has reviewed for the home page", () => {
    const extra: ModelInfo = { ...catalog[0], id: "new-unreviewed-model", displayName: "New model" };
    const ids = homeModels([...catalog, extra]).map((m) => m.id);
    expect(ids).not.toContain("new-unreviewed-model");
    expect(ids).toEqual(HOME_MODELS.map((m) => m.id));
  });

  it("omits a reviewed id the catalog no longer offers", () => {
    const ids = homeModels(catalog.filter((m) => m.id !== "llama-3.3-70b-instruct-fp8")).map((m) => m.id);
    expect(ids).toEqual(["qwen3-8b"]);
  });
});

describe("heroStatusLine", () => {
  it("names the HOME_MODELS rows by their short names", () => {
    expect(heroStatusLine()).toBe(
      "Today the public API answers from a mock engine; Qwen3 8B and Llama 3.3 70B have run on real GPUs in paid test sessions.",
    );
  });

  it("names the catalog's model for each row (the short name starts its display name)", () => {
    for (const spec of HOME_MODELS) {
      const m = catalog.find((c) => c.id === spec.id)!;
      expect(m.displayName.startsWith(spec.shortName), spec.id).toBe(true);
    }
  });
});

describe("code sample", () => {
  const base = "https://api.example.test/v1";
  const code = codeText(base);

  it("uses the real base URL, key variable and model id, with the guarded loop", () => {
    expect(code).toContain(`base_url="${base}"`);
    expect(code).toContain('os.environ["JACAMAR_API_KEY"]');
    expect(code).toContain('model="qwen3-8b"');
    expect(code).toContain("if chunk.choices and chunk.choices[0].delta.content:");
  });

  it("has no bracketed placeholder and fits the card", () => {
    expect(code).not.toMatch(/\[[A-Z]/);
    for (const line of code.split("\n")) expect(line.length, line).toBeLessThanOrEqual(60);
  });

  it("highlights exactly the base URL, key and model lines", () => {
    const marked = CODE_LINES(base)
      .filter((l) => l.highlight)
      .map((l) => l.tokens.map((x) => x.text).join("").trim());
    expect(marked).toEqual([`base_url="${base}",`, 'api_key=os.environ["JACAMAR_API_KEY"],', 'model="qwen3-8b",']);
  });

  it("calls the model tagged Preview", () => {
    const preview = HOME_MODELS.filter((m) => m.tag === "Preview").map((m) => m.id);
    expect(preview).toEqual([SAMPLE_MODEL_ID]);
    expect(code).toContain(`model="${SAMPLE_MODEL_ID}"`);
  });
});

describe("docs links", () => {
  const prefix = `${REPO_URL}/blob/main/`;

  /** GitHub's anchor for a Markdown heading: lower case, punctuation dropped, spaces to "-". */
  const slug = (heading: string) =>
    heading
      .trim()
      .toLowerCase()
      .replace(/[^\p{L}\p{N}\s_-]/gu, "")
      .replace(/\s/g, "-");

  it("point at files that exist in this repository", () => {
    for (const url of [DOCS_URL, COST_MODEL_URL, RESULTS_URL]) {
      expect(url.startsWith(prefix), url).toBe(true);
      const file = url.slice(prefix.length).split("#")[0];
      expect(existsSync(path.join(REPO_ROOT, file)), file).toBe(true);
    }
  });

  it("send Results to a heading that exists", () => {
    const [file, fragment] = RESULTS_URL.slice(prefix.length).split("#");
    expect(fragment).toBeTruthy();
    const headings = readFileSync(path.join(REPO_ROOT, file), "utf8")
      .split("\n")
      .filter((l) => /^#{1,6} /.test(l))
      .map((l) => slug(l.replace(/^#+ /, "")));
    expect(headings).toContain(fragment);
  });
});
