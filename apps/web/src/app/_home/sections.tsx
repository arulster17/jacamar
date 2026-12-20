import Link from "next/link";
import type { ReactNode } from "react";

import { LIMITS, METHOD_FIGURES, RESULT_ROWS, RESULTS_URL, type LimitGroup, type ResultRow } from "./content";
import { BracketMark, CheckMark, DashMark } from "./icons";
import { btnMain, container, fieldLabel, h2, h2Small, mono, tableHeadText, textLink } from "./styles";

// ---------------------------------------------------------------------------

const figure = `${mono} text-home-text`;

/** One of the lab's two rules: its limits as figures (if it shows any), then the rule in a sentence. */
function RuleGroup({ group, children }: { group: LimitGroup; children: ReactNode }) {
  return (
    <div className="border-t border-home-line pt-5">
      <p className={`${mono} text-[12px] tracking-[0.06em] text-home-muted uppercase`}>{group.label}</p>
      {group.figures.length === 0 ? null : (
        <div className="mt-3 flex gap-8">
          {group.figures.map((f) => (
            <div key={f.value} className="flex flex-col gap-1.5">
              <p
                className={`${mono} text-[clamp(26px,3.2vw,34px)] leading-none font-medium tracking-[-0.03em] whitespace-nowrap`}
              >
                {f.value}
                <span className="text-[16px] tracking-normal text-home-muted">{f.unit}</span>
              </p>
              <p className="text-[13px] text-home-muted">{f.caption}</p>
            </div>
          ))}
        </div>
      )}
      <p className="mt-4 max-w-[52ch] text-[15px] text-pretty text-home-muted">{children}</p>
    </div>
  );
}

// ---------------------------------------------------------------------------

function Gate({ row }: { row: ResultRow }) {
  if (row.gate === "pass") {
    return (
      <span
        className={`${mono} inline-flex items-center gap-1.5 rounded-full bg-home-emerald py-0.5 pr-2.5 pl-2 text-[12px] font-semibold tracking-[0.04em] text-home-ground uppercase`}
      >
        <CheckMark />
        Pass
      </span>
    );
  }
  if (row.gate === "reference") {
    return (
      <span className={`${mono} inline-flex items-center gap-1.5 text-[12px] tracking-[0.04em] text-home-muted uppercase`}>
        <BracketMark />
        Reference
      </span>
    );
  }
  return (
    <span className="flex flex-col items-start gap-1.5">
      <span
        className={`${mono} inline-flex items-center gap-1.5 rounded-full border border-dashed border-home-gold py-0.5 pr-2.5 pl-2 text-[12px] font-semibold tracking-[0.04em] text-home-gold uppercase`}
      >
        <DashMark />
        Inconclusive
      </span>
      {row.gateNote ? (
        <span className={`${mono} text-[12px] text-home-muted`}>
          {row.gateNote.map((line) => (
            <span key={line} className="block whitespace-nowrap">
              {line}
            </span>
          ))}
        </span>
      ) : null}
    </span>
  );
}

function Verdict({ selected }: { selected: boolean }) {
  return selected ? (
    <span className="inline-flex items-center gap-2 font-semibold text-home-emerald">
      <span aria-hidden="true" className="block size-2 bg-home-emerald" />
      Selected
    </span>
  ) : (
    <span className="inline-flex items-center gap-2 font-semibold text-home-text">
      <span aria-hidden="true" className="block size-2 border-[1.4px] border-home-muted" />
      Blocked
    </span>
  );
}

/**
 * A config's detail with each "·"-separated part kept whole ("1k in / 1k out" never splits),
 * and each dot kept with the part before it, so no line starts with "·".
 */
function DetailParts({ detail }: { detail: string }) {
  const parts = detail.split(" · ");
  return parts.map((part, i) => (
    <span key={part}>
      <span className="whitespace-nowrap">
        {part}
        {i < parts.length - 1 ? " ·" : null}
      </span>
      {i < parts.length - 1 ? " " : null}
    </span>
  ));
}

/**
 * A load in the table's right-aligned column: an integer gets an invisible ".000" so its
 * units digit sits under those of "2.213" and "5.239". Nothing prints "2.000".
 */
function AlignedLoad({ value }: { value: string }) {
  return (
    <>
      {value}
      {value.includes(".") ? null : (
        <span aria-hidden="true" className="invisible">
          .000
        </span>
      )}
    </>
  );
}

