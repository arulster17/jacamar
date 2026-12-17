import Link from "next/link";
import type { ReactNode } from "react";

import { CODE_LINES, codeText, type CodeToken } from "./content";
import { CopyButton } from "./copy-button";
import { ArrowShort } from "./icons";
import { btnGhost, btnMain, container, focusRingInset, mono, textLink } from "./styles";

const TOKEN_CLASS: Record<NonNullable<CodeToken["kind"]>, string> = {
  kw: "text-home-muted",
  str: "text-home-emerald",
  val: "text-home-gold",
};

function Tokens({ tokens }: { tokens: CodeToken[] }): ReactNode {
  return tokens.map((tok, i) =>
    tok.kind ? (
      <span key={i} className={TOKEN_CLASS[tok.kind]}>
        {tok.text}
      </span>
    ) : (
      tok.text
    ),
  );
}

/** The code card: the shown text and the copied text come from the same lines. */
function CodeCard({ apiBase }: { apiBase: string }) {
  const lines = CODE_LINES(apiBase);
  return (
    <div>
      <figure className="m-0 overflow-hidden rounded-[3px] border border-home-line bg-home-surface">
        <figcaption
          className={`${mono} flex h-11 items-center justify-between gap-4 border-b border-home-line pl-4 text-[12px] tracking-[0.04em] sm:pl-6`}
        >
          <span className="truncate text-home-muted">Python · OpenAI SDK</span>
          <span className="flex h-full shrink-0 items-center">
            {/* Below 400 px there is no room to show it, but screen readers still get it. */}
            <span className="sr-only text-home-gold min-[400px]:not-sr-only min-[400px]:inline">
              Change three lines
            </span>
            <span aria-hidden="true" className="ml-4 hidden h-5 w-px bg-home-line min-[400px]:block" />
            <CopyButton text={codeText(apiBase)} />
          </span>
        </figcaption>
        {/* Focusable and named: on phones the lines scroll sideways, and a keyboard user
            must be able to reach their ends (Safari does not focus a scroller by itself). */}
        <pre
          tabIndex={0}
          role="region"
          aria-label="Code sample"
          className={`${mono} overflow-x-auto p-4 text-[12.5px] leading-5 text-home-text sm:p-6 sm:text-[14px] sm:leading-[22px] ${focusRingInset}`}
        >
          <code className="block min-w-max">
            {lines.map((line, i) => {
              const nl = i < lines.length - 1 ? "\n" : "";
              return line.highlight ? (
                // <mark>: the three lines to change, marked in the markup, not by colour alone.
                <mark
                  key={i}
                  className="-mx-4 block bg-home-raised px-4 text-inherit shadow-[inset_2px_0_0_#DDB65E] sm:-mx-6 sm:px-6"
                >
                  <Tokens tokens={line.tokens} />
                  {nl}
                </mark>
              ) : (
                <span key={i}>
                  <Tokens tokens={line.tokens} />
                  {nl}
                </span>
              );
            })}
          </code>
        </pre>
      </figure>
      <p className={`${mono} mt-3 text-[12px] text-home-muted`}>
        Non-streaming responses carry their cost in the X-Loom-Cost-USD header; streams carry it in the final usage
        chunk when you ask for usage.
      </p>
    </div>
  );
}

export function Hero({ apiBase, promo }: { apiBase: string; promo: string | null }) {
  return (
    <section aria-labelledby="hero-heading">
      <div className={`${container} pt-12 pb-14 lg:pt-20 lg:pb-[72px]`}>
        <p className={`${mono} text-[13px] tracking-[0.08em] whitespace-nowrap text-home-muted uppercase`}>
          Inference for open-weight LLMs
        </p>
        <h1
          id="hero-heading"
          className="mt-8 font-display text-[clamp(36px,10vw,64px)] leading-[1.02] font-bold tracking-[-0.025em] sm:text-[clamp(22px,7.6vw,64px)]"
        >
          <span className="block">Open-weight models.</span>
          {/* Phones: this line may wrap, so the h1 stays well above the section h2s. From sm
              it stays on one line: 7.6vw keeps it inside the content box. */}
          <span className="block sm:whitespace-nowrap">OpenAI-compatible API.</span>
          <span className="block">
            Prices set by <span className="text-home-emerald">measurement.</span>
          </span>
        </h1>
        <div className="mt-10 grid grid-cols-1 items-start gap-10 lg:mt-12 lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] lg:gap-14">
          <div className="flex flex-col gap-8">
            <p className="max-w-[46ch] text-[17px] leading-[1.6] text-pretty text-home-muted sm:text-[19px]">
              Every price starts from what the model measured to cost at our latency target, on rented GPUs.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link href="/signin" className={`${btnMain} min-h-[52px] px-6 text-[16px]`}>
                Request access
                <ArrowShort />
              </Link>
              <a href="#pricing" className={`${btnGhost} min-h-[52px] px-6 text-[16px]`}>
                See pricing
              </a>
            </div>
            <div className="flex flex-col gap-2 text-[14px] text-home-muted">
              {promo === null ? null : (
                <p>
                  Approved accounts start with <span className={`${mono} text-home-text`}>{promo}</span> of free credit.
                </p>
              )}
              <p>
                Today the public API answers from a mock engine; both models have run on real GPUs in paid test
                sessions.
              </p>
              <p className="md:hidden">
                Have an account?{" "}
                <Link href="/signin" className={textLink}>
                  Sign in
                </Link>
              </p>
            </div>
          </div>
          <CodeCard apiBase={apiBase} />
        </div>
      </div>
    </section>
  );
}
