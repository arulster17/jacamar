import { isOrgActive } from "@/lib/authz";
import { poolFromAvailability } from "@/lib/model-catalog";
import { listCatalog } from "@/lib/models";
import { STATUS_NOT_KNOWN, type StatusAnswer } from "@/lib/playground-wait";
import { gatewayUrl } from "@/lib/services";
import { currentOrgContext } from "@/lib/session";

export const dynamic = "force-dynamic";

/**
 * How long one gateway read may take. Copied from loadCatalog's read of the same gateway
 * (src/lib/models.ts). Who needs it: the waiting page, so one slow read cannot hold a
 * status check longer than a poll period (5 s).
 */
const GATEWAY_TIMEOUT_MS = 3000;

/**
 * Whether a cold model has started yet, for the playground's wait (src/lib/playground-wait.ts):
 * GET ?model=<id>. Reads only the gateway's public `GET /v1/models/{id}` availability over
 * the internal gateway URL, with no key: no reservation, no rate-limit token. It never
 * falls back to the pool hashes in Redis (src/lib/models.ts parsePoolHash reads a `ready`
 * hash with no replica as unavailable, which would stop the wait on a pool that is only
 * cold). When the gateway cannot be reached the answer says so (`gatewayReached: false`)
 * and the page keeps waiting until its limit. The model id must be one of the catalog's
 * ids, so the route cannot be used to ask the gateway for any other path.
 */
export async function GET(req: Request) {
  const ctx = await currentOrgContext();
  if (!ctx) return Response.json({ error: "Sign in first." }, { status: 401 });
  if (!isOrgActive(ctx)) return Response.json({ error: "This account is not active." }, { status: 403 });
  const model = new URL(req.url).searchParams.get("model");
  let ids: string[];
  try {
    ids = (await listCatalog()).map((m) => m.id);
  } catch {
    return Response.json({ error: "The model list could not be read." }, { status: 503 });
  }
  if (!model || !ids.includes(model)) return Response.json({ error: "Unknown model." }, { status: 400 });

  let answer: StatusAnswer = STATUS_NOT_KNOWN;
  try {
    const res = await fetch(`${gatewayUrl()}/v1/models/${encodeURIComponent(model)}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(GATEWAY_TIMEOUT_MS),
    });
    if (res.ok) {
      const body = (await res.json()) as { id?: unknown; availability?: unknown } | null;
      const pool = body?.id === model ? poolFromAvailability(body.availability) : null;
      // A state the contract does not name is no usable answer: keep STATUS_NOT_KNOWN.
      if (pool && pool.state !== "unknown") {
        answer = { state: pool.state, retryAfterS: pool.retryAfterS ?? null, gatewayReached: true };
      }
    }
  } catch {
    // keep STATUS_NOT_KNOWN: the gateway was not reached or its answer did not parse
  }
  return Response.json(answer, { headers: { "Cache-Control": "no-store" } });
}
