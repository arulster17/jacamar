import { randomUUID } from "node:crypto";

import { beforeAll, describe, expect, it } from "vitest";

import { hashApiKey, isWellFormed } from "@/lib/apikeys";
import { AuthzError, type Actor } from "@/lib/authz";
import { getPool } from "@/lib/db";
import { createKey, listKeys } from "@/lib/data/keys";
import { getPlaygroundKey, playgroundRequestCloud, revokePlaygroundKeys } from "@/lib/data/playground";

import { activeUser, addMember, hasDb, makeAdmin, signUp } from "./helpers";

async function rowFor(plaintext: string) {
  const r = await getPool().query("SELECT * FROM api_keys WHERE key_hash = $1", [hashApiKey(plaintext)]);
  return r.rows[0];
}

describe.skipIf(!hasDb)("playground session keys", () => {
  let admin: Actor;
  beforeAll(async () => {
    admin = await makeAdmin();
  });

  it("mints a well-formed key for the caller's org, stores only its hash, and reuses it", async () => {
    const u = await activeUser(admin);
    const k1 = await getPlaygroundKey(u);
    expect(isWellFormed(k1)).toBe(true);
    const row = await rowFor(k1);
    expect(row).toMatchObject({ org_id: u.orgId, created_by: u.userId, name: "Playground", scopes: ["playground"], revoked_at: null });
    expect(await getPlaygroundKey(u)).toBe(k1);
    // Hidden from the API keys page.
    expect((await listKeys(u)).map((k) => k.id)).not.toContain(row.id);
  });

  it("is refused for an org that is not active", async () => {
    const pending = await signUp();
    await expect(getPlaygroundKey(pending)).rejects.toBeInstanceOf(AuthzError);
  });

  it("rotates after the TTL: the old key is revoked, a new one minted", async () => {
    const u = await activeUser(admin);
    const old = await getPlaygroundKey(u);
    await getPool().query("UPDATE api_keys SET created_at = now() - interval '2 hours' WHERE key_hash = $1", [hashApiKey(old)]);
    const fresh = await getPlaygroundKey(u);
    expect(fresh).not.toBe(old);
    expect((await rowFor(old)).revoked_at).not.toBeNull();
    expect((await rowFor(fresh)).revoked_at).toBeNull();
  });

  it("is per user and per org, and sign-out revokes only that user's keys", async () => {
    const u = await activeUser(admin);
    const v = await activeUser(admin);
    const ku = await getPlaygroundKey(u);
    const kv = await getPlaygroundKey(v);
    expect(ku).not.toBe(kv);
    expect((await rowFor(kv)).org_id).toBe(v.orgId);
    expect(await revokePlaygroundKeys(u.userId)).toBe(1);
    expect((await rowFor(ku)).revoked_at).not.toBeNull();
    expect((await rowFor(kv)).revoked_at).toBeNull();
  });
});

/** A usage event for `keyId` with the given id and cloud, as billing stores it. */
async function event(ctx: { orgId: string }, keyId: string, cloud: string, at = new Date()): Promise<string> {
  const id = randomUUID();
  await getPool().query(
    `INSERT INTO usage_events (id, org_id, api_key_id, model_id, price_version, cloud, prompt_tokens,
       completion_tokens, latency_ms, status, cost_micros, created_at)
     VALUES ($1, $2, $3, 'qwen3-8b', '77000:77000:368000', $4, 10, 5, 100, 'ok', 1000, $5)`,
    [id, ctx.orgId, keyId, cloud, at],
  );
  return id;
}

describe.skipIf(!hasDb)("playground request cloud (the demo note's signal)", () => {
  let admin: Actor;
  beforeAll(async () => {
    admin = await makeAdmin();
  });

  it("reads the cloud of the caller's own playground request, local or runpod", async () => {
    const u = await activeUser(admin);
    const keyId = (await rowFor(await getPlaygroundKey(u))).id;
    expect(await playgroundRequestCloud(u, await event(u, keyId, "local"))).toBe("local");
    expect(await playgroundRequestCloud(u, await event(u, keyId, "runpod"))).toBe("runpod");
  });

  it("finds nothing for a missing event, another user's or org's request, or an older one", async () => {
    const u = await activeUser(admin);
    const v = await activeUser(admin);
    const uKey = (await rowFor(await getPlaygroundKey(u))).id;
    const vKey = (await rowFor(await getPlaygroundKey(v))).id;
    expect(await playgroundRequestCloud(u, randomUUID())).toBeNull();
    expect(await playgroundRequestCloud(u, await event(v, vKey, "local"))).toBeNull();
    // Same org, another member's playground key.
    const w = await addMember(u.orgId, "member");
    const wKey = (await rowFor(await getPlaygroundKey(w))).id;
    expect(await playgroundRequestCloud(u, await event(u, wKey, "local"))).toBeNull();
    // The caller's own ordinary API key (not the playground's).
    const apiKey = (await createKey(u, { name: "ci", spendLimitMicros: null })).id;
    expect(await playgroundRequestCloud(u, await event(u, apiKey, "local"))).toBeNull();
    expect(await playgroundRequestCloud(u, await event(u, uKey, "local", new Date(Date.now() - 2 * 86_400_000)))).toBeNull();
  });
});
