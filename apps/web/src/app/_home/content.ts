// The home page's content: links, the per-model tags, the code sample and the lab's
// figures. Pure (no I/O), so it is unit tested. Only the server side imports it: hero.tsx
// renders CODE_LINES and hands codeText() to the copy button as a plain string prop.

import type { ModelInfo } from "@/lib/model-catalog";
import { formatPricePerMillion } from "@/lib/money";

/** The public repository (Apache-2.0). Docs links point into it: the app has no docs pages. */
export const REPO_URL = "https://github.com/arulster17/jacamar";
export const DOCS_URL = `${REPO_URL}/blob/main/docs/README.md`;
export const COST_MODEL_URL = `${REPO_URL}/blob/main/docs/cost-model.md`;
// docs/benchmark-lab.md, heading "## Phase 0 experiments" (content.test.ts checks the
// file and the heading exist).
export const RESULTS_URL = `${REPO_URL}/blob/main/docs/benchmark-lab.md#phase-0-experiments`;

/** The id the code sample calls: the model tagged "Preview" below. */
export const SAMPLE_MODEL_ID = "qwen3-8b";

export type ModelTag = "Preview" | "Soon";

export interface HomeModelSpec {
  id: string;
  /** The model's short name in the hero's sentence about paid test sessions. */
  shortName: string;
  tag: ModelTag;
  gpu: string;
  precision: string;
  precisionNote: string;
  /** A "Soon" row does not show its id: nothing invites a call to it. */
  showId: boolean;
}

// Tags and hardware for the home page. The owner has not yet confirmed these prices or
// tags (2026-12-13); prices come from config/models.yaml through listCatalog(), so they
// always match the dashboard. Hardware: config/models.yaml `hardware` (qwen3-8b 1x L40S;
// llama-3.3-70b-instruct-fp8 2x H100 SXM, TP=2). The registry marks both rows "preview".
// Today the public API answers from a mock engine; both models ran on real GPUs only in
// paid test sessions, and the 70B's M4 latency check (C10) failed, so the home page tags
// the 70B "Soon".
export const HOME_MODELS: readonly HomeModelSpec[] = [
  {
    id: "qwen3-8b",
    shortName: "Qwen3 8B",
    tag: "Preview",
    gpu: "1x L40S",
    precision: "BF16",
    precisionNote: "The quality gate's reference",
    showId: true,
  },
  {
    id: "llama-3.3-70b-instruct-fp8",
    shortName: "Llama 3.3 70B",
    tag: "Soon",
    gpu: "2x H100",
    precision: "FP8",
    precisionNote: "Quality gate passed against BF16",
    showId: false,
  },
];

/**
 * The hero's line on what answers today, naming the HOME_MODELS rows (static, so it shows
 * even when the catalog cannot be read). True for both rows: each ran on real GPUs in
 * paid M4 test sessions (docs/phase1-m4-acceptance.md); neither serves the public API.
 */
export function heroStatusLine(models: readonly Pick<HomeModelSpec, "shortName">[] = HOME_MODELS): string {
  const names = models.map((m) => m.shortName);
  const list = names.length <= 2 ? names.join(" and ") : `${names.slice(0, -1).join(", ")} and ${names.at(-1)}`;
  return `Today the public API answers from a mock engine; ${list} have run on real GPUs in paid test sessions.`;
}

export interface HomeModel extends HomeModelSpec {
  name: string;
  contextLabel: string;
  input: string;
  output: string;
}

/**
 * HOME_MODELS joined with the catalog by id, in HOME_MODELS order. A catalog row not
 * listed in HOME_MODELS is dropped (a newly priced model appears here only after someone
 * reviews it), and a HOME_MODELS id the catalog no longer offers is left out.
 */
export function homeModels(catalog: readonly ModelInfo[]): HomeModel[] {
  const byId = new Map(catalog.map((m) => [m.id, m]));
  const out: HomeModel[] = [];
  for (const spec of HOME_MODELS) {
    const m = byId.get(spec.id);
    if (!m) continue;
    out.push({
      ...spec,
      name: m.displayName,
      contextLabel: `${Math.round(m.maxContext / 1024)}K context`,
      input: formatPricePerMillion(m.inputPerMtokMicros),
      output: formatPricePerMillion(m.outputPerMtokMicros),
    });
  }
  return out;
}

// ---------------------------------------------------------------------------
// The hero's code sample. The page renders these tokens and the copy button copies
// codeText(), built from the same lines, so what is shown and what is copied match.

export type TokenKind = "kw" | "str" | "val";

export interface CodeToken {
  text: string;
  kind?: TokenKind;
}

export interface CodeLine {
  tokens: CodeToken[];
  /** One of the three lines a user changes from OpenAI code (base URL, key, model). */
  highlight?: boolean;
}

const t = (text: string, kind?: TokenKind): CodeToken => (kind ? { text, kind } : { text });

/** A Python string literal for a URL (JSON escaping is valid Python for these). */
function pyString(s: string): string {
  return JSON.stringify(s);
}

