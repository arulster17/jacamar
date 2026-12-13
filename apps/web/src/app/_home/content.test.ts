// The home page's content: model tags joined with the registry catalog (prices always
// the dashboard's), and the code sample that is both shown and copied.

import { readFileSync } from "node:fs";
import path from "node:path";

import yaml from "js-yaml";
import { describe, expect, it } from "vitest";

import { catalogFromRegistry, type ModelInfo } from "@/lib/model-catalog";
import { formatPricePerMillion } from "@/lib/money";

import { CODE_LINES, HOME_MODELS, SAMPLE_MODEL_ID, codeText, homeModels } from "./content";

const doc = yaml.load(readFileSync(path.resolve(__dirname, "../../../../../config/models.yaml"), "utf8"));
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

describe("code sample", () => {
  const base = "https://api.example.test/v1";
  const code = codeText(base);

  it("uses the real base URL, key variable and model id, with the guarded loop", () => {
    expect(code).toContain(`base_url="${base}"`);
    expect(code).toContain('os.environ["LOOM_API_KEY"]');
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
    expect(marked).toEqual([`base_url="${base}",`, 'api_key=os.environ["LOOM_API_KEY"],', 'model="qwen3-8b",']);
  });

  it("calls the model tagged Preview", () => {
    const preview = HOME_MODELS.filter((m) => m.tag === "Preview").map((m) => m.id);
    expect(preview).toEqual([SAMPLE_MODEL_ID]);
    expect(code).toContain(`model="${SAMPLE_MODEL_ID}"`);
  });
});
