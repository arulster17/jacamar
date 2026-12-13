import Link from "next/link";

import { LIMITS, METHOD_FIGURES, RESULT_ROWS, RESULTS_URL, type ResultRow } from "./content";
import { ArrowLong, ArrowShort, BracketMark, CheckMark, DashMark, Square } from "./icons";
import { btnMain, container, eyebrow, h2, mono, tableHead, textLink } from "./styles";

// ---------------------------------------------------------------------------

export function LimitsStrip() {
  return (
    <section aria-labelledby="limits-heading" className="border-y border-home-line bg-home-surface">
      <div className={`${container} pt-8 pb-8`}>
        <p id="limits-heading" className={eyebrow}>
          The lab&apos;s limits
        </p>
        <ul className="mt-6 -mx-4 grid grid-cols-2 gap-px bg-home-line lg:-mx-6 lg:grid-cols-4">
          {LIMITS.map((l) => (
            <li key={l.value} className="flex flex-col gap-3 bg-home-surface px-4 py-6 lg:px-6 lg:py-8">
              <Square className="bg-home-emerald" />
              {/* Smaller floor and unit on phones so "0.05 nats" stays on one line in a 2-column cell. */}
              <p
                className={`${mono} text-[clamp(32px,6vw,48px)] leading-none font-medium tracking-[-0.03em] whitespace-nowrap`}
              >
                {l.value}
                <span className="text-[18px] tracking-normal text-home-muted sm:text-[22px]">{l.unit}</span>
              </p>
              <p className="text-[14px] leading-[1.55] text-pretty text-home-muted">{l.caption}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------

const figure = `${mono} text-home-text`;

export function Method() {
  return (
    <section aria-labelledby="method-heading" className="border-t border-home-line">
      <div className={`${container} flex flex-col gap-10 py-16 lg:py-24`}>
        <div className="flex flex-col gap-3">
          <p className={eyebrow}>Method</p>
          <h2 id="method-heading" className={h2}>
            Measured before it is priced.
          </h2>
        </div>
        <ul className="grid grid-cols-1 gap-8 lg:grid-cols-3 lg:gap-10">
          <li className="flex flex-col gap-3 border-t border-home-line pt-5">
            <h3 className="font-display text-[22px] leading-[1.25] font-semibold">The upper bound, not the average</h3>
            <p className="text-[15px] text-pretty text-home-muted">
              A load counts only if the upper end of each p95&apos;s 95% interval, over three runs, stays inside the
              target. Every price is set at that load.
            </p>
          </li>
          <li className="flex flex-col gap-3 border-t border-home-line pt-5">
            <h3 className="font-display text-[22px] leading-[1.25] font-semibold">Quality is a gate</h3>
            <p className="text-[15px] text-pretty text-home-muted">
              A faster config is selected only if it passes the quality gate against BF16. On Qwen3 8B chat, FP8
              weights with an FP8 KV cache held <span className={figure}>{METHOD_FIGURES.loadRatio}</span> BF16&apos;s load for{" "}
              <span className={figure}>{METHOD_FIGURES.costShare}</span> of its blended cost. Its gate was inconclusive,
              so it was not selected.
            </p>
          </li>
          <li className="flex flex-col gap-3 border-t border-home-line pt-5">
            <h3 className="font-display text-[22px] leading-[1.25] font-semibold">Prepaid, so no surprise invoice</h3>
            <p className="text-[15px] text-pretty text-home-muted">
              Every request is checked against your balance before it runs. Usage, balance and keys are in the dashboard.
            </p>
          </li>
        </ul>
      </div>
    </section>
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

/** A config's detail with each "·"-separated part kept whole ("1k in / 1k out" never splits). */
function DetailParts({ detail }: { detail: string }) {
  const parts = detail.split(" · ");
  return parts.map((part, i) => (
    <span key={part}>
      <span className="whitespace-nowrap">{part}</span>
      {i < parts.length - 1 ? " · " : null}
    </span>
  ));
}

export function Results() {
  return (
    <section
      id="results"
      aria-labelledby="results-heading"
      className="scroll-mt-6 border-y border-home-line bg-home-surface"
    >
      <div className={`${container} flex flex-col gap-8 py-16 lg:py-[88px]`}>
        <div className="flex flex-wrap items-end justify-between gap-x-12 gap-y-4">
          <div className="flex flex-col gap-3">
            <p className={eyebrow}>Results</p>
            <h2 id="results-heading" className={h2}>
              Measured in the open
            </h2>
          </div>
          <a href={RESULTS_URL} className={`${textLink} inline-flex min-h-11 items-center gap-3 font-semibold no-underline`}>
            See all results
            <ArrowLong />
          </a>
        </div>
        <div className="relative">
          <div
            role="region"
            aria-labelledby="results-caption"
            tabIndex={0}
            className="overflow-x-auto rounded-[3px] border border-home-line bg-home-ground focus-visible:outline-2 focus-visible:outline-offset-3 focus-visible:outline-home-gold"
          >
            <table className="w-full min-w-[760px] border-collapse text-[15px] lg:min-w-0">
              <caption id="results-caption" className="sr-only">
                Lab results for three configs
              </caption>
              <thead>
                <tr className="border-b border-home-line">
                  <th scope="col" className={`${tableHead} sticky left-0 z-[1] w-[31%] bg-home-ground px-5 text-left`}>
                    Config
                  </th>
                  <th scope="col" className={`${tableHead} w-[18%] px-5 text-right`}>
                    Load at target (req/s)
                  </th>
                  <th scope="col" className={`${tableHead} w-[17%] px-5 text-right`}>
                    Our cost per 1M tokens, blended
                  </th>
                  <th scope="col" className={`${tableHead} w-[21%] px-5 text-left`}>
                    Quality gate
                  </th>
                  <th scope="col" className={`${tableHead} w-[13%] px-5 text-left`}>
                    Lab verdict
                  </th>
                </tr>
              </thead>
              <tbody>
                {RESULT_ROWS.map((r) => {
                  const bg = r.selected ? "bg-home-raised" : "bg-home-ground";
                  return (
                    <tr key={r.detail} className={`border-b border-home-line last:border-b-0 ${bg}`}>
                      <th scope="row" className={`sticky left-0 z-[1] px-5 py-4 text-left align-middle font-normal ${bg}`}>
                        <span className="block font-semibold">{r.name}</span>
                        <span className={`${mono} block text-[13px] text-home-muted`}>
                          <DetailParts detail={r.detail} />
                        </span>
                      </th>
                      <td className="px-5 py-4 text-right align-middle">
                        <span className={`${mono} block text-[15px] whitespace-nowrap`}>{r.load}</span>
                        <span className={`${mono} block text-[12px] whitespace-nowrap text-home-muted`}>fails at {r.failsAt}</span>
                      </td>
                      <td className={`${mono} px-5 py-4 text-right align-middle text-[15px]`}>{r.cost}</td>
                      <td className="px-5 py-4 align-middle">
                        <Gate row={r} />
                      </td>
                      <td className="px-5 py-4 align-middle">
                        <Verdict selected={r.selected} />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {/* Below lg the table scrolls sideways: a fade on the right edge shows there is more. */}
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-px right-px w-8 rounded-r-[3px] bg-linear-to-l from-home-ground to-transparent lg:hidden"
          />
        </div>
        <div className="flex flex-col gap-3">
          <p className="text-[14px] text-pretty text-home-muted">
            Our measured cost to serve, at each run&apos;s October 2026 GPU price; not a customer price. Loads compare
            only within one workload.
          </p>
          <p className="text-[15px] text-home-muted">The bench, the quality gate and the platform are open source.</p>
        </div>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------

const STEPS = [
  { n: "01", title: "Your client", body: "The OpenAI SDK, or any OpenAI-style client." },
  { n: "02", title: "Gateway", body: "OpenAI-compatible, with streaming. Keys, rate limits and balance checks." },
  { n: "03", title: "Pool manager", body: "Starts GPU pods on demand and stops them when idle." },
  { n: "04", title: "GPU pods on RunPod", body: "Mutual TLS to the gateway." },
] as const;

function FlowArrow() {
  return (
    <span aria-hidden="true" className="flex items-center justify-center">
      {/* Below lg: a vertical line with a down triangle. */}
      <span className="flex h-7 flex-col items-center lg:hidden">
        <span className="h-5 w-px bg-home-muted" />
        <span className="size-0 border-x-4 border-t-[6px] border-x-transparent border-t-home-muted" />
      </span>
      {/* lg and up: a horizontal line with a right triangle. */}
      <span className="hidden w-full items-center lg:flex">
        <span className="h-px flex-1 bg-home-muted" />
        <span className="size-0 border-y-4 border-l-[6px] border-y-transparent border-l-home-muted" />
      </span>
    </span>
  );
}

export function Architecture() {
  return (
    <section aria-labelledby="architecture-heading">
      <div className={`${container} flex flex-col gap-10 py-16 lg:py-24`}>
        <div className="flex flex-col gap-3">
          <p className={eyebrow}>Architecture</p>
          <h2 id="architecture-heading" className={h2}>
            From your client to a GPU.
          </h2>
        </div>
        <div className="grid grid-cols-1 lg:grid-cols-[1fr_36px_1fr_36px_1fr_36px_1fr] lg:items-stretch">
          {STEPS.map((s, i) => (
            <div key={s.n} className="contents">
              {i > 0 ? <FlowArrow /> : null}
              <div
                className={`flex flex-col gap-1.5 rounded-[3px] border border-home-line p-5 ${
                  i === STEPS.length - 1 ? "bg-home-raised" : "bg-home-surface"
                }`}
              >
                <span className={`${mono} text-[12px] text-home-muted`}>{s.n}</span>
                <h3 className="font-display text-[20px] leading-[1.25] font-semibold">{s.title}</h3>
                <p className="text-[14px] text-home-muted">{s.body}</p>
              </div>
            </div>
          ))}
        </div>
        <p className="border-t border-home-line pt-5 text-[16px] text-pretty text-home-muted">
          Around it: prepaid, double-entry billing with Stripe Checkout; a dashboard with keys, usage and a playground;
          AWS infrastructure defined in Terraform.
        </p>
      </div>
    </section>
  );
}

// ---------------------------------------------------------------------------

export function Closing({ promo }: { promo: string }) {
  return (
    <section aria-labelledby="access-heading" className="border-y border-home-line bg-home-surface">
      <div
        className={`${container} grid grid-cols-1 gap-8 py-14 lg:grid-cols-[1fr_auto] lg:items-end lg:gap-16 lg:py-[72px]`}
      >
        <div className="flex flex-col gap-3">
          <p className={eyebrow}>Access</p>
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
              <span>
                Approved accounts start with <span className={`${mono} text-home-text`}>{promo}</span> of free credit. Create
                a key in the dashboard.
              </span>
            </li>
          </ol>
        </div>
        <div className="flex flex-col items-stretch gap-3 sm:items-start">
          <Link href="/signin" className={`${btnMain} min-h-[52px] px-6 text-[16px]`}>
            Request access
            <ArrowShort />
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
