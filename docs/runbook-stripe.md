# Stripe test mode: runbook

Operating the Stripe webhook (`POST https://hooks.<domain>/stripe/webhook`, spec
`docs/phase1-m3-spec.md` §8) on the deployed box. Stripe stays in **test mode** through
Phase 1; live mode needs the prerequisites of spec §8.13 first (notably an Events-API sync,
LM1). Alarms named below are in spec §5.3; the commands run on the box inside the billing
container. The CLI there is `/app/.venv/bin/loom-billing` (the image's entrypoint,
`services/billing/Dockerfile:43`), not on `PATH` for `docker exec`, so
`docker compose exec billing loom-billing ...` fails. Call it by its path:

```sh
B=$(sudo docker ps -q -f "label=com.docker.compose.project=${LOOM_DEPLOY_PROJECT:-loom}" -f label=com.docker.compose.service=billing)
sudo docker exec "$B" /app/.venv/bin/loom-billing stripe-event list --unapplied
```

`loom-billing ...` below means that command.

Facts the steps rely on:

- Stripe retries a delivery that does not get a 2xx: in live mode for up to three days,
  **in test mode only a few times over a few hours** (Stripe's documentation). Seen twice
  in B7 (2026-12-02, test mode): the first attempt got 502, Stripe retried on its own
  14-16 s later (21:05:06 → 21:05:20 and 22:42:57 → 22:43:13 UTC), and the dashboard then
  showed the next retry in 50 and 51 minutes (Stripe's plan; that retry was not observed).
  Measured in B7 on 2026-12-07 (sandbox), for one failing delivery timed by our gateway's
  log: 3 attempts in all, at 04:42:14.881, 04:42:31.486 (+16.6 s) and 05:42:37.651 UTC
  (+1 h 0 min 6 s), each 401, so the last attempt came about an hour after the first. The
  dashboard, read at about 23:16 UTC, listed exactly those 3 attempts, each "All delivery
  attempts have failed" with no next retry, and no 4th attempt reached the gateway in the
  17 h 35 min from the last one to the endpoint's deletion. When Stripe gave up between
  05:42:37 and that reading was not observed. Measured again in B7 on 2026-12-21/22
  (sandbox), for a second failing delivery timed the same way: 3 attempts in all, at
  09:00:01.927, 09:00:18.314 (+16.4 s) and 10:00:03.802 UTC (+59 min 45 s), each 401; the
  dashboard, read at about 10:13 UTC, listed exactly those 3, each "All delivery attempts
  have failed", and no later attempt reached the gateway in the 24 h 3 min after the 3rd
  (our log; the dashboard was not read again then). Not measured: the attempt times at the
  first (`hooks.`) test endpoint, and live mode's schedule
  (`docs/phase1-m3-acceptance.md`, B7 row and "B7 in detail").
  Each retry and each resend is signed afresh.
- **How long an event can still be resent (sandbox): accepted at event age
  29 d 21 h 11 min, refused at 30 d 0 h 10 min**, counted from the event's `created`.
  Measured in B7 with `stripe events resend`, 2026-12-07 to 2027-01-02: 36 resends of one
  event were accepted, and the next was refused with `resource_missing`: "Event
  'evt_1UiKf3REZMRHwbNM5UW2x4fC' is no longer available because it's aged out of our
  retention policy. See https://docs.stripe.com/event-destinations#event-retention for more
  information." A retrieve of the event answered the same. A second event, never resent
  before, was refused the same way at age 30 d 1 h 43 min. So for these two events the
  refusal does not come from how often an event was resent (one had 36 accepted resends, the
  other none); Stripe's error text names the event's age ("aged out of our retention
  policy").
  On the dashboard (sandbox, 2027-01-02) the first event, which the API called aged out, was
  still shown with a Resend control; the one click on it, at event age 30 d 5 h 5 min,
  answered "We were unable to resend the event. Please try again later.", with no new
  delivery. The second event showed "Events older than 30 days have limited data." and no
  Resend control.
  Not measured: live mode's resend limit; the age at the dashboard's last accepted resend;
  whether the dashboard's message comes from the event's age (it names no cause; tried
  once); whether the dashboard offers Resend for an event younger than 30 days with no
  delivery in the past 15 days (`docs/phase1-m3-acceptance.md`, B7 row and "B7 in detail:
  close item (1)").
- A Checkout Session expires 1 hour after it is created: billing sends `expires_at` = now +
  3600 s and `adaptive_pricing.enabled` = false
  (`services/billing/src/loom_billing/stripe_api.py:32`, `:124-126`). B7 checked both in
  Workbench, Logs, `POST /v1/checkout/sessions` (2026-12-02, m3-s's $5 checkout): `created`
  22:40:14 UTC, `expires_at` 23:40:14 UTC (+3600 s), adaptive pricing `"false"`.
- billing answers 200 only after COMMIT. 500 means "stored unapplied with `last_error`",
  503 means "nothing stored". Both make Stripe retry.
- Resending more than needed is harmless: the event id is applied at most once (`duplicate`).

## Missed deliveries and resend

After any of S2a, S2b, S2c, S5, S1a (a handler failure), H1, H2 or H3 (the table in spec
§8.5), and **once the cause is fixed**:

1. In the Stripe dashboard (test mode, the endpoint's event deliveries) list the events of
   the six subscribed types (`checkout.session.completed`,
   `checkout.session.async_payment_succeeded`, `checkout.session.async_payment_failed`,
   `charge.refunded`, `charge.dispute.created`, `charge.dispute.funds_withdrawn`) whose deliveries did not get a 2xx, from one
   hour before the alarm until now.
2. Resend each to the endpoint: the dashboard's **Resend**, or
   `stripe events resend <event id> --webhook-endpoint <we_...>` with **the operator's own
   key**, never billing's (billing's restricted key has Checkout Sessions write only).
3. Check that each answered 200 and that
   `loom-billing stripe-event list --unapplied` shows nothing new.

An event past Stripe's resend limit is lost to Loom (spec §8.10); say so in the incident
note. In the sandbox a resend was accepted 29 d 21 h 11 min after the event's `created` and
refused at 30 d 0 h 10 min ("Facts the steps rely on"). Not covered by any alarm (T26): the
endpoint disabled or edited in Stripe, a fault only on Stripe's side, an expired or invalid
certificate: found in the dashboard or by a customer, then resent.

### By alarm

- **S2a** (`signature_mismatch`): the secret on the box is not the endpoint's. Compare
  `STRIPE_WEBHOOK_SECRET` (Secrets Manager `loom/platform/stripe`) with the endpoint's signing
  secret in the dashboard, fix it, redeploy billing, then resend what Stripe gave up on.
- **S2b** (`stale_timestamp`): the box's clock is off by more than 300 s. Check chrony
  (Amazon Time Sync), fix the clock; Stripe's retries succeed afterwards; resend the rest.
- **S2c** (500/503 from the webhook): read billing's logs (`stripe.event_failed`,
  `stripe.webhook_unavailable`). Postgres down or slow also shows as S5. After the fix,
  resend per the steps above.
- **S4** (handler failure): read the event's `last_error` first
  (`loom-billing stripe-event list --unapplied`). A **lock or statement timeout** is a
  transient failure, recorded like a handler bug (spec §8.10); the retry job has usually
  applied the event by the next minute and nothing else is needed. Any other error is a
  handler bug on that payload shape: see "Poison event".
- **S5** (retry job stopped): Postgres is down, or the job fails every minute. Check
  `docker compose -p <project> logs billing | grep stripe.retry_run_ended`.
- **S1a / S1b** (stuck events): see below.

## Stuck events: list, resolve, never hand-adjust

`loom-billing stripe-event list [--unapplied]` shows stored events, newest first, with
`result`, `last_error`, `error_count` and `stale_reported_at`.

`loom-billing stripe-event resolve <event id> --admin-email <admin> --reason "<why>"` closes
one event in a single audited transaction (`admin_audit_log`, action `stripe_event.resolve`,
the reason in `details`). **It posts nothing, ever**: no credit, no clawback. Once resolved
no retry or redelivery applies the event, with one exception (the reopen sweep, below). It
is refused (exit 2, nothing changed) for a non-admin, an unknown or already processed
event, a clawback whose PaymentIntent is not a non-empty string, and a clawback whose
payment is already credited. If the event row is locked (the webhook or the retry job is
working on it) or the database is slow, `resolve` prints `busy, retry: ...` to stderr and
exits **75**, nothing changed: run it again in a minute. The same exit 75 (`list` too)
means the database did not answer in time (nothing changed), or the connection broke
mid-way (the message says the event may or may not have been resolved: check with `list`,
then retry if it is still unresolved). Any other database error exits 1 with its message and
no claim about what changed.

Which case is which:

- **Poison event** (a handler bug: `last_error` names an exception on a payload shape): do
  **not** resolve. Fix forward: a release that fixes the handler lets the retry job apply it
  within a minute of the deploy. For a clawback whose payment exists this is the only exit
  (`resolve` refuses it), so a refund or dispute of a credited payment is never dropped by
  hand.
- **A credit event that cannot be applied** (unknown org, wrong currency, no amount): none
  can come from a Loom checkout on a Loom-only sandbox, so in practice it is an operator's
  own test or a payment made by hand in the dashboard: **resolve** it; nothing is credited.
  If a real customer's payment ever lands here, do **not** resolve it: a release that fixes
  the cause applies it (it stays unapplied until then). M3 has no hand credit for a Stripe
  payment.
- **A clawback with no payment** (a refund of a payment Loom never sold, e.g. made in the
  dashboard, or of a purchase that is itself still stuck): **resolve** it. Nothing is taken
  back now. If its purchase is credited later, the retry job's sweep reopens the clawback
  (its `last_error` reads `reopened: payment credited after resolve`) and the handler takes
  the amount back within about a minute. **Never make a hand adjustment for a resolved
  clawback whose payment may still arrive:** the sweep would take it a second time.
- Other event types are stored as `ignored` (processed) and never stuck.

A stuck event is reported once (S1a) 15 minutes after it arrived; S1b stays above 0 until
every reported event is resolved or applied. With more than 500 unapplied events the oldest
are not re-run until the backlog is worked down (they are all stale).

### Inquiries

A dispute whose status starts with `warning_` is an inquiry: Stripe has withdrawn nothing, so
its `charge.dispute.created` is stored as `ignored` and no credit is taken back. If it
escalates to a chargeback, `charge.dispute.funds_withdrawn` takes the credit back, so the
endpoint must be subscribed to that type. An endpoint made with the earlier five types needs
it added by hand in the Stripe dashboard, **before** the release that ignores inquiries is
deployed: the older release stores the new type as `ignored` and still takes the credit back
at `charge.dispute.created`, so nothing is missed or taken twice. After a rollback to an
older release, check by hand each inquiry that arrived while the newer release ran: the older
release does not take the credit back if it escalates, so an admin credit adjustment must.

### Won disputes and refunds after them (T18)

A dispute that Loom wins does not reinstate the credit by itself; an admin credit adjustment
does. That adjustment does not lower the payment's clawed-back total, so if the same charge
is later refunded the refund takes nothing back. If a won-dispute adjustment was made and
the charge is later refunded, the admin **reverses the adjustment by hand**.
A refund that later fails (`charge.refund.updated`, not subscribed) keeps its clawback: the
customer is short until an admin adjustment.

## Rolling the webhook secret (T15)

1. In the Stripe dashboard, roll the endpoint's signing secret and choose an overlap window
   (Stripe signs every delivery with both secrets during it).
2. Put the new `whsec_` into Secrets Manager `loom/platform/stripe`
   (`STRIPE_WEBHOOK_SECRET`). The secret is one JSON object with `secret_key` and
   `webhook_secret`, and you cannot read the current value from your laptop, so put the
   whole object: the current `rk_test_` key and the new `whsec_`, from your laptop with
   `read -rs`, `jq -n --arg` and `--secret-string file:///dev/stdin`, exactly as in
   [runbook-platform.md](runbook-platform.md) section 4, step 2. A value with only the new
   `whsec_` makes the next apply fail.
3. Redeploy billing (`loom-deploy apply` with the current release) **at any point inside
   the overlap window**: every delivery stays verifiable, since any matching `v1` is enough.
4. Check `loom_billing_stripe_webhooks_total{result="signature_mismatch"}` did not move and
   a test event answers 200.

Rolling `STRIPE_SECRET_KEY` (the restricted `rk_test_` key, Checkout Sessions write only)
takes effect at the next billing restart; Checkout creation is the only call that uses it.

## Checks and limits worth knowing

- `GET https://hooks.<domain>/stripe/health` answers
  `{"listener":"stripe_webhook","status":"ok"}`: the Route 53 health check (H3). It proves
  DNS, TLS handshake, Caddy routing and billing's listener, not Postgres, a valid
  certificate or Stripe's endpoint being enabled.
- The sandbox is Loom's alone. A payment made by other means in it yields stuck events to
  resolve (above).
- A payload that Postgres `jsonb` refuses (a NUL character, a lone surrogate) cannot be
  stored: 503 on every attempt (S2c), lost once Stripe gives up (spec §8.10).
- The webhook has no overall deadline; with the default timeouts a delivery is answered
  within about 30 s at worst (`LOOM_STRIPE_WEBHOOK_DB_TIMEOUT_S`, `_LOCK_TIMEOUT_MS`,
  `_STATEMENT_TIMEOUT_MS`).
