import { COST_MODEL_URL, type HomeModel } from "./content";
import { ArrowLong, Square } from "./icons";
import { container, eyebrow, h2, mono, tableHead, textLink } from "./styles";

const ERROR_TEXT = "Prices could not be loaded. Try again shortly.";

function Pill({ tag }: { tag: HomeModel["tag"] }) {
  const tone =
    tag === "Preview" ? "border-solid border-home-emerald text-home-emerald" : "border-dashed border-home-muted text-home-muted";
  return (
    <span
      className={`${mono} inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-[0.08em] uppercase ${tone}`}
    >
      {tag}
    </span>
  );
}

function subLine(m: HomeModel): string {
  return m.showId ? `${m.id} · ${m.contextLabel}` : m.contextLabel;
}

function priceClass(m: HomeModel, size: "table" | "card"): string {
  const soon = m.tag === "Soon";
  if (size === "card") return `${mono} text-[28px] leading-none tracking-[-0.03em] ${soon ? "font-normal text-home-muted" : "font-medium"}`;
  return `${mono} leading-none tracking-[-0.03em] ${
    soon ? "text-[clamp(24px,2.4vw,30px)] font-normal text-home-muted" : "text-[clamp(30px,3vw,38px)] font-medium"
  }`;
}

function PriceTable({ models }: { models: HomeModel[] | null }) {
  return (
    <div className="hidden overflow-hidden rounded-[3px] border border-home-line bg-home-surface lg:block">
      <table className="w-full table-fixed border-collapse text-[15px]">
        <caption className="sr-only">Prices per 1M tokens</caption>
        <thead>
          <tr className="border-b border-home-line">
            <th scope="col" className={`${tableHead} w-[30%] text-left`}>
              Model
            </th>
            <th scope="col" className={`${tableHead} w-[17%] text-right`}>
              Input
            </th>
            <th scope="col" className={`${tableHead} w-[17%] text-right`}>
              Output
            </th>
            <th scope="col" className={`${tableHead} w-[14%] text-left`}>
              Measured on
            </th>
            <th scope="col" className={`${tableHead} w-[22%] text-left`}>
              Precision
            </th>
          </tr>
        </thead>
        <tbody>
          {models === null ? (
            <tr>
              <td colSpan={5} className="px-6 py-7 text-[15px] text-home-muted">
                {ERROR_TEXT}
              </td>
            </tr>
          ) : (
            models.map((m) => (
              <tr key={m.id} data-model={m.id} className="border-b border-home-line last:border-b-0">
                <th scope="row" className="px-6 py-7 text-left align-middle font-normal">
                  <span className="flex flex-col items-start gap-2">
                    <span className="font-display text-[24px] leading-[1.2] font-bold tracking-[-0.01em]">{m.name}</span>
                    <Pill tag={m.tag} />
                    <span className={`${mono} text-[13px] text-home-muted`}>{subLine(m)}</span>
                  </span>
                </th>
                <td className="px-6 py-7 text-right align-middle">
                  <span className={priceClass(m, "table")}>{m.input}</span>
                </td>
                <td className="px-6 py-7 text-right align-middle">
                  <span className={priceClass(m, "table")}>{m.output}</span>
                </td>
                <td className={`${mono} px-6 py-7 align-middle text-[16px]`}>{m.gpu}</td>
                <td className="px-6 py-7 align-middle">
                  <span className="flex flex-col gap-0.5">
                    <span className={`${mono} text-[16px] font-semibold text-home-emerald`}>{m.precision}</span>
                    <span className="text-[14px] text-home-muted">{m.precisionNote}</span>
                  </span>
                </td>
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
}

function PriceCards({ models }: { models: HomeModel[] | null }) {
  return (
    <ul className="divide-y divide-home-line rounded-[3px] border border-home-line bg-home-surface lg:hidden">
      {models === null ? (
        <li className="p-5 text-[15px] text-home-muted">{ERROR_TEXT}</li>
      ) : (
        models.map((m) => (
          <li key={m.id} data-model={m.id} className="flex flex-col gap-3 p-5">
            <div>
              <div className="flex items-center justify-between gap-3">
                <span className="font-display text-[22px] leading-[1.2] font-bold tracking-[-0.01em]">{m.name}</span>
                <Pill tag={m.tag} />
              </div>
              <p className={`${mono} mt-1 text-[13px] text-home-muted`}>{subLine(m)}</p>
            </div>
            <dl className="grid grid-cols-2 gap-4">
              <div className="flex flex-col gap-1.5">
                <dt className={`${mono} text-[11px] tracking-[0.06em] text-home-muted uppercase`}>Input</dt>
                <dd className={priceClass(m, "card")}>{m.input}</dd>
              </div>
              <div className="flex flex-col gap-1.5">
                <dt className={`${mono} text-[11px] tracking-[0.06em] text-home-muted uppercase`}>Output</dt>
                <dd className={priceClass(m, "card")}>{m.output}</dd>
              </div>
            </dl>
            <p className={`${mono} text-[13px] text-home-muted`}>
              {m.gpu} · {m.precision}
            </p>
          </li>
        ))
      )}
    </ul>
  );
}

export function Pricing({ models }: { models: HomeModel[] | null }) {
  return (
    <section id="pricing" aria-labelledby="pricing-heading" className="scroll-mt-6">
      <div className={`${container} flex flex-col gap-10 py-16 lg:py-24`}>
        <div className="flex flex-wrap items-end justify-between gap-x-12 gap-y-4">
          <div className="flex max-w-[680px] flex-col gap-3">
            <p className={eyebrow}>Models and pricing</p>
            <h2 id="pricing-heading" className={h2}>
              Priced per million tokens, from measured cost.
            </h2>
          </div>
          <p className={`${mono} text-[13px] tracking-[0.08em] text-home-muted uppercase`}>USD per 1M tokens</p>
        </div>
        <PriceTable models={models} />
        <PriceCards models={models} />
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <span aria-hidden="true" className="flex w-16 shrink-0 items-center">
            <span className="h-0.5 flex-1 bg-home-emerald" />
            <Square className="bg-home-emerald" />
          </span>
          <p className="flex-[1_1_420px] font-display text-[22px] leading-[1.3] font-semibold">
            Every price starts from measured cost at the latency target.
          </p>
          <a href={COST_MODEL_URL} className={`${textLink} inline-flex min-h-11 items-center gap-3 font-semibold no-underline`}>
            See how it is measured
            <ArrowLong />
          </a>
        </div>
      </div>
    </section>
  );
}