/** Below lg: one card per config, every field labelled. */
function ResultCards() {
  return (
    <ul className="divide-y divide-home-line overflow-hidden rounded-[3px] border border-home-line lg:hidden">
      {RESULT_ROWS.map((r) => (
        <li key={r.detail} className={`flex flex-col gap-3 p-5 ${r.selected ? "bg-home-raised" : "bg-home-ground"}`}>
          <div className="flex items-start justify-between gap-3">
            <span className="font-display text-[18px] leading-[1.25] font-semibold">{r.name}</span>
            <span className="flex shrink-0 flex-col items-end gap-1.5">
              <span className={fieldLabel}>Lab verdict</span>
              <Verdict selected={r.selected} />
            </span>
          </div>
          {/* Full width under the name and verdict: beside the verdict, a part that does not wrap ran into it on phones. */}
          <p className={`${mono} text-[13px] text-home-muted`}>
            <DetailParts detail={r.detail} />
          </p>
          {/* Three columns from md: below it a third column is too narrow for the gate's note, which does not wrap. */}
          <dl className="grid grid-cols-2 gap-4 md:grid-cols-3">
            <div className="flex flex-col gap-1.5">
              <dt className={fieldLabel}>Req/s at target</dt>
              <dd>
                <span className={`${mono} block text-[17px] leading-[1.3]`}>{r.load}</span>
                <span className={`${mono} block text-[12px] text-home-muted`}>fails at {r.failsAt}</span>
              </dd>
            </div>
            <div className="flex flex-col gap-1.5">
              <dt className={fieldLabel}>Blended cost / 1M</dt>
              <dd className={`${mono} text-[17px] leading-[1.3]`}>{r.cost}</dd>
            </div>
            <div className="col-span-2 flex flex-col gap-1.5 md:col-span-1">
              <dt className={fieldLabel}>Quality gate</dt>
              <dd>
                <Gate row={r} />
              </dd>
            </div>
          </dl>
        </li>
      ))}
    </ul>
  );
}