// The playground's guarded loop (src/lib/playground.ts): a usage chunk has an empty
// `choices` list. `flush=True` is left out so the longest line stays under 60 characters.
export function CODE_LINES(apiBase: string): CodeLine[] {
  return [
    { tokens: [t("import", "kw"), t(" os")] },
    { tokens: [t("from", "kw"), t(" openai "), t("import", "kw"), t(" OpenAI")] },
    { tokens: [] },
    { tokens: [t("client = OpenAI(")] },
    { tokens: [t("    base_url="), t(pyString(apiBase), "val"), t(",")], highlight: true },
    { tokens: [t("    api_key="), t('os.environ["JACAMAR_API_KEY"]', "val"), t(",")], highlight: true },
    { tokens: [t(")")] },
    { tokens: [] },
    { tokens: [t("stream = client.chat.completions.create(")] },
    { tokens: [t("    model="), t(pyString(SAMPLE_MODEL_ID), "str"), t(",")], highlight: true },
    {
      tokens: [
        t("    messages=[{"),
        t('"role"', "str"),
        t(": "),
        t('"user"', "str"),
        t(", "),
        t('"content"', "str"),
        t(": "),
        t('"Say hello."', "str"),
        t("}],"),
      ],
    },
    { tokens: [t("    stream="), t("True", "str"), t(",")] },
    { tokens: [t(")")] },
    { tokens: [] },
    { tokens: [t("for", "kw"), t(" chunk "), t("in", "kw"), t(" stream:")] },
    {
      tokens: [
        t("    "),
        t("if", "kw"),
        t(" chunk.choices "),
        t("and", "kw"),
        t(" chunk.choices[0].delta.content:"),
      ],
    },
    { tokens: [t("        print(chunk.choices[0].delta.content, end="), t('""', "str"), t(")")] },
  ];
}

export function lineText(line: CodeLine): string {
  return line.tokens.map((x) => x.text).join("");
}

export function codeText(apiBase: string): string {
  return CODE_LINES(apiBase).map(lineText).join("\n");
}

// ---------------------------------------------------------------------------
// The lab's figures. Static: each comes from a recorded run or a written limit.

export interface Limit {
  value: string;
  unit: string;
  caption: string;
}

export interface LimitGroup {
  label: string;
  /** Shown as large figures above the rule's sentence; none for the quality gate. */
  figures: readonly Limit[];
}

// The lab's latency target, docs/cost-model.md:27 ({ttft_ms: {p95: 1000}, tpot_ms:
// {p95: 50}}) and :39-40 (a load point meets it only if the upper end of each p95's 95%
// CI is within it). The quality gate is named without its limits (the owner, 2026-12-20:
// the page drops the gate's numbers); the rule is docs/quality-gate.md:3-12.
export const LIMITS: readonly [LimitGroup, LimitGroup] = [
  {
    label: "Latency target, p95",
    figures: [
      { value: "1", unit: " s", caption: "to first token" },
      { value: "50", unit: " ms", caption: "per output token" },
    ],
  },
  { label: "Quality gate, against BF16", figures: [] },
];

// docs/benchmark-lab.md, "### Qwen3-8B config sweep result (7a8237d0, 2026-10-10)" (run
// 7a8237d0 on RunPod, chat-sharegpt, 1x L40S): fp8-kv8 5.239 req/s against bf16 2.213
// (2.37x), blended $0.0467 against $0.1032 (45%); its gate was inconclusive on GSM8K.
// Chat only: on fixed-1k-1k the same run measured 2.25x and 46%, so the page names the
// chat workload. The same config on AWS g6e.xlarge (1x L40S, run 95cde129, "### Qwen3-8B
// on AWS g6e.xlarge result (95cde129, 2026-10-11)") FAILED its gate on IFEval (-2.03 pts
// against a 2-pt margin), so the page names both verdicts.
export const METHOD_FIGURES = { loadRatio: "2.4x", costShare: "45%" } as const;

export type GateResult = "pass" | "reference" | "inconclusive";

export interface ResultRow {
  name: string;
  detail: string;
  load: string;
  failsAt: string;
  cost: string;
  gate: GateResult;
  /** Shown under the gate pill, one entry per line. */
  gateNote?: readonly string[];
  /** The lab's decision for this config: selected, or blocked by its gate. Not a serving status. */
  selected: boolean;
}

// Row 1: reports/70b-h100-v2/leaderboard.md, the fixed-1k-1k row (run 9f0853d7 on RunPod,
// 2 req/s, fails at 4, $0.5464 blended, gate pass). Rows 2 and 3:
// reports/8b-config-sweep-v1/leaderboard.md and docs/benchmark-lab.md, "### Qwen3-8B
// config sweep result (7a8237d0, 2026-10-10)" (run 7a8237d0 on RunPod, chat-sharegpt;
// GSM8K -0.28 [-1.14, +0.61] against a -1.00 margin). Row 3's AWS rerun (95cde129) failed
// IFEval: its gate note says so.
export const RESULT_ROWS: readonly ResultRow[] = [
  {
    name: "Llama 3.3 70B",
    detail: "FP8 · 2x H100 · RunPod · 1k in / 1k out",
    load: "2",
    failsAt: "4",
    cost: "$0.5464",
    gate: "pass",
    selected: true,
  },
  {
    name: "Qwen3 8B",
    detail: "BF16 · 1x L40S · RunPod · chat",
    load: "2.213",
    failsAt: "2.449",
    cost: "$0.1032",
    gate: "reference",
    selected: true,
  },
  {
    name: "Qwen3 8B",
    detail: "FP8 weights + FP8 KV cache · 1x L40S · RunPod · chat",
    load: "5.239",
    failsAt: "5.511",
    cost: "$0.0467",
    gate: "inconclusive",
    gateNote: ["GSM8K −0.28 [−1.14, +0.61],", "margin −1.00.", "On AWS: failed IFEval."],
    selected: false,
  },
];
