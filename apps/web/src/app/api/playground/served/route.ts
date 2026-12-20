import { isOrgActive } from "@/lib/authz";
import { playgroundRequestCloud } from "@/lib/data/playground";
import { isRequestId, servedByMock, type ServedAnswer } from "@/lib/playground";
import { currentOrgContext } from "@/lib/session";

export const dynamic = "force-dynamic";

/**
 * Where one of the caller's playground requests was served, from the gateway's own usage
 * event for it (GET ?id=<X-Jacamar-Request-Id>). `found` is false until billing has stored the
 * event; the playground asks again a few times, and shows its demo note only on
 * `mock: true`.
 */
export async function GET(req: Request) {
  const ctx = await currentOrgContext();
  if (!ctx) return Response.json({ error: "Sign in first." }, { status: 401 });
  if (!isOrgActive(ctx)) return Response.json({ error: "This account is not active." }, { status: 403 });
  const id = new URL(req.url).searchParams.get("id");
  if (!isRequestId(id)) return Response.json({ error: "Invalid request id." }, { status: 400 });
  const cloud = await playgroundRequestCloud(ctx, id);
  const answer: ServedAnswer = { found: cloud !== null, mock: servedByMock(cloud) };
  return Response.json(answer, { headers: { "Cache-Control": "no-store" } });
}
