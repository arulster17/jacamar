# Rolling over the pod CA under load: no trust failures, three short restart gaps

The gateway talks to each GPU pod's proxy over mutual TLS. The certificates on both sides
are signed by the pod CA, a private certificate authority the platform owns. This page is
about replacing that CA while traffic flows. Design: [m4-1-ca-rollover-spec.md](../m4-1-ca-rollover-spec.md)
(M4-1). Procedure: [runbook-pod-ca.md](../runbook-pod-ca.md). Results: item B20 in
[phase1-m3-acceptance.md](../phase1-m3-acceptance.md) and item C19 in
[phase1-m4-acceptance.md](../phase1-m4-acceptance.md).

## Problem

Before M4-1, a pod trusted only the CA that signed it, and the gateway trusted only the
current CA, so a switch broke mutual TLS until every pod was re-keyed
([spec](../m4-1-ca-rollover-spec.md#goal-and-scope)). The goal: replace the CA under load
with no request failing for a trust reason, and every other failure recorded, not
silently dropped.

## Measurement

B20 runs the rollover under load on the box (the one AWS instance that runs the platform),
with mock pods instead of GPUs.

**The first run (2026-12-02, release 7b07406) was corrected to partly** on 2026-12-05
([details](../phase1-m3-acceptance.md#b20-in-detail-the-first-run-2026-12-02-release-7b07406)).
It found 0 trust failures, but its gateway half could not have seen one, and its proxy
half covered only part of the window. Each recreated pool manager
terminated its mock pods, which deleted their proxy logs, so the proxy side was read only
up to each gate. The gateway logged only the exception's class name, so a rejected
certificate looked like a refused connection.

**The re-run (2026-12-08, release 24324b4) passed**
([details](../phase1-m3-acceptance.md#b20-in-detail-2026-12-08-release-24324b4)). Over the
whole window (00:33:00Z to 00:55Z) no trust failure was found in the gateway's lines, the
manager's, or any of the window's 8 proxy logs. Two positive controls proved the searches
could see one: a trust probe made the gateway log a deliberate `CERTIFICATE_VERIFY_FAILED`,
and each live proxy logged a handshake sent without a client certificate.

Requests still failed; each failure is recorded with its step and cause. Of 4,200
requests: 2,403 × 200 (5 streams cut after the 200, so 2,398 completed), 1,272 × 429,
322 × 503 and 203 × 502, all in or just after the three manager-recreate windows:

- 502: 202 connection refused to the terminated old pods, plus one name-lookup error at
  step 3.
- 503 `model_unavailable`: 12 while the pool was cold at step 2, the rest while the new
  pods started (26 s from create to ready).
- 429: 1,124 at the gateway's per-key limit and 148 at Caddy's per-address limit (cause
  inferred: Caddy logs no line), both because the unpaced load client sent its next
  request at once after each fast 502 or 503.

None carried a TLS reason. The 503s' `Retry-After` was the cold-start estimate, since the
mock pods die with the manager. B20's rule does not check that header.

## Fix

- **Two trusted CAs during the change.** A new secret, `pod-ca-next`, puts a second CA into
  one trust bundle used by the gateway, the manager and every pod. The rollover is three
  deploys: add (both trusted, old signs), switch (new signs), drop (old removed). At each
  step every party trusts every certificate it can meet, and the gateway reloads the bundle
  without being recreated
  ([spec](../m4-1-ca-rollover-spec.md#rollover-sequence-a-old-b-new)).
- **Evidence that can see a failure.** PR #83: the gateway logs the TLS reason and has the
  trust probe ([record](../phase1-m4-acceptance.md#stages-on-release-24324b4)). The manager
  archives each pod's proxy log when it stops the pod
  ([B20](../phase1-m3-acceptance.md)).
- **Honest restart gaps (PR #84).** Each deploy still restarts the manager. Before, the
  model then answered 503 with `Retry-After` 240 on the 8B and 450 on the 70B, telling a
  client to wait 7.5 minutes for a pod back in seconds. C19 accepts a failed request only
  as a 503 `model_unavailable` inside a measured restart window, with `Retry-After` an
  integer from 1 to 240 s (the limit for the sessions below; at most 120 s since a change
  of 2026-12-24). Now, while a restarted manager
  adopts a ready pod, the model answers `warming` / `adopting` with `Retry-After` 15
  ([spec §4](../phase1-m4-spec.md#4-acceptance-items)).

## Result

B20 passed on 2026-12-08. C19 then ran the rollover on real GPU pods in four of M4's
paid sessions (the e231259 and f6ed82b 8B sessions gave the same result), with a light
request loop running
([24324b4](../phase1-m4-acceptance.md#c19-in-detail),
[a0f7154](../phase1-m4-acceptance.md#c19-in-detail-a0f7154),
[ac675c6 8B](../phase1-m4-acceptance.md#release-ac675c6-the-8b-session-2026-12-14-paid),
[ac675c6 70B](../phase1-m4-acceptance.md#the-70b-attempt-2-2026-12-15-paid)):

| Session | Failed requests, each a 503 with `Retry-After` 15 inside its window | Adoption per step | Session as a whole |
|---|---|---|---|
| 8B, 24324b4, 2026-12-09 | 4 of 187 | 2.5, 2.4, 2.5 s | FAIL (C10, C18) |
| 8B, a0f7154, 2026-12-10 | 4 of 167 | 2.1, 2.1, 2.0 s | FAIL (C10) |
| 8B, ac675c6, 2026-12-14 | 3 of 176 | 2.1 s | every driver item PASS; partly in the record |
| 70B, ac675c6, attempt 2, 2026-12-15 | one per step | 2.3, 2.2, 2.2 s | FAIL (C10) |

C10 is the latency gate; C18 checks the teardown and the money. No trust failure was found
in what was read in each session.
C19 is PASS by the driver but partly in the record each time, because the proxy side of the
trust scan was not read over the runbook's whole window and those pods are gone.

This rollover is not zero downtime: under option A, which M4 used, each step's manager
restart fails requests with 503 for a few seconds. Option B, a reload without a restart, is
planned for M5 and not built ([issue #80](https://github.com/arulster17/jacamar/issues/80);
[PLAN.md](../PLAN.md#decisions-so-far), row "C19 / M4-1 option"). M4 as a whole was closed
as not passed, for a different item: the 70B's C10
([record](../phase1-m4-acceptance.md#the-closing-decision-the-verdict-and-the-money)).