/** From lg: the same rows as a table. */
function ResultTable() {
  return (
    <div className="hidden overflow-hidden rounded-[3px] border border-home-line bg-home-ground lg:block">
      <table className="w-full border-collapse text-[15px]">
        <caption id="results-caption" className="sr-only">
          Lab results for three configs
        </caption>
        <thead>
          <tr className="border-b border-home-line">
            {/* px-5, the same as the cells, so the right-aligned heads end where their numbers do. */}
            <th scope="col" className={`${tableHeadText} w-[31%] px-5 text-left`}>
              Config
            </th>
            <th scope="col" className={`${tableHeadText} w-[15%] px-5 text-right`}>
              Req/s at target
            </th>
            <th scope="col" className={`${tableHeadText} w-[15%] px-5 text-right`}>
              {/* No-break spaces keep the unit whole: "Blended" over "cost / 1M", never "/ 1M" alone. */}
              Blended cost{" / "}1M
            </th>
            <th scope="col" className={`${tableHeadText} w-[25%] px-5 text-left`}>
              Quality gate
            </th>
            <th scope="col" className={`${tableHeadText} w-[14%] px-5 text-left`}>
              Lab verdict
            </th>
          </tr>
        </thead>
        <tbody>
          {RESULT_ROWS.map((r) => (
            <tr
              key={r.detail}
              className={`border-b border-home-line last:border-b-0 ${r.selected ? "bg-home-raised" : "bg-home-ground"}`}
            >
              <th scope="row" className="px-5 py-4 text-left align-middle font-normal">
                <span className="block font-semibold">{r.name}</span>
                <span className={`${mono} block text-[13px] text-home-muted`}>
                  <DetailParts detail={r.detail} />
                </span>
              </th>
              <td className="px-5 py-4 text-right align-middle">
                <span className={`${mono} block text-[15px] whitespace-nowrap`}>
                  <AlignedLoad value={r.load} />
                </span>
                <span className={`${mono} block text-[12px] whitespace-nowrap text-home-muted`}>
                  fails at <AlignedLoad value={r.failsAt} />
                </span>
              </td>
              <td className={`${mono} px-5 py-4 text-right align-middle text-[15px]`}>{r.cost}</td>
              <td className="px-5 py-4 align-middle">
                <Gate row={r} />
              </td>
              <td className="px-5 py-4 align-middle">
                <Verdict selected={r.selected} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Results() {
  return (
    <section
      id="results"
      aria-labelledby="results-heading"
      className="scroll-mt-6 border-y border-home-line bg-home-surface"
    >
      <div className={`${container} flex flex-col gap-10 py-16 lg:py-24`}>
        <div className="flex flex-wrap items-baseline-last justify-between gap-x-12 gap-y-4">
          <h2 id="results-heading" className={h2}>
            Measured before priced.
          </h2>
          <a href={RESULTS_URL} className={`${textLink} inline-flex min-h-11 items-center font-semibold underline`}>
            See all results
          </a>
        </div>
        <div className="grid grid-cols-1 gap-10 md:grid-cols-2 md:gap-12">
          <RuleGroup group={LIMITS[0]}>
            A load counts only if the upper end of each p95&apos;s 95% interval, over three runs, stays inside the
            target. Every price is set at that load.
          </RuleGroup>
          <RuleGroup group={LIMITS[1]}>
            A faster config is selected only if it passes the quality gate: its next-token probabilities and task
            scores are compared with BF16&apos;s. On Qwen3 8B chat, FP8 weights
            with an FP8 KV cache held <span className={figure}>{METHOD_FIGURES.loadRatio}</span> BF16&apos;s load for{" "}
            <span className={figure}>{METHOD_FIGURES.costShare}</span> of its blended cost. Its gate was inconclusive on
            RunPod and failed IFEval on AWS, so it was not selected.
          </RuleGroup>
        </div>
        <div className="flex flex-col gap-4">
          <ResultCards />
          <ResultTable />
          <p className="text-[14px] text-pretty text-home-muted">
            Our measured cost to serve, at each run&apos;s October 2026 GPU price; not a customer price. Loads compare
            only within one workload.
          </p>
        </div>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------

const STEPS = [
  { title: "Gateway", body: "OpenAI-compatible, with streaming. Keys, rate limits and balance checks." },
  { title: "Pool manager", body: "Starts pods on demand and stops them when idle." },
  {
    title: "GPU pods on RunPod",
    body: "Mutual TLS to the gateway. Used in paid test sessions; mock pods answer the public API today.",
  },
] as const;

export function Architecture() {
  return (
    <section aria-labelledby="architecture-heading">
      <div
        className={`${container} grid grid-cols-1 gap-8 py-12 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-14 lg:py-16`}
      >
        <div className="flex flex-col gap-4">
          <h2 id="architecture-heading" className={h2Small}>
            From your client to the engine.
          </h2>
          <p className="text-[15px] text-pretty text-home-muted">
            Around it: prepaid, double-entry billing with Stripe Checkout; a dashboard with keys, usage and a playground;
            AWS infrastructure defined in Terraform.
          </p>
        </div>
        <dl>
          {STEPS.map((s) => (
            <div
              key={s.title}
              className="border-t border-home-line py-4 last:border-b sm:grid sm:grid-cols-[200px_1fr] sm:gap-6"
            >
              <dt className="font-display text-[18px] leading-[1.35] font-semibold">{s.title}</dt>
              <dd className="mt-1 text-[15px] text-home-muted sm:mt-0">{s.body}</dd>
            </div>
          ))}
        </dl>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------

export function Closing({ promo }: { promo: string | null }) {
  return (
    <section aria-labelledby="access-heading" className="border-y border-home-line bg-home-surface">
      <div
        className={`${container} grid grid-cols-1 gap-8 py-14 lg:grid-cols-[1fr_auto] lg:items-end lg:gap-16 lg:py-[72px]`}
      >
        <div className="flex flex-col gap-3">
          <h2
            id="access-heading"
            className="font-display text-[clamp(28px,5vw,40px)] leading-[1.05] font-bold tracking-[-0.02em] text-balance"
          >
            Keep your OpenAI SDK. Change the URL, the key and the model.
          </h2>
          <ol className="mt-3 flex flex-col gap-2.5 text-[15px] text-home-muted">
            <li className="flex gap-0">
              <span className={`${mono} w-6 shrink-0 text-[14px] text-home-emerald`}>1</span>
              <span>Sign in with an email link.</span>
            </li>
            <li className="flex gap-0">
              <span className={`${mono} w-6 shrink-0 text-[14px] text-home-emerald`}>2</span>
              <span>A person reviews every new account.</span>
            </li>
            <li className="flex gap-0">
              <span className={`${mono} w-6 shrink-0 text-[14px] text-home-emerald`}>3</span>
              {promo === null ? (
                <span>Once approved, create a key in the dashboard.</span>
              ) : (
                <span>
                  Approved accounts start with <span className={`${mono} text-home-text`}>{promo}</span> of free credit.
                  Create a key in the dashboard.
                </span>
              )}
            </li>
          </ol>
        </div>
        <div className="flex flex-col items-stretch gap-3 sm:items-start">
          <Link href="/signin" className={`${btnMain} min-h-[52px] px-6 text-[16px]`}>
            Request access
          </Link>
          <p className="text-[14px] text-home-muted">
            Have an account?{" "}
            <Link href="/signin" className={textLink}>
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </section>
  );
}
