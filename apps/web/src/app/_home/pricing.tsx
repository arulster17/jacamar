import { COST_MODEL_URL, type HomeModel } from "./content";
import { container, fieldLabel, h2, mono, tableHead, textLink } from "./styles";

const ERROR_TEXT = "Prices could not be loaded. Try again shortly.";
/** The registry was read but lists none of the home page's models (all disabled or unpriced). */
const EMPTY_TEXT = "No models are listed right now.";

/** The text to show in place of rows: null when there are rows to show. */
function noRowsText(models: HomeModel[] | null): string | null {
  if (models === null) return ERROR_TEXT;
  return models.length === 0 ? EMPTY_TEXT : null;
}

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
    soon ? "font-normal text-home-muted" : "font-medium"
  } text-[clamp(30px,3vw,38px)]`;
}

function PriceTable({ models }: { models: HomeModel[] | null }) {
  return (
    <div className="hidden overflow-hidden rounded-[3px] border border-home-line bg-home-surface lg:block">
      <table className="w-full table-fixed border-collapse text-[15px]">
        <caption className="sr-only">Prices in USD per 1M tokens</caption>
        <thead>
          <tr className="border-b border-home-line">
            <th scope="col" className={`${tableHead} w-[32%] text-left`}>
              Model
            </th>
            <th scope="col" className={`${tableHead} w-[17%] text-right`}>
              Input / 1M
            </th>
            <th scope="col" className={`${tableHead} w-[17%] text-right`}>
              Output / 1M
            </th>
            <th scope="col" className={`${tableHead} w-[14%] text-left`}>
              Measured on
            </th>
            <th scope="col" className={`${tableHead} w-[20%] text-left`}>
              Precision
            </th>
          </tr>
        </thead>
        <tbody>
          {models === null || models.length === 0 ? (
            <tr>
              <td colSpan={5} className="px-6 py-7 text-[15px] text-home-muted">
                {noRowsText(models)}
              </td>
            </tr>
          ) : (
            models.map((m) => (
              <tr key={m.id} data-model={m.id} className="border-b border-home-line last:border-b-0">
                <th scope="row" className="px-6 py-7 text-left align-middle font-normal">
                  <span className="flex flex-col items-start gap-2">
                    {/* Pill under the name below xl, beside it from xl: the same layout in every row. */}
                    <span className="flex flex-col items-start gap-2 xl:flex-row xl:items-baseline xl:gap-3">
                      <span className="font-display text-[24px] leading-[1.2] font-bold tracking-[-0.01em]">{m.name}</span>
                      <Pill tag={m.tag} />
                    </span>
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
      {models === null || models.length === 0 ? (
        <li className="p-5 text-[15px] text-home-muted">{noRowsText(models)}</li>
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
                <dt className={fieldLabel}>Input / 1M</dt>
                <dd className={priceClass(m, "card")}>{m.input}</dd>
              </div>
              <div className="flex flex-col gap-1.5">
                <dt className={fieldLabel}>Output / 1M</dt>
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
    <section id="pricing" aria-labelledby="pricing-heading" className="scroll-mt-6 border-t border-home-line">
      <div className={`${container} flex flex-col gap-10 py-16 lg:py-24`}>
        <div className="flex flex-wrap items-baseline-last justify-between gap-x-12 gap-y-4">
          <h2 id="pricing-heading" className={`${h2} max-w-[680px]`}>
            Priced per million tokens, from measured cost.
          </h2>
          <a href={COST_MODEL_URL} className={`${textLink} inline-flex min-h-11 items-center font-semibold underline`}>
            How cost is measured
          </a>
        </div>
        <PriceTable models={models} />
        <PriceCards models={models} />
      </div>
    </section>
  );
}
