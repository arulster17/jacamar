# Phase 1 M4: serving smoke on RunPod (spec)

Results up to 2026-12-16 (record of every release in
[phase1-m4-acceptance.md](phase1-m4-acceptance.md)): M4 has not passed, and it was closed
as not passed, with the 70B recorded as failed (the user's decision of 2026-12-15, §9 item
31); its verdict printed "M4 FAILED (exit 1)" on 2026-12-16, and the closing's steps L70,
TD, LT, LL and V were made, and the operator EC2 was stopped (not terminated) on 2026-12-16
at 09:58:03Z (`user.txt` line 575; the record, "Closing M4 (2026-12-15 on)"). After
a0f7154: a paid probe pod on release 2bf3a65 (2026-12-11; not a gate session); the paid
8B on e231259 (2026-12-12) FAILED C10; a paid trial pod on 8b8a19c (2026-12-13) could not
read the engine cgroup's `nr_throttled` (§9 item 29); the paid 8B on f6ed82b
(2026-12-13/14) FAILED C10 on rule (a) only, at the 10 ms pod-hop allowance then in force
(§9 item 30); on release ac675c6 the paid 8B (2026-12-14) has every driver item PASS, C18
after its look; partly: C19's proxy half and the session log scan; FP8 smoke run 1
(2026-12-14, bench account, run `ae83710e`) printed "COUNTED PASS on ac675c6"; 70B attempt
1 (2026-12-15) stopped at the wake, a slow-download bootstrap failure by the user's class;
70B attempt 2 (2026-12-15) FAILED C10 on three TTFT p95 rules ((c) gateway 378.468 >
360.027 ms, (a) direct D' 353.161 > 349.997 ms, (b) gateway 378.468 > direct 363.377 + 10
ms), by the driver 19 items PASS, C10 FAIL, C15 N/A and C18 `PENDING` at its exit, C18
PASS after its billing-page look. The FAIL stands for
ac675c6, and the 70B's C10 is a FAIL until a session measures a pass. M4 to date after
attempt 2: $21.1999 by the driver of the $52.50 cap. No new 70B, no limit change and no
fix release inside M4 (§9 item 31).

M4's closing steps (record: [phase1-m4-acceptance.md](phase1-m4-acceptance.md), "Closing M4
(2026-12-15 on)"): attempt 2's billing-page look L70 (answer sent 2026-12-15T17:14:35Z)
made its C18 PASS, so attempt 2 has every driver item PASS but C10 (FAIL), with C15 N/A;
in the record C19's proxy half and the session log scan (the user's "(a)") are partly, and
the console watch was not run; the final teardown TD (2026-12-15T17:23:37Z to 17:24:43Z,
mode m3) exited 4 with C18
`PENDING`; its look LT (read taken 17:26:17Z) passed over all 23 billed hours, each Total
within $0.001 of RunPod's bill, with no data-transfer line; the late money re-read LL
(read taken 2026-12-16T08:06:26Z: balance $29.28, no Global Volumes rows, no data-transfer
line) made the teardown's C18 PASS (check-report teardown exit 0); the verdict V
(2026-12-16T08:13:09Z to 08:13:12Z) printed "M4 FAILED (exit 1)" and exited 1, failures
exactly "m4-70b.json: the session did not pass: c10 FAIL", incomplete and inconclusive
empty. M4 to date $21.1999 by the driver of the $52.50 cap, unchanged since attempt 2.

Results (2026-12-09, and release a0f7154 on 2026-12-10): M4 had not
passed; record of
releases 24324b4 and a0f7154 in [phase1-m4-acceptance.md](phase1-m4-acceptance.md). Releases run:
076e3db (2026-12-05: the first 8B session stopped at C7 with $0 on a 401 from GraphQL; a
later pod failed its
bootstrap on directory permissions, fixed by PR #71), 9cf1e8d (2026-12-05: the 8B session
failed C10 and C11, and no PASS of it carries over) and 24324b4 (rehearsal passed
2026-12-08; the 8B session of 2026-12-09 failed C10 and C18, driver exit 1, 20 PASS and 2
FAIL, C19 PASS by the driver and partly in the record; the teardown's C18 PASS by the
driver and partly in the record (the lease prefix not read at the teardown), and NOT RUN
under C18's rule merged since with PR #109 (§9 Q17);
`loom-m4-acceptance verdict` exited 1, "M4 FAILED"). No FP8 smoke and no 70B session had
run then (both ran on 2026-12-14 and 2026-12-15: above). M4 to date after the 24324b4 session $2.4662 by the driver ($2.4413 settled by RunPod) of $48 (the driver's cap
$35). The FAIL stands for 24324b4; the 8B session after it needed a new release that changes the
product for the measured cause, named before the run (the user's decisions of 2026-12-09:
[PLAN.md](PLAN.md), Decisions, "After the failed 8B on 24324b4 (2026-12-09)"), and a new
pod CA no earlier than 2026-12-10 UTC. The user's decisions of 2026-12-09 that change this
spec are §9 answers 13 to 17, merged with PRs #111, #110 and #109 (the C18 rule of
answers 16 and 17 came after the 24324b4 run, whose FAIL stands). On 2026-12-10 release
a0f7154 (the merge of PR #123, the fix §9 answer 18 names; it carries every PR since
24324b4, 36 in all: 35 merged into `main` and #107, merged into #106's branch; those that
change the product or M4's driver are #123, #111, #110, #109, #113, #92 and #102, the
poolmgr local backend's ports) was deployed in mode m3; its free rehearsal passed by the
driver, but its (b) and c2 forms were 14.502 and 16.163 ms, over C10's paid 10 ms limit,
and the NO-GO at 17:27:07Z names both, and the pair not like-for-like, as its reason. As of about 17:35Z that day no paid
8B had run on it, no 8B gate result existed for a0f7154 and there was no M4 spend that day
([phase1-m4-acceptance.md](phase1-m4-acceptance.md), "Release a0f7154 (2026-12-10)"). Later
that day the box moved to c8g.large and the paid 8B session on a0f7154 (20:09:42Z to
22:20:37Z) FAILED C10 (driver exit 1, 20 PASS, C18 PENDING; M4 to date $3.6251 by the
driver); the FAIL stands for a0f7154, and what the next 8B session then needed is in §9
answer 19 and [phase1-m4-acceptance.md](phase1-m4-acceptance.md), "Release a0f7154
(2026-12-10)". On 2026-12-11 the user set M4's driver cap and M4 total to one number,
$52.50, and the serving files' guard to $29.50 (§9 answers 23 and 24; §6), and confirmed
"Re-runs after a FAIL" for M4 (§9 answer 25). The status paragraph below is as of 2026-12-08.

Status: draft, 2026-12-01. The user's decisions on §9's questions were recorded 2026-12-01
and §1-§8 follow them (cap $35, raised from $25 the same day; C19 on both models, C3 with
a throwaway pod-CA certificate, abort billing by what the gateway received, the FP8 smoke
before the 70B; §9 keeps the questions and the answers). Built so far, on `main`: P2-P4
(§2); the Terraform prerequisites (P6, P7, P9's lease writer, P10's site keys, P11's
switch; PR #34) and the deploy side of P6-P10 with the serving modes and P8's bundle (PR
#36); P15, abort billing (PR #35); the $35 cap in CLAUDE.md and the serving files'
`monthly_cap_usd` 32.5 (PR #37); P12's `loom-deploy acceptance --driver m4` and the Lab
CSVs in the image, and P13's `loom-m4-requests` (PR #38). With PR #39 (branch
`m4-driver`): P12's driver, `loom-m4-acceptance` (§7), and its local rehearsal on the dev
stack (`rehearse --local`, passed 2026-12-01; CI runs it on its own stack, as leg
`m4-rehearsal` of job `acceptance-suite`, whose verdict is job `acceptance`).
P1 as written (M3 Stage B) is not met: recorded done on 2026-12-03, it was reopened by the
corrections of 2026-12-05 (B7, B20 and m3-a partly) and 2026-12-06 (B4 FAIL: the RDS
master user secret was readable by `loom-admin`;
[phase1-m3-acceptance.md](phase1-m3-acceptance.md)); m3-a passed on 2026-12-06 (P1a's,
P1b's and H2's ALARM mails arrived), and so did B4 after its fix (PR #81's resource
policy, applied with the user's yes; all 15 secrets refuse both of the user's profiles,
30 of 30), so B7 and B20 remain. On 2026-12-07 the user changed P1 for B7 only: "why
though. can we continue dev assumign b7 behaves? i dont want to wait weeks for this" (P1
as amended by the user: the B1-B26 items must pass, except B7, which may stay partly; the
scope, as the operator told it back to the user the same day, and no wider: M4 may run
before B7 passes; B7 stays recorded as partly until the B7 session actually measures it;
B20 is still required before the paid M4 runs; if B7's measurement later shows a problem,
it is fixed in billing, and M4's results don't change; [PLAN.md](PLAN.md), Decisions, "P1
and B7 (2026-12-07)"). B7's status and what closes it: its row in
[phase1-m3-acceptance.md](phase1-m3-acceptance.md), with no early pass. B20 passed on
2026-12-08 (release 24324b4, mode m3: the rollover under load with both halves read over
the whole window, both positive controls found, and every recreate window's failures
recorded with step and cause), so P1 as amended by the user on 2026-12-07 is met (B7 stays
partly, which that change allows); each later M4 session also needed M4's other
prerequisites and, since the 9cf1e8d session failed C10 and C11, the rule for re-runs after
a FAIL (§3 stop rules; CLAUDE.md, "Re-runs after a FAIL"). Done since:
P5 (the serving account: funded with $50 by the user, 2026-12-04, §9 Q8; auto-pay and
auto-reload off, confirmed by the user 2026-12-04), P16 (the RunPod REST v2 migration,
added 2026-12-03: merged as PR #53; v2 paths exercised one by one, no end-to-end smoke
pass yet; the US-pinned runpod-smoke-fp8 on the M4 release closes it, held to the original
bar; both reapers' dry-run invokes passed on `/v2`). The M4 release is `main` 076e3db, the
merge of PR #67,
with PRs #61-#67 (P16). Not done: the `images` dispatch that builds 076e3db and the apply,
both under P14's yes; the box rehearsal (§3 step 1), the FP8 smoke (§3 step 3) and both
sessions. M4 runs after
M3 Stage B, from the AWS box (order decided 2026-12-01, [PLAN.md](PLAN.md), "Remaining
Phase 1 order"). The 8B session of 2026-12-05 (release 9cf1e8d) missed C10 and C11; the
user's decision of the same day (§9 Q10) fixed the gateway's connection reuse and changed
how C10 and C11 measure, never loosening a gate: C10 is now judged on two paths on the
same pod (through the gateway and straight to the pod) against the bare engine on the same pod (the Lab as information, §9 item 28), and C11
on new connections every 20 pairs. The user's rule of 2026-12-05 ("i am very against
having explained misses if the test is not good") and decisions of that day (§9 Q11)
tightened the driver, never loosening a gate: NOT RUN never passes a session (exit 4,
"incomplete", and `loom-m4-acceptance verdict` is M4's pass); a failed rehearsal C5b
blocks the paid sessions; C10 is not re-run after a miss ("A miss is a fail"; from §9 item 30 a miss smaller than the run's own noise is INCONCLUSIVE, never a pass), a gateway
at its CPU limit is a miss and missing data is invalid; C19, C18, C15, C12 and C3 check
what §4 asks without allowances. Background:
[phase1-runpod-plan.md](phase1-runpod-plan.md) §3-§11 and
§13 (row M4), [phase1-m3-spec.md](phase1-m3-spec.md) (the box, secrets, deploy, alarms),
[m4-local-gateway-check.md](m4-local-gateway-check.md) (what M4 needs wherever it runs),
[m4-1-ca-rollover-spec.md](m4-1-ca-rollover-spec.md), and "What M4 must check on a real
pod" in [services/poolmgr/README.md](../services/poolmgr/README.md).

## 1. Goal and scope

M4 is the first time the pool manager runs real pods. It proves, on one pod at a time:
one Qwen3-8B pod (1x L40S), then one Llama 3.3 70B FP8 pod (2x H100 SXM, TP=2), each
served through the real gateway on the M3 box. Plan §13, row M4:

- the mTLS path works, and the pod refuses a request without our client certificate and
  a request from another IP;
- usage equals the engine's tokens exactly, including a client abort and a pod
  terminated mid-stream;
- cold start, gateway-to-pod RTT and GPU metrics are recorded;
- a load test through the gateway at the Lab's goodput reports TTFT and tokens/s within
  the Lab's intervals plus the RTT, and within the gateway's 10 ms of the same requests
  sent straight to the pod in the same session (§9 Q10);
- the engine log holds no prompt text, and teardown is verified.

It also runs the pod checks M2 left to M4 (README items 1-6), re-measures the gateway's
p50 added overhead against a real pod, and runs one pod CA rollover against each model's
pod (C19, §9 Q5).

"Exactly" on a client abort is §9 Q4's rule: a stream that ends early is billed what the
gateway received from the engine, and the gateway never stops reading the engine while
the client lags, so what stays unbilled is bounded by the network and the engine's abort
latency, not by how the client reads (C5 measures it against a 0.5 s budget).

Non-goals: always-on serving, more than one replica, autoscaling, network volumes, live
Stripe, outside users (signups stay admin-approved, so the test tenant has the pods to
itself), dashboards (M5), both models up together (M5's window), and a forced setup
failure on a paid pod (README item 4's `loom_terminate setup_failed`, `serve_start.sh:125`:
a natural one is recorded if it happens).

## 2. Prerequisites

None of these is in `main` today unless marked done. Each paid step refuses to start until
all of them hold (C0 checks the ones it can see).

| # | Prerequisite | Where it is tracked |
|---|---|---|
| P1 | M3 Stage B done: the box up on a release of `main`, B1-B26 passed; as amended by the user on 2026-12-07 ("why though. can we continue dev assumign b7 behaves? i dont want to wait weeks for this"): the B1-B26 items must pass, except B7, which may stay partly | Met as amended (2026-12-08), not as written (B7 partly): recorded done 2026-12-03, corrected 2026-12-05 (B7, B20, m3-a partly) and 2026-12-06 (B4 FAIL: the RDS master user secret was readable by `loom-admin`); m3-a passed on 2026-12-06, and B4 the same day after its fix (PR #81, applied; all 15 secrets refuse both of the user's profiles, 30 of 30), so B7 and B20 (partly) remained; B20 passed on 2026-12-08 (release 24324b4, mode m3). Under P1 as amended (2026-12-07; the scope, as the operator told it back to the user, and no wider: M4 may run before B7 passes; B7 stays recorded as partly until the B7 session actually measures it; B20 is still required before the paid M4 runs; if B7's measurement later shows a problem, it is fixed in billing, and M4's results don't change): B7's status and what closes it are in its row, with no early pass; with B20's pass P1 as amended is met; the next M4 session (then) also still needs M4's other prerequisites and, since the 9cf1e8d session failed C10 and C11, the rule for re-runs after a FAIL; [phase1-m3-acceptance.md](phase1-m3-acceptance.md), Stage B table; [PLAN.md](PLAN.md), Decisions, "P1 and B7 (2026-12-07)" |
| P2 | M4-1, the pod CA rollover | Done (PR #27); plan §13, "M4 prerequisites from M3" |
| P3 | `openssh-client` in the poolmgr image (`OpenSshExec` runs `ssh`, `cli.py:209`) | Done (PR #30; `services/poolmgr/Dockerfile:17`) |
| P4 | The gateway-to-pod RTT metric in the gateway's Prometheus endpoint | Done (PR #31; `loom_gateway_upstream_rtt_seconds`, `loom_gateway/metrics.py:129-130`) |
| P5 | The RunPod serving account (the user creates it), funded to at most $50 and at least the session's plan (the driver's `plan` estimate, §7, so RunPod does not stop the pods mid-session), with auto-pay and auto-reload off. The user's decision of 2026-12-04 (§9 Q8; the account held $50 then): the balance is a backstop, not the bound on M4's spend. The bounds are M4's open cap (§3: $52.50 since 2026-12-11, §9 Q23, $35 before, − M4-to-date, less $1.25, the FP8 smoke's cap, for each smoke run still allowed; so $50.00 before the first session, which holds out the smoke and one retry), the spend guard (`monthly_cap_usd` exactly $29.50 since 2026-12-11, §9 Q24; 32.5 before) and `plan` (§6, "Bounds"). Until 2026-12-04 P5 asked for a balance of at most M4's open cap, so that the balance was the last hard bound (m4-local-gateway-check.md, change 4); §6, "Lost manager", says what the change costs. No top-up during M4: the account gets no money after its $50 funding of 2026-12-04 without the user's yes, so that $50 bounds the serving spend of all of M4, not of each session (C0's MANUAL half asks, `no_top_up`). The smoke is paid from the bench account and never lowers this balance. Two API keys: the reaper's (`serving-runpod-key`) and the manager's | Done (2026-12-04); user; plan decision 2026-10-31; cap $52.50 since 2026-12-11 ($35 before), §6, §9 Q23; balance up to $50, §9 Q8 |
| P6 | The manager's RunPod key on the box. The instance role is denied `serving-runpod-key` (`iam.tf:75-78`, `secrets.tf:43-57`), so the manager gets its own secret container (`poolmgr-runpod-key`, instance role read only), rendered into `poolmgr.env` as `RUNPOD_API_KEY`. Plan §10 already says the manager's key is readable only by the instance role | This spec; Terraform and `loom-deploy` |
| P7 | The manager's SSH key as a secret (`poolmgr-ssh`, generated by `secrets init`, rendered 0400) and `LOOM_POOLMGR_SSH_KEY`. The manager refuses to start on the box without it (`settings.py:158-163`); the key must also survive restarts so adoption can reach running pods | This spec; `secrets.tf`, `deploy.py` |
| P8 | The pinned pod proxy bundle in the release: the `images` workflow builds it (`loom-podproxy-bundle`), its sha256 matches `config/serving-artifacts.lock`, `LOOM_POOLMGR_PROXY_BUNDLE` points at it (required with provider runpod, `settings.py:122-126`) | This spec; `images.yml`, `compose.prod.yml` |
| P9 | Lease records from the poolmgr container. IMDS hop limit 1 cuts it off from the instance role (`phase1-m3-spec.md` §5.6). Route (b), chosen 2026-12-01 (§9 Q2): a narrow IAM user (`s3:PutObject`, `GetObject`, `DeleteObject` on `serving/leases/*` only, `ListBucket` on that prefix), its access key created by the operator and stored in its own Secrets Manager container `poolmgr-lease-writer` (+$0.40 a month) like the SES SMTP user, rendered 0400 into the poolmgr's secrets with `AWS_SHARED_CREDENTIALS_FILE` pointing at it. The hop limit stays 1. The instance role had M3's put, get and delete on `serving/leases/*`, unused after (b); the user removed them (2026-12-01; `iam.tf:97-99`, `phase1-m3-spec.md` §5.2, §5.6, A6's test pins their absence), so a lease check on the box host now fails with `AccessDenied`; C0 runs the check from the poolmgr container and first proves the caller is the lease writer (`infra/aws/platform/README.md`, "Live check") | This spec; Terraform (`iam.tf`, `secrets.tf`) and `deploy.py` |
| P10 | **Serving modes.** `compose.prod.yml` hard-codes the mock backend today (`LOOM_POOLMGR_MOCK_BACKEND`, `LOOM_POOLMGR_LOCAL_HOST`, `LOOM_POOLMGR_ALLOW_CIDRS`, `compose.prod.yml:146,159-160`) and mounts `./serving.m3.yaml` into the gateway and poolmgr (`:93,162`). M4 adds a mode chosen per apply (`loom-deploy apply --serving m3\|m4-8b\|m4-70b`, recorded in `release.json`) that sets the serving file and the env set together through `compose.env`: `m3` = `serving.m3.yaml` plus the three mock variables (the M3 state, also the rehearsal and the resting mode after M4); `m4-*` = the M4 file (§3), no mock variables, `LOOM_POOLMGR_LEASE_BUCKET`, and the EIP rendered into `gateway_egress_cidrs`. The manager refuses provider local outside dev without the mock flag (`settings.py:166-168`) and refuses the flag with provider runpod (`settings.py:129-134`), so a mismatched pair does not start. Also `LOOM_CLOUD=runpod` on the gateway in `m4-*` (`loom_gateway/settings.py:25` defaults to `local`, and usage events carry it). Two new keys in `/loom/platform/site` (`site.tf:11-19` has neither): `elastic_ip` (output `elastic_ip`, `outputs.tf:16`) and `lease_bucket` | This spec; `compose.prod.yml`, `deploy.py`, `site.tf` |
| P11 | The serving reaper live: `LOOM_RUNPOD_REAPER_DRY_RUN` follows a variable instead of the hard-coded `"true"` (`reaper_serving.tf:41`), `serving_reaper_enabled = true` (schedule, and P1a/P1b actions, `alarms.tf:37,55`). The operator puts the reaper's key into `loom/platform/serving-runpod-key`. `LOOM_RUNPOD_REAPER_PREFIX` stays at its default: the serving rule matches `loom-serve-` whatever the prefix (`runpod_reaper_lambda.py`, the module docstring and `SERVING_PREFIX`/`SERVING_NAME_RE`); the stale note at `reaper_serving.tf:5-6` is fixed in the same change. A hard gate before the 70B session (§6, "Lost manager") | This spec; Terraform |
| P12 | `loom-m4-acceptance` (§7); an open-loop mode for the load generator; the Lab CSVs (`reports/8b-config-sweep-v1/leaderboard.csv`, `reports/70b-h100-v2/leaderboard.csv`, `docs/img/data/70b-h100-9f0853d7-load-sweep.csv`) copied into the devstack image (`services/devstack/Dockerfile:34-40` copies neither `reports/` nor `docs/`); and `loom-deploy acceptance --driver m4`, which today hard-codes `loom-m3-acceptance` and its m3-only options and host check (`--p4-release`, `--domain`, `--release`, `--webhook-secret-file`, m3-p; `deploy.py:1968-2011`). The m4 path takes its own arguments, writes `m4-<phase>.json`, skips m3-p, and starts the container detached (§7). C3's signing tool (§4, C3), run in the poolmgr container | This spec; PR #38 (branch `m4-acceptance-plumbing`): `--driver m4` (`deploy.py` `cmd_acceptance_m4`: passes `--json`, `--release`, `--domain` and `--elastic-ip`, copies `release.json` into the acceptance directory, an `--only` run's report is `m4-<phase>-only-<items>.json` and an earlier report is moved aside; `docker stop` waits 12 min, `stop_grace_period` in `compose.prod.yml`) and the Lab CSVs at their repository paths under `/app` (`LOOM_M4_LAB_DIR`, the driver's `--lab-root` default; `loom_devstack/m4_lab.py`) |
| P13 | The prepared request sets: built off the box (the `images` workflow, which has the network) from the `chat-sharegpt` dataset (673 MB, pinned sha256) and `fixed-1k-1k` with both tokenizers at their registry revisions, each set a few MB with its own sha256, uploaded with the release and placed by `loom-deploy apply` under `/var/lib/loom/acceptance/requests/` (already mounted into `acceptance`, `compose.prod.yml:269`). The bench's ShareGPT reader `json.load`s the whole file (`sharegpt.py:36`), several GB of RAM on a 4 GiB box shared with every service, so the dataset never goes on the box | Branch `m4-acceptance-plumbing`: `loom-m4-requests` (`loom_devstack/m4_requests.py`; the Lab's seeds, arrivals and bodies; refuses a seed or workload profile hash other than the Lab's), the `images` step "Acceptance request sets", the manifest's `acceptance_requests`, placed by a full apply. Files: `chat-sharegpt-8b.jsonl`, `chat-sharegpt-8b-shared.jsonl` (C10's shared windows, since 2026-12-24, §9 item 37), `fixed-1k-1k-70b.jsonl`, `fixed-1k-1k-70b-shared.jsonl` (the same for the 70B, §9 item 41), `sets.json` (provenance) and `manifest.json` (`{file name: sha256}` of the others) |
| P14 | The user's yes for the Terraform apply (P6, P7, P9's IAM user and `poolmgr-lease-writer`, P10's site keys, P11) and the `images` dispatch that builds the M4 release (CLAUDE.md: never without a yes). **Given 2026-12-01** (§9 Q1): one yes covers that apply and that dispatch; the reaper and P1 alarms stay live after M4. Any further apply or dispatch (a fix found in a session) asks again | §9 Q1 |
| P15 | Abort billing by what the gateway received (§9 Q4): the gateway reads a stream's upstream independently of the client into a per-stream backlog of at most `LOOM_STREAM_BACKLOG_BYTES` (256 KiB); a stream whose backlog would overflow while the upstream is open is cut (`client_too_slow`); every end other than the client receiving `[DONE]` settles `aborted` for the prompt plus, per choice, the highest running count received (the engine's final usage when it was received), and closes the upstream at once. Metrics `loom_gateway_stream_aborts_total{reason}` and `loom_gateway_unforwarded_completion_tokens_total`. Contracts §9's "Per-chunk usage" sentence (`phase1-contracts.md:1059-1064`), `loom_platform`, the gateway, their tests and M1's abort checks (`acceptance.py:1076-1091`, and the slow reader, part 1b, `acceptance.py:1175-1328`) change together | Branch `m4-abort-billing` |
| P16 | The RunPod REST v2 migration merged (`rest.runpod.io` is gone, so every v1 REST call fails; spec [runpod-v2-migration-spec.md](runpod-v2-migration-spec.md)), and dry-run invokes of both reapers pass on `/v2` (its §9 step 4). The M4 release is `main` 076e3db (the merge of PR #67), not the migration's merge commit 137a509. It contains the v2 smoke's fixes #61-#64 (migration spec §9 step 7; #63, the pool manager's stall guards and start deadline, and #64, the download restart, change the pool manager M4 runs, its §9 step 10); the serving balance rule (P5) and the driver's reaper-tail rule (`REAPER_TAIL_S`, §3), PR #65 (d533327); the fakes checked against real, redacted v2 pod JSON, PR #66 (9339357); and the weight download's too-slow check, PR #67 (§9 Q9): `serve_engine.sh` fails a download whose bytes left, at its measured rate, need more than 5/4 of the time to its deadline less 60 s, after one restart on the other transport, with the measured and needed rates, instead of at the deadline (a ~6 MB/s host about 8 min in), and the FP8 smoke is pinned to US datacenters with a 30 MB/s download floor. The `images` dispatch (P14; not run as of 2026-12-04) builds `main` while it is still 076e3db, so a later `main` commit, a docs-only merge included, is not this release; the FP8 smoke runs on 076e3db too (§3 step 3) | PR #53 merged; v2 paths exercised one by one, no end-to-end smoke pass yet; the US-pinned runpod-smoke-fp8 on the M4 release closes it, held to the original bar (smokes 2026-12-04; branch `runpod-api-v2`; migration spec §9; PRs #61-#67) |

## 3. Run sequence

**Serving files.** Two committed templates, `deploy/serving.m4-8b.yaml` and
`deploy/serving.m4-70b.yaml`, each listing **one** model. The other model is then
`not_configured` and no wake can start it (`loom_platform/serving.py:186-188`,
`manager.py:1166-1168`); the spend guard alone would admit both. Both files: provider
`runpod`; `gateway_egress_cidrs: ["<Elastic IP>/32"]`, rendered by `loom-deploy` from the
site key (P10), so no IP is committed; `monthly_cap_usd: 29.5`, the M4 guard of the
user's answer of 2026-12-11 (§9 Q24; `SERVING_GUARD_USD`; C0 refuses any other value, and
any value in a later month after M4 spend in an earlier one, §6). **Since the new work
(2026-12-20, §9 item 32)** the 8B file holds the new work's 8B track guard; **since
2026-12-22 (§9 item 35)** it is `monthly_cap_usd: 50.0` (`TRACK_GUARD_USD`, the owner's "$50,
as I proposed", in any month: C0 and the probe refuse any other value, refuse no calendar
month as such, and refuse any start whose session could pass the end of the current UTC month,
`guard_month_problems`; from 2026-12-20 to 2026-12-22 it was 11.0, "Equal to the cap
(Recommended)", built for January 2027 only, items 32 and 33); the 70B
file holds the 70B track's guard, `monthly_cap_usd: 50.0` too, **since 2026-12-24 (§9 item
39)**: the owner's "2: yes, $50 in any month.", with the same checks (from 2026-12-20 to
2026-12-24 it kept 29.5, no C0 admitted it, and from 2026-12-21 `loom-deploy apply` refused
the mode m4-70b, item 33). Before 2026-12-11 it was
32.5: M4's $35 cap less two FP8 smoke caps of $1.25, which run in the bench account where
the guard cannot see them;
`max_price_ratio: 1.05` (the default 1.25 admits a 2x H100 SXM at $10.98/h, `serving.yaml:15`,
listed $8.78 with stock "High" in the API read of 2026-12-11, `bench/prices.yaml`; before
2026-12-11 the row was $7.98, stock "Low" on 2026-10-08, and the default admitted $9.98/h);
`max_replacements_per_hour:
1` (the lowest allowed, `serving.py:107` is `PositiveInt`; the manager holds the model at
`crash_loop` after the second failure, `manager.py:1532`); `lease_ttl_s: 1200`;
`bootstrap_timeout_s: 1200`; `idle_stop_s: 600`; `max_replicas: 1`. Why 1200 s: it is above
the slowest 70B cold start estimate (13.5 min, plan §5), a lost manager then costs at most
one 1200 s lease on the 70B instead of an hour, and the guard reserves $2.93 per 70B create
instead of $8.78 ($2.66 instead of $7.98 before 2026-12-11), so a failed 70B bootstrap still
leaves room for one retry
([m4-local-gateway-check.md](m4-local-gateway-check.md), "Why `lease_ttl_s` 1200").
Switching modes is `loom-deploy apply --serving <mode>`, done only after `serving_pods`
shows no live pod.

**Order.**

1. **Rehearsal, free.** The M4 release in mode `m3` (mock backend): `loom-m4-acceptance
   rehearse` runs every step that needs no RunPod (tenant, SDK calls, counters, C5a and
   C5b, C11's probe with its rotations, C10's preflights, one pair of its paths at the
   8B's rate and window and one shared window (§9 item 37) on a mock engine set to the 8B's
   C10 shape (§5, "The rehearsal's C10"), report, stop and teardown logic) and records the
   `acceptance` container's peak RSS and the box's free memory. It covers the driver and
   the control-plane paths on the same commit. C5a and C5b run as in §4: through the public
   URL (Docker's NAT, Caddy and both TCP legs, the path the paid runs use), the same request
   (the mock honours `min_tokens` and streams `top_logprobs` up to 20,
   `bench/src/loom_bench/mock/server.py:96,116,623`) and the same `SO_RCVBUF`. For C5b it
   records whether `client_too_slow` fired and the stream bytes the gateway had received
   when it cut (its `stream cut: client too slow` log line, `received_bytes`, contracts §9
   "Stream reading"), which is what the downstream buffers plus the 256 KiB backlog held;
   the completion tokens billed at the cut times the driver's mean bytes per content chunk
   over its first 10 is recorded beside it (never the gate). **Gate for the paid sessions
   (§9 Q11):** the rehearsal's cut fired, at under 6 MB (half of the 70B's ~12 MB stream,
   about 4k tokens at ~1.5 KB each), measured from the gateway's own `stream cut` line;
   the rehearsal's C5b fails otherwise (no line, after three reads of the log, or a cut at
   6 MB or more), and a failed rehearsal C5b blocks both paid sessions until C5b is
   re-planned (a longer stream or a smaller buffer) on a new release and that rehearsal
   passes. There is no switched-off C5b: a paid session reached with the gate off is
   refused at C0. The 70B also needs the 8B's cut under 6 MB from its log. Only the
   gateway-to-pod leg differs on
   a real pod, and the gateway reads it whatever the client does, so the bytes at the cut
   carry over. It is not the runbook's paid smoke
   ([runbook-runpod.md](runbook-runpod.md), "Smoke test"): no pod-side path runs. The
   release is built from a clean commit of `main`; C0 refuses a dirty one. C0 requires
   every rehearsal item (C0, C7, C1, C4, C5a, C5b, C11, C10, C18) in the report and PASS,
   recomputed from the report's items (no exception), so a partial report (`rehearse
   --only ...`) does not open a paid session; a report from before §9 Q10 is for another release and
   fails C0 for that: rehearse again on the new release.
2. **8B session** in mode `m4-8b`. It is the real-pod smoke for the 70B's shared paths
   (venv, users, ports, allowlist, watchdog, metrics names, SIGHUP, the CA rollover); the
   8B itself has no paid smoke.
3. **FP8 smoke, bench account** (§9 Q7), only if every 8B gate passed: `runpod-smoke-fp8`
   (one Secure 1x L40S pod; estimate $0.93, worst case $1.19, cap $1.25,
   `runbook-runpod.md:111`) from the operator's machine with the
   bench's RunPod account, as that runbook's "Smoke test" says: `bench plan` first, then
   `bench run` on the M4 release's commit with a clean git tree. It runs in US
   datacenters only (`provider.data_center_ids`; the user's answer of 2026-12-04, §9 Q9):
   two runs of the 8B `runpod-smoke` on 2026-12-04 (4efc4d31 and 56630e3b, not FP8 smoke
   runs) landed in EU-NL-1, where Hugging Face downloads ran at ~6 MB/s, and this smoke's
   25.8 GB (Qwen3-8B, then the FP8 checkpoint) would take about 72 min there, past its
   65 min TTL. A slow US host is still possible, and the cold start's own deadline (the
   pod's TTL) does not see the FP8 fetch and the jobs after it, so the smoke also sets a
   download floor (`weights_min_bytes_per_s`, 30 MB/s; its plan needs about 25 MB/s to fit
   the TTL): under it the download is restarted once on the other transport, then the run
   fails about 8 min into its download instead of at its TTL, and that run is one of the
   two. A run that never got a pod (it only waited for L40S stock, `capacity_wait_s`,
   about $0) is not one of the smoke's two runs and adds nothing to M4-to-date. Its
   `run-record.json` (`pods_seen` empty, no spend) is still given to the driver: it
   answers the start the check allowed, and the driver keeps it but does not count it. A run whose pods were all refused before
   any engine started (§9 answer 20: placed outside `data_center_ids`, a placement that
   cannot be read, a persistent volume in the create answer, the price guard, a pod a
   failed create made anyway) is not one
   of the two either, but it is recorded with its cost: the bench writes its
   `refused-before-engine.json` only when the run's own events show a `pod_refused` and no
   `engine_started`, the 70B's C0 takes that file as `--fp8-smoke-refused <path>`, and its
   cost counts in M4-to-date. Such a run is given only by that file: the driver refuses
   the same run's `run-record.json` (its `refused_pods` or `unknown_creates` set and no
   `engine_started_cells`), so which record comes first never decides whether it counts.
   A run without that file counts: it is given as the bench's
   own `run-record.json` (`--fp8-smoke-record`), or, only when the bench wrote no record,
   as `--fp8-smoke <run id> --fp8-smoke-usd <usd>`. After such a run the bench starts no other RunPod pod until the operator, once
   the owner was told, names each refused pod (`bench run ... --after-refused-pod <pod
   id>`). Before any FP8 smoke, one L40S smoke runs on the code of PR #145 (§9 answer 20;
   `runbook-runpod.md`, "Before the FP8 smoke: one L40S smoke that shows a real create
   answer"). It runs the FP8 path the
   70B serves: RedHatAI's FP8-dynamic compressed-tensors checkpoint (made like the 70B's)
   loaded by vLLM v0.30.0 with no `--quantization` flag, and a warm restart onto it
   (`bench/experiments/runpod-smoke-fp8.yaml:1-22`). Pass: the runbook's checks (both
   cells' `engine_started`, `quality` events for both, a `gate` event for `vllm-fp8` with
   a measured divergence, no `quality_failed` or `divergence_failed`). A failed smoke
   stops M4 before the 70B for a re-plan, after which one retry may run (two runs at
   most; §3, stop rules). A smoke failure that leaves no run for a release that needs
   one stops M4, and the operator asks the user (the user's words of 2026-12-11, §9
   answer 26; §3, stop rules). Each run's cost counts in M4-to-date (§6) though the bench
   account pays it; the 70B's C0 takes the id and cost of every run that got a pod.
   **After a pass** (§9 answer 21, the owner's "One more after a pass"): a second counted
   run may start only for a new 70B release, that is, when the release on the box
   differs from the commit the passed run was made on; still two counted runs in all.
   If run 1 fails, run 2 goes to the first 70B and no run is left for a retry. The
   driver decides this from recorded facts only: each counted run's `run-record.json`,
   which the bench writes at the end of every run, gives its id, its cost (the bench's
   recorded spend), the commit it ran on (`git_sha`, taken only when `git_dirty` is
   false) and the facts of the pass rule above, which the driver applies (and also needs
   the run's status `completed`: the operator's reading, at least as strict as the
   runbook's list).
   A passed run whose commit is not recorded, and a run given without its record, let
   no further counted run start (the stricter reading). The 70B's C0 needs a counted run
   recorded as passed on the release's commit; a pass made on another release is not
   this release's smoke. The operator's MANUAL confirmation that the smoke passed on the
   release's commit is still asked, in addition. The driver keeps its own list of the
   smoke runs in `m4-start.json` (§9 answer 21, "The driver's own list of runs"): each
   run is saved when its record is first given, and every start the check allows is kept
   for good; each counted run must have answered its own start (the latest one at or
   before the run's recorded start time) on that start's release, and one start allows
   one run, counted or not; all read the same whatever order the records come in. The two-run count and
   the after-a-pass rule still depend on the operator giving every run's record once: a
   run started without the check, whose record is never given, is not seen.
   Still not smoked through the manager before the 70B: TP=2 and NCCL (`NCCL_P2P_LEVEL`),
   sm_90 FP8 GEMMs, about
   70 GB of weights on a 120 GB disk against the 1200 s bootstrap timeout (~84-145 MB/s
   needed; a host too slow for it now fails early, §3 stop rules and §9 Q9), and H100 SXM
   stock. Lab run 9f0853d7 ran the first two on 2x H100 SXM through the bench, not the
   manager; the 70B's failed-bootstrap worst case is priced in §6.
4. **70B session** in mode `m4-70b`, only if every 8B gate and the FP8 smoke passed, on the
   same release. C6 is its last step and doubles as the teardown.
5. **Final teardown** (C18, §9 Q17): `teardown-money` while the box is still in the M4
   mode (the money step: RunPod's pods, the lease prefix and M4's settled money, within 2 h
   of the last pod), then `loom-deploy apply --serving m3`, then `teardown`: the box rests
   in the mock mode, where no request can wake a paid pod, and C18 checks it and the money
   step's record. Then the console look over M4's billed hours and, at least 25 h after
   the last pod, M4's late re-read (`c18-look --phase teardown`, `--kind look` and
   `--kind late`). Any later real-pod
   serving needs the user's yes or M5's approval. Then the results note
   `docs/phase1-m4-acceptance.md`.

**Steps within a session.** C0 runs first. Then:

- **8B:** wake and cold start (C7); C13, C14; C4 opens its counters, C1, C4 closes them;
  C2; C5; C16; C17; C11 (a counter window: it counts the gateway's new connections); C10
  (its preflights, then each repetition on the direct path, through the gateway and on the
  bare arm, and after each repetition one shared window, §5)
  with C3, C8, C9 and C14's renewal overlapped; C19; C12; C6
  (the replacement's cold start is a second C7 sample); C15 last; C18.
- **70B:** wake and cold start (C7); C13, C14; C4 with C1; C2; C5; C16; C17; C11; C10 with
  C3, C8, C9 and C14's renewal; C19; C12; C6 last; C18.

Right after C7, in both sessions, the driver checks that the pod sampler on the wake pod
reads the engine cgroup's counter (D, "No cgroup counter after the wake" in the stop rules
below; §9 item 29). The check is not an item and not a step.

C19 comes after C10 in both sessions: C3's throwaway certificate (§4) is signed by the CA
in use before the rollover, and the load test runs on an unchanged trust set. It comes
before C12, so C12's scan covers its light request loop, and before C6, which ends the
pod.

`--only` refuses a selection that leaves out an item it depends on (C4 needs C1, C15
needs C6, C12 needs C13, whose engine.log size it judges growth from, and runs after the
items whose prompts it looks for). An `--only` run is never a passing session: its report
is incomplete (exit 4). Between steps the driver
sends one short canaried request a minute (paused during C4's, C5's and C11's counter
windows and C10's preflights), so
a pause never reaches `idle_stop_s`.

**Never both models, nothing else on the models.** The serving files enforce one model; C0
also refuses a session while any `serving_pods` row is live, or while any org other than
the test tenant holds an unrevoked API key (the M3 acceptance tenants: the operator revokes
them first). From the switch on, nothing else may call a model: not `loom-m1-acceptance`
or `loom-m3-acceptance` (their m3-0 calls both models and would wake a paid pod), not the
playground.

**Stop rules** (the driver enforces them; the spend guard never stops a running pod, plan §5):

- **M4's open cap** is $52.50 (M4's cap since the user's answer of 2026-12-11, §9 Q23,
  one number with the user's M4 total; before it $35, which the user raised from $20 on
  2026-12-01, $5 for C19 on both models and the rest retry headroom, §6) − M4-to-date −
  $1.25 × r, where
  $1.25 is the FP8 smoke's cap (step 3) and r the counted smoke runs not yet used: 2
  before the first (the smoke and one retry), 1 after one counted run, 0 after two. Until
  §9 answer 21 (2026-12-11) r was 0 once a run passed; since then one more counted run may
  start after a pass, for a new 70B release, so its $1.25 stays held out (in the 70B's
  session too) until both runs are used. M4-to-date is every `serving_pods` row's cost since M4's start (the first
  session's first create, recorded in `/var/lib/loom/acceptance/m4-start.json`), not
  month to date (`spend.py:33-36` resets on the 1st), plus the reported cost of every
  FP8 smoke run that got a pod, the failed one too, and of every run whose pods were
  all refused before any engine started (recorded in the same file by the 70B's C0; a
  run that only waited for stock is not one, step 3). Holding
  out the caps of the runs still to come keeps the creates the driver starts, and the
  smoke runs, within the cap (with the per-step rule below, which counts a new pod's reaper
  tail): the bench account pays the smoke, so neither the serving guard nor the serving
  balance sees it. The exceptions are the creates the manager starts on its own, when the
  manager or the box is then lost before the new pod reaches `ssh_online` (§6, "Lost
  manager"): a second create after a failed bootstrap, and a replacement after a ready
  pod is lost mid-session; since 2026-12-11 the serving guard ($29.50, §9 Q24) bounds
  them (§6, "Lost manager"). Example: the 8B session runs under an open cap of $50.00
  and spends s8; the smoke passes at $0.93; before the 70B the open cap is $52.50 − s8 −
  $0.93 − $1.25 = $50.32 − s8 (r = 1: one counted run may still start, for a new
  release). The serving balance (P5, at most $50 since 2026-12-04, §9 Q8) is not part
  of this arithmetic; C0 checks only that it is at most $50 and covers the session's plan.
- **A second FP8 smoke run** (a retry, after a failed first run and its re-plan, step 3)
  adds its reported cost to M4-to-date like the first, and the 70B's C0 takes both runs.
  Its $1.25 was held out from the start (r = 2), so the 8B session could not spend it:
  with runs costing c1 and c2 (each ≤ $1.25), the open cap before the 70B is
  $52.50 − s8 − c1 − c2 ≥ $50.00 − s8. Had only one cap been held out ($51.25), the 8B
  could have spent up to $51.25, and a failed run and its retry would then take M4 past
  $52.50. A third run is not allowed:
  two failed smoke runs stop M4 before the 70B and go to the user. The same holds for a
  second run after a pass (§9 answer 21), which may start only on a new release: its
  $1.25 was held out from the start too. A run that never got a
  pod (it only waited for stock) is not counted (step 3), nor is a run whose pods were all
  refused before any engine started (§9 answer 20), whose cost still counts in
  M4-to-date.
- **A smoke failure that leaves no run for a release that needs one** (the user, typed,
  read at about 2026-12-11T07:56:21Z, item 2, exact: "A smoke failure that leaves no run
  for a release that needs one: stop and ask me."): when a release that needs an FP8 smoke
  run (the 70B's release, a retry's new release included) has none left after a failed
  run, M4 stops and the operator asks the user (§9 answer 26).
- **Before each FP8 smoke run** (§9 answer 20): a refused run is not one of the two, so
  its cost is not held out of the open cap ahead of time, and the number of refused runs
  has no limit of its own (each needs the owner told first). One refused run can cost up
  to the smoke's $1.25 cap (`bench plan`'s `max_spend`). So the 8B may leave M4-to-date
  at $50.00 (the cap less two smoke caps), and one refused run then two counted runs
  would take M4 past $52.50 ($50.00 + 3 × $1.25 = $53.75) before the 70B's C0 refuses.
  The rule: before any FP8 smoke run,
  M4-to-date (the serving pods since M4's start, and every smoke run so far, refused runs
  included) + $1.25 x the counted runs still allowed must be at most the cap ($52.50
  since 2026-12-11; `M4_CAP_USD`); otherwise the
  smoke does not start, and M4 stops and reports to the owner. Also, by §9 answer 21:
  fewer than two counted runs so far, and, after a pass, the release on the box
  (only the acceptance directory's `release.json`, which must agree with `--release` when
  that is given; a typed release never stands in for a missing file) differs from the
  passed run's recorded commit; a counted run given without its record, a pass with no
  recorded commit, a counted run on a passed run's commit that began after that pass, or
  a release that cannot be read stops the smoke too. The driver checks it:
  `loom-m4-acceptance plan --phase 70b --before-fp8-smoke`, given the record of each
  smoke run not yet given to it (`--fp8-smoke-record`, `--fp8-smoke-refused`); exit 3 =
  stop (`before_smoke_check`). It keeps every run given in `m4-start.json`, and on exit 0
  adds the start it allowed (the box's release and the time) to its list of starts, kept
  for good (`M4Start.start_problems`, added after the review of d884ea4). Each start must
  be answered by the record of a run that began at or after it and before the next start
  (a run that got no pod, or whose pods were all refused, answers it too and is not
  counted); each counted run must have answered a start (the latest at or before its
  recorded start time; a run with no recorded start time, or that began before every
  start, cannot be shown to have), its recorded clean commit must be that start's
  release, and one start allows one run, counted or not (the operator's reading, the
  stricter one: a run after a refused or no-pod run needs a new check too). The check and
  the 70B's C0 (and M4's `verdict`, deleted on 2026-12-21) read these from the whole list,
  so the answer is the same whatever order the records were given in and whichever command
  saw them first; any problem stops the smoke and
  the 70B's C0 until the owner decides. So the smoke runs from a clean checkout of the
  box's release commit, and each run needs its own check. A run given again whose id is
  already kept is refused (the kept run stays) unless it is the same entry, or a bench
  record replacing a typed `--fp8-smoke` entry at a cost at least as high: a typed entry
  never replaces a run from a bench record, and a lower cost never replaces a kept one.
  Example of the money after a pass on an older release, at the $52.50 cap: run 1 passed
  on release A at $0.93 with $50.32 of serving spend, so M4-to-date is $51.25; + $1.25 x 1
  = $52.50: the run on release B may start; one cent more of serving spend and it may
  not. (At the $35 cap before 2026-12-11 the same example was $0.93 with $32.82 of
  serving spend, M4-to-date $33.75, + $1.25 = $35.00.)
  Who needs it: the owner, whose cap for M4 ($52.50 since 2026-12-11, §9 Q23; $35
  before) must hold by plan. Its numbers are this section's ($1.25, the smoke's cap; the
  cap, `M4_CAP_USD`); none is new. The cost of a counted
  run never breaks it: with M4-to-date + $1.25 x r ≤ the cap before a run of at most
  $1.25, the same holds after it with r − 1.
- Before each step: each live pod's `cost_per_hr_micros` × (the step's planned length,
  MANUAL waits included, + `lease_ttl_s`) must fit in M4's open cap: M4-to-date + it ≤
  cap − $1.25 × r, where r is the counted FP8 smoke runs not yet used (§9 answer 21:
  2 before the first run; 1 after one counted run, passed or failed, since one more may
  still start after a pass for a new 70B release; 0 after two). In the 70B session r is
  1 while a counted run is left after the pass, else 0. At the $52.50 cap (since
  2026-12-11): ≤ $50.00 in an 8B session before any smoke run (r = 2: $52.50 − 2 ×
  $1.25), ≤ $51.25 at r = 1 (in the 70B session, or in an 8B session for a new 70B
  release after one counted run: $52.50 − $1.25), ≤ $52.50 at r = 0. (At the $35 cap
  before 2026-12-11: $32.50, $33.75 and $35.)
  The `lease_ttl_s` term covers a driver or manager that dies mid-step. A step that
  creates a pod (the wake, the 8B's C6 replacement) adds it at the phase's price ceiling
  for at least 2.5 h (`REAPER_TAIL_S`): until its container starts it has no watchdog,
  and a lost manager leaves it to the reaper (§6, "Lost manager"; 2 h, the reaper's
  15-minute schedule and one failed reaper run). So no create the driver starts could be
  taken past the cap by a lost manager: none once M4-to-date is above cap − $1.25 × r −
  the create's tail (each phase's price ceiling × 2.5 h: the 70B's $9.24/h × 2.5 h =
  $23.10, the 8B's $1.16/h × 2.5 h = $2.90). At the $52.50 cap: on the 70B none above
  $29.40 at r = 0 ($52.50 − $23.10) and none above $28.15 at r = 1 ($51.25 − $23.10); on
  the 8B none above $47.10 at r = 2 ($50.00 − $2.90), $48.35 at r = 1 ($51.25 − $2.90)
  and $49.60 at r = 0 ($52.50 − $2.90) (`step_need_micros`, `open_cap_micros`; computed
  from the code's constants). Otherwise
  `loom-poolmgr stop <model>`, wait for no live pod, report, exit. With the 70B up at the
  ratio's price ($9.24/h) this stops the run at M4-to-date of cap − $1.25 × r − 1200 s ×
  $9.24/h ($3.08), less the step: at the $52.50 cap $49.42 at r = 0 and $48.17 at r = 1.
  (Before 2026-12-11, with the $35 cap, the $7.98 row and an $8.42/h ceiling: the 70B's
  tail $21.05, no 70B create above $13.95 at r = 0 or $12.70 at r = 1, no 8B create above
  $29.60 at r = 2, $30.85 at r = 1 and $32.10 at r = 0, and the stop at about $32.19 at
  r = 0 and $30.94 at r = 1.)
- Every exit path (error, SIGINT, SIGTERM, SIGHUP) stops the model and waits for no live
  pod. If `drain_max_s` + 2 × `reconcile_every_s` (630 s) pass without that, the driver
  terminates the pod with `RunpodApi.terminate_pod` from the poolmgr container and reports
  it (the reused `stop_model` waits only 120 s, `acceptance.py:523-532`).
- While waiting for a pod to be ready, the driver polls `serving_pods` every second. On a
  `failed` or `terminated` row for the model it stops warming (`ensure_ready` re-warms
  every 15 s, `acceptance.py:506`), deletes `loom:pool:<model>:wake`
  (`loom_platform/pool.py:35`) and issues `loom-poolmgr stop`. Its timeout is
  `bootstrap_timeout_s`. A failed bootstrap ends the session. **Slow download** (the
  user's answer of 2026-12-04, §9 Q9): when the pod failed because its weights downloaded
  too slowly, too slow, not in time or stalled (the row's failure is serve_engine's
  `weight download too slow`, `weight download not done within the start's Ns` or
  `weight download stalled`, under 64 MiB in 120 s through every restart, as in smoke
  run 3's xet trickle), the session may be re-run at once under the standing approval,
  on a new pod that usually lands on another host. Any other weights failure (a missing
  or refused repo, `not cached`) is not covered: it ends the session for a re-plan or
  goes to the user, as other failed bootstraps do. A stall from a Hugging Face or xet
  outage looks the same on the pod; the limit of two below bounds it. The
  re-run's C0 and the budget rule ("Before each step") still hold: the
  failed pod's cost is in M4-to-date, and the worst case (§6) already prices two failed
  70B bootstraps. The stop after the second such failed bootstrap is lifted (the user,
  2026-12-05, §9 Q11: "i approve up to 48 dollar budget for this entire section so if
  somethings need reruns you can go ahead and do them, as long as the budget stays under
  that"): re-runs go on while M4's whole spend stays within the user's total and each
  session within the driver's cap and the guard. Since 2026-12-11 (§9 Q23, Q24) the
  total and the cap are one number, $52.50, and the guard is $29.50 (before: $48, $35 and
  32.5); when the driver refuses a step at its open cap, stop and report (raising it is a
  code change for the user to merge). The manager's `max_replacements_per_hour: 1` still holds the model at
  `crash_loop` after a second failure within the hour, and only `loom-poolmgr reset`
  clears it. Any other failed 70B bootstrap (a timeout of another kind, `price_too_high`,
  `crash_loop`, any other reason) ends the session for a re-plan, as before. A second
  create that started anyway is reported and counted against the cap. Nothing in the
  driver blocks the re-run by itself: `m4-start.json` keeps M4's start, the smoke runs
  and the allowed smoke starts (the 70B's re-run gives the same bench records again,
  `--fp8-smoke-record` and `--fp8-smoke-refused`; each is then the same entry as the one
  kept, so nothing changes; a typed `--fp8-smoke` pair for a run kept from a bench record
  is refused and C0 FAILs, so give the records, not typed pairs), and
  `loom-deploy acceptance --driver m4` moves the failed session's report aside. C0 still
  refuses a live row, a hold or a pod RunPod still lists, and on the 70B it also refuses
  on the smoke runs, as on a first 70B start: a run given again that differs from the one
  kept, an allowed start with no run record after it, a counted run with no allowed start
  before it or on another commit than that start's release, two runs on one start, a
  counted run begun on a passed run's commit after that pass, more than two counted runs,
  and no counted run passed on this release (`M4Start.start_problems`, `order_problems`).
- MANUAL steps in paid sessions wait at most 300 s (`--manual-timeout-s`, 900 in M3,
  `m3_acceptance.py:689`). On timeout the item is recorded NOT RUN and the session goes
  on, but it does not pass: NOT RUN makes the report incomplete (exit 4; §7, §9 Q11), and
  the session is run again. The only item a full session skips by plan is C15 on the 70B,
  recorded `N/A`.
- No capacity costs nothing: the driver waits up to 30 min with the manager's backoff,
  then stops and reports (`SessionStop` `no_capacity`; the driver records the session as
  FAIL). Such a session, with no pod made and $0 spent, may run again on the same release
  (the user's answer of 2026-12-11, §9 Q25: read as "Re-runs after a FAIL"'s pre-defined,
  automatically detected invalid measurement); its stop stays recorded as it is.
- **No cgroup counter after the wake (D)** (the user, 2026-12-13T09:51:27.958Z, §9 item 29, exact: "D: stop the session right after the wake when no cgroup counter is found. My rule for recording such a stop: the session never started measuring, so it is NOT RUN, not a pass and not a FAIL; its money counts in M4's total; a new session may start at once on the same release, like the slow-download case; after two such stops in a row, stop and ask me. Put that wording in the PR. If you see a problem with it, tell me before you build on it.";
  "reading 1" to "reading 4" below are the operator's readings, which the user said yes to
  at 10:04:16.998Z, §9 item 29; everything else in this bullet, outside the user's quoted
  words and the four readings, is the operator's build, whether or not a choice is marked
  as the operator's). In the 8B and the 70B session right after C7 (before C13 and before the trickle
  starts), and in the trial pod (`probe --bare-trial`) right after its wake, the driver
  reads the pod sampler's file on the wake pod over the manager's SSH
  (`m4_items_pod.cgroup_check`): the sampler's last `start` line (its `version`, `cgroup`,
  `cpu_quota` and `cgroup_facts`) and every `s` line after it. If the read worked and
  holds at least one parsed `s` line after that start line, no unparsable line, and no `s`
  line with an integer `cg_cpu.nr_throttled` (reading 3's test; "integer" is the
  operator's reading of its "number", the judge's own reading of the counter), the driver
  saves the check's record in the report and stops the session (`SessionStop`
  `no_cgroup_counter`): it stops the model and waits for no live pod; in the 8B and the 70B
  session it then runs the session's C18, writes the report and exits 4; the trial pod's
  `probe` runs no C18, writes its report and exits 1, as on every probe stop, with
  `stop.reason` and `exit_reason` `no_cgroup_counter` (§7). The session's report records
  `stop.reason` `no_cgroup_counter` and `not_run_stop` true; its C0 and C7 keep what they recorded, but nothing of the session
  counts for any item and the next session measures everything again (reading 1), so a C7
  FAIL recorded before the stop does not stand, and the operator tells the user when that
  happens; C0's checks of an earlier report and the 70B's C0 (and M4's `verdict`, deleted on
  2026-12-21) read it as incomplete, never a pass and never a FAIL. If a session's D stop's
  own cleanup failed (`d_stop_problems`: its C18 FAIL or NOT RUN, or no C18 recorded at all; the run ended as
  another stop, such as a signal during the save just before the D stop, whose C18 is NOT
  RUN and whose `teardown-money` is owed; pods still live after the stop; or the pod rows
  unreadable at its end) or its report is not on disk in the acceptance directory, the
  driver exits 1 instead: the session is still NOT RUN for every item, but it is not a restart,
  and the operator reads the report first (the operator's choice). Its pod's cost is in
  `serving_pods`, so in M4-to-date like every pod's. A new session may start on the same
  release with no new ask as soon as C0's settled-money check allows (reading 2). A
  counter that is found while the engine cgroup's own quota is "max" (`cpu.max`) or -1
  (`cpu.cfs_quota_us`) is not a stop: the report shows it (`cgroup_check.quota_flag`
  "max", with `tell_owner`, which also names the nearest quota set on a visible parent
  cgroup, `cgroup_facts.quota_nearest_set`) and the operator tells the user; no stop
  unless the user says so (reading 3; a quota that could not be read is flagged the same
  way, the operator's choice). The rule applies to the 8B, the 70B and the trial pod
  alike, and a trial pod stopped by D is not "the second trial pod" (reading 4). D checks
  the wake pod only: C6's replacement and a pod that replaces a lost one are not checked
  (the judge still reads their counter, and an unread one keeps C10 NOT RUN). Two in a
  row: before every paid start, C0 and the probe's preflight count the D stops recorded in
  the session and probe reports in `/var/lib/loom/acceptance` (moved-aside ones included),
  across the 8B, the 70B and the trial pod (the operator's reading of reading 4's "under
  the same two-in-a-row limit"); only a check that found a counter, or the user's word,
  ends a row (the operator's stricter reading; a read that failed ends no row). After two
  D stops in a row they refuse every paid start unless the operator answers the MANUAL
  step `cgroup-reopen` with the user's words and their time, given after the second stop
  (a time not after that stop, or later than the driver's clock, is refused);
  the driver keeps that answer in `m4-cgroup-reopens.json` (how "stop and ask me" is
  enforced is the operator's choice). A read that failed (the SSH call, no `python3` on
  the pod, the output cut, unparsable sampler lines, a sampler file that exists but could
  not be opened or read, or is not a regular file) is recorded (`cgroup_check.outcome`
  `not_read`, with the cause) and is not a stop: it is not the user's
  "no cgroup counter is found".
  A sampler that wrote no line: the operator's question (first asked in other words at
  2026-12-13T11:11:42.941Z, and as sent again at 14:20:29.946Z, §9 item 29; the operator's
  words):
  "Should a pod sampler that wrote no line at all within 60 s after the wake stop the session as a D stop?"
  The user's answer, typed at 2026-12-13T14:39:32.669Z (§9 item 29), exact:
  "Yes: a sampler that wrote no line within 60 s after the wake stops the session as a D stop. Your four design choices stand."
  So when the read worked but found no sampler file, no start line, or no `s` line after
  the start line (`cgroup_check.outcome` `no_sampler_lines`), and a read that started 60 s
  or more after the check's first read (made right after C7, or right after the trial
  pod's wake) still finds none (`m4_items_pod.NO_LINES_STOPS` True), the driver stops the
  session as above (`SessionStop` `no_cgroup_counter`, and all that follows it above, exit
  codes included), and the stop counts toward two in a row like any D stop. A read that
  failed is still `not_read` and no stop.
  How the build reads "within 60 s after the wake" (the operator's reading, not the user's
  words; the user's words are "no line within 60 s after the wake"): the build counts the
  60 s from the check's first read and stops only when a read that started 60 s or more
  after that first read still finds no line, so a sampler whose first line comes a little
  after 60 s but before that last read is not stopped. The operator chose it so that a slow
  SSH read cannot cause a stop; it can only make D stop less often, never more.
  Not in the rehearsal (mock pods run no sampler): its report records the check
  as `skipped`. While the outcome is `no_sampler_lines` the check reads again every 5 s
  until a read that started 60 s or more after its first read (the last sleep is cut short
  to land on that; a read that started before the 60 s and ended after it is followed by
  one more at once). The 60 s and the 5 s are bounds of the build's choosing, and the
  user's answer above then named the 60 s (the sampler writes its start line at most 30 s
  after it starts and a line a second after that). One SSH read takes at most 90 s (its
  30 s timeout plus a 60 s margin), so the check takes about 240 s at worst (COMPUTED:
  60 + 90 + 90 s, a 90 s read that started just before the 60 s, then one more of 90 s); a
  failed read is not retried. No time box, plan or cap number changes.
- Time boxes from the first create: 8B 299 min (193.5 min until the shared windows, §9
  item 37), 70B 220 min (167 min until its own shared windows, §9 item 41) (§6; the 70B's grew from 80
  min for C19 and C5b, and both grew for §9 Q10's two-path C10: each holds the session's
  steps and one C10 re-run with the slack each box had before, 8B 11400 + 6420 + 120 s
  (8235 + 3255 + 120 s until item 37),
  70B 8310 + 4440 + 450 s, 6720 + 2850 + 450 s until item 41). At the box the driver stops the model, whatever is left.
- **The calendar** (the user, typed, read at about 2026-12-11T07:56:21Z, item 1, exact:
  "The calendar: yes. Plan for the last 70B (a retry included) to be done with every M4
  pod gone before 2027-01-01 00:00Z, and the teardown by 2027-01-03."): M4 is planned so
  that the last 70B session, a retry included, ends with every M4 pod gone before
  2027-01-01 00:00Z, and the final teardown (step 5) is done by 2027-01-03 (§9 answer 26).
  Why the dates (the operator's reasons, given with the proposal): the guard counts only
  the current UTC month (`spend.py:33-36`), so its $49.67 lost-manager bound (§6) holds
  only while all of M4's serving spend is in December; from 2027-01-01 C0 subtracts
  December's M4 serving spend from the guard's ceiling (§6, "Bounds"), so January C0s
  refuse until a code change sets a new guard; and RunPod's per-pod bill reaches about one month back
  only, so C0 and `teardown-money` refuse once M4's baseline (2026-12-05) is out of its
  reach (C0, §4).
- **The new work's calendar** (2026-12-20, §9 item 32). The return to the 70B is new work,
  not M4 reopened (the owner's answer to question 1, "New work (Recommended)"), and "No,
  January is fine (Recommended)" (question 2): paid runs may happen in January. The code
  change the bullet above names is made: the new work counts from its own start
  (`new-work-start.json`: its start, its baseline balance read at its first paid start
  with its time, and its recorded deposits), never from M4's 2026-12-05 baseline, so
  C0, C18 and `teardown-money` no longer need RunPod's bill to reach back to M4's baseline.
  **Since 2026-12-22 (§9 item 35) no month is pinned:** the 8B file's guard is $50.00
  (`TRACK_GUARD_USD`) in any month, and C0 and the probe no longer refuse by calendar
  month or lower the guard by the new work's spend in earlier months (the owner: "remove
  the month check, so the release can start in any month", "$50, as I proposed" and, for
  the earlier-months ceiling, "Yes, remove it (Recommended)"). From 2026-12-20 to
  2026-12-22 the guard was $11.00, built for January 2027 only: December and February
  and later were refused (the operator's gate with the owner's yes of 2026-12-21, "January
  only, labelled mine (Recommended)", item 33), and a January C0 was refused after any of
  the new work's spend in December (the earlier-months check). The driver's own $11 cap
  is unchanged and counts from the new work's start, not the month (§6). One calendar
  limit is in the code, not in a rule: RunPod's per-pod bill, as the driver reads it,
  starts about one month back (the API's default; `m4_billing_ops` sends no start), and
  `m4_c18.parse_read` marks a read whose bill starts after its window's start as unable
  to decide, so C0's settled balance refuses once the new work's baseline (set at its
  first paid start) is older than that (C0, §4). A first paid start in December 2026 sets
  the baseline then. **Month end** (the owner's answer of 2026-12-21, "Refuse near month
  end (Recommended)", §9 item 33, kept by the owner's answer of 2026-12-22, "Keep, for the
  current month (Recommended)", item 35): an
  8B C0 (the answer names C0) and the trial pod's preflight (the operator's reading of
  that answer, stricter: the trial pod's own creates count against the same guard, with
  the probe's own time box) refuse a start when now + the time box + `lease_ttl_s`
  (the session's plan: 17,940 + 1,200 = 19,140 s for the 8B, 11,610 + 1,200 = 12,810 s
  until §9 item 37; the probe's `--time-box-min`
  + 1,200 s) + the reaper's tail (`REAPER_TAIL_S`, 9,000 s: `SERVING_MIN_AGE` 2 h + up to
  one 15-minute wait for the reaper's next run + one failed run's 15 minutes, §6 "Lost
  manager") is later than the end of the current UTC month at the check (since
  2026-12-22, in every month; until then the end of the guard's pinned month,
  2027-02-01T00:00Z); exactly at the end is admitted. The check runs at the start
  of C0 (or of the probe's preflight) and again right before the start is recorded, after
  the MANUAL step and the balance read; the wake follows at once. Who needs it: the owner,
  whose guard stops counting the session's earlier pods once the month's count starts
  again at 0. Every figure is an existing constant. For the 8B the last admitted start is
  7 h 49 min before the end of each month (2026-12-31T16:11:00Z in December 2026; until
  §9 item 37's longer time box, 6 h 3 min 30 s and 17:56:30Z, so it moved 1 h 45 min 30 s
  earlier; for a 70B C0, since its track has a guard (2026-12-24, §9 item 39), 13,200 + 1,200 +
  9,000 s = 6 h 30 min, 2026-12-31T17:30:00Z (the box of §9 item 41); the trial pod, with its 90-minute default box, 2026-12-31T19:40:00Z); the option's cost line
  of 2026-12-21, "the last 4 hours or so of January cannot start a session", left the
  reaper's tail out (the operator's note, not the owner's words).
  The new work's end date is not set (the owner, 2026-12-20: "End date: ask me once the
  work is sized.").

## 4. Acceptance items

Box items run from the `acceptance` container through `loom-deploy acceptance` (§7). "Per
model" items run in both sessions. Every item writes its numbers to the JSON report.

| ID | Check | How | Pass | Recorded |
|---|---|---|---|---|
| C0 | Preflight | Driver, before each session | Release is a clean commit of `main`; the mode and the serving file agree (P10) and the file is as §3 with provider runpod and `[<EIP>/32]`; no mock-backend flag; P3-P13 and P15 present; the rehearsal's report for this release exists, from the box through the public URL, every item PASS recomputed from its items, and its C5b cut under 6 MB read from the gateway's log (§3 step 1; no exception, §9 Q11); before the 70B, the 8B's report the same: every 8B item PASS (NOT RUN refuses the 70B), its C5b cut under 6 MB from the log, the same release; the request sets match their sha256, for the 8B the shared windows' traces too (`chat-sharegpt-8b-shared.jsonl`, §9 item 37: the file there with its sha256, 3 traces of 465 s with 45 s of warm-up, the pinned rate and 3 seeds, `max_tokens` on every request, and the sha256 of each trace's path list; one missing or different: refused), and for the 70B its own (`fixed-1k-1k-70b-shared.jsonl`, §9 item 41: the same checks, 3 traces of 180 s with 30 s of warm-up); RunPod `list_pods()` empty; `loom-poolmgr status` shows no holds; no other org holds an unrevoked key; the budget rule (§3) holds; no two D stops in a row since the last check that found a cgroup counter, counted from the session and probe reports in the acceptance directory, unless the operator gave the user's word at the MANUAL step `cgroup-reopen` (§3 stop rules, "No cgroup counter after the wake (D)"; the trial pod's stops count, the operator's reading of the user's yes to reading 4); `monthly_cap_usd` exactly $29.50 (the user's answer of 2026-12-11, §9 Q24; before it, ≤ 32.5) and ≤ $29.50 − M4's `serving_pods` spend in earlier UTC months (the guard cannot see that, nor the FP8 smoke runs, §6; both checks apply). From the poolmgr container, the lease writer check (`infra/aws/platform/README.md`, "M4", "Live check"): STS `GetCallerIdentity` is the IAM user `loom-poolmgr-lease-writer`, and a put, a list of the prefix showing it, a get, a delete and a second delete of `serving/leases/m4-check` succeed (each failure reported as its error code only). C3's CSR (`--c3-csr`) parses, its self-signature verifies and its key is EC P-256. Before the 70B: `--fp8-smoke-record <run-record.json>` (the bench's own record of the run) given once per counted smoke run that got a pod, the failed one too (refused without one; at most two counted; a run whose record shows it got no pod and spent nothing is taken but not counted, §3 step 3), each recorded in `m4-start.json` with its id, cost, commit, times and pass, and added to M4-to-date; the runs given are kept in `m4-start.json` even when C0 fails (§9 answer 21, the driver's own list); every start the check before a smoke run allowed (all kept) must be answered by the record of a run that began after it, every counted run must have answered its own start on that start's release, one run (counted or not) per start, and a counted run on a passed run's commit that began after that pass is refused (§3, "Before each FP8 smoke run": the same whatever order the records come in); a run given again whose id is already kept is refused unless it is the same entry or a bench record replacing a typed entry at no lower cost; `--fp8-smoke <run id> --fp8-smoke-usd <usd>` only for a counted run the bench wrote no record for (its cost counts; its result, commit and start time are not recorded, so it cannot be matched to an allowed start and C0 refuses until the owner decides). One counted run must be recorded as passed (§3 step 3's pass rule and status `completed`, applied by the driver to the record) on the release's commit (§9 answer 21); a pass on another commit, or with no recorded commit, is refused. A run record is refused when its cost is known to be too low or not known to be complete (as below, and a create whose pod is not known). A run whose pods were all refused before any engine started is given instead as `--fp8-smoke-refused <its refused-before-engine.json>`, once per such run: recorded in `m4-start.json` with each pod's id and reason and added to M4-to-date, but not one of the two (§9 answer 20). Refused: a record that is not the bench's, not of `runpod-smoke-fp8`, does not say that no engine started, names no refused pod, or whose cost leaves something out (`spent_excludes`, a persistent volume's charge), is known to be too low (a pod refused at create that was not terminated) or is not known to be complete (`unknown_creates`: a create whose pod is not known, §9 answer 20); a run given both ways. **Since the new work (2026-12-20, §9 item 32):** the 70B's C0 refused at once until 2026-12-24 (no cap or guard); since then (§9 item 39) it checks the 70B file's guard against `TRACK_GUARD_USD` ($50.00 exactly), fits the plan ($36.96, §9 item 41) in the 70B track's open cap ($43.00 − the 70B track's to-date − $1.25 × the counted smoke runs still allowed), asks the operator for the cap 43.00, and refuses near the month's end as the 8B's does; the 8B's guard is checked against `TRACK_GUARD_USD`, exactly ($50.00 since 2026-12-22, in any month, §9 item 35; from 2026-12-20 it was $11.00 in the UTC month 2027-01 only and at most $11.00 less the new work's spend in earlier months, items 32 and 33); the plan fits the 8B track's open cap ($11 − the 8B track's own to-date, no smoke held out); the operator's cap answer is the track's (11) and the top-up confirmation is `no_unrecorded_top_up` (no top-up other than the recorded deposits); the balance settles against the new work's baseline plus the recorded deposits, and the first paid C0 (or the trial pod's preflight) records the new work's start and baseline in `new-work-start.json`, the baseline dated at the balance read (not at C0's start: a deposit credited in between is in that balance and must not be recordable again; review finding 6). **Since 2026-12-21 (§9 item 33):** C0 and the trial pod's preflight refuse a start whose session could pass the end of the guard's month (§3, "The new work's calendar", **Month end**; since 2026-12-22, §9 item 35, the current UTC month at the check, in every month), checked at their start and again right before the start is recorded. M4's text follows. **Manual:** the operator confirms the driver's $52.50 cap (the user's answer of 2026-12-11, §9 Q23, one number for the driver's cap and the user's M4 total; CLAUDE.md, "Spending money": the answer is 52.50, and anything else is refused; before 2026-12-11 the cap was $35 and the answer 35), auto-pay and auto-reload off and no top-up since the $50 funding (P5; refused otherwise) and, before the 70B, that P11 is live and the FP8 smoke passed on the release's commit (§3 step 3). **The balance** (§9 Q16, rule 6): the driver reads the RunPod serving balance itself, from the poolmgr container (`m4_billing_ops`: GraphQL `clientBalance` and REST `/v2/billing/pods`), and takes it only settled: its drop since M4's baseline equals RunPod's per-pod GPU + disk + CPU bill for every pod created since, within $0.0001, read every minute up to 2 h after M4's last pod was gone (a C0 long after the last session reads once); unsettled, unreadable, or a billed pod no `serving_pods` row holds: refused. Then ≤ $50 (P5's backstop, the user's decision of 2026-12-04, §9 Q8) and ≥ the session's plan (`plan`'s estimate, §7). The first paid C0's balance is recorded in `m4-start.json` as C18's teardown baseline, dated at M4's start (when M4 started earlier with none recorded: the balance at `started_at` from the report of the session that set it, else the operator's `m4_start_balance_usd`, at most $50 and at least today's balance, which the settled read then checks against RunPod's bill; with no baseline at all, M4 has spent nothing and this read is the baseline, recorded as not checked against a bill (`settled: null`): the session's C18 identity checks it). RunPod's per-pod bill answers about one month back only (`metadata.query.startTime`; the driver sends no start), so once M4's baseline is older than that C0 refuses, never passes | Release sha, M4-to-date, balance, free memory, each FP8 smoke run's id and cost, the lease writer as the ARN's resource part (`user/loom-poolmgr-lease-writer`; never the ARN, which holds the account id) |
| C1 | mTLS path through the real gateway, per model | Wake with one request (503 `model_unavailable` + `Retry-After`), wait until ready, then the SDK's four calls (chat and completions, streamed and not) through `https://api.<domain>/v1` | All 200. Pool hash URL is `https://<public_ip>:<mapped 8443>` and `server_name` = pod id, equal to the `serving_pods` row. A TLS connection from the poolmgr container with SNI = pod id sees a certificate whose SAN is the pod id; one expecting another name fails. The proxy logs no peer for accepted connections (`proxy.py:240,262,266` are its only peer lines), so the source address is proven by C2's log lines (the proxy sees the EIP), C13's `allow` file (exactly `<EIP>/32`) and these calls passing that allowlist | Pod id, data center, URL |
| C2 | Refused without our client certificate, per model | From the poolmgr container (the EIP passes the allowlist): TLS with no client certificate; with a certificate from a throwaway CA; with a valid client certificate but no `X-Loom-Pod-Token`. The first two send an HTTP request after the handshake and read until EOF or the alert (TLS 1.3 checks the client certificate after the client's Finished) | No HTTP response in the first two, and the proxy log has `TLS handshake with <EIP> failed` (WARNING, `proxy.py:266`) for each, not the DEBUG close (`:262`); the third gets 403 (`proxy.py:374`) | Log lines (counts only) |
| C3 | Refused from another IP with a valid client certificate, per model (§9 Q6) | **Manual**, overlapped with C10 so it costs no extra pod time; design below the table. Before the session, on the laptop: `loom-m4-acceptance --external --c3-prepare` prints the laptop's public IPv4, makes a fresh EC P-256 key (mode 0600 in `--c3-dir`, never printed) and prints a CSR for it as one base64 line. The operator starts the box run with `--other-ip <ip> --c3-csr <base64>` (no TTY: `compose run -T`, `deploy.py:1995`). At C3 the driver has the poolmgr container sign the CSR with the pod CA (valid 15 min) and prints the certificate as one base64 line, its serial and validity, the pod's `<ip>:<port>` and pod id (never the pool hash: it holds the token). On the laptop: `loom-m4-acceptance --external --c3-dir <dir> --pod <ip>:<port> --server-name <pod id> --client-cert <base64>` checks the certificate, opens TLS 1.3 to the pod with that certificate and key (an HTTP request follows if a handshake completes), then deletes the key and certificate whatever the result; the operator writes its JSON report to the box (`manual/<phase>-c3.json`), which the box run requires; the box run polls the proxy log. Since 2026-12-05 the other-IP host is the operator EC2 instance `loom-m4-operator` (or a laptop); "laptop" below means that host | The whole pass row (§9 Q11): without the other-IP host's report within the wait C3 is NOT RUN, and the session does not pass. Laptop: TCP connects, zero bytes back, no ServerHello, its own `pass`, its `laptop_ip` equal to `--other-ip` (a probe that could not read its address does not pass), key and certificate deleted. Pod log: `refused connection from <laptop IP>: source address not allowed` (`proxy.py:238-240`) inside the probe window, and no `TLS handshake with <laptop IP>` line. Match the laptop's IP: scanners leave refused lines too. The certificate was valid at the probe: the box's check that it chains to the `pod-ca` in use (one of the CAs a pod's `ca.crt` trusts, `proxy.py:143-146`) passed, the laptop's check that it holds the laptop key's public key passed, and the probe time lies within its notBefore-notAfter. The laptop's key file is gone after the probe. The proxy log neither rotated nor the proxy restarted during the probe (a lost `TLS handshake with` line would pass unseen) | Laptop IP, log line time, certificate serial, notBefore, notAfter, probe time, key deleted |
| C4 | Usage equals engine tokens, completed requests, per model | Read `vllm:prompt_tokens_total` and `vllm:generation_tokens_total` through the proxy before and after C1's calls (from the poolmgr container); `wait_posted`. One prompt of at least 64 tokens (vLLM caches whole 16-token blocks) is sent twice, the second non-streamed | Sum of `usage_events` prompt and completion tokens equals each counter delta exactly; no other org's usage in the window. Every streamed chunk carries usage (vLLM 0.30.0 honours `continuous_usage_stats`, plan §8). The repeated prompt's `usage.prompt_tokens_details.cached_tokens` > 0, equals `usage_events.cached_prompt_tokens`, and its cost uses the cached input price (plan §9) | Both deltas, cached tokens |
| C5 | Usage on a client abort, per model, two cases (§9 Q4; P15) | Through the public URL. `R = n × ceil(0.5 s / TPOT) + 1`, TPOT being the driver's mean inter-chunk time over the request's first 10 content chunks, floored at 1 ms (M1's `residual_bound`, `acceptance.py:671-675`; the 0.5 s covers the RunPod-to-AWS RTT plus vLLM's abort). Each case waits for the usage row, the replica's `vllm:num_requests_running` = 0 and the gateway metrics. **C5a, prompt hang-up:** M1 item a part 1a (`acceptance.py:1046-1108`), `min_tokens` 100, `max_tokens` 400; hang up after 10 content chunks. **C5b, slow reader:** M1 item a part 1b's case (`acceptance.py:1175-1328`, which streams 8 choices on the mock) on part 1a's request with one choice, with `min_tokens` = `max_tokens` = 8000 and `top_logprobs` 20 (about 12 MB of stream at ~1.5 KB per token; it must exceed the downstream buffers, Docker's NAT, Caddy and the kernel's autotuned socket buffers of a few MB each, plus the 256 KiB backlog, which nothing proves before the rehearsal: the paid C5b runs only after the rehearsal's cut came under 6 MB, §3 step 1); the driver's socket has `SO_RCVBUF` 4096; it reads 10 content chunks, then stops reading and stays connected, keeping the response's event iterator referenced until the row is in (a dropped iterator is closed, which closes the connection: a hang-up, `client_gone`, as in part 1b's first CI run, `acceptance.py:1223-1227`) | **C5a:** row `aborted`; prompt tokens = prompt delta; client saw ≤ billed completion tokens ≤ generation delta; generation delta − billed ≤ R. **C5b:** the usage row is written while the driver is still connected (the cut); `loom_gateway_stream_aborts_total{reason="client_too_slow"}` +1; row `aborted`; prompt tokens = prompt delta; billed ≥ client saw; generation delta − billed ≤ R; `loom_gateway_unforwarded_completion_tokens_total` > 0. Prompt delta = prompt tokens holds for one choice only: the engine counts the prompt once per sequence (vLLM fans `n` out into child requests; the mock likewise, `sim.py:367`) and billing once, so a case with n choices checks prompt delta = n × billed prompt tokens, as M1's 8-choice part 1b does (`engine_prompt_tokens`, `acceptance.py:678-685`) | Both cases: client count, billed, engine delta, residual (engine delta − billed), unforwarded tokens, TPOT. C5b: bytes received at the cut (the gateway's `stream cut: client too slow` log line, `received_bytes`, contracts §9 "Stream reading"; the only source of the figure: billed × mean chunk bytes is recorded for information and never stands in for it, §9 Q11), against the rehearsal's |
| C6 | Exact usage when the pod is terminated mid-stream, per model | M2's `pod_kill_replaced` (`m2_acceptance.py:236-306`) with a real terminate and a longer stream: `min_tokens` = `max_tokens` = 4000 (under `LOOM_MAX_TOKENS_CAP` 16,384 and the 32,768 context), so it outlasts RunPod's asynchronous stop (M2's 200 tokens end in about 5 s on the 8B). After 10 content chunks the driver calls `RunpodApi.terminate_pod` in the poolmgr container (`runpod_api.py`, `RunpodApi.terminate_pod`: REST `DELETE /v2/pods/{id}`, GraphQL on 401/403). Driver-side stream timeout 660 s (the gateway's upstream read timeout is `request_timeout_s` 600, `routing.py:312-317`). 70B: before the kill the warm loop and trickle stop and the wake key is deleted (a live wake makes the next tick create a replacement, `manager.py:1061-1079`); `loom-poolmgr stop` as soon as the stream ends | Stream ends with an `upstream_lost` error chunk and `[DONE]`; row `aborted` with (prompt, completion) = the last per-chunk usage the client saw; within 2 × `pod_state_every_s` + `reconcile_every_s` + 30 s (105 s; a first miss triggers a GET, `manager.py:775-791`) the row is terminated with `terminated_by='runpod'`, failure `pod_lost`; the pool leaves `ready`. 8B: one request then gets 503 and a replacement becomes ready; `loom-poolmgr reset` after. 70B: no new `serving_pods` row for the model after the kill | Terminate-to-error-chunk time, whether the end was a reset or the read timeout, detection delay, replacement's cold start (8B) |
| C7 | Cold start recorded, per model | `serving_pods.stages` and `ready_at`, `loom_poolmgr_cold_start_seconds` at `http://poolmgr:9102/metrics`, the gateway's `Retry-After` while warming | Recorded, not gated; the pod is ready before `bootstrap_timeout_s` | §5 |
| C8 | Gateway-to-pod RTT recorded, per model | The RTT metric (P4) during C1 and C10's gateway windows (a histogram: quantiles interpolated in its buckets), the direct path's raw per-request and per-connection TCP_INFO min_rtt over C10's direct windows (exact) (both the separate windows; the shared windows' RTTs are in neither list, §9 item 37), plus 20 TCP connects from the poolmgr container | Recorded, not gated | p50, p95, data center |
| C9 | GPU metrics recorded, per model | During C10: `nvidia-smi` over SSH every 5 s (bench's `NVIDIA_SMI_ARGS`, `parse_nvidia_smi`), and the RunPod GraphQL pod runtime (`runtime.gpus[].gpuUtilPercent`, `memoryUtilPercent`) every 15 s | `nvidia-smi` parses and shows utilisation > 0 on every GPU under load. The API half is recorded; if its fields do not exist it is recorded as not available (plan §9 said "to verify the fields in M4") | Per-GPU samples, API vs `nvidia-smi`; each sample stamped when its SSH call started (`t_s`) and returned (`t_end_s`), every call listed with both (`smi_calls`, failed ones too; §9 Q13); the pod's log copy at C9's end (§5 "Pod-side records") |
| C10 | Load test against the bare engine on the same pod, and against the pod itself, per model (§9 Q3, Q10, items 28, 37 and 43) | §5: each of the 3 repetitions on three arms, on the same pod, with the same requests at the same times (gateway, direct, bare; bare, direct, gateway; bare, direct, gateway: the gateway and direct repetitions keep today's order, G D \| D G \| D G, so the gateway-direct pairs (c2's and (r)'s; (b)'s too until §9 item 37) keep today's slot distances (G − D −1, +1, +1 per repetition); each bare repetition runs right before or right after its paired direct one; never two gateway repetitions in a row; each gateway repetition first or right after a direct one): through the gateway from the `acceptance` container; straight to the pod from the poolmgr container with the manager's client certificate; and the bare arm B, a loopback client on the pod itself (§9 item 28). The gateway and direct paths' load client is the same program, `m4_c10_direct`, a process of its own for every repetition: on the gateway path a child process of the driver, on the direct path piped into the poolmgr container (c3, §9 Q14). B's client is `m4_c10_bare`, standard library only, sent for every repetition over the manager's SSH on the session's stdin (`bash -s`, which runs the image's python3 as `python3 -I -B -c <loader>`; the loader reads one frame, the program's length and sha256, the program, then the data, and checks the sha256; plain `python3 -` reads stdin to its end before it runs, so it could not keep that stdin open as the program's stop line), writing no file on the pod and holding its output until its window and drain end: plain HTTP to `127.0.0.1:8000`, one new connection per request closed at `[DONE]` (the Lab's way), the request set's body exactly as it is (usage once, at the end) plus a fresh `cache_salt`, with the direct path's 20 s start lead, its planned start sent in the pod's time (§9 item 28); the pod sampler is not paused. The Lab row stays the source of the request set, its rate and its window (C0). Before any load, a preflight on each arm: 3 short streams one after the other, by that arm's program. After each repetition's three windows runs one shared window (§5, "Shared windows"; §9 item 37): one process of `m4_c10_direct` in the poolmgr container, with one load loop per path. It starts at least 65 s after the last gateway load request ended. A re-run's first gateway repetition waits the same. The shared form has its own preflight: one short request per path. The 70B has its own shared set since 2026-12-24 (§9 item 41) | G, D and B: the gateway, direct and bare arms' combined figures, each the geometric mean of its 3 repetitions (B's repetition n runs the requests of G's and D's repetition n). **B's TTFT is timed from the wire** (the owner's decision by name, 2026-12-20, §9 item 32: "Yes, time B from the wire (Recommended)"): each measured B request's first token less the moment its request went on the wire (`wire_ms`), not its send stamp, each value less the rows' rounding (`BARE_ROW_ROUNDING_MS`, the strict side: the operator's reading, with the owner's yes of 2026-12-21, "Yes, all three", §9 item 33); D', G, D and every other arm are unchanged, and the noise rule reads the same B_i. At least as strict: wire ≥ send on every row, so B can only drop. A measured B request (ok, with a first token) without a finite wire time not before its send, or rows that do not hold the summary's population, leave that repetition's B timed from the send with a test-client fault (class (1), `BARE_NO_WIRE`): never a pass. Stored verdicts of earlier sessions are not changed. **(c)** G TTFT p95 ≤ B TTFT p95 + 20 ms (10 ms until 2026-12-14, §9 item 30) + RTT p95 + 10 ms, the RTT term never a value placed inside a histogram bucket (§9 Q11): the smaller of the gateway histogram's interpolated p95 and the exact p95 of its log's raw `upstream_min_rtt_us` (when the log holds every sample the histogram counted) or else that bucket's lower edge; TPOT p95 ≤ B TPOT p95 + 1.0 ms; tok/s ≥ 0.99 × B tok/s; errors ≤ 1%. **(a)** D' TTFT p95 ≤ B TTFT p95 + 20 ms (10 ms until 2026-12-14, §9 item 30) + the exact p95 of the direct connections' min_rtt (the smaller of its per-request and per-connection figures). D' is D with, in each direct repetition, every measured request that had to open its own connection counted at its TTFT less min(2 × its `min_rtt_ms`, its `wire_ms` − `sent_ms`) (§9 item 28, the user's answer of 2026-12-12T23:41:01Z): a request had to open its own connection when its row has `new_conn`, its connection was first used by it, and at its send every connection the client had opened earlier was carrying another request (sent before its send, done after it) or was last used 60 s or more before (the client's keep-alive expiry, `KEEPALIVE_S`); any other request, and one without `min_rtt_ms` or `wire_ms`, keeps its whole TTFT. Each repetition's figure is the summary's TTFT p95 when no request qualifies, else the smaller of it and the exact p95 of those values + the rows' rounding (`BARE_ROW_ROUNDING_MS`); without the rows, or with rows that do not give the summary's request count, the summary's TTFT p95; combined as D (geometric mean). Rule (r) and the error limits read D as measured; rules (b) and c2 leave the same handshakes out of direct figures of their own (below; §9 item 43; until 2026-12-25 they read D's TTFT as measured, every handshake in); D TPOT p95 ≤ B TPOT p95 + 1.0 ms; D tok/s ≥ 0.99 × B tok/s; D errors ≤ 1%. The allowances (10 ms, 1.0 ms, 1%) were fixed on 2026-12-13T03:39:01Z, before any bare-arm data, and are never moved after a run (§9 item 28), except by the user's own decision by name: the TTFT allowance of (a) and (c) moved from 10 ms to 20 ms on 2026-12-14 (the user's decision A, §9 item 30). The Lab row's figures (8B 360.854 / 42.6806 / 627.5736; 70B 336.1137 / 34.2546 / 1982.9005), and B's, D's and G's readings against them, are recorded next to the rules as information only, never a pass rule. **(b)** G_S TTFT p95 ≤ D_S' TTFT p95 + 10 ms, read from the 3 shared windows only (§5, "Shared windows"; §9 item 37). Each shared window sends one 420 s trace twice, back to back, at the Lab's total rate, after 45 s of warm-up (the 70B: a 150 s trace after 30 s, §9 item 41). Each measured request goes through the gateway in one pass and straight to the pod in the other; a fixed rule says which comes first. One client process sends and times both paths on one clock. In each window G_S and D_S are the exact p95 of that client's TTFT (first token less send) over that path's measured requests. G_S keeps every connection a gateway request waited for. D_S' is D_S without the direct test client's own handshakes, by (a)'s mechanism: each direct request that had to open its own connection counts its TTFT less min(2 × its `min_rtt_ms`, its `wire_ms` − `sent_ms`); never above D_S (§9 item 43). A direct request whose own handshake is not known (its rows, new connection, `min_rtt_ms` or `wire_ms` not recorded) is a test-client fault: a miss stands, a would-be pass is invalid. Each is combined as the geometric mean of its 3 windows. No gateway timer enters (b). On each path, measured requests that did not end ok, those cancelled at the drain's end included, ≤ 1% over the 3 windows. The separate windows' G TTFT p95 less D TTFT p95 (this rule until item 37; since item 43 D without the same handshakes) is recorded, and named in C10's result line when it is over 10 ms; it is never judged. **(c2)**, next to (b), never instead of it (§9 Q14): per request, the time outside the pod round trip = client TTFT − the pod round trip's first byte from the wire (gateway path: the gateway log's `upstream_first_byte_ms` for the request id the gateway answered with; direct path: the direct client's own first byte, and there less its own handshakes, which sit in its time before the wire, by the same mechanism and with the same fault as (b)'s, but for a request with no value at all, which makes c2 not run (below), §9 item 43); each repetition's exact p95, combined over the 3 repetitions as (b) is (geometric mean): G2 ≤ D2 + 10 ms. A measured request (not warm-up, ok, with a first token) without its value on either path makes c2 not run: C10 is then NOT RUN, never a pass, and not re-run. **(r)** per pair (G's and D's repetition n), the gateway's new upstream connections in its window ≤ the direct path's + max(5, 2% of the requests). Preflights: each path one connection for its 3 streams, the gateway at most one new upstream connection, TCP_INFO read, `cache_salt` accepted, and on a paid pod the cached prompt tokens reported; on both paths each request's times joined to its bench record, and through the gateway the gateway's request id read for each stream and found in the gateway's log with its `upstream_first_byte_ms` (c2 joins on it); B: 3 streams each answered 200 with a first token, `cache_salt` accepted, on a paid pod the cached prompt tokens reported, the pod's python version and the client's sha256 recorded. Each preflight runs once, B's after the gateway's and the direct path's, the shared form's (one request per path, §9 item 37) last. A failed gateway, direct or shared preflight (a 5xx included) fails C10 before any load. A failed B preflight is judged with B's validity at the attempt's end: a test-client cause (its program not started, its SSH session lost, its output cut; the full list in §9 item 28) makes the first attempt (the one that follows it) invalid unless a miss stands, and the re-run attempt is judged on its own B repetitions; any other cause (a non-200, no first token, `cache_salt` refused or not known to be accepted; the full list in §9 item 28) makes (a) and (c) not measured on every attempt unless a miss of them stands; the attempt still runs G, D and B, so a miss on any rule still stands. **B's validity (§9 item 28)**: (1) B's test client fell behind or failed (saturated; no send-lag sample or send lag p99 over 50 ms; its CPU at 95% of a core for 3 slices of 5 s in a row; its loop lag p99 over the paired direct repetition's + 1 ms; its program not started or not finished, its SSH session lost, its output cut or a figure missing; its start more than 0.5 s from its planned start, or not checked; the full list in §9 item 28): an invalid input; (2) B slower or different for another reason (the engine cgroup's `cpu.stat` `nr_throttled` (as the pod sampler reads it) rose in B's window; B's cached prompt share below the paired direct repetition's by more than 0.01; vLLM's own TTFT mean in B's window above the paired direct window's by more than 5 ms; B's longest all-stream chunk gap above the paired direct repetition's by more than 50 ms; B's measured request ids not exactly the paired direct repetition's and the plan's, or for any of them B's scheduled time, prompt tokens or completion tokens not equal to the paired direct row's; a measured B request not ok or short of its tokens; the compile guard or the sampler not covering B's window, as §9 item 28 defines covering (2026-12-24, audit finding F30: a sampler line on which a stall could not be seen, for want of a GPU utilisation or a `vllm` reading, does not count as cover; the fraction asked of the lines on which one could is the same 0.9 a second, copied; a window with fewer is "not measured", never zero stalls, but a shorter blind run, up to about a tenth of the window, still reads as covered and can hide a stall from the stall sign (§9 item 28, Cover); the sampler's own retry of a failed probe is product code and is not in this change)): (a) and (c) not measured unless a miss of them stands; (3) a stall sign or a compile sign in B's window (§9 item 28 lists them), read for every B repetition whose pod the driver reached, whether or not B printed a result: a product event, judged before any test-client reason. In (2) and (3), B's window for the throttling count, B's chunk gap, the guard's and the sampler's cover and the signs runs from the end of B's warm-up to the end of its drain (B's start + its duration + the drain timeout: 8B 255 + 60 s, 70B 180 + 90 s; with no start time from B, the span of §9 item 28 ("Signs in every B repetition")), so it holds every measured request to its end; a sign counts when stamped up to 6.0 s after that end (the compile guard's detection latency: its file walk every 5 s + its look every 1 s), while the cover and the throttling count stay on the window itself; the paired direct repetition's chunk gap, vLLM's TTFT mean and B's send lag, CPU and loop lag stay on the measured window, like the paired direct figures they are compared with. Verdict (§5, §9 Q11, item 28): a product event is a miss (in a gateway or shared window: the gateway at its CPU limit, "gateway CPU-bound"; a gateway restart or TLS reload; the gateway not answering its metrics page; the pod changed or missing; a shared window that did not run; gateway 5xx over 1%, read for the three gateway windows and again for the three shared windows; an engine stall or compile sign in a bare window); a rule missed on valid inputs is a miss (unless its every miss is an inconclusive term miss, below), and with B incomplete a miss of (a) or (c) stands only if it still holds when each failed or missing B request is counted the way that most favours the platform (as never answered: TTFT and TPOT with no upper bound, no tokens for tok/s; a short B request, ok with fewer tokens than asked, is not counted so: it counts with its measured times and its tokens, and stays a (2) reason on its own); otherwise a rule whose every miss is an inconclusive term miss (the noise rule, §5, §9 item 30) makes the attempt inconclusive (C10 INCONCLUSIVE: never a pass, never a FAIL, not re-run in the session), whatever is invalid or not run elsewhere; otherwise an invalid input (the test client fell behind, send lag, `acceptance` at its CPU limit, a missing measurement, the direct path's like-for-like rules, which since §9 item 37 guard c2 and (r) only, a shared window's own checks, which judge (b) only, and of which only the client's and the gateway container's CPU record's (V5, V11, §9 item 37) can make a path's miss of the 1% limit invalid, B's test-client causes) makes the attempt invalid; else c2 not run, (b) not run (no complete set of 3 shared windows: no shared set, a count of windows other than 3, a window that did not send exactly what the assignment gave it, or no TTFT p95 on a path of a window; §9 item 37), or (a) and (c) not measured for a bare-arm reason, makes it not run (C10 NOT RUN); else pass. A miss of (a) or (c) stands when it misses on B's figures as read and, with B incomplete, still misses with each failed or missing B request counted the way that most favours the platform. No bare-arm reason turns a miss into anything else. The `acceptance` container is the driver's, `<project>-m4-acceptance` on the box (`loom-deploy acceptance --driver m4`); under `rehearse --local` the driver runs on the host and its own process's CPU (all threads, per 5 s sample), plus its gateway-path client's CPU slice covering that sample (a child process since §9 Q14), stands in for it, under the same rules. "A miss is a fail" (the user, 2026-12-05): a miss is never re-run; only an invalid attempt is, once; if both attempts are invalid, C10 is "not measured", a failure. From 2026-12-14 one kind of miss is INCONCLUSIVE instead (the user's decision B, item 1, §9 item 30): a miss of the TTFT or TPOT term of (a) or (c), of (b)'s TTFT, or of c2's out-of-pod p95, smaller than the run's own noise and smaller than the term's own allowance (§5, the paragraph The noise rule); C10 is then INCONCLUSIVE, never a pass and never a FAIL, is not re-run in the session, and may be measured again in a new session on the same release (§9 item 30); every other miss is still a fail. The rehearsal gates errors, (r) and the preflights, and records (b), since §9 item 37 from its one shared window; it has no bare arm (mock pods have no SSH; the operator's reading of "Sessions without a bare arm are NOT RUN", confirmed by the user on 2026-12-13T03:39:01Z: it covers the paid sessions, and the rehearsal keeps today's rehearsal rule, below; its missing bare arm is not a bare-arm reason for NOT RUN); its rule labels (`rules`) never say "pass" for a check it did not make or gate: (a) and (c), with no bare arm, read "not measured: no bare arm (errors within 1%)" and (b) and c2 "recorded, not gated" (§7); in a paid session, (a) and (c) not measured read "not measured: no bare arm (never a pass)" when B did not run and "not measured: the bare arm's inputs (never a pass)" for B's (2); c2's per-request data must still be complete in the rehearsal, and since §9 item 37 its shared window must have run, sent what it was given and hold a TTFT p95 on both paths, else C10 is NOT RUN there too | §5; per path and repetition: new connections, requests, peak in flight, loop lag, cached prompt fraction, the longest all-stream chunk gap; the direct path's raw RTT, headers and first-byte times; the gateway's per-request split from its log or "not available"; the paired TTFT differences; each repetition's c2 record (requests measured, joined, missing by reason, exact figures) and the pooled-p95 form of c2 (information, not gated); per direct repetition, rule (a)'s new-connection record (§5) and D's TTFT p95 as measured and as (a) reads it; per bare repetition: its summary, counts, B's wire − sent (information only), send and loop lag, CPU slices, cached prompt fraction, longest all-stream chunk gap, the engine cgroup's `cpu.stat` `nr_throttled` (as the pod sampler reads it) at start and end, vLLM's TTFT mean around its window, its start against its planned start, the guard's and the sampler's read of its window and drain (coverage, counts, gaps, signs, the throttling bracket) and, in the records file, the lines the read returned (from 10 s before the checked window to the read, 8.0 s after its end (the signs' 6.0 s + 2.0 s), or earlier when B started more than 0.5 s late (§9 item 28), plus the guard's and the sampler's start, pause and stop lines from any time; each line cut to the fields the checks use; the whole files stay in the pod-log archive); per bare repetition and in B's preflight, the pod's python version and the client's sha256; D − B and G − B beside each rule, and beside (a)'s TTFT also D' and D' − B; each arm against the Lab row (information); per shared window its entry in `attempts[].shared` (§5, "Shared windows"), and the separate windows' G less D (never judged); observations (measured differences only, no inferred cause). Beside the report, the records file `c10/c10-<phase>-<UTC>.json.gz`: every request's client times on all three arms and in the shared windows, each bare repetition's guard and sampler lines (above), and the docker-stats timeline of every container over the whole item (§5) |
| C11 | Gateway p50 added overhead, per model | M1 item d's `overhead_probe.py` in the poolmgr container against the real pod (as m3-d), 400 pairs in 20 epochs of 20 (§9 Q10): each epoch on new connections on both paths (a new direct client; the gateway's pod connection replaced by a hang-up, checked on its connection counter), then 2 unmeasured pairs; which path goes first alternates. A counter window (no trickle). Nothing is subtracted from either path. The probe stops after the first epoch whose rotation was not verified (C11 fails then) | p50 < 10 ms (median of all gateway times − median of all direct times), the gateway's rotation verified in every epoch, the direct path one new connection per epoch | p50, p90, p99 of each path and of the paired difference, the direct connection's min_rtt per epoch, each epoch's p50 overhead, the gateway's overhead histograms and per-request split |
| C12 | No prompt text in any log, per model | Every prompt the driver writes carries a fresh canary (C1-C5, C17, C19's request loop, the trickle, and one request the engine refuses with a 4xx). C10's prompts are the Lab's, unchanged (a canary would change token counts), so the driver also samples 20 distinctive 40-character substrings from the C10 prompts it sent. Over SSH, `grep -r -c -F -f -` with all of them on stdin over `/var/log/loom/*.log`, `/opt/loom/proxy-venv.log`, `/var/lib/loom/*.log` and the `/var/lib/loom/ctl` directory; then M3's container-log scan (m3-i) on the box | 0 matches in every file; the refused request got a 4xx; `engine.log` is not empty and grew from C13's size on this pod (no size from C13: not measured, a failure; `--only` refuses C12 without C13). Only counts and sizes come back, never log text | File sizes, counts |
| C13 | Pod setup (README 1-3), per model | Over SSH: `python3` on sshd's `PATH` and on PID 1's (read with a filter that prints only `PATH=`; `/proc/1/environ` holds the pod-scoped key); `/opt/loom/proxy-venv/bin/loom-podproxy --help` as `loomproxy` (root passes any directory mode); `id loomproxy loomengine`; `stat` of `/etc/loom/proxy/*` and of `/opt/loom`, `/etc/loom`, `/etc/loom/proxy`; `ss -ltnp`; `HF_HUB_OFFLINE=1` in the engine's environ (filtered); the `allow` file | Both `python3`s are CPython 3.12 (the bundle is cp312, `bundle.py:63-72`), or the report says why the difference is harmless; uids 10002/10003; files 600 `loomproxy`; `/etc/loom/proxy` 700 `loomproxy`, `/opt/loom` and `/etc/loom` root's with o+x and no group or other write; engine as `loomengine` on `127.0.0.1:8000` only, proxy on `0.0.0.0:8443`; `allow` holds exactly `<EIP>/32`; `engine.log`'s size is read (C12 judges its growth from it). Implied by readiness, and recorded: `engine_isolation ok` (the bootstrap fails without it: `start_engine` in `bootstrap.py`) and the venv install (the proxy runs from `/opt/loom/proxy-venv`) | Versions, paths |
| C14 | sshd and lease (README 4a-b), per model | Over SSH: `authorized_keys` and `/var/lib/loom/sshd_config`; a throwaway key is refused; read `/run/loom/lease` across one renewal (overlapped with C10); `loom_poolmgr_lease_renewals_total`; the S3 record | One authorized key, the manager's; `PasswordAuthentication no`, `AllowUsers root`; throwaway login exit 255; the epoch moves and equals `serving_pods.lease_until`; renewals `error` stays 0; `serving/leases/<pod id>` has `lease_until` = `serving_pods.lease_until` and is at most `lease_renew_every_s` + `reconcile_every_s` + 30 s (345 s) old (a failed write only logs a warning, `manager.py:1511-1514`, and the live reaper would then reap the pod at 2 h) | Epochs, record age |
| C15 | The pod terminates itself at its lease (README 4c), 8B only, the session's last pod step | On C6's replacement: stop the trickle, delete the wake key, `docker stop` the poolmgr container (as m3-s does with billing, `m3_acceptance.py:399-409`; the `acceptance` image has the docker CLI only, no compose plugin, `Dockerfile:8-10`). Before the stop, from the poolmgr container over the manager's pinned SSH, `m4_pod_checks pod-clock` measures θ = the pod's clock − the box's: six rounds of one line each over one session, the round with the smallest round trip bounding θ in [θ_lo, θ_hi]. With no key in the container, the driver detects the end by TCP connects to the pod's public SSH and 8443 ports every 10 s, then every second from 30 s before the epoch (both ports at once, 1 s timeout), until three rounds in a row are refused or time out. Then `docker start` poolmgr and confirm with `list_pods()` in it. If the pod still answers at lease epoch + 120 s: `docker start` poolmgr, `loom-poolmgr stop`, `RunpodApi.terminate_pod` from the poolmgr container, and C15 fails | The pod is gone at or after its lease epoch, judged in its own time and conservatively (§9 Q11, no fixed allowance): the last answer + θ_lo ≥ the integer epoch the pod holds (a sufficient condition, not a necessary one: a pod that terminated itself within about a second plus the round trip of its epoch can fail it although it acted correctly; such a fail is a fail, never explained away, and the rule changes only as CLAUDE.md's *The rule* allows, §9 item 36); also gone ≥ epoch − 5 s (box time; the old rule's inequality, kept as a necessary condition); gone before epoch + 120 s in box time and gone + θ_hi before it in the pod's. θ not measured: C15 fails. After the restart, adoption marks the row terminated by `runpod` and deletes its lease record; no new pod. H1 fires while poolmgr is down: expected, noted | Lease epoch (and the pod's integer epoch), θ_lo, θ_hi, the round trip, last answer and gone times |
| C16 | Metric names and GPU fields (README 5), per model | `/metrics` through the proxy; `nvidia-smi` over SSH | `vllm:num_requests_running`, `vllm:generation_tokens_total`, `vllm:prompt_tokens_total`, `vllm:num_requests_waiting`, `vllm:time_to_first_token_seconds`, `vllm:e2e_request_latency_seconds` exist; GPU name, count, driver and CUDA version parse and match the pod's `gpu_type_id` and count. The manager checks `engine_isolation` and drops the other `loom-sys` lines (`start_engine` in `bootstrap.py`), so the driver reads gpus, driver and CUDA version itself | KV-cache and prefix-cache metric names present (for M5) |
| C17 | SIGHUP during a stream (README 6), per model | Over SSH read `/opt/loom/proxy-venv.pid` (`serve_bootstrap.sh:132`). A stream with `min_tokens` = `max_tokens` = 2000 (about 50-60 s; the manager pops the command on its next 15 s tick, then delivers over SSH); after 5 chunks `loom-poolmgr rekey --model <m>`. Read the pid file again after `[DONE]` | The stream reaches `[DONE]` with no error, row `ok`; the pid is unchanged and the process alive; `/opt/loom/proxy-venv.log` has `reloaded certificate, key, client CA, token and allowlist` (`proxy.py:545-548`) timed between the stream's first chunk and its `[DONE]`; the manager logs `admin rekey: new server certificate on pod <id>` (`manager.py:1004`; it does not log the proxy's pid: `deliver` in `bootstrap.py`); a fresh TLS connection sees a new serial and `notBefore`; a new request returns 200 | Serials, first chunk, reload and `[DONE]` times |
| C18 | Teardown verified, after each session and in the teardown | `loom-poolmgr stop`, then from the poolmgr container `list_pods()`; `serving_pods`; the lease prefix; the serving balance and RunPod's per-pod bill (`m4_billing_ops`). The teardown is two runs (§9 Q17, D9): `teardown-money` in the M4 mode right after the last session (C18's money step for all of M4), then, after `loom-deploy apply --serving m3`, `teardown` in mode m3 (§3 step 5). **Manual**, at the stop (300 s; in the teardown, at the m3 run): the operator checks network volumes in the RunPod console (`RunpodApi` lists none), invokes the serving reaper with `{"dry_run": true}`, checks P1a/P1b. **Manual, later** (`loom-m4-acceptance c18-look --phase 8b\|70b\|teardown`, §9 Q16 and Q17, D7 and D8): a look at the serving account's billing page once it lists the hours RunPod billed; for the teardown also M4's late re-read (`--kind late`) | Pods `[]` and volumes none (the account is serving only); every row terminated with `terminated_by` and `terminated_at`; no record under `serving/leases/`; the reaper run has no error and 0 targets. **Money** (§9 Q16, D4-D6): the window is this session's C0 (its settled balance) or, for the teardown's money step, M4's baseline (`m4-start.json`). The driver reads every minute until the window is **settled**: the balance's drop equals RunPod's GPU + disk + CPU bill for the window's pods within $0.0001 (two separate RunPod pipelines agreeing; a spend rate of 0 or equal repeated reads are not settlement); still unsettled 2 h after the window's last pod was gone (the latest `terminated_at` of a pod RunPod can bill; a mock-backend row, data center `local`, never moves it, §9 Q17): FAIL, and a read taken after that bound never counts as settled, even when it agrees (its time is taken when the read has returned). On the settled drop: over-count (the driver's accrual − the drop) ≤ max($0.05, 2% of the accrual) (D4), else C18 fails and the accrual is fixed (§9 Q11); under-count (the drop − the accrual) ≤ max($0.005, 0.5%) (D5). A pod RunPod billed in the window that no `serving_pods` row holds fails. Every read's summary and each distinct RunPod answer whole (the per-pod records; no key or token) go into the report. The `earlier_session_lag` line items are retired: every C0 reads a settled balance, so no earlier charge lands in a window. **The look** (D8, "When the page shows the hours", §9 Q17): its answer gives who looked, when, the hourly rows the page showed (each UTC hour start with its Total as shown; never the date picker's range: a row for an hour that starts after the look refuses the answer), and whether a data-transfer line is there. `look_needed` names `hours` (each UTC hour in which RunPod's per-pod records hold an amount, not 0, for the window's pods, with RunPod's bill for that hour, every pod), `not_before` (the settled read) and `from`/`to` (the first such hour and the end of the last). A look decides C18 only if (i) the money half has settled and passed (C18 is `PENDING` only then; the look is from `not_before` on), (ii) every hour in `hours` is among the rows it lists, and (iii) each such hour's Total as shown is within $0.001 of `hours`: then PASS. A look made before the page shows those hours in full (an hour missing, or a Total below the bill by more than $0.001) is "not made yet": it decides nothing and a later look may be made. A Total above the bill by more than $0.001 is a charge the bill does not explain: FAIL, and so is a data-transfer line, on any look after C18. No look, ever: C18 stays `PENDING` and the session is incomplete (exit 4; the 70B's C0 and `verdict` take it as incomplete), never a pass. Every look is kept. **The teardown** (D9, §9 Q17): `teardown-money` (`loom-deploy` refuses it outside the m4 modes) checks no live row, every terminated row marked, RunPod's pods and the lease prefix empty, then the money half over all of M4 (from M4's baseline, the same settled rule, D4, D5 and the 2 h bound D6), and passes or fails; its report `m4-teardown-money.json` is the money step's record. `teardown` in mode m3 checks the mode m3 (else FAIL), no live row, every terminated row marked, and that record: it exists, is the driver's `teardown-money` report of this release and of this M4 start and baseline, passed, saw RunPod's pods and the lease prefix empty, was made after the last `serving_pods` row ended, and no row was created after it or is missing from its window (a row created later makes it stale). A failed record fails C18; none, or one that does not cover the teardown, leaves C18 NOT RUN (never a pass). Then the MANUAL half, and C18 waits `PENDING` for the look over the hours billed in M4's window and for **M4's late re-read**: made at least 25 h after the last pod of the last session was gone (the Global Volumes tab says its usage is billed about a day after it happens: 24 h, plus the page's hour of lag), showing no data-transfer line and no Global Volumes amount in M4's window, and the account balance unchanged from the money step's settled balance to the cent the page shows (the settled balance within half a unit of the last digit shown: the page rounds, it showed $47.56 for 47.5586753462). A late re-read showing any of those charges is a FAIL, whenever it is made after C18; one showing none before the 25 h is "not made yet". The teardown's C18 passes only when a look and the late re-read both passed, and `verdict` checks both again. After the last session the poolmgr runs the mock backend | Spend per session, every read, the settled balance and drop, RunPod's per-pod bill, over- and under-count with their limits, the hours the look needs, each look; for the teardown the money step's record and each late re-read |
| C19 | One pod CA rollover against a real pod, per model (§9 Q5: both models; the user approved $5 more for it, §6) | **Manual**: step 0 of [runbook-pod-ca.md](runbook-pod-ca.md) (make the new CA) is done before each session, free and off the clock: one new CA for the 8B's rollover and another for the 70B's, which starts from the CA the 8B's left in use. Steps 1-3 run in the session, after C10 (§3), while the driver keeps a light canaried request loop running; each `loom-deploy apply` in them passes the session's `--serving m4-<phase>` (P10) | A failed request passes only if it is a 503 `model_unavailable` sent and answered inside its step's measured restart window [S_n, E_n] (§9 Q11; the user chose M4-1's option A on 2026-12-06, §9 Q12) and carrying a `Retry-After` header whose value is an integer of seconds from 1 to 120 (the user, 2026-12-06, §9 Q12, and for the maximum the owner, 2026-12-22, §9 item 34; it was 240 before: a missing header, a value that is not an integer, 0 or over 120 fails C19, and the failure names the step and the value): S_n the recreated poolmgr container's `StartedAt` (after the step's prompt, a new container), E_n the last pool read before the pod showed up under a new token, plus the gateway's 1 s pool cache (the pool is read every 0.25 s through C19). Anything else fails C19: a failure before step 1 or after the last adoption, a 429, an exception, another code, a 503 outside its window, a 503 inside its window without a valid `Retry-After`, a step whose window was not measured. 30 s of the loop before step 1 and after the last adoption, every request 200, each stretch running on until it also holds 15 requests (slow answers space the sends out: at 0.45 s a send lands every 2.25 s, 14 in 30 s), and failing on its count after 90 s; each window holds a request; the loop never idles over 30 s. Each apply exits 0 with its gate true; the manager adopts the running pod after each restart (no new `serving_pods` row); the pod is re-keyed by the new CA; after the drop the manager trusts one CA (an unread trust fails). B20's logs: no trust marker in any manager's log or the gateway's: each manager's log is read after its step's adoption and again, from its step's prompt, just before the next step's prompt (the first manager's from C19's start), and the last manager's again after the final steady 30 s; a read that fails fails C19 (lines a manager writes between the next prompt and its recreation are not read: compose removes the old container); no gateway `upstream attempt failed` line for the model outside a window (it counts failed attempts, not their TLS reason, until the gateway logs the reason: a follow-up); no `TLS handshake with <EIP> failed` or `reload failed` line in the pod proxy's log, which neither rotated nor restarted | Requests and failures per step with send and answer times and each failure's `Retry-After`, each window, step times, log counts |

**C3's throwaway certificate (§9 Q6).** No private key that the platform trusts beyond
the probe moves, and nothing secret is printed:

- The pod CA's key stays where it is. `loom-deploy` renders secret `pod-ca` into
  `/run/loom/secrets/poolmgr/ca.key` (`deploy.py:1163-1166`), mounted read-only into the
  poolmgr container only (`compose.prod.yml:148-149,163`); the `acceptance` container has
  no secrets (§7). The gateway's and the manager's client keys are not used.
- The throwaway key is made on the laptop and never leaves it. Only the CSR (the public
  key) goes to the box, as a run argument (public, so argv is fine, §7), and only the
  certificate (public) comes back, through the box run's log.
- The signing script is piped into the poolmgr container like `pod_tool`
  (`acceptance.py:470-473`) and writes nothing to disk. It loads the CA from
  `LOOM_POOLMGR_CA_CERT` / `_KEY`, verifies the CSR's self-signature, and issues a
  certificate for the CSR's public key only. The certificate gets the client profile of
  `CertificateAuthority._issue` (`pki.py:154-189`: `CA:false`, `clientAuth`, no SAN), CN
  `loom-m4-c3-probe`, notBefore = now − 60 s and notAfter = now + 15 min. The CSR's subject
  and extensions are ignored. The script checks that the certificate is directly issued by
  `ca.crt` before it returns it.
- The certificate is signed at C3, not before the session, so its 15 minutes cover the
  probe (MANUAL wait 300 s) with margin. During them any pod proxy would accept it as a
  client certificate (`proxy.py:143-146`: any client certificate from a trusted CA), but
  only from an allowlisted address (the EIP, `proxy.py:238-242`), and a request also needs
  the pod token (`proxy.py:373-375`); the laptop has neither. With no SAN it can never pass
  as a pod's server certificate. There is no revocation list: the 15 minutes are the
  bound, and the laptop deletes the key at the end of the probe.
- The proxy refuses before the TLS handshake, so the certificate is never sent. What the
  real certificate adds to a cert-less probe is that the refused client held a credential
  a pod accepts from an allowed address, so the refusal is by address alone.

**C19's restart windows: what the 503s say (2026-12-06, after PR #82's review).** C19
(with PR #82) needs each 503 `model_unavailable` inside a restart window to carry
`Retry-After` with an integer from 1 to 240 s (at most 120 s since the change of
2026-12-24, §9 item 34); the check is unchanged here, the product
changed. Before, the recreated manager published the model as `cold` with its
`cold_start_estimate_s` until adoption ended: `Retry-After: 240` on the 8B and 450 on the
70B, which fails C19 on the 70B and tells a client to wait 7.5 minutes for a pod back in
seconds. Now (contracts §10 "Restart gap"): while no manager runs, the hash left behind
still routes to the running pod; from the new manager's first publish until the pod is
adopted the model is `warming` with reason `adopting` and `Retry-After: 15` on both
models, ahead of any hold; the model is published `ready` as soon as its own pod is
adopted. One adoption has 120 s in all (`ADOPTION_DEADLINE_S`), so clients hear 15 s for
at most about that long; a pod not adopted by then is failed. A failed adoption fails C19
anyway (the pod is not adopted); the model then says `cold` with the cold-start estimate.
Why 15 s: the 8B's three C19 restarts on release 9cf1e8d (2026-12-05) took 3.8, 3.4 and
3.1 s from the new manager's first log line to its `adopted pod` line (the manager's log
in CloudWatch). The manager now logs each adoption's time (`adopted pod <id> (<model>) in
<s> s`) and C19 records it per step as `adoption_s` (information; no pass rule reads it).
The 15 s answer was first measured live in the 8B session of 2026-12-09 on release
24324b4 (on the box from 2026-12-07 to 2026-12-10; B20's mock run there had no running
pod to adopt, the mock pods dying with the old manager): all four 503s inside the restart
windows carried
`Retry-After` 15, and the adoptions took 2.5, 2.4 and 2.5 s; that C19 is PASS by the driver
and partly in the record, for the proxy half of the trust scan
([phase1-m4-acceptance.md](phase1-m4-acceptance.md), "C19 in detail").

## 5. Measurements

**Cold start (C7).** Two numbers per pod: create to first token (`stages['first_token']`,
comparable with the Lab and plan §5) and create to routable (`ready_at - created_at`,
adds proxy `/health` and the one-token probe). Every stage offset (`pod_running`,
`ssh_online`, `sshd_ready`, `weights_ready`, `engine_started`, `engine_healthy`,
`first_token`), data center and whether the image was cached go in the report. Compared
with plan §5: 8B 162-221 s with the image cached, 245-421 s without; 70B FP8 estimated
5.1-7.5 min, up to 13.5 min. Also compared with `cold_start_estimate_s` (240 / 450, the
gateway's `Retry-After`); the note says whether those need changing. The 8B replacement in
C6 is a second sample.

**RTT (C8).** p50 and p95 of the RTT metric per replica over C10's separate measured windows,
reported next to `loom_gateway_overhead_seconds` and never folded into it (plan §4, §9).
The TCP connect median from the poolmgr container is the cross-check.

**GPU (C9).** Per GPU and per sample: utilisation, memory used and total, power, from
`nvidia-smi`; `nvidia-smi topo -m` once on the 70B. The RunPod API figures next to them,
with the difference. The 70B should show about 0.95 of memory used (`gpu_memory_utilization`).
Each sample carries when its SSH call started (`t_s`) and when it returned (`t_end_s`), and
`smi_calls` lists every call with both (a failed one with no samples) and the pod's own
clock just before and after `nvidia-smi` ran (`date +%s.%N` in the same script), so a slow
SSH call shows as a gap instead of hiding inside the 5 s spacing, the pod sampler's lines
(same clock) line up with each call, and `pod_clock_offset` bounds the pod's clock against
the driver's (§9 Q13). Not a pass rule.

**Pod-side records (no gate; §9 Q13).** The user's decision D2 of 2026-12-09: the next 8B
session records on the pod why the engine paused (release 24324b4's session saw two
engine pauses of about 7.5 s and 3.3-4 s in gateway windows G0 and G1, with no engine log
kept). None of this is read by a pass rule, and none of it changes C9's, C10's or C12's.
- **The pod sampler** (`services/poolmgr/src/loom_poolmgr/scripts/pod_sampler.py`),
  started by serve_engine next to the engine as `loomengine`, `nice -n 19`: one JSON line a
  second in `/var/log/loom/podstats/podstats.jsonl` with every line of one long-running
  `nvidia-smi --query-gpu=... -lms 1000` loop since the last (utilisation, memory,
  temperature, power, SM and memory clocks, pstate, the clock event (throttle) reasons
  bitmask; persistence mode once), the engine's own `/metrics` (`vllm:num_requests_running`,
  `_waiting`, `num_preemptions_total`, `kv_cache_usage_perc`, token counters, and the `_sum`
  and `_count` of the TTFT, inter-token, end-to-end, queue, per-request preemption and
  per-step token histograms; with when each scrape started and how long it took; every
  `vllm:` name once), the engine cgroup's `cpu.stat` (`nr_throttled`, `throttled_usec`),
  memory and pressure, the CPU quota and CPU set once, the host's pressure, CPU line and
  load, each engine process's CPU ticks, state, threads, memory and major faults, each of
  their threads that ran, waited or changed (CPU ticks, ns on CPU and ns waiting to run, from
  `schedstat`), and every 5 s the files written under the engine's home and /tmp (compile
  caches). Each line also carries the sampler's own cost: its CPU so far, its ended
  children's and its `nvidia-smi` loop's ticks (`self`), the line's scheduled time
  (`slot`), how late it woke for it (`late_ms`) and how long the line took (`took_ms`), so
  its share of the pod's CPU and of the cgroup's quota can be told apart from the
  engine's. serve_engine says once the first token is served whether it still runs
  (`loom-sys sampler_alive`). From the release after 8b8a19c (§9 item 29, B) it finds the
  engine's cgroup from the engine's `/proc/<pid>/cgroup` and its own `/proc/self/mountinfo`
  (cgroup v2, v1 and hybrid, with or without a cgroup namespace, a sub-tree bind-mounted or
  the whole tree visible), uses a directory only when it lies at the engine's path under
  the mount's root and its `cgroup.procs` lists the engine's pid (on a v1 hierarchy only,
  `tasks` when the directory has no `cgroup.procs`; else that domain's files
  are not read; never a bare mount point, which could be the host's root cgroup and give a
  false zero rise), and records `cgroup_facts` in its start line (`version` 3): the raw
  `/proc/<pid>/cgroup` text, the mounts at, under and above `/sys/fs/cgroup` and every
  cgroup mount, what `/sys/fs/cgroup` is and holds, both processes' cgroup namespace links,
  the kernel release, each hierarchy's candidate directories and their check, the
  directories chosen, why each missing file is missing, and the CPU quota of the engine's
  cgroup and of each visible level above it up to its mount (`quota_levels`,
  `quota_nearest_set`). When the membership check could not be made (the sampler's user
  could not read the pid list), the hierarchy's refusal says so in words, distinct from
  the refusal for a list that was read and does not hold the engine's pid. When the search
  itself raised an unexpected error, `cgroup_facts.search_err` names it and the sampler
  still writes its start line and `s` lines, with `cg_cpu` null: the counter reads as not
  found, never as zero. These are the engine user's view (uid 10003); root's view is not
  recorded. C10's B validity reads its `nr_throttled` (item 28) and D reads its lines
  right after the wake (§3 stop rules). At most about 2 x 32 MiB on the pod. What it records
  follows the read-only research on vLLM 0.30.0 pauses of 2026-12-09 (operator notes,
  not in the repository);
  its per-thread `py-spy` dump and `VLLM_GC_DEBUG` are not done (the second changes the
  pinned engine environment: the user's call).
- **The pod's logs on the box**, in `/var/lib/loom/poolmgr/pod-logs` beside the proxy
  logs (`loom_poolmgr.podlogs`): the engine log, the proxy log, the sampler's files and,
  when the pod lets `dmesg` be read, its GPU driver (`NVRM`, `Xid`) lines,
  copied by the driver at the end of C9 and of C12 (C12 is the last item on the 8B's first
  pod before C6 terminates it from outside the manager, which then cannot reach it), and
  by the manager before it terminates a pod it can still reach. A copy is never known to
  be complete (the pod ran on); C9 and C12 record each copy's files, sizes and sha256, and
  a failed copy is a note, never a failure. C9's copy runs after C10 has ended, inside the
  driver's wait for C9 (`manual_timeout_s` + 120 s): it is cut to what is left of that
  wait less 30 s, and not made when too little is left, so it can never make C9 "did not
  return". Only regular files are read (a link, FIFO or device in their place is refused
  and named), each read bounded by its cap. Pods RunPod loses (C6's kill, C15's lease
  end) are not copied by the manager; C15's pod's logs are not copied at all.
- **The gateway's event-loop lag** (`loom_gateway.loop_lag`): one `event loop lag` log
  line every 10 s with the p50, p95 and max of how late a 100 ms sleep woke, when the
  worst tick ended, the process's CPU over the window and its garbage collections; and
  one `gc gen2` line per generation-2 collection (its start on the wall clock, length,
  the collecting thread's CPU time and context switches, counts; fields in
  `docs/runbook-platform.md` §10, "The gateway's garbage-collection lines").

What these read is the 8B's evidence for a cause; C10's verdict stays its pass rules'
(§4). The sampler's 1 s `/metrics` scrape and its `nvidia-smi` loop run on the pod during
C10 too. Its own CPU is recorded in each line; what its scrape costs vLLM's API server
loop (which serves both of C10's paths) is not measured.

**Load test (C10).** (The shared windows that rule (b) reads since 2026-12-24 have longer
traces of their own: "Shared windows" below.) Open loop, Poisson arrivals, the Lab's
workload, seed, windows and 3 repetitions, so the 95% intervals are computed the Lab's way (bench's stats: geometric
mean over repetitions, log-t interval). Requests come from the prepared sets (P13) and keep
the profiles' `ignore_eos` (the gateway allows it, `request_body.py:65`). The driver reads
the Lab figures from the CSVs copied into the image (P12), not from numbers in code. From §9 item 28 the comparisons with the Lab here are information only; the rules compare with the bare arm B (§4 C10).

| | 8B | 70B FP8 |
|---|---|---|
| Lab row | 7a8237d0 `bf16`, `reports/8b-config-sweep-v1/leaderboard.csv` (`leaderboard.md:78`) | 9f0853d7 `vllm-tp2-fp8`, `reports/70b-h100-v2/leaderboard.csv` (`leaderboard.md:69`; `docs/img/data/70b-h100-9f0853d7-load-sweep.csv:4`) |
| Workload, rate | `chat-sharegpt`, 2.213 req/s (fails at 2.449) | `fixed-1k-1k` (`/v1/completions`), 2 req/s (fails at 4) |
| Window | 255 s, 45 s warmup, 60 s drain (`qwen3-8b-config-sweep-runpod.yaml:104-109`) | 180 s, 30 s warmup, 90 s drain (`llama-3.3-70b-h100-tp2-runpod.yaml:71-77`) |
| TTFT p95 | 339 [318, 361] ms | 304 [275, 336] ms |
| TPOT p95 | 40.8 [38.9, 42.7] ms | 29.4 [25.2, 34.3] ms |
| Output tok/s | 718.1 [627.6, 821.8] | 2,036.5 [1,982.9, 2,091.6] |
| Pod time, 3 repetitions on each of three arms (§9 Q10, item 28) | up to 54.25 min; with the 3 shared windows (§9 item 37) up to 107 min | up to 47.5 min; with its 3 shared windows (§9 item 41) up to 74 min |

The Lab's load generator ran on the pod over loopback, so its TTFT has no network in it;
M4 adds the gateway, mTLS and the RTT. The served config also differs by
`--enable-prompt-tokens-details` (plan §9) and the gateway asks for usage on every chunk
(plan §8). The report lists these with a miss as known differences, not as measured
causes. The engine's own `vllm:time_to_first_token_seconds` and
`vllm:e2e_request_latency_seconds` over the window are recorded too; their quantiles are
interpolated inside vLLM's 250-500 ms buckets, so only their means are exact, and no
verdict or cause is drawn from them.

**Two paths (§9 Q10).** The Lab's run came from another host, without our gateway or
network path, so a miss against it alone cannot say whether the gateway costs too much.
Each repetition therefore also runs straight to the pod, in the same session on the same
pod, interleaved in pairs that send the same requests at the same times (gateway,
direct; direct, gateway; direct, gateway: each path has the same mean position as in
direct, gateway; gateway, direct; direct, gateway, so the engine's drift falls on both
paths, though not exactly evenly, and no gateway repetition follows another, see
"Keep-alive on both clients"). The direct path is `m4_c10_direct` piped into the poolmgr container: the
bench's open loop with the manager's client certificate (TLS 1.3, SNI = the pod id, the
pod token), the body the gateway would send for the same request (usage on every chunk,
an explicit `max_tokens`: C0 refuses a set without one), and a fresh `cache_salt` per
repetition so that one path's prompts never warm the engine's prefix cache for the other
(the gateway refuses `cache_salt`; a pod that refuses it fails the preflight). Its
requests bypass the gateway, so they are not billed; their pod time is in the session's
cost. Its transport times each request: TCP_INFO min_rtt of the connection that carried
it (raw samples, so (a)'s RTT term is an exact percentile, not a bucket), the response
headers and the first byte from when it went on the wire. The gateway's own split (its
request log: time to the pod's headers, first byte, first token, pre-dispatch, new
connections, min_rtt) is read for each gateway window by the field names of the release
that fixed its connection reuse, and recorded as "not available" on a release without
them (on the box `docker logs` reads Docker's local cache of the awslogs stream). From §9 item 28 the comparisons with the Lab here are information only; the rules compare with the bare arm B (§4 C10).

**Keep-alive on both clients.** Both paths' clients keep their connections alive (60 s
idle, below the gateway's and the pod proxy's 75 s), as Caddy keeps its connections to the
gateway (32 idle per host by default, so at the 70B's 56-85 streams in flight production
also opens some). Before §9 Q10 the bench closed its connection at `[DONE]`, so every
request paid a new connection; it now reads the body to its end (at most 3 s), and the
Lab's future runs keep idle connections 4 s (below uvicorn's 5 s). C10 records each
path's new connections in each window, the gateway's upstream ones from its connection
counter, and (r) compares them per pair: both pools start cold, see the same arrivals and
keep idle connections 60 s. The direct generator is a new process each repetition; the
gateway's pool idles out (60 s) during the direct repetition before each gateway one
(255 + 60 s or 180 + 90 s), and the first gateway repetition follows only the preflight's
3 streams, one connection. Before the review of 2026-12-05 the order was direct, gateway;
gateway, direct; direct, gateway, so the second gateway repetition began seconds after
the first with its peak pool, while the direct one began cold: not like-for-like for (b)
and (r). The trickle runs during C10 and may keep one gateway connection or add one to the
gateway's count; the slack covers it. Since §9 item 37 a shared window follows each
repetition; its two pools start cold too ("Shared windows", next), and a re-run's first
gateway repetition, which follows a shared window, waits the same 65 s.

**Shared windows (§9 item 37).** Rule (b) reads only these, since the owner's decision of
2026-12-24 (from which release: item 37, "From which release"). C10 runs, on both models,
`G0 D0 B0 S0 | B1 D1 G1 S1 | B2 D2 G2 S2`: the nine separate windows as they were, and one
shared window S after each repetition. In a shared window one client sends to both paths at
once, on one clock.
- *Length and load.* On the 8B 885 s: 45 s of warm-up, pass 1 of 420 s, pass 2 of 420 s with no pause;
  then up to 60 s of drain. Both paths together get the Lab's rate, 2.2134 requests a
  second. The window plays one trace of `chat-sharegpt-8b-shared.jsonl` twice; no other
  window sends these traces. On the 70B (§9 item 41) 330 s: 30 s of warm-up and two passes of
  150 s; then up to 90 s of drain; 2.0 requests a second for both paths together; the traces
  of `fixed-1k-1k-70b-shared.jsonl`.
- *Paths.* Requests are paired in arrival order, and a fixed hash of the trace's seed and
  the pair's number says which of the two goes by the gateway in pass 1 (item 37 has the
  exact rule). In pass 2 every measured request takes the other path. Warm-up requests are
  sent once.
- *Client.* One process of `m4_c10_direct` (mode `c10-shared`) in the poolmgr container, two
  of the bench's open loops, one per path, each with its own address, credential and
  connection pool. The direct path sends a fresh `cache_salt` per window, the gateway path
  none.
- *Start.* 20 s after the driver starts it, and at least 65 s after the last gateway load
  request ended, so that both pools start cold (the gateway's idle expiry is 60 s).
- *Figures.* Per window and path the exact p95 of the client's TTFT over that path's
  measured requests (G_S, D_S; since §9 item 43 the direct one without the direct client's
  own handshakes); each combined as the geometric mean of the 3 windows. The
  gateway's own timer is recorded, never judged.
- *Checks.* A shared window's own checks (V1 to V12) are in item 37, each with its number,
  its source and its effect. None can make a pass. A shared client that crashed, printed
  no figure or started over 0.5 s late fails C10, as the gateway's client does. A request
  not sent as the assignment says, or a path whose measured requests are not counted in a
  window, makes (b) not run and C10 NOT RUN. A window that did not run is a product event,
  a miss. The other checks make a would-be pass invalid; those that only make (b) easier
  to pass leave a miss standing.
- *The error limit.* A path over the 1% (cancelled requests counted) is a miss. When every
  window ran, sent what it was given and has its request counts, it is a miss even if that
  path has no TTFT figure. Only what an error count depends on makes this miss invalid:
  the client (V5) or the gateway container's CPU record (V11), never the cache, connection
  or loop-lag checks (V7, V8, V10). The TTFT miss is judged against every invalid reason.
- *Report.* `attempts[].shared`, one entry per window: the trace's seed, the assignment and
  its hash, both loops' starts and their gap, the gateway's idle time before the window,
  and per path the figures, counts, errors, cancelled requests, connections, cache share
  and the p95 of each pass; and `checks`, V1 to V12. The gates' field names: item 37,
  "Report and records".
- *A phase with no shared set* has no shared window: its (b) is "not run", never a pass. That
  was the 70B until §9 item 41; both paid phases have one now.

**The verdict (§9 Q11, the user's decisions of 2026-12-05).** Each rule is judged on its
own inputs, in this order:

1. **Product events are misses**, whatever else was measured: the gateway container at its
   CPU limit (3 samples in a row at ≥ 95% of a core: "gateway CPU-bound"; the gateway is
   the thing under test, and a lagging client only lowers its load); the gateway's
   connection counter going back (a restart) or its client certificate changing in a
   window (a TLS reload opens a new pool); the gateway not answering its metrics page (a
   refused, timed-out or broken connection); the ready pod changing or missing within the
   attempt; the gateway's 5xx over 1% of its measured requests (each of these in a gateway
   or a shared window since §9 item 37; the 5xx share is read for the three gateway windows
   and again for the three shared windows); a shared window that did not run (no ready pod);
   an engine stall sign or a compile sign in a bare repetition's window and drain, read whether or not B printed a result (§9 item 28); a gateway repetition that
   did not run.
2. **A rule missed on valid inputs is a miss**, whatever is invalid elsewhere, unless its every miss is an inconclusive term miss (2b): (c) on the gateway path's client and B's; (a) on the direct path's and B's; (r) on both connection counts; c2 on
   both clients and the like-for-like rules of the separate windows (these were (b)'s until §9
   item 37); (b) on the shared windows' own checks ("Shared windows", above), where a miss
   also stands when the only failed checks make (b) easier to pass, and where a path over the
   1% limit is a miss unless the client (V5) or the gateway container's CPU record (V11) is
   what failed. A c2 or (r) miss also stands when its only
   invalid inputs make it easier to pass (a direct generator at its CPU limit or whose
   loop lagged more than the gateway client's, a gateway with more cache hits, a direct
   path with more new connections): the miss is then more certain. The direct path's
   other client problems (saturated, send lag, a figure missing, a repetition failed or
   not run) can move D either way: c2 is then invalid, not a miss (rule 3). With B incomplete, a miss of (a) or (c) stands only if it still holds when each failed or missing B request is counted the way that most favours the platform (as never answered: TTFT and TPOT with no upper bound, no tokens for tok/s; a short B request counts with its measured times and its tokens, and stays a (2) reason on its own) (§9 item 28).
   2b. **Otherwise a rule whose every miss is an inconclusive term miss, with no flagged input, makes the attempt inconclusive** (the noise rule, below; §9 item 30): C10 is INCONCLUSIVE, never a pass and never a FAIL, and not re-run in the session, whatever is invalid or not run elsewhere (`m4_c10_judge.verdict`, `noise_state`).
3. **Otherwise an invalid input makes the attempt invalid**, the only kind re-run, once.
   The user's list: the test client fell behind (`client_saturated_count` > 0, send lag
   p99 > 50 ms), the `acceptance` container at its CPU limit, a missing stats sample (a
   gateway repetition's docker-stats record must hold every planned sample, each with
   the `gateway` and `acceptance` containers, none more than 10 s from the next). Mapped
   onto it by the implementation, as test-client causes or missing measurements: no
   send-lag samples; a figure the direct script must print missing (saturation count,
   send lag, its start time, its CPU slices and their times, its connection and loop-lag
   figures); the direct generator's CPU slices not covering the window, or 3 slices of
   5 s in a row at a core (its own CPU: the poolmgr container also runs the manager, so
   its `docker stats` is recorded only); the direct path failing (the test instrument: a
   pod that does not answer also fails the gateway path's (c)); the direct path's
   like-for-like rules (loop lag p99 above the gateway client's by more than 1 ms, a
   prefix-cache hit share above 2% or the gateway's above the direct path's by more than
   1 point, the direct path opening more new connections than the gateway + the slack or
   more than 0.25 per request; since §9 item 37 these guard c2 and (r) only); a shared window's
   checks that item 37 marks invalid, and those it marks easier when (b) does not miss; the gateway's metrics page not read for a client-side
   reason; a figure a rule needs missing on either path (a new-connection count, a
   loop-lag p99, on paid runs the cached prompt share): B's test-client causes (§9 item 28 (1), and a B preflight failed for a test-client cause); a rule that cannot be checked is
   never passed.
4. **Otherwise c2 without its per-request data, (b) not run (no complete set of 3 shared windows, §9 item 37), or (a) and (c) not measured for a bare-arm reason (§9 item 28 (2), or a B preflight failed for another cause), makes the attempt not run** (§9 Q14, items 28 and 37): C10 is NOT RUN, never a pass, and not re-run (c2's missing per-request data and B's (2) add no invalid trigger; c2's own validity list can make it invalid, rules 2 and 3).
5. Else pass.

**The noise rule (§9 item 30: the user's decision B, item 1, of 2026-12-14T00:44:10.460Z; the formula the operator's proposal, made the rule by the user's yes of 2026-12-14T04:28:36.556Z; as built in `m4_c10_judge`).** The order of the verdict, as built (`verdict`): a product event: FAIL; else a rule missed on valid inputs that is not inconclusive: FAIL; else a rule whose every miss is an inconclusive term miss, with no flagged input: INCONCLUSIVE; else an invalid input: invalid (re-run once, as before); else a rule not run: NOT RUN; else PASS. An attempt-level invalid reason turns only a pass or a not run into invalid, never an inconclusive or a miss. Terms (`NOISE_TERMS`): (a)'s TTFT and TPOT, (c)'s TTFT and TPOT, (b)'s TTFT and c2's out-of-pod p95, on the 8B and the 70B; never an error limit, (r), tok/s, a product event, or anything NOT RUN or invalid. Each term's d_i, i = 1 to 3, is its left figure minus its right figure in repetition i, the rule's fixed additions left out: (a) TTFT D'_i − B_i (each direct repetition's rule-(a) figure, its `a_ttft` p95; when rule (a) read D as measured, D_i − B_i, which is then (a)'s figure and not a missing one: the builder's choice C1); (a) TPOT D_i − B_i; (c) G_i − B_i; (b) G_S,i − D_S',i, both from shared window i, the direct one without its client's own handshakes (§9 items 37 and 43; until then G_i − D_i of the separate windows, D as measured); c2 G2_i − D2_i, D2_i without them too (item 43). G_i and D_i are each repetition's own summary p95, unrounded, paired with the repetition records in the driver's order only when their counts agree; otherwise every figure of that path is missing (C3). B_i are B's per-repetition summary figures as read; when the miss stands on B with its failed or missing requests counted the way that most favours the platform (B incomplete, and that bound the larger, so the smaller miss), they are `bare_rep_bound`'s per-repetition bounds; the same choice is made for a term that did not miss, and recorded as the term's `b_figure` (C2). c2's G2_i and D2_i are each repetition's out-of-pod record's exact p95, which the judge stores rounded to 0.001 ms; they are the figures c2's combined figure is made from, so c2's d_i are 3-decimal figures, not unrounded ones (C4). Noise (`noise_ms`) = the sample standard deviation (n − 1) of d_1 to d_3 divided by √3, the standard error. It needs exactly 3 finite figures (`NOISE_REPETITIONS` 3, pinned by a test to C10's three slots); with a figure missing there is no noise figure and the miss stays a miss, a FAIL. The rehearsal's single pair has no noise figure, and its (b) and c2 are not gated, so nothing in the rehearsal is inconclusive (C8). A term's miss = its gate's recorded value (the judge's combined left figure, 3 decimals, as recorded) minus the unrounded bound the check compared it against (C5): for (a) and (c), B's combined figure (as read or bounded, as above) plus the rule's fixed additions; for (b) and c2, the bound the judge used. The miss is inconclusive (`term_inconclusive`) only when it is above 0, smaller than the noise and smaller than the term's own fixed allowance (`noise_cap`): (a) TTFT 20 ms (`BARE_TTFT_ALLOWANCE_MS`), (c) TTFT 30 ms (20 + the gateway's own 10 ms), TPOT of (a) and (c) 1.0 ms, (b) and c2 10 ms. The noise is computed from the unrounded per-repetition figures (c2's as above), the two are compared with no more rounding, and equal is not smaller. A rule is INCONCLUSIVE only when every miss text of that rule is an inconclusive term miss: an error-limit, tok/s or (r) miss, or another term's miss that is not inconclusive, keeps it a miss (C6), and so does any flagged input of the rule (C7). A term missed on invalid inputs stays invalid; a (b) or c2 miss whose only invalid inputs make it easier to pass counts as on valid inputs, as for any (b) miss, and stays a miss (a FAIL): it is never inconclusive (C7, since the review of PR #160). A term whose rule has any flagged input is never inconclusive: the stricter reading, the operator's (`noise_state`; for (b) and c2 an invalid input or one that only makes them easier, for (a) and (c) an invalid input of the path, B's test-client causes or B's other reasons but those that only say B is incomplete, which the approved "With B incomplete" covers, and for every rule an attempt-level invalid reason); such a miss stays what it was before the noise rule, a miss or invalid. The report keeps, in every attempt, `gates.noise` (`rule`, `approved_on` 2026-12-14T04:28:36.556Z, `repetitions`, and per term `d_ms`, `noise_ms`, `value`, `bound`, `miss_ms`, `cap_ms`, `under_noise_and_cap` (the term's miss under its noise and its cap), `rule_state` (its rule's final state), `flagged_inputs` (its rule's flagged inputs), `inconclusive` (true only when its rule ended INCONCLUSIVE), `b_figure`, or `no_noise` with its reason) and, for an INCONCLUSIVE rule, the attempt's `inconclusive` lines. An INCONCLUSIVE attempt ends the session's C10 (no re-run in the session, `MISS_RERUNS` 0); the item's status is INCONCLUSIVE (§7). Not applied backwards: the FAILs of 2026-12-09, 2026-12-10, 2026-12-12 and 2026-12-14 (f6ed82b) stand.

So a pass needs every rule passed on valid inputs and no product event: everything the old rule needed on the same data, except the Lab terms of (a) and (c), which §9 item 28 replaces by the user's own decision, and (a)'s new-connection term (§9 item 28, the user's answer of 2026-12-12T23:41:01Z), and from 2026-12-14 the TTFT allowance of 20 ms and the noise rule (§9 item 30, the user's own decisions A and B; an INCONCLUSIVE attempt is never a pass), and from 2026-12-24 rule (b)'s source, the shared windows (§9 item 37, the owner's own decision; its data are new, so it has its own test and is not compared with the old rule) (the tests check it on 6,144 combinations of raw facts, the error limits included, and the loop over every sequence of up to three attempts, against a frozen copy of the old rule, with only those terms exempt; the frozen file is not edited). A late start of the direct generator is recorded, not invalid: its window is taken
from its own start. The
pod proxy's upstream pool keeps idle connections httpx's default 5 s (vLLM's own
keep-alive is also 5 s by its documentation, not read on a pod), so the engine can close a
connection just as the pod proxy reuses it. Since the fix for the owner's answer to
question 8 of the direct-path decision (PR #153), which changes the pinned pod proxy
bundle (`config/serving-artifacts.lock`), when a request to the engine fails with a TCP reset or
a broken pipe (httpx's `ReadError`) before the engine's response head is complete, the
pod proxy sends it once more on a new connection, once only;
`test_podproxy_engine_reset.py` reproduces that case with a stand-in engine that resets a
reused connection with the request unread. A reset usually means the engine had not read
the request; if it had (an abortive close, or a reset partway through the response head),
the engine runs it twice. What it costs: a request whose first send succeeds gets no added
work. A request sent once more takes the failed attempt's time plus a new loopback
connection and a full resend; when the second send succeeds it answers 200, not 502, so in
C10 and C11 it shows as a slower success, not as an error. How much slower on a pod is
not measured. Every other failure before the response head (a clean close without a
response, a refused connection, a timeout, or the second attempt failing) still answers
502 (503 on `/health`). What caused
the three 502s of the probe of 2026-12-11 (pod ta27y2xbmrnjqn, release 2bf3a65) is not
measured: the fix covers the reproduced case only, so an occasional 502 from another cause
can still hit either path.

The gateway path's generator runs in the `acceptance` container against
`http://gateway:8080/v1`, so the Caddy hop (m3-d measures it) stays out of the gated
figure; since §9 Q14 as a child process of the driver, not inside it. It shares the box's 2
vCPUs with every service (a t4g.medium, 4 GiB, up to 2026-12-10; a c8g.large since, §9
answer 19). A run where the client fell behind
(`client_saturated_count` > 0, or send lag p99 above 50 ms) or the `acceptance` container
sat at its CPU limit is invalid, not failed; the gateway at its CPU limit is a miss (§9
Q11). The driver records per-container CPU (`docker stats`, every 5 s) and the gateway's
overhead histogram over each window; a missing stats sample makes the attempt invalid. The test tenant (as
M2's `_tenant`, `m2_acceptance.py:98-125`) gets $20 of ledger credit (no real money) and
raised limits (`Db.raise_limits`): the defaults (120 rpm and 16 in flight per org) refuse
the 8B's 133 rpm and the 70B's ~60 streams in flight. The load uses about $2 of credit.

**One client program on both paths (§9 Q14, c3).** Until 2026-12-09 the gateway path's
open loop ran inside the driver's process, next to its observer threads (docker stats,
metrics snapshots, the 1 s checkpoints), while the direct path's ran as its own process.
Now both paths run `m4_c10_direct`, the same program, a new process for every
repetition and preflight: the same bench open loop, the same transport
(`TimingTransport`: when each request went on the wire, its headers, its first byte, its
connection's TCP_INFO min_rtt), the same 60 s keep-alive and pool size, the same pacing
(the arrival schedule from a `start_at_unix` the driver sets) and the same send-lag and
loop-lag accounting. The gateway path's is the driver's child (`python -` with the
program and its data on stdin, the tenant's key in the data, never in argv), with a 10 s
start lead (the direct path keeps its 20 s: its program text goes through `docker exec`
into another container); the lead is counted inside its repetition's 30 s overhead, so
C10's planned length is unchanged (§6). The gateway path's invalid rules are the ones it
had: its client's saturation and send lag, the `acceptance` container's CPU (the child
is in that container's cgroup; under `rehearse --local` its CPU slices are added to the
driver's), the docker-stats record; its CPU slices are recorded only. A client that fails
or prints none of the figures the in-process generator always had fails C10, as that
generator's crash did; it is never an invalid attempt (D3 adds no invalid trigger). So
does a gateway client whose t0 came more than 0.5 s after its planned start: the window's
observer (docker stats, the metrics snapshots behind (r) and (c)'s RTT term, the CPU and
restart checks) is anchored to the planned start, and the in-process generator shared
its t0, so the two could not drift apart before. The order, the windows, the observers
and every other rule are unchanged. (2026-12-24, §9 item 37: a shared window runs the same
program too, as one process for both paths in the poolmgr container; the separate windows
keep a process each.)

**Rule c2 (§9 Q14).** (b) compares TTFT p95s, which hold the engine's time; c2 compares
the part of each request's TTFT outside the pod round trip. Per request: the client's
TTFT (first content chunk minus the send) minus the pod round trip's first byte, timed
from when the request went on the wire: on the gateway path the gateway's own
`upstream_first_byte_ms` from its request log, joined by the request id the gateway
answers with (`X-Loom-Request-Id`); on the direct path the direct client's first byte
minus its wire time. Since §9 item 43 the direct client's own handshakes, which sit in its
time before the wire, are left out of its value as rule (a) leaves them out; the gateway's
value keeps everything. The requests are those behind the client's TTFT p95 (not warm-up,
ok, with a first token). Each repetition's exact p95 (bench `percentile`), combined over
the repetitions as (b) combines TTFT p95s (bench `log_mean_ci`, geometric mean): gateway
≤ direct + 10 ms. The log is read up to the window's end + the drain + 30 s, so a request
sent in the window and settled in the drain is joined; the gateway split and (c)'s RTT
samples keep the lines settled by the window's end + 30 s, as before. A request id not in
that read is looked for once more in the same range 5 s later (Docker's log copier may
lag): the same evidence read again, not a new measurement. The gateway path's preflight
checks both halves of the join before any load: the client read the gateway's request id
for each of its 3 streams, and each of those ids is in the gateway's log with its
`upstream_first_byte_ms` (an unreadable log, or a release whose gateway does not log the
field, fails C10 there, not after a paid load). c2's inputs'
validity was (b)'s until §9 item 37 (the same clients, the same pairs): c2 added a miss or
nothing, never an invalid attempt. Since item 37 (b) reads other windows, and c2 has its own
list: the separate pair's checks (loop lag, cache shares, connections, send lag, CPU) with
the same numbers and the same effects. A measured
request without its value on either path (not in the gateway's log, no request id, no
wire or first-byte time) makes c2 not run, and C10 NOT RUN. The report also records the
other aggregation, every repetition's requests pooled into one p95 per path, as
information only (not gated). In the rehearsal c2 is recorded, not gated, as (b); its
data must be complete there too. Applied to the 8B session of 2026-12-09 (release
24324b4) by `scripts/m4_c10_c2_stored_data.py`: its report holds no per-request client
records, so c2's p95 form cannot be computed; the mean form (client TTFT mean minus pod
first-byte mean, gateway minus direct) is 12.15 / 11.13 / 11.16 ms against 10, which is
not c2's verdict. The FAIL of 24324b4 stands.

**What C10 stores.** Beside the report, `c10/c10-<phase>-<UTC>.json.gz` in the
acceptance directory (mode 0600; not `m4-*.json`, which the verdict reads as reports):
every repetition's per-request rows on both paths (send, wire, headers, first byte, first
token, last token, end, prompt, completion and cached tokens, status, HTTP status,
warm-up, new connection, the connection's min_rtt (a duration in ms) when the response
headers arrived (information only, except that rules (a), (b) and c2 read it on the direct requests that had to open their own connection, §9 items 28 and 43; on the gateway path it is the
round trip to the gateway on the Docker bridge, not to the pod; absent from the records
of releases before this field), the request id: the gateway's on its path, the client's
own on the direct path), in ms from the repetition's t0 (the transport's times converted with
the open loop's t0 bounded from the sends, within µs), and the whole item's
`docker stats` timeline of every container on the host (time-stamped CPU % and memory):
the window observers' samples (one every 5 s in each measured window, the shared windows'
included), and between repetitions (preflights, log reads) a sample every 5 s. A repetition holds the gap
sampler from before its client starts until it exits (a gap sample in flight ends first):
no `docker stats` runs in a repetition's start lead, warm-up or drain, and never two at
once, so C10 adds no load to the box under test beyond the window observer's, as before
2026-12-09. Those spans are listed in the file (`held`): not sampled, by design. No prompt, key or token. The report
holds the file's name, sha256, size and counts; a failed write is noted and leaves the
verdict as it is. Its size is estimated at about 1 MB uncompressed for the 8B's six
repetitions (not measured yet).

Since §9 item 37 the records file also holds two entries per shared window, paths
`shared-gateway` and `shared-direct`: a repetition's fields, the window's index, the loop's
own t0 in ms from the window's `t0_unix`, and in each row one field more, `pass` (0 in the
warm-up, then 1 or 2; a request keeps its request id in both passes). An attempt's nine
entries of the separate windows are unchanged, and so is the format name,
`loom-m4-c10-records/1`. The file about doubles (ESTIMATE).

From the release that carries §9 item 28 the records file also holds the bare arm's rows as a third path, `bare`, with the direct path's per-request fields (the request id is the client's own; no gateway request id; min_rtt is null, loopback), and, per bare repetition, the compile guard's and the sampler's lines as the window read returned them (from 10 s before the checked window to the read, 8.0 s after its end, or earlier when B started more than 0.5 s late (§9 item 28), plus their start, pause and stop lines from any time), each cut to the fields the checks use (the whole files stay in the pod-log archive). Its format name stays `loom-m4-c10-records/1`; its field `bare_arm` says "on", or why not. The report holds, per bare repetition: its summary figures, counts, send and loop lag, its client's CPU slices, its cached prompt share, its longest all-stream chunk gap, the engine cgroup's `cpu.stat` `nr_throttled` (as the pod sampler reads it) at its start and end, vLLM's TTFT mean around its window, its start against its planned start, the compile guard's and the sampler's read of its window and drain (coverage, counts, gaps, signs, the throttling bracket) and their coverage past its end; per gateway and direct repetition, their longest all-stream chunk gap; per bare repetition and in B's preflight, the pod's python version and the client's sha256; beside each rule D − B and G − B, and beside (a)'s TTFT also D' (the figure (a) compared) and D' − B; and each arm read against the Lab row, information only. The records file is estimated at about 1.5 times its two-path size (110-122 thousand JSON characters per repetition today, measured on 2026-12-12's records; the bare arm not measured yet), plus each bare repetition's guard and sampler lines: about 54 kB for a 210 s window before compression (MEASURED by the build's first fix round on probe-1's files), so about 74 kB for an 8B read (ESTIMATE: 54 kB scaled from 210 s to the read's about 288 s, 10 s before + 270 s of window and drain + 8 s; the start, pause and stop lines not counted). Per direct repetition the report also holds rule (a)'s new-connection record: the measured requests, those on a new connection, those that qualified, those kept whole by reason (an earlier connection idle, with its gap or with no end; an earlier request that failed before its headers on a connection not named, until 60 s after it ended or with no end; no min_rtt; no wire time; its connection used before), the total and the largest time taken off, the source of the figure (as measured, rows, or a fallback and its reason), and D's TTFT p95 as measured and as (a) reads it; beside (a) both geometric means; per bare repetition B's wire − sent p50 and p95, information only.

**The rehearsal's C10 (§3 step 1).** Free: mock pods on the box, mode `m3`. It exists so
the gateway path can be measured against the direct path at C10's load on the box's own
CPU before a paid session. Since 2026-12-09:

- **Load.** One pair (gateway, then direct) of the 8B set's rep 2, the 8B session's
  pause-free repetition: its own requests at its own arrival times, at the set's rate and
  window (2.213 req/s, 255 s with 45 s of warm-up, 60 s of drain). Since 2026-12-24 (§9 item
  37) one shared window follows it (G2, D2, then S on the first new trace: 885 s and 60 s
  of drain). Before 2026-12-09 the rehearsal sent rep 0's first requests at 0.5 req/s for 90 s.
- **Same code as the paid C10.** The same client program on both paths, the same
  preflights, records file, per-request rows, (b) and c2 computation (`m4_c10_judge`).
  Nothing in the paid sessions' C10 changes: no limit, no rule, no invalid trigger.
- **The mock engine at the 8B's C10 shape**, for C10 only. Before C10's preflights the
  driver sets the ready pod's mock engine (`loom_bench.mock`, inside the poolmgr
  container) through `m4_mock_engine` and the mock's `/mock/timing`; after C10, whatever
  the outcome, it reads the step clock's statistics and puts the old timing back. The
  shape comes from the 8B session on 24324b4 (C10 gateway rep 2, the gateway's request
  log, 611 requests): one decode step of 37.75 ms for every running stream (the median
  TPOT), never lengthened by a prefill; each request's first token on the first step
  after a delay of 59.85 ms + 0.076 ms per uncached prompt token (the session's pod
  first-token time fits 116.47 ms + 0.0760 ms per prompt token; the mock adds 1.5 steps
  on average); token counts and arrivals from the requests themselves (rep 2, each
  `max_tokens` with `ignore_eos`). An engine not found, or one that did not take the
  shape, fails C10 before any load (not measured, never a pass).
- **`cache_salt`.** The mock now honours it as vLLM does (the salt goes into the first
  prompt block's hash). Before, it ignored it: the direct repetition, run after the
  gateway one with the same prompts, found them all in the prefix cache and skipped their
  prefill. That is why the rehearsal of 2026-12-08 recorded (b) at 232.7 ms on the
  gateway path against 41.9 ms on the direct path.
- **What it records.** `rehearsal.c10_forms`: the (b) form (since §9 item 37 from the
  shared window: each path's TTFT p95 there, and the difference, with `source` "the shared
  window", its `errors` and `not_run`; the old form, from the pair, is shown beside it as
  `b.separate_windows` and judged by nothing; since §9 item 43 every direct figure is without
  the direct client's own handshakes, with the figure as measured beside it) and the c2 form, from the pair as before (each path's p95 outside
  the pod round trip per repetition, with its population and joined count, combined, and
  the difference), the pooled c2 form, and the labels. Both forms are "recorded, not
  gated": a rehearsal label never says pass for a check it did not make (PR #92). Whether
  the rehearsal's own verdict should gate them at the paid limits is the user's decision,
  not made here. What the forms do to the paid 8B is set outside this spec, by the user:
  for PR #113 on 2026-12-09, "Record, and stop to ask (Recommended)" ([PLAN.md](PLAN.md),
  Decisions, "After the failed 8B on 24324b4 (2026-12-09)", item (15), not this spec's §9
  answer 15). On 2026-12-10 at about 10:48Z, in standing answers for while they were away
  (about 5 to 6 hours, by the user's note), the user wrote: "Go for the
  paid 8B only if the rehearsal's numbers are at or under 10 ms. Over 10 ms: no paid run;
  continue the gateway fix work in the test rig, merge nothing." ([PLAN.md](PLAN.md),
  Decisions, row "M4 on release a0f7154 (2026-12-10)"). Since 2026-12-22 that stop, an
  invalid pair included, binds the new work's 8B (the owner; §9 item 34); since 2026-12-24 it
  reads (b) from the shared window, and "the pair" also means that window (§9 item 37). (a) and
  (c) need the bare arm: "not measured". With the forms: which attempt they come
  from (`attempt`, from 0), its verdict and invalid reasons; each repetition's loop-lag
  p99, prefix-cache share and mock step clock; since §9 item 37 `shared`, the shared window's
  figures, its mock step clock and which checks held (`checks_ok`); and `like_for_like`.
  Its `pairs` hold two entries with the same fields (`rep`, `loop_lag_p99_ms`,
  `cached_prompt_fraction`, `b_easier`, `b_invalid`). The first is the pair's: what the paid
  C10's loop-lag and prefix-cache guards would have said of it. Until item 37 they guarded
  (b) and c2; now they are c2's, under the same two field names, and the rehearsal does not
  apply them. The second, `rep` "shared 3", is the shared window's, which (b) reads: every
  reason its checks V1 to V12 found, whether the rehearsal applies the check or not, a path
  over the 1% limit, and a mock shape that was lost. The reasons the rehearsal applies and
  that make the attempt invalid are in `invalid_reasons` too. So the kit's start script can
  see an invalid shared window as it sees an invalid pair. A non-empty list means that (b)
  or c2 was not measured as the paid rule asks. `mock_engine`: the shape, the timing it replaced, whether it was put
  back, and the step clock's statistics since the last repetition's start (steps, slips,
  the latest and mean lateness of a step's start). Each repetition's own are in its
  `mock_clock`: the driver sets the shape again at each repetition's start (which starts
  the statistics again) and reads them at its end, so a mock that could not hold its
  37.75 ms step on the box shows, per path.
- **Gated as before:** errors, (r), the preflights, the invalid rules and the product
  events (a gateway at its CPU limit is a miss here too). New, rehearsal only: a
  repetition over which the mock engine did not keep the 8B's C10 shape (not reset at its
  start, or not at the shape when read at its end) makes the attempt invalid (re-run
  once; never a pass); since §9 item 37 the shared window too. Of that window's checks the
  rehearsal records V7 (cache) and V10 (loop lag) without applying them, as it does the
  pair's guards, and does not gate the 1% limit (V6). Every other check applies: the attempt
  is invalid, or C10 fails or is NOT RUN, as in a paid session. With no TTFT p95 on a path of
  the window (b) is not run, and C10 is NOT RUN; before, such a (b) was labelled "not
  recorded".
- **Length.** C10's step is planned at 1795 s: 740 s for the pair (2 × (255 + 60 + 30) + 20
  + 30 s of preflights) and 1055 s for the shared window (§6). The rehearsal's steps total
  2815 s; its 6765 s box holds them, two C10 re-runs (6405 s) and the 360 s of slack it had.
  Until §9 item 37: a 740 s step, 1760 s of steps and a 3600 s box. The box is free and
  only bounds a hung run.
- **What it cannot show.** The mock is not vLLM: no queueing tail (the fit's residual p95
  is +115 ms), no prefill that lengthens a step, no engine pause, and its tokenizer is
  not Qwen3's. The pod runs on the box, inside the poolmgr container: there is no
  internet round trip (the 8B's was 33-53 ms), and the mock engine, its proxy and the
  direct client share the box's 2 vCPUs with the gateway, which a real pod does not. The
  rehearsal's numbers are a check on the gateway's cost at C10's load, not a forecast of
  the paid C10. A rehearsal never turns a paid FAIL into a pass; the FAIL of C10 and C18
  on 24324b4 stands.

## 6. Cost and cap

**The new work's money (2026-12-20, §9 item 32).** M4 is closed (its verdict of
2026-12-16 printed "M4 FAILED (exit 1)"); the return to the 70B is new work with its own cap,
guard, calendar and money start point. Its numbers replace M4's below for every step the
driver admits; M4's stay as M4's record.
- *The 8B track's cap: $11* (`TRACK_CAP_USD`; the owner's "$11 (Recommended)"), one number
  for the trial pod (`probe`) and the paid 8B sessions of the new work. Who needs it: the
  driver, to admit a step only while the 8B track's to-date (its own pods only, since
  2026-12-24, §9 item 39) plus the step's plan stays within it (C0's plan, the probe's money check, the budget before each step). Where it
  comes from (the option's text): the trial pod at its cap 2.50 + one 8B session at full
  plan 4.13 + one retry at full plan 4.13 = 10.76, rounded up (the 8B's plan then: 12,810 s
  at $1.16/h = $4.127667). No FP8 smoke money is held out of it. **Since 2026-12-24 (§9
  item 37)** the 8B's plan is 19,140 s, $6.1673 ($6.167334), and the cap did not move, so
  the retry in that reason is no longer certain: after a trial pod at its cap one full plan
  fits (8.6673) and a second does not (14.8347). A later start is admitted only while the
  money counted so far plus 6.1673 is at most 11.
- *The 8B serving file's guard: $50.00, in any month* (`TRACK_GUARD_USD`; the owner's
  decision of 2026-12-22, "$50, as I proposed", §9 item 35; it replaces the $11.00 for
  January 2027 only of 2026-12-20, "Equal to the cap (Recommended)", items 32 and 33). Who
  needs it: the pool manager (its own creates). Where it comes from: the owner's number.
  The manager counts every priced `serving_pods` row of the UTC month, so December 2026
  already holds M4's spend ($20.84 as the manager counted it, a figure read on
  2026-12-22). The guard admits the wake there too: with no 70B pod in the month (with one:
  the 70B guard's bullet below), at most 20.84 + 11 − 6.167334 =
  25.672666 of the month spent before a wake, plus the create's reserve at most
  1.16 × 1200 s / 3600 = 0.386667: 26.059 ≤ 50 (December needs a guard of at least about
  $26.06; $11 would refuse even the first December wake; until §9 item 37, with the plan of
  4.127667: 27.712333, 28.099 and $28.10). The reserve the manager uses is
  `spend.guard_allows`'s (called by `manager._try_create`): the price book's listed price,
  $1.09/h for `l40s-x1`, no disk, × `lease_ttl_s` 1,200 s = 0.363333. **The guard no
  longer keeps a lost manager inside the serving balance.** The manager's own create can
  pass at a month-to-date of at most 50 − 0.363333, and the reaper's tail adds
  1.16 × 9000 s / 3600 = 2.90: 52.536667 counted, 52.80 with RunPod's +0.5% (C18's limit),
  above the most the account may hold at C0 ($50, `SERVING_BALANCE_MAX_USD`). In such a
  case the prepaid balance, not the guard, is the ceiling: the owner's decision ("the
  prepaid balance stays the hard ceiling, as I accepted for a lost manager on
  2026-12-04"). That RunPod stops pods at a $0 balance is not measured (§6, "Lost
  manager"). The operator's estimates told to the owner (§9 item 35): one orphaned pod
  about $13.97; repeated manager creates after the driver is lost about $31.86 of the
  new work's in December 2026, and in a fresh month the whole prepaid balance. Until
  2026-12-22 the $11.00 guard kept one such case at $2.60 over the guard (13.60, inside
  the $29.28 balance; the form had said "about $2.58"). The month-end refusal stays: see
  §3, "The new work's calendar" (**Month end**).
- *The 70B track's cap: $43.00* (`TRACK_CAP_USD`; the owner's answer of 2026-12-24, exact in
  part: "cap $43.00", §9 item 41), for the FP8 smokes and the paid 70B sessions of the new
  work. Who needs it: the driver's C0, the plan and the budget before each step. Where it
  comes from (the design's table): one 70B session's plan 36.96 (13,200 s + `lease_ttl_s`
  1,200 s = 14,400 s at the $9.24/h ceiling) + the first FP8 smoke at its cap 1.25 + 1.25 held
  out for the second + one stop before the verdict at its most 3.08 = 42.54, up to the next
  $0.50. It replaces the $33.50 of the same day (item 39), which was on hold until the design
  of the 70B's shared windows was in. The open cap is $43.00 − the 70B track's to-date −
  $1.25 × the counted smoke runs still allowed. What that admits: §9 item 41. A track with no
  cap still refuses every step (`TRACK_NOT_SET`). From 2026-12-20 to 2026-12-24 the 70B
  track had no cap and no guard, and every 70B step refused so ("The 70B track's cap is
  decided later, when its hold lifts.").
- *Each track's money apart* (`m4_session.track_to_date_micros`; the owner's answer of
  2026-12-24, §9 item 39, exact: "3: yes, build the per-track money counting into PR 2; $33.50 is on hold until the design is in.").
  The 8B track's to-date is the trial pod's and the 8B sessions' pods; the 70B track's is the
  70B sessions' pods and every FP8 smoke run, a refused one too. A `serving_pods` row's track
  is told by its `model_id`: the column is NOT NULL, the manager writes it before it asks for
  the pod and never updates it, and each M4 serving file holds one model, its track's. A row
  that names neither model counts against **every** track: counted twice, never hidden. The
  budget before a step still counts every live pod in the step's need. Unchanged, and still one
  account: the money identity (baseline, deposits, RunPod's bill, the balance), C18 and the
  manager's monthly guard. The reports show `track_to_date_usd`, which the cap counts, beside
  `new_work_to_date_usd`, both tracks together. By plan the two caps together are 11 + 43.00 =
  54.00; no cap bounds that sum, only the prepaid balance does.
- *The FP8 smoke's two runs.* The new work has its own two counted runs (`MAX_SMOKE_RUNS`),
  counted from its own start file; M4's run of 2026-12-14 is not one of them (the owner's
  answer of 2026-12-24, "3: the new work gets its own two FP8 smoke runs."). §3 step 3's rules
  for them are unchanged.
- *The 70B serving file's guard: $50.00, in any month* (`TRACK_GUARD_USD`; the owner's answer
  of 2026-12-24, "2: yes, $50 in any month."), copied from the 8B's above. Who needs it: the
  pool manager (its own creates). The wake is admitted, in December 2026 too: at most 20.84 +
  the 8B track's whole 11 (the guard counts the month, not a track) + 43.00 − 36.96 = 37.88
  of the month spent before it, plus the create's reserve, 8.78 × 1200 s / 3600 = 2.9267 (3.08
  at the price ceiling): 40.96 ≤ 50. In December 2026 only, the other order can be refused: at
  the 8B track's own edge (4.832666 spent) an 8B wake after 70B pods that cost more than about
  $23.96 in that month; the manager then creates no pod and no money is spent. A fresh month
  holds both (48.219). It does not keep a lost
  manager inside the serving balance: one orphaned 70B pod's reaper tail is 9.24 × 9000 s /
  3600 = 23.10, on top of a last own create at up to 50 − 2.9267. The prepaid balance, at
  most $50 at C0, is then the only bound; that RunPod stops pods at a $0 balance is not
  measured.
- *The money start point.* The new work counts from its own start (`new-work-start.json`,
  format `loom-new-work-start/1`): its first paid start (an 8B C0 or the trial pod's
  preflight) records the start and the serving balance it read as the baseline, with its
  time. M4's `m4-start.json`, its reports and records are history: the driver never reads
  or writes `m4-start.json`, and refuses a start file that is not of the new format. The
  reports say `"work": "new-work"` and `new_work_to_date_usd`, never M4-to-date.
- *Deposits.* The owner will add one $20 deposit later ("i can add 20, tell me when to add
  it"; "The $20: not now. Tell me when the deposit-counting change has shipped; I add it
  then."). `loom-m4-acceptance record-deposit --usd --at --stated-by [--words]` keeps each
  deposit (amount, time, who stated it, their words) in the start file. The money identity
  of C0's settled balance, C18 and `teardown-money` is then: the window's base balance +
  the recorded deposits made after the window's start − RunPod's bill = the balance. A
  deposit that is not recorded leaves the balance above that, so the balance never settles
  and C0 refuses (its message names a deposit that is not recorded when the balance is
  above the base plus the recorded deposits). C0's MANUAL key is `no_unrecorded_top_up`
  ("no top-up other than the recorded deposits"; M4's `no_top_up` is never read). Limits:
  the recorded deposits total at most $20 (`DEPOSITS_MAX_USD`; the owner's stated amount,
  kept by the owner's answer of 2026-12-21, "Keep $20 (Recommended)", §9 item 33; the
  reason is the chosen option's description, the operator's wording: "Recommended because
  a mistyped deposit record (200 for 20) would otherwise hide real spend in the money
  check."; a second deposit needs a small PR with the owner's yes); a deposit's time must be after the baseline (when one is
  recorded) and not in the future, and the same amount at the same time is not recorded
  twice (the operator's readings, with the owner's yes of 2026-12-21, "Yes, all three").
  The baseline is dated at the balance read that set it (C0's or the trial pod's), so a
  deposit credited before that read, which the baseline already holds, is refused.
  `SERVING_BALANCE_MAX_USD` stays $50.
  *Caution (no code; review finding 7):* the owner should not make a deposit inside a
  teardown window (from `teardown-money` to the late re-read, at least 25 h after the last
  pod) or while a C0 or a trial pod's preflight is running. In the teardown window the
  late re-read checks the balance unchanged from the money step's settled balance, so a
  deposit there fails C18; during a C0 the balance read may or may not hold it, and its
  record then refuses or the balance does not settle. Add the $20 between sessions, record
  it with `record-deposit`, then renew the account statement (§9 item 32, question 4).

**M4's money from 2026-12-11 (§9 answers 23 and 24).** The driver's cap and the user's
total for all of M4 are one number, **$52.50** (`M4_CAP_USD`; they were $35 and $48), and
the M4 serving files' guard is **$29.50** (`monthly_cap_usd`, `SERVING_GUARD_USD`; it was
32.5). Who needs each number, and where it comes from:
- *The cap.* The driver needs it to admit the next session's whole plan on top of
  M4-to-date (C0, and the budget before each step, §3). It comes from the option the user
  chose: "the most the $50 balance plus $2.50 of bench-paid smoke can back". The smoke
  runs count in M4-to-date, but the bench account pays them, so they never lower the
  serving balance: $50 + 2 × $1.25 = $52.50. C0's balance check is unchanged: at most $50,
  at least the session's plan.
- *The guard.* The pool manager needs it: it is the only check on the creates the
  manager starts itself (the second pod after a failed bootstrap, a replacement for a
  lost ready pod), which the driver does not price. It lies between two bounds. At least
  $24.13: a 70B C0 passes only with a balance of at least the 70B's plan, $28.798, so the
  serving spend is then at most $50 − $28.798 = $21.202, and the 70B's wake needs one
  reservation on top, $8.78 × 1200 s / 3600 = $2.9267 (the guard reserves the listed price
  for `lease_ttl_s`, `spend.py`): $24.1287. At most $29.5779: one lost-manager case ends at
  most at the guard + $20.1733 ("Lost manager" below), and (G + $20.1733) × 1.005 ≤ $50
  keeps RunPod's bill inside the $50 balance even 0.5% above the count (C18's limit).
  C0 and the probe refuse a serving file whose guard is not exactly $29.50.
- *What the user accepted with the guard* (the option's description): "Cost: in a narrow
  case (the driver counting over 1.7% more than RunPod bills; measured 0.94%) a 70B start
  could be refused, which is recorded as a FAIL." A 70B wake is refused when the
  month-to-date count is above $29.50 − $2.9267 = $26.5733, and C0 admits a 70B at a bill
  of up to $26.13, so this needs the driver to count more than 26.5733 / 26.13 − 1 = 1.70%
  above RunPod's bill.
- *Looser and stricter.* Looser: the cap, so C0 and each step's budget check now admit up
  to $52.50 of M4 spend where they admitted $35 (the user's raise). Stricter: the guard
  ($29.50 where it was 32.5) and C0's check of it (exactly $29.50, where any value up to
  32.5 passed).
- The paragraphs below keep the figures of their dates. Where they name $35, $48 or 32.5
  as the rule in force, it is the rule before 2026-12-11 unless they say otherwise.

**The user's $48 (2026-12-05, §9 Q11; $52.50 since 2026-12-11, §9 Q23).** "i approve up to 48 dollar budget for this entire
section so if somethings need reruns you can go ahead and do them, as long as the budget
stays under that." The $48 covers all of M4: the FP8 smoke runs on the bench account, the
8B session of 2026-12-05 (release 9cf1e8d) and every re-run. The creates the manager
starts on its own and their accepted overrun stay governed by §9 Q8 as given (the $48
does not reinterpret it). The driver's cap
stayed **$35** (`M4_CAP_USD`) until 2026-12-11, with the serving files' 32.5 guard: the
driver refuses a step before M4-to-date would cross its open cap, and then M4 stops and
reports; raising the driver's cap is a code change for the user to merge. Re-runs within
the user's total ($48; $52.50 since 2026-12-11) need no new ask (this lifts §9 Q9's stop after the second slow-download failure), and a code fix still
stops for the user to merge and build.

The driver's cap: **$52.50** since 2026-12-11 (§9 Q23; it was $35), retries and the FP8
smoke runs included, once P5 holds, the same number as the user's total for M4. Before
that the user raised M4's standing approval from $20 on 2026-12-01: first by $5 for C19 on both
models (§9 Q5, $25), then to $35, the $5 for C19 and the rest retry headroom, with the
plan kept to about $25 (the estimate below and the worst case, $23.22, were under $25
until §9 Q10; the two-path C10 puts the worst case at $28.86, "Worst case" below).
CLAUDE.md's standing approval (`CLAUDE.md:62`) says so from the user's change of
2026-12-01 (PR #37, on `main`); agents run M4 under that text (C0's MANUAL half confirms
it).
Rates from plan §11: 8B $1.10/h, 70B $8.02/h (the 2026-10 accrual; $8.80/h from
2026-12-11, below), disk included. Plan
estimate: 8B 1.5 h $1.65 + 70B 1.5 h $12.02 = **$13.67**. At the M4 files'
`max_price_ratio` 1.05 the manager accepts up to about $1.16/h (8B) and $9.24/h (70B,
$8.78 × 1.05 + disk, rounded up to the cent; `PRICE_CEILING_USD_PER_H`); the worst case
below uses those. Before 2026-12-11 the 70B's row was $7.98 and its ceiling $8.42/h.

**The 70B's price from 2026-12-11.** RunPod's API (a public `gpuTypes` query, no key, at
2026-12-11 06:05:17 UTC) gave $8.78/h for a Secure Cloud 2x H100 SXM pod, stock "High";
`bench/prices.yaml` holds it since. With the 120 GB disk ($0.016439/h) the 70B's list
rate is $8.80/h (it was $8.02/h in plan §11's rates) and its ratio ceiling $9.24/h. The
table's 70B column below and the worst case keep the earlier figures as history; at the
new price they are: cold start $0.75-1.98; C1-C17 block $2.64; C11 $0.59; C10 both paths
$4.62 (and $4.62 for a re-run); C19 $2.20-3.08 (15-20 min at $8.80-9.24/h); C6 $0.15; a
session with no re-runs $10.94-13.05; the plan estimate for 1.5 h, $13.20, so M4's plan
estimate is 8B $1.65 + 70B $13.20 = **$14.85** (it was $13.67, above). The driver's
`plan` for the 70B is $36.96 (14400 s at $9.24/h; $28.798 until §9 item 41, $23.87 before §9 item 28), the reaper's tail on
the 70B $23.10 (it was $21.05), and the guard reserves $2.93 per 70B create (it was
$2.66). Not known: whether RunPod's `cost` for a 2-GPU pod is per pod or per GPU
(`docs/runpod-v2-migration-spec.md`, D10); a per-GPU $4.39 is refused by the manager's
"looks per GPU" rule (it refuses below 3/4 of the listed price, $6.585/h).

| Step (list price unless noted) | 8B | 70B |
|---|---|---|
| Cold start | 3-7 min, $0.06-0.13 | 5.1-13.5 min, $0.68-1.80 |
| C1, C2, C4, C5, C12-C14, C16, C17 | ~18 min, $0.33 | ~18 min, $2.41 |
| C11 (20 epochs on new connections, §9 Q10) | ~3 min, $0.06 | ~4 min, $0.53 |
| C10, three arms (C3, C8, C9, C14's renewal overlapped; §9 Q10, item 28), with 3 shared windows (§9 items 37 and 41) | up to 107 min (6420 s), $1.96 at $1.10/h (54.25 min, 3255 s, $0.99 until item 37) | up to 74 min (4440 s), $10.83 at $8.78/h (47.5 min, 2850 s, $6.95 until item 41) |
| C10 re-run (only after an invalid attempt, at most one; a miss is a fail, §9 Q11; an INCONCLUSIVE attempt is not re-run in the session, §9 item 30; the plan and the boxes still hold two, so no money check is lowered) | 107 min, $1.96 | 74 min, $10.83 |
| C19, list to ratio price | 15-20 min at $1.10-1.16/h, $0.28-0.39 | 15-20 min at $8.02-8.42/h, $2.00-2.81 |
| C6 | replacement cold start, $0.06-0.13 | last step, ~1 min, $0.13 |
| C15 | up to 22 min on the replacement, ≤ $0.41 | not run |
| Session, no re-runs | about 162-188 min, $2.97-3.45 (ESTIMATE; 114-135 min, $2.09-2.48 until §9 item 37, plus 48 min and $0.88 expected, 52.75 min and $0.97 planned) | about 110-125 min, $16.11-18.32 at $8.78/h (ESTIMATE; 90-105 min, $13.16-15.37 until §9 item 41, plus 20 min and $2.95 expected, 26.5 min and $3.88 planned) |
| Time box | 299 min (193.5 min until §9 item 37) | 220 min (167 min until §9 item 41) |

The C1-C17 block grew from ~15 to ~18 min for C5b (§4): the engine stops at the cut after
about 4k tokens at most, about 2-3 min at the 70B's ~30 tok/s for one stream, and less on
the 8B. That rests on the rehearsal's gate (§3 step 1: the cut came under 6 MB); without
the cut the 70B would make all 8000 tokens, about 4.5 min and $0.63, and a paid session
does not run at all unless the box's rehearsal C5b passed (C0 refuses, §3 step 1, §9 Q11). The 70B's box grew from 80 to 100 min to hold C19 and C5b with its two re-runs
(70 + 2 × 15 min); the 8B's 120 min already held its C19 (98 + 18 min with one re-run).
§9 Q10 (2026-12-05) grew both boxes again, to 157 and 135 min; §9 item 28 (2026-12-12) grew them to 193.5 and 167 min (three arms): C10 runs each repetition on three arms (§9 item 28). The bare arm adds 3 × (window + drain + 30 s overhead + 20 s start lead) per attempt: 8B 3 × 365 = 1095 s, 70B 3 × 320 = 960 s, so the step is 8B 3255 s and 70B 2850 s. The time box keeps its formula, steps + one C10 + 120 s (8B) or + 450 s (70B): 8B 8235 + 3255 + 120 = 11610 s, 70B 6720 + 2850 + 450 = 10020 s. C0's plan, (box + 1200 s lease) × the price ceiling: 8B $4.1277 (was $3.4220), 70B $28.798 (was $23.87). Measured: the 8B C10 item took 1702-1733 s against 2160 planned (2026-12-09 to 12-12). Each B repetition runs to its full drain timeout before its window read (the read waits until 8.0 s after B's start + duration + drain timeout: the signs' 6.0 s latency + 2.0 s, bounded as in item 28), while B's client usually ends sooner, so the bare arm adds at least 3 × (20 + 255 + 60 + 8) = 1029 s per 8B attempt and 3 × (20 + 180 + 90 + 8) = 894 s per 70B attempt, plus each repetition's pod-clock read and window read (COMPUTED lower bounds from the code's waits; the reads not measured), inside the unchanged 3 × 365 / 3 × 320 s planned. (The earlier estimate, 816-883 s from the 272-294 s measured between repetition starts, no longer holds.) B's preflight (one SSH session, 3 streams) is not planned separately: it sits inside the step's existing 30 s for preflights (the trial tool plans it at 60 s, the builder's estimate; not measured). A B preflight that hangs takes up to about 555 s (its SSH timeout 3 × 2 × 60 + 30 + 15 + 5 = 410 s, its exec's timeout 35 s later, then the stop by run id, up to 110 s; COMPUTED from the code's timeouts; whether a hung session reaches them is INFERRED, not measured), and, its cause being a test-client one, makes the first attempt invalid, so the re-run runs. Each B repetition's pod-clock read and window read sit inside its 30 s overhead, of which about 22 s is left after the 8.0 s read delay; if they take longer, the repetition overruns its plan (not measured). With no start time from B the read waits until 8.0 s after the later of the planned drain's end and the call's end (item 28), so such a repetition waits no longer than one with a start time when its call ends by the planned drain's end. A B session that hangs until its SSH timeout (B's 20 s start lead + the plan + 80 s, then up to 20 s to stop; its exec times out at the SSH timeout + 35 s) is then stopped by its run id before the window read, and that stop has its own timeout of 110 s (`BARE_STOP_TIMEOUT_S` 60 + `BARE_STOP_GRACE_S` 20 + 30): after a failed exec the stop comes before the call's end, and the read waits until 8.0 s after the call's end; after a session that returned without its end line the stop comes after the call's end, before the read. So such a repetition takes about 443-568 s on the 8B (78-203 s over its 365 s plan) and about 398-523 s on the 70B (78-203 s over its 320 s), the upper ends with the stop at its own timeout, plus the pod-clock read (its timeout 120 s) and the window read (its timeout `BARE_WINDOW_TIMEOUT_S` + 60 = 180 s) (COMPUTED from the code's timeouts; whether a hung session reaches them is INFERRED, not measured). Such a repetition already makes its attempt invalid by its (1) reason, so this never gives a pass. Six such 8B repetitions over two attempts would be about 470-1,220 s over plan, plus their reads; with a hung preflight (about 525 s over its 30 s share) and every read at its timeout, about 3,500 s over plan (525 + 6 × 203 + 6 × (120 + 180) = 3,543 s; COMPUTED). Against that stand the 8B box's 120 s beyond its steps (the box's one C10 is the re-run) and the measured under-run: past 8B C10 items took 1702-1733 s against 2160 s planned, about 430 s an attempt on two arms (MEASURED, above), and B's floor is 66 s under its 1095 s plan, so about 1,100 s over two attempts (COMPUTED; the other steps' under-run not counted). Whether a hung link reaches those timeouts is NOT KNOWN; if it does, a time-box stop is likely, and it never gives a pass. No planned number, cap or allowance moves. The session row's lower ends are main's (97 and 75 min) plus the bare arm's floors (17.15 and 14.9 min), before B's reads (COMPUTED; the reads not measured). A re-run's budget check asks for the whole re-run row, 8B 6420 s (3255 s until §9 item 37) and 70B 2850 s, so no money check is lowered. (2026-12-24, §9 item 37: the 8B's figures in this paragraph are those of item 28's three arms. Each of the 3 shared windows adds 20 + 60 + 885 + 60 + 30 = 1055 s to the 8B's step, 6420 s in all; its box is 11400 + 6420 + 120 = 17940 s, 299 min, by the same formula; C0's plan is $6.1673. The 70B's are item 41's: each of its 3 shared windows adds 20 + 60 + 330 + 90 + 30 = 530 s to its step, 4440 s in all, which is also what its re-run's budget check asks for; its box is 8310 + 4440 + 450 = 13200 s, 220 min, by the same formula; C0's plan is $36.96.) A second
re-run is cut by the box, as before. The 70B keeps its 450 s for its cold start's spread
(C7 is planned at the worst, 13.5 min); a first draft cut it to 150 s to keep the 70B's
`plan` at the reaper's tail ($21.05). With 450 s, the 70B's 135 min and a 1200 s lease
(9300 s) are above the tail (9000 s), so its `plan` estimate is $21.75 ($23.87 from
2026-12-11, at $9.24/h, against a tail of $23.10; from §9 item 28, 167 min and a 1200 s lease (11220 s), still above the tail; from §9 item 41, 220 min and a 1200 s lease (14400 s)).
The 8B's C19 already fit under $20; the $5 is what C19 on the 70B needs. P11's gate and
the lost-manager case below are unchanged by it.

**FP8 smoke** (§3 step 3, §9 Q7): `runpod-smoke-fp8`, estimate $0.93, worst case $1.19,
cap $1.25 (`runbook-runpod.md:111`), enforced by `bench plan` and the bench's budget guard.
It runs in the bench account, outside the serving account and its guard, so the serving
files' guard does not see it (until 2026-12-11 the guard, 32.5, was the $35 cap less the
caps of two runs, the smoke and at most one retry). Each run that got a pod is part of
M4's reported spend and of M4-to-date (§3), the failed one too, so it counts against the
cap ($52.50; $35 before 2026-12-11); a run that only waited for stock
and never got a pod (about $0) is not counted (§3 step 3). A run whose pods were all
refused before any engine started is not one of the two runs, but its cost (the bench's
estimate) is part of M4-to-date like any run's (§9 answer 20); it is not held out ahead,
so §3's check before each smoke run keeps the cap (§3, stop rules). Until a run has
happened, its $1.25 cap is held out of M4's open cap (§3: $2.50 before the first run);
since §9 answer 21 that holds after a pass too, while a counted run may still start for a
new 70B release. Refused or
misplaced FP8 smoke pods (the user, typed, read at about 2026-12-11T07:56:21Z, item 3,
exact: "Refused or misplaced FP8 smoke pods: count them in the bench's spend and in my
M4 total, by hand, as you recommended."): each such pod's cost counts in the bench's
spend and in M4's total ($52.50). Before PR #145 merged (2026-12-11T10:33:57Z) neither
counted a pod refused at create by itself: the bench terminated such a pod before it
became a host, so it accrued nothing, and the driver had no input for it. PR #145 adds
both: the bench's refused-pod spend rows (§9 answer 20, "The money") and the driver's
`--fp8-smoke-refused`, which adds the run's cost to M4-to-date. Where the code still does
not count a cost (a persistent volume's own charge, `spent_excludes`; a create whose pod
is not known, `unknown_creates`; C0 refuses both such records), the operator adds it to
both by hand from RunPod's billing (§9 answer 26; the operator's reading of the user's
"by hand"). The recommendation the user's words point to (the operator's, before the
answer): with PR #145 the driver counts them in M4-to-date, and if PR #145 does not
merge, the operator adds them to M4's total by hand.

**Worst case**, at the ratio's prices: the 8B for its whole box ($3.04, one re-run
included), the 70B for its whole box ($18.95, one re-run included), two failed 70B
bootstraps of 1200 s each ($5.62; `max_replacements_per_hour: 1` holds the model after the
second), and the FP8 smoke at its cap ($1.25): **$28.86**; a retried smoke adds up to
$1.25 more ($30.11). With the 8B session of 2026-12-05 already spent (about $1.22, its
C10 and C11 missed, §9 Q10), M4's worst case is **$30.08** ($31.33 with a smoke retry):
$4.92 under the $35 cap the driver enforces (`M4_CAP_USD`; $3.67 with the retry), and above
the ~$25 plan. From 2026-12-11, at the 70B's $9.24/h ceiling: the 70B's box $20.79
(8100 s), two failed 70B bootstraps $6.16 ($3.08 each), so $3.04 + $20.79 + $6.16 +
$1.25 = **$31.24** ($32.49 with a smoke retry); with only the $1.22 of 2026-12-05 spent,
**$32.46** ($33.71). That is not the money actually spent: it leaves out the 8B sessions
of 2026-12-09 and 2026-12-10. With M4 to date as it is, $3.6251 by the driver after
those sessions, the worst case is $3.6251 + $3.04 + $20.79 + $6.16 + $1.25 = **$34.87**,
$0.13 under the $35 cap then in force. With a smoke retry it is $34.87 + $1.25 =
**$36.12**, $1.12 over the $35 cap. The probe pod (cap $2.50, inside M4's $48, §9
answer 19) is also left out of both sums; its spend lands in M4 to date (`m4_probe`), so
with it at its cap the sums are $37.37 and $38.62. The driver refuses to start a step
whose plan would take M4 to date past its cap (C0 and M4's open cap, §3); it does not
stop money already being spent (§6, "Lost manager"). Under the $52.50 cap of 2026-12-11
(§9 Q23) all four sums fit: $17.63, $16.38, $15.13 and $13.88 to spare. The user asked on
2026-12-11 (read at about 06:12:43Z) for one proposal for M4's money as a whole ("the
driver's cap, the monthly guard and my M4 total"); the user's answers to it are §9
answers 23 and 24.
Until
§9 Q10 it was $23.22 ($24.47): the two-path C10 and C11's epochs moved the boxes by 37 and
35 min (+$0.72 and +$4.92). Before the 2026-12-01 decisions it was $19.17 under $20. C19 on
the 70B and C5b moved the 70B's box by 20 min (+$2.81), and the smoke adds $1.25. The $5
was approved for C19; the smoke and C5b fit in the same $25, and the raise to $35 is retry
headroom, not planned spend.

**A slow-download failure** (§3 stop rules, §9 Q9). `serve_engine.sh` measures the
download's rate at the end of every 120 s window from the second on (the larger of the
window's and the attempt's average); when, at that rate, the bytes left (of the
registry's `hf.size_bytes`, 72.7 GB for the 70B FP8) need more than 5/4 of the time to
its deadline less 60 s, it restarts the download once on the other transport and then
fails the start with the measured and needed rates. A 70B pod on a ~6 MB/s host then
fails about 8 min into `serve_engine` (two windows, the restart, two more), about 9-17
min after its create with the image pull: about $1.15-2.40 at the ratio's price instead
of $2.55-2.81 for the full 1200 s (from 2026-12-11, at $8.80-9.24/h: about $1.32-2.62
instead of $2.93-3.08). The worst case above still prices each of the two
failed bootstraps at 1200 s ($5.62; $6.16 from 2026-12-11), and it stays the upper bound: a failure of another
kind costs that, and so does a download somewhat short of the needed rate, which the
5/4 deliberately leaves to run and which then fails at the deadline. A re-run after
such a failure (§3) spends from the same cap under the same rules: $52.50 since
2026-12-11, also the user's total for all of M4 (§9 Q23); before it, $35 within the
user's $48 (§9 Q11).

**Bounds.** The guard refuses a create when month-to-date + listed $/h × `lease_ttl_s` > cap
(`spend.py:56-61`, `manager.py:1099-1110`); at 1200 s it reserves $0.36 (8B) and $2.93
(70B; $2.66 before 2026-12-11). It reserves the listed GPU price only, without disk (`manager.py:1100`), while the
row's cost adds disk (`manager.py:1304-1306`), so a lost manager costs at most one lease at
the row's price ($0.39 / $3.08 at the ratio; $2.81 before 2026-12-11). The guard counts this database's rows in this
UTC month (`spend.py:33-36`) and cannot see the FP8 smoke. C0 and the probe need the
file's `monthly_cap_usd` to be exactly $29.50 (§9 Q24) and at most $29.50 minus M4's
`serving_pods` spend in earlier UTC months. In a later month than M4's first, after M4
spend in an earlier month, both cannot hold, so C0 and the probe refuse until a code
change (the owner's yes) sets a new guard. (Before 2026-12-11 the file had to be at most
32.5 minus that spend.) The driver's own rule (§3) uses
M4-to-date, the smoke runs included, and counts each create for at least the reaper's
tail (2.5 h, "Lost manager" below). Stop and report before any step that could cross
the cap ($52.50; $35 before 2026-12-11); the driver's `plan` exits 3 instead of starting it, never a higher cap. `plan`
counts the session for its box and a lease, but at least the reaper's tail. Since §9 Q10
both boxes and a lease (8B 299 + 20 min, $6.1673, and 193.5 + 20 min, $4.1277 until §9 item
37; 70B 220 + 20 min, $36.96, and 167 + 20 min, $28.798 until §9 item 41, $21.75 before
2026-12-11) are above the tail ($2.90 and $23.10, $21.05 before 2026-12-11), so the box sets a full session's estimate and a shorter
selection lowers it, never below the tail. An exit 3 means stop and go to the user. M5's
serving file carries M5's own cap.

**Lost manager before the container starts.** The lease is enforced by `serve_start.sh`'s
watchdog inside the container (`serve_start.sh:58-75`). If the manager or the box is lost
while a pod still pulls the image, nothing on the pod ends it. The serving reaper then
reaps it once it is 2 h old with no lease record (`runpod_reaper_lambda.py`, `SERVING_MIN_AGE` and `LEASE_STALE_AFTER`) on its
15-minute schedule (`reaper_serving.tf:57`), so the first run that may reap it comes up to
2.25 h after the create. A failed run is not retried (`reaper_serving.tf:51`,
`maximum_retry_attempts = 0`): a listing oddity, a call timeout or a Lambda timeout makes
the run raise, and the next scheduled run is the retry. The bound counts one failed run:
up to 2.5 h × $9.24, $23.10 on the 70B, which crosses the $52.50 cap after more than
$29.40 of earlier spend (before 2026-12-11, with the $35 cap: 2.5 h × $8.42, $21.05,
and $13.95). Two failed runs in a row are outside it: P1a (reaper errors) reports any
failed run, and after a second the operator terminates the pod by hand. Until 2026-12-04
the bound
for this case was the account balance, held at most at M4's open cap (§3), so M4 as a
whole, the smoke runs included, still ended at or under $35. Since the user's decision of
2026-12-04 (§9 Q8, P5) the balance may be up to $50 and no longer bounds it, so the
driver does (CLAUDE.md: stop before a run that could cross a cap): its per-step rule and
`plan` count each create the driver starts (the wake, the 8B's C6 replacement) for at
least this 2.5 h (§3, "Before each step"; `REAPER_TAIL_S`), so no such create starts
that this case could take past the cap. Two kinds of create stay outside that rule,
because the manager starts them on its own and the driver does not price them:

- *A second create after a failed bootstrap.* The driver ends the session (§3), but a
  second create the manager started anyway is not a driver step.
- *A replacement after a ready pod is lost mid-session* (`pod_lost`). The trickle keeps
  the wake alive, and the manager replaces the pod (`max_replacements_per_hour: 1`,
  within its guard). The driver priced the lost pod for its step and a lease, not the
  replacement's tail.

Since 2026-12-11 the guard bounds one such case (§9 Q24). The manager's create passes
only while the month-to-date count + its reservation (the listed price × 1200 s: $2.9267
on the 70B, $0.3633 on the 8B) is at most $29.50. If the manager is then lost before the
new pod reaches `ssh_online`, the reaper's tail adds at most $23.10 (70B) or $2.90 (8B).
So the month's serving spend ends at most at $29.50 − $2.9267 + $23.10 = **$49.67** on
the 70B ($32.04 on the 8B), and RunPod's bill at most at $49.92 if it bills 0.5% above
the count (C18's limit): inside the $50 balance. With the smoke runs on the bench
account (at most $2.50), M4 ends at most at $52.17, inside the $52.50. A run whose pods
were all refused before any engine started (§9 answer 20) is not one of those two runs
and has no count limit of its own, and its cost is on top: with refused runs costing R in
all, M4 ends at most at $52.17 + R. The check before each FP8 smoke run (§3) keeps
M4-to-date + $1.25 × r within the cap when each smoke run starts, but the guard does not
see the bench account, so it does not lower this bound (the operator's reading, written
when PR #150 took in PR #145; no new limit). In December the
month-to-date count is M4's serving spend: the serving account billed no pod from
2026-11-10 until M4's start on 2026-12-05. This bound holds only while all of M4's serving
spend is in one UTC month (the guard counts only this month, `spend.py:33-36`; a create
after midnight UTC sees the new month's count only); the user's calendar of 2026-12-11
(§3, "The calendar"; every M4 pod gone before 2027-01-01 00:00Z) plans M4 inside December.
(Before 2026-12-11, under the 32.5
guard, the $35 cap, the $7.98 row and an $8.42/h ceiling: on the 70B a wake at the
highest M4-to-date the driver allowed, $13.95, one failed bootstrap, $2.81, and the
second pod's tail, $21.05, gave **$37.81**, $2.81 over $35; a lost replacement could add
its whole tail over the cap, $21.05; on the 8B $0.39 over, $35.39 with both smoke runs.)

Two such cases in one month, or two failed reaper runs in a row, are outside that
bound. The backstop for them is the serving balance (at most $50 for all of M4, P5's no
top-up) plus the smoke runs on the bench account (at most $2.50): M4 ends at **$52.50**
at most, if RunPod stops the pods at a $0 balance (not known; nothing has measured it).
Each case needs two events, a failed bootstrap or a lost ready pod, then the
manager or the box lost before the new pod's container starts. The guards against it
are P11, a C0 gate before the 70B session, and the operator, who watches the RunPod
console during the 70B session and terminates by hand any pod not yet at `ssh_online`
if the box is lost. If it happens anyway, record it and report it with the session's
results; up to the $50 balance it is not by itself a reason to stop M4 (the user's answer
of 2026-12-04, §9 Q8, and CLAUDE.md's M4 exception). The driver's rules still hold: once
M4-to-date is above its cap ($52.50; $35 before 2026-12-11), its per-step rule and `plan` refuse any further step that keeps or creates a pod, and going
on past that needs the user's yes. An overrun from any other cause (a create the driver
started) is outside that answer: stop and report to the user.

**AWS side** (Q1's yes, given 2026-12-01; route (b) for Q2): three secret containers,
`poolmgr-runpod-key` (P6), `poolmgr-ssh` (P7) and `poolmgr-lease-writer` (P9, the lease
writer's key): $1.20 a month; the lease writer IAM user (free); the site keys and the
reaper's Lambda runs (free tier). The reaper and P1 alarms stay live after M4 (Q1). This
is AWS spend under Q1's yes and the monthly budget alarm ($75; $108 with the c8g.large
box, M3 spec §14), not under M4's cap ($52.50 since 2026-12-11, §9 Q23), which
covers RunPod. Per use, up to 2026-12-10: the t4g.medium runs in unlimited mode
(no `credit_specification`, `ec2.tf`), so C10's sustained CPU may bill surplus credits at
$0.04 per vCPU-hour, under $0.10 for M4. Since 2026-12-10 the box is a c8g.large (§9
answer 19), at about $33.69 a month more by list price (an estimate). Box egress to the
pods (request bodies): cents.
The operator records `CPUCreditBalance` and the box's `NetworkOut` at C0 and after C10.

## 7. Driver: `loom-m4-acceptance`

New module `services/devstack/src/loom_devstack/m4_acceptance.py`, script entry in
`services/devstack/pyproject.toml`. Built like `loom-m3-acceptance`: box mode in the
one-shot `acceptance` service, an `--external` mode on the operator's laptop, `--only`,
MANUAL steps that poll up to `--manual-timeout-s` (300 in paid sessions), a JSON report.

```
loom-m4-acceptance plan --phase 8b|70b       # estimate vs the open cap (§3, §6); exit 3 = refused
loom-m4-acceptance plan --phase 70b --before-fp8-smoke [--fp8-smoke-record <path> ...] \
    [--fp8-smoke-refused <path> ...]         # before each FP8 smoke run (§3); exit 3 = stop
loom-m4-acceptance rehearse                  # mode m3, mock backend, free (§3 step 1)
loom-m4-acceptance run --phase 8b --other-ip <ip> --c3-csr <base64> [--only c1,c4] [--json <path>]
loom-m4-acceptance run --phase 70b --other-ip <ip> --c3-csr <base64> \
    --fp8-smoke-record <run-record.json> [--fp8-smoke-refused <path>] \
    [--only ...] [--json <path>]
loom-m4-acceptance teardown-money            # C18's money step, in the M4 mode (§9 Q17)
loom-m4-acceptance teardown                  # C18 in mode m3, after the switch
loom-m4-acceptance c18-look --phase 8b|70b|teardown [--kind look|late]
    # C18's later console look (§9 Q16, Q17); --kind late: the work's late re-read (teardown)
loom-m4-acceptance record-deposit --usd <amount> --at <ISO time> --stated-by <who> [--words <text>]
    # the new work: keep one deposit to the serving account (§6, "Deposits"; never spends)
# laptop, C3: print its public IPv4, make a key in <dir> (0600) and print its CSR
loom-m4-acceptance --external --c3-prepare --c3-dir <dir>
# laptop, C3: check the certificate, probe, delete the key and the certificate
loom-m4-acceptance --external --c3-dir <dir> --pod <ip>:<port> --server-name <pod id> \
    --client-cert <base64>
```

Each session needs its own `--c3-prepare` (a fresh key and CSR): the laptop deletes the key
after the probe. `--fp8-smoke-record` takes the bench's `run-record.json` of each counted
FP8 smoke run that got a pod, the failed one too (at most two counted; a run whose record
shows it got no pod is taken but not counted, §3 step 3): the driver reads the run's id,
cost, commit, times and pass from it (§9 answer 21) and keeps it in `m4-start.json`, a
failed C0 too. `--fp8-smoke` and `--fp8-smoke-usd` come in pairs, one pair per
counted run the bench wrote no record for; such a run counts in the money, lets no
further counted run start, and (with no recorded start time) cannot be matched to the
start the check allowed, so C0 refuses until the owner decides; it never replaces a run
already kept from a bench record. `--fp8-smoke-refused` takes the bench's
`refused-before-engine.json` of a run whose pods were all refused before any engine
started, once per such run: its cost counts in M4-to-date, and it is not one of the two
(§9 answer 20). Such a run is given only by that file: its `run-record.json` given with
`--fp8-smoke-record` is a usage error, so the order the two records come in cannot make it
counted. A record that is not the bench's, not of `runpod-smoke-fp8`, or does not
say that no engine started is a usage error.

**Exit codes** (§9 Q11). 0: every item of the phase PASS (C15 on the 70B is the one
planned `N/A`) and no stop rule fired; 1: an item failed or a stop rule fired (a signal
stop included); 2: a usage error; 3: `plan` refused; 4: incomplete, nothing failed but an
item is NOT RUN (a MANUAL step's timeout, C19 left mid-rollover, C3 without the other-IP
host's report), PENDING (C18 before its console look, or the teardown's before its late
re-read, §9 Q16, Q17), an unplanned `N/A`, or missing (an `--only` run): never a pass; 6 (`EXIT_INCONCLUSIVE`, from §9 item 30): nothing failed, no stop rule fired and C10 is INCONCLUSIVE (decided before 4, so a session with C10 INCONCLUSIVE and C18 PENDING exits 6): never a pass and never a FAIL. An INCONCLUSIVE item counts as complete in the report, never as passed (`complete`, `passed`); the report also records `inconclusive`.
A session stopped right after the wake with no cgroup counter (`no_cgroup_counter`, §3 stop
rules) exits 4, whatever its C0 and C7 recorded: NOT RUN, never a pass and never a FAIL (§9
item 29). It exits 1 instead when the stop's own cleanup failed (`d_stop_problems`: its C18
FAIL or NOT RUN, or no C18 recorded at all; the run ended as another stop, such as a signal
during the save just before the D stop; pods still live after the stop; or the pod rows
unreadable at its end) or its report is not on disk in the acceptance directory: still NOT
RUN for every item, but not a restart; the operator reads the report first. `run` also
exits 1, writing nothing, when its report path already holds a D-stopped report
(`holds_d_stop`): writing over it would lose that stop from the two-in-a-row count (§3 stop
rules); move it aside first, as `loom-deploy acceptance` does. The trial pod's `probe` exits 1 on any stop, this one included
(`exit_reason` `no_cgroup_counter`). The
report records `passed`, `complete`, `not_run`, `pending` and `missing`. `c18-look` exits
with the report's code after the look (2 when its C18 cannot take it);
`loom-deploy acceptance --driver m4 -- c18-look --phase P [--kind late]` runs it in any
mode and keeps each look's record in `m4-c18-look-P.json` (`m4-c18-look-teardown-late.json`
for the late re-read). `loom-deploy` runs `teardown-money` only in an m4 mode (§9 Q17).
`teardown` in an m4 mode exits 1 by design (C18 checks the mode m3): run it again after
`loom-deploy apply --serving m3`.

**C10's rule labels.** Each C10 attempt in the report has `rules`, one label per rule:
"pass", "miss", "invalid", or in the rehearsal one of the labels below. In `rules`, a
check that was not made or not gated never says "pass". In the rehearsal (no Lab), (a)
and (c) with no miss and no invalid input read "not measured: no bare arm (errors within 1%)": only their error rates were checked. (b) with no invalid input reads
"recorded, not gated" (`gates.b` keeps its value, bound, `pass` and `gated: false`), or,
until §9 item 37, "not recorded: no TTFT on a path (not gated)" when a path had no TTFT and
`gates.b` was absent (since then `gates.b` is always there, and such a (b) is not run,
below). c2 (§9 Q14) is labelled as (b) in the rehearsal ("recorded, not gated"), and
anywhere it could not be computed "not run: per-request data missing or not joined (never
a pass)". This "not measured" is a rule's label, not C10's "not measured" outcome (§4).
Labels only: the verdict, the exit code and the gates are as before, and a paid
session's labels are unchanged (`m4_c10_judge.rule_labels`; PLAN.md, Decisions, "C10
rehearsal labels (2026-12-08)"). That was 2026-12-08. Since §9 item 37 (2026-12-24), a (b)
that was not run reads "not run: no complete set of shared windows (never a pass)", in a paid
session and in the rehearsal, with its reasons in `gates.b.not_run` (a phase with no shared
set always does: the 70B until §9 item 41).

**No `verdict` command since 2026-12-21** (the owner's answer "Delete it (Recommended)",
§9 item 33): the driver and `loom-deploy` no longer have it (`loom-deploy acceptance
--driver m4 -- verdict` is refused before anything is moved aside). M4's verdict ran on
2026-12-16 ("M4 FAILED (exit 1)"; `m4-verdict.json` and its sha256 are in
[phase1-m4-acceptance.md](phase1-m4-acceptance.md)), and only release ac675c6's code
reproduces it. The new work has no verdict command: what passes it as a whole was to be
decided later, with the 70B track (the owner's answer "Later, with the 70B track
(Recommended)"), and is decided since 2026-12-24 (§9 item 40; no command is added);
each session's own report and exit code still judge every item. The paragraph below
describes M4's verdict as release ac675c6 built it (history).

**M4's verdict.** M4 passes only when `loom-m4-acceptance verdict` exits 0 (`loom-deploy
acceptance --driver m4 -- verdict`, any serving mode; report `m4-verdict.json`, quoted in
the acceptance record). It reads only the reports: `m4-rehearse.json` (`check_rehearsal`),
`m4-8b.json` and `m4-70b.json` (each recomputed from its items, its C5b cut under 6 MB
from the gateway's log; the 70B's own report is re-checked, not only the 8B's before the
70B), all of one release, the last `m4-teardown.json` (C18 PASS in mode m3, its C18 checked
after both sessions' own C18, and its balance window starting at `m4-start.json`'s
baseline: a teardown run before the 70B, or left from an earlier attempt, is no evidence of
the last one, exit 4; its C18 holds the money step's record and a passed late re-read made
at least 25 h after the last pod was gone, §9 Q17, else exit 4), and `m4-start.json` (M4's start, a passed FP8 smoke run). Exit 0
passed, 1 failed, 4 incomplete, 6 nothing failed and an 8B or 70B report's C10 is INCONCLUSIVE (§9 item 30; decided before 4; it prints `M4 NOT PASSED: C10 INCONCLUSIVE (exit 6)` and records `inconclusive`; a D-stopped report's items are not counted; the session check lists it as incomplete (`rerun the session`), and the 70B refuses after an 8B whose C10 is INCONCLUSIVE). Each report must be of one release: a session kept under the user's B8 (§9 item 30) is of the release it came from, which this check does not yet accept (not built). A report stopped by D (`stop.reason` `no_cgroup_counter`, or a
saved `cgroup_check` stop record) is incomplete (exit 4) whatever its items recorded, never a
pass and never a FAIL (§9 item 29). It records the deploy's current release beside the reports' (a later apply
does not fail it).

Run through `loom-deploy acceptance --driver m4 -- run --phase 8b ...` (P12). It starts the
container detached and follows its log, so a dropped SSM session ends only the follow, not
the driver; the driver handles SIGHUP like SIGTERM (§3). `run` calls `plan` first and
refuses on exit 3. Reports go to `/var/lib/loom/acceptance/m4-<phase>.json`;
`docs/phase1-m4-acceptance.md` is written from them, like
[phase1-m3-acceptance.md](phase1-m3-acceptance.md).

**Secrets.** The `acceptance` container has the docker socket and no AWS credentials or
RunPod key. Anything that needs the manager's key, SSH key, client certificate or a pod
token runs as a stdin-piped stdlib script in the poolmgr container (the `pod_tool`
pattern, `acceptance.py:470-473`): SSH with the manager's key and per-pod `known_hosts`,
mTLS to the proxy with the token in a 0600 temp file (`acceptance.py:1514-1545`), and
`RunpodApi`. C15's clock offset (`m4_pod_checks pod-clock`: one SSH session, six
request/answer rounds, `date +%s.%N` on the pod) runs the same way. C3's signing script runs the same way, with the pod CA (§4, "C3's throwaway
certificate"). No secret goes in argv, `docker inspect` output, the report or stdout; the
pool hash is never printed. C3's CSR and certificate are public and may; the laptop's
key never leaves the laptop.

**Reused.** `acceptance.py`: `Stack`, `Report`, `ItemResult`, `check`, `Db`
(`raise_limits`), `ensure_ready` (with the failed-row stop, §3), `stop_model` (with the
630 s fallback, §3), `wait_replaced`, `sdk_chat`, `sdk_completion`, `canary`, `check_rows`,
`wait_posted`, item a's abort and item d's probe. `m2_acceptance.py`: `_tenant`,
`pod_kill_replaced` (longer stream, C6). `m3_acceptance.py`: `public_stack`, `tls_verify`,
`metric_value`, `wait_for`, MANUAL steps, `--external`, m3-i. Bench: `RunpodApi`,
`runpod_ssh`, `metrics/gpu.py`, `loadgen/arrivals.poisson`, `loadgen/native.run_open_loop`
(it passes no API key today, `native.py:36-58`: the open-loop mode adds one, P12), the
workload profiles and `summarize_run`.

**Tests.** Offline, against fakes (`FakeRunpod`, a fake exec) and the local backend; fast
and deterministic for CI's flake check. No test calls RunPod.

**Layout (PR #39, branch `m4-driver`).** `m4_acceptance.py` holds the CLI, `plan`, C0, the step
order (`STEPS`), `--only` (`select_items`, `DEPENDS`), the session runner, the signal
handlers and the report. `m4_session.py` holds the contract the items follow:
`SessionCtx` with the stop rules as methods (`checkpoint`, `sleep`, `wait_ready`,
`stop_and_wait`, `require_budget`, `manual`), `PoolmgrExec` (the `loom-poolmgr` CLI and
stdin-piped scripts, data in the program text, never in argv), `Trickle`, the budget
arithmetic, and the cap: `M4_CAP_USD` is $52.50, the user's answer of 2026-12-11 (§9
Q23; it was $35, CLAUDE.md's standing approval as the user raised it on 2026-12-01), and
the open cap is the rule of PR #37: $52.50 − M4-to-date − $1.25 × r, r the counted FP8
smoke runs not yet used (2 before the first, so $50.00; `MAX_SMOKE_RUNS`; a pass no
longer sets r to 0, §9 answer 21), with the cost of every run that got a pod in
M4-to-date; `SERVING_GUARD_USD` is $29.50 (§9 Q24), and the serving files'
`monthly_cap_usd` must equal it and be at most it less M4's spend in earlier months (M4's
rule; both committed files now hold the new work's `TRACK_GUARD_USD`, $50.00: the 8B's since
§9 item 35, the 70B's since item 39).
`SERVING_BALANCE_MAX_USD` is $50, the most C0's MANUAL half accepts for the serving
balance (P5, §9 Q8); the least is the session's `plan` estimate. `REAPER_TAIL_S` (2.5 h:
the reaper's `SERVING_MIN_AGE`, imported from `runpod_reaper_lambda.py`, and two runs of
its 15-minute schedule, `REAPER_FAILED_RUNS_COVERED` = 1) is the least a create counts
for, in `step_need_micros` and `plan` (§6, "Lost manager").
`m4_pod_ops.py` is piped into the poolmgr container (`RunpodApi.list_pods`,
`terminate_pod`, C0's prerequisite booleans, and `lease-check`, the lease writer check of
`infra/aws/platform/README.md`; it prints the caller as `user/loom-poolmgr-lease-writer`,
never the account id). The items are in `m4_items_tls.py` (C1, C2,
C3 and its `--external` side, C17), `m4_items_usage.py` (C4's window, C5a, C5b, C6, C15),
`m4_items_pod.py` (C7, C9, C12, C13, C14 and its renewal half, C16), `m4_c18.py` (C18,
C0's settled balance and `c18-look`; its RunPod reads are the piped `m4_billing_ops.py`,
the balance and `/v2/billing/pods` with the manager's key, numbers as RunPod's exact text) and
`m4_items_load.py` (C8, C10, C11, C19; C10's verdict is `m4_c10_judge.py`, pure functions
of what an attempt measured). Three more scripts are piped into the poolmgr
container, so the CA key, the client certificate, the SSH key, the pod tokens and the
lease writer's credentials stay in it: `m4_tls_ops.py` (C1-C3, C17: TLS probes, the CSR
signing, the proxy log read over SSH from a byte offset) and `m4_pod_checks.py` (C9, C12-C14,
C16, C18: SSH to the pod with the pinned known_hosts, the proxy's and the manager's
metrics, the lease record and prefix, RunPod's GPU runtime) and `m4_c10_direct.py` (C10's
load client, both paths since §9 Q14, and both at once in a shared window since §9 item 37:
a repetition or a shared window, the preflights, and the stop: the
driver runs it on any exit during a repetition, a signal, the time box or a failed exec,
since killing `docker exec` would leave the generator running; it also stops at its own
deadline and on a stop marker, and signals only a process whose command line holds its
run id; on the gateway path the driver runs the same program as its own child process); `m4_items_usage.py` and
`m4_items_load.py` pipe their own small scripts (engine counters, lease record, the
overhead probe, TCP connects, the pod's certificate). `SessionCtx.shared` keys beyond
`m4_session`'s list: `c1_stream_usage` (C1 -> C4), `c10_rtt` (C10 -> C8),
`c10_direct_rtt` (C10 -> C8: the direct path's raw min_rtt per window; `c10_windows` holds
both paths' windows and the shared ones, for C9; the shared windows' RTTs are in neither RTT
list), `c10_gateway_load_end` (when the last gateway load request ended, for the 65 s wait),
`c10_requests`, `c10_timeline` and `c10_oop_values` (C10's
own: the per-request rows, the docker-stats timeline and c2's values, for its records
file),
`pod_engine_log_bytes` (C13 -> C12). C6 on the 70B sends `loom-poolmgr stop` once the
manager has detected the loss (and on every exit path), not as soon as the stream ends as
§4's table says: a stop drains the ready pod (`manager.py` `_admin_remove`), and a drained
pod found gone records no `pod_lost` (`_lost` sets it only for a ready pod), so the
earlier stop would fail C6's own pass rule. MANUAL steps are answered by a JSON object the
operator writes to `/var/lib/loom/acceptance/manual/<phase>-<step>.json` on the box.
What `loom-deploy acceptance --driver m4` (P12) gives the driver: `--domain`,
`--release`, `--elastic-ip`, a copy of `release.json` in the acceptance directory; the
Lab CSVs at their repository paths under `/app` in the image; the request sets (P13) with
`requests/manifest.json` mapping each file name to its sha256, `requests/sets.json`
(`loom-m4-requests/1`, each phase's file, size, window and repetitions; under `shared` the
same for the shared windows' traces, with the assignment's name and each trace's path-list
sha256, §9 items 37 and 41), `<workload>-<phase>.jsonl` and
`<workload>-<phase>-shared.jsonl`. `--gateway-url` replaces `https://api.<domain>/v1` (refused by
`run`); a rehearsal on the dev stack is `rehearse --local` (below). Test fakes:
`services/devstack/tests/devstack_m4_driver_kit.py`, and C10's
`services/devstack/tests/devstack_m4_c10_kit.py`.

**As built, beyond §3 and §4's text** (review of branch `m4-driver`):

- C0 of a paid session also refuses: no `m4-rehearse.json` for this release, or one with
  an item not PASS (recomputed from its items; no exception, §9 Q11), its C5b cut not
  under 6 MB from the gateway's log, stopped, a local one (below), or one whose
  `session.gateway_url` is not `https://api.<domain>/v1` (`rehearse` refuses
  `--gateway-url` without `--local`); the C5b gate off (no paid session runs without
  C5b); before the 70B, no `m4-8b.json` of this release, of the 8B phase and model, with
  every 8B item PASS and its cut under 6 MB (any NOT RUN, such as C19 mid-rollover,
  blocks the 70B: rerun the 8B session), or no `started_at` in `m4-start.json`; a request set C10 would refuse (its workload, the
  Lab's 3 repetitions, §5's window, the Lab row's rate: `m4_items_load.check_load_inputs`,
  free, so it fails before a pod exists, not after ~30 min of one); request sets built
  from another commit than the release (`sets.json`'s `source_commit`; C0 checks the sets
  with `m4_requests.verify`, C10 reads them with `m4_requests.load_set`); for the 8B no
  shared set, or one that does not verify (§9 item 37; C10 reads it with
  `m4_requests.load_shared_set`); no `--elastic-ip`.
  `run` refuses `--manual-timeout-s` over 300 (the steps' planned lengths assume it).
- One driver at a time: `run`, `teardown-money`, `teardown` and `c18-look` take an exclusive, non-blocking `flock` on
  `/var/lib/loom/acceptance/m4.lock`. A second `run` after a dropped SSM session would
  otherwise stop the first session's model and terminate its pod. `loom-deploy
  acceptance --driver m4` refuses the dev stack's options after `--` (`--local`,
  `--acceptance-dir`, `--gateway-url`: they move the lock and `m4-start.json`, or skip
  the public URL), and `rehearse --local` stops leftover pods before C0 only when the
  poolmgr runs mock pods and the serving file is not RunPod's.
- The AWS account id is never printed or recorded: every failed script's stderr, item
  note and stop detail passes through `m4_session.redact` (an ARN becomes its resource
  part, any other 12-digit run `<account>`), and the scripts that call S3 or STS report
  an error code or exception type, never botocore's message (it names the caller's ARN
  and the bucket `loom-platform-leases-<account id>`). The lease record's existence comes
  from a list of its exact key: the writer's `ListBucket` is conditional on `s3:prefix`,
  so a get of a missing key may answer 403 rather than 404.
- The exit path stops models only once the session has begun its steps (`ctx.woke`): a
  refused C0 stops nothing (a live row it found is someone else's; `teardown` handles
  it). It saves the report right after the stop.
- `wait_ready` takes the `serving_pods` ids from before the wake request (`before=`): the
  gateway publishes the wake before it answers 503, and the manager inserts the
  `creating` row at once (`manager.py:584-588, 1115-1121`).
- The stop path: the trickle's flag, `docker start` of the poolmgr container (C15 may have
  left it stopped), the wake deleted and `loom-poolmgr stop`, then the join of a trickle
  request in flight and the stop again. A `serving_pods` read that fails is unknown, not
  "none left" (a fresh connection, polling to the deadline); the 630 s fallback
  terminates every `loom-serve-` pod RunPod lists as not TERMINATED and every live row's
  pod id, so a row with no pod id yet is covered.
- **Stop grace.** `loom-deploy acceptance --driver m4` stops the container with a 720 s
  grace (`M4_STOP_TIMEOUT_S`, PR #38). On a signal stop the
  driver's exit path fits it: at most `drain_max_s` + 2 × `reconcile_every_s` (630 s)
  to the fallback terminate, then `SIGNAL_SETTLE_S` (45 s) for the rows, the report saved,
  the tenant revoked; C18 is recorded NOT RUN and left to `loom-m4-acceptance
  teardown-money` (in the same mode) and `teardown`.
  A signal stop is a stop: the session exits 1 and does not pass. Only the first signal
  raises; later ones are recorded and never interrupt a cleanup.
- C7 not PASS with no ready replica ends the session (`error`): every later item's
  requests would wake the model outside `wait_ready`'s rules.
- C5's arithmetic and the cut's log line are M1's helpers from PR #35
  (`acceptance.residual_bound`, `mean_interval`, `engine_prompt_tokens`, `cut_log_fields`),
  not copies.
- **Local rehearsal** (`loom-m4-acceptance rehearse --local`, `loom_devstack/m4_local.py`):
  the rehearsal's items (C0, C7, C1, C4, C5a, C5b, C11 with its rotations, C10's
  preflights, its one pair at the 8B's rate and window and its one shared window on the
  mock's C10 shape (§5), C18's mock half)
  through the same runner on the dev compose stack, run from a checkout like
  `loom-m1-acceptance`: its URLs and database from the `LOOM_*_PORT` variables and
  `COMPOSE_PROJECT_NAME`, the published gateway port for C5 and C10 (Docker's NAT, no
  Caddy), no `release.json`, the local provider under `LOOM_ENV=dev` accepted for the mock
  backend, other orgs' keys noted, mock pods an earlier run left stopped first, and a
  stand-in 8B request set (its shared traces included) built with `m4_requests.build` from
  the repository on a
  generated ShareGPT-format file and the bench's `SimpleTokenizer` when `--requests-dir`
  holds none. Reports go to `results/m4-acceptance/` (or `--json`) and say
  `session.local: true`; a paid C0 refuses them, so only the box's rehearsal (§3 step 1)
  gates C5b. First run 2026-12-01 (WSL, a second dev stack next to the user's): passed in
  232 s, the slow reader cut at 3.15-3.32 MB received (gateway log; billed × mean chunk
  bytes within 2%), so under the 6 MB gate; the driver's peak RSS 246 MB. `run` has no
  `--local`. CI runs it on its own freshly built stack, as leg `m4-rehearsal` of job
  `acceptance-suite` (in parallel with M1's and M2's legs); job `acceptance` fails unless
  every leg passed.

## 8. What stays manual

- C3 on the other-IP host (the operator EC2 instance `loom-m4-operator`, or a laptop):
  before each session `--external --c3-prepare` (its IP, a fresh key and the CSR, passed
  to the box run as `--other-ip` and `--c3-csr`); during C10 the probe with the
  certificate the box run prints; its JSON report is handed to the box run (written to
  `manual/<phase>-c3.json` while it waits, required: without it C3 is NOT RUN) and goes
  into the results note.
- C0's no top-up since the $50 funding (P5), and auto-pay and auto-reload check (the
  balance itself the driver reads, settled, §9 Q16), and before the 70B that P11 is live and the FP8 smoke
  passed; watching the RunPod console during the 70B session, and terminating by hand
  any pod not yet at `ssh_online` if the box is lost (§6, "Lost manager").
- The FP8 smoke (§3 step 3): `bench plan`, then `bench run` of `runpod-smoke-fp8` on the
  release's commit with a clean tree, from the operator's machine with the bench account,
  and its checks per [runbook-runpod.md](runbook-runpod.md), "Smoke test". It runs in US
  datacenters only; a run that got no pod is not one of its two runs (§9 Q9).
- C18's volume check, reaper dry-run invoke and P1a/P1b at the stop (operator's
  credentials and console), and later its console look at the billing page, once the
  money half has settled (`c18-look`, §9 Q17, D8): the hourly rows the page listed, with
  each Total as shown, and whether a data-transfer line is there; for the teardown also
  M4's late re-read, at least 25 h after the last pod (`c18-look --kind late`). The
  look may be the operator's own read of the console in the user's Chrome (the user,
  2026-12-09, §9 Q17); the record says who looked. The balance and RunPod's per-pod bill
  are read by the driver; the lease prefix is listed by the driver from the poolmgr
  container with the lease writer's `ListBucket` (P9).
- `CPUCreditBalance` and `NetworkOut` at C0 and after C10.
- Revoking other orgs' API keys before the first session.
- A glance at RunPod's console log for each pod (PID 1's stdout should hold only
  `serve_start` lines), noted in the report.
- Acknowledging H1 during C15.
- C19's runbook steps in both sessions, step 0 (a new CA) before each.
- Before any of it (the cap's change of `CLAUDE.md:62`, §6, is on `main`: PR #37): running the apply and the
  `images` dispatch under the user's yes (Q1, given 2026-12-01), creating the lease writer's key (P9), creating and funding the serving
  account and its two keys (P5).

## 9. Open questions for the user

**Answered by the user, 2026-12-01** (1-7), with a decision (8) and answers (9) of
2026-12-04, decisions (10, 11) of 2026-12-05, a decision (12) of 2026-12-06,
decisions (13 to 17) of 2026-12-09, records (18, 19) of 2026-12-10 and decisions (20 to
26) of 2026-12-11 added, and applied
to §1-§8 above. The answers are the record; the questions as first asked follow them (8,
10 and 11 were the user's own decisions, not questions; 12 was asked in
[m4-1-ca-rollover-spec.md](m4-1-ca-rollover-spec.md) and 13 to 17 in the question form,
so they are not in that list; 18 and 19 are records, not questions; 20 to 26 are the
user's typed decisions and question-form answers, each quoted with its question there; 20
and 21 came with PR #145, 22 to 26 with PR #150). Answer 3 was changed
by decision 11. Answer 13's "no separate diagnostic pod run" was changed by the user's
answer recorded in 19 (2026-12-10: the probe pod).

1. Yes: one yes for M4's `terraform apply` and `images` dispatch; the reaper and P1
   alarms stay live after M4.
2. (b): the narrow IAM user, its key in Secrets Manager container `poolmgr-lease-writer`.
3. Accepted as written. **Changed 2026-12-05: "A miss is a fail."** (the user, decision
   11). The re-run once after a miss (best of two) is gone: a valid miss fails C10 at
   once. Only an attempt made invalid by the test client or a missing measurement is
   re-run, once (§5, §9 Q11); if both attempts are invalid C10 is "not measured", a
   failure. PR #73's first version kept the re-run once after a miss; this removes it. (From 2026-12-14 a C10 miss smaller than the run's own noise is INCONCLUSIVE, not a FAIL: §9 item 30.)
4. **Changed: bill what the engine generated.** On a client abort a slow-reading client
   that hangs up must not get the tokens the engine ran ahead with for free ("less holes
   in our billing that can be abused"). As first recorded: "billed completion tokens are
   the engine's counter delta, not what the client saw". That wording cannot be enforced
   literally: the counter is pod-wide, and after the gateway closes the upstream vLLM
   aborts the request without a final usage chunk. The enforceable rule, built on branch
   `m4-abort-billing` (P15): **a stream is billed what the gateway received from the
   engine.** The gateway reads the upstream independently of the client into a backlog of
   at most 256 KiB and never pauses while the upstream is open; a client too far behind is
   cut (`client_too_slow`), which closes the upstream and stops the engine; every end other
   than the client receiving `[DONE]` bills the prompt plus, per choice, the highest running
   count received (the engine's final usage if it arrived). Unbilled is only what the
   engine made after the last event the gateway received: at most n × decode rate ×
   (gateway-to-pod RTT + about one engine step), which the client cannot enlarge; C5
   checks it against a 0.5 s budget. Non-streaming requests and C6 are unchanged. This
   changes contracts §9, `loom_platform`, the gateway and their tests, and M1's abort
   check, in one change. The user is told of the rewording with this spec.
5. **Changed: C19 on both models.** The user approved up to $5 more for it: M4's cap
   became **$25** ($20 + $5 for C19). Later the same day the user raised the cap to
   **$35** ("you can change the spending limit to 25 but im good with spending up to 35"):
   the $5 for C19, the rest retry headroom; the plan stays about $25. §3, §6 and the
   driver's plan move to $35 (worst case $23.22, §6, the FP8 smoke included; $24.47 with
   one smoke retry).
6. **Changed: a real certificate.** C3's probe uses a throwaway client certificate from the
   pod CA, valid about 15 minutes, made for the probe and deleted after it; the gateway's
   own key never leaves the box. The pass rule is unchanged (zero bytes, the refused line).
   As designed (§4, "C3's throwaway certificate"): the laptop makes the key and a CSR, the
   poolmgr container signs it with the pod CA at C3, only the CSR and the certificate
   (both public) cross, and C3 also proves the certificate was valid at the probe.
7. **Changed: add the FP8 smoke.** Run `runpod-smoke-fp8` (about $0.93, bench account)
   before the 70B session, as well as the rehearsal and 8B-first (§3 step 3; counted in
   M4's spend and the cap, §6).
8. **Added 2026-12-04: the serving balance may be up to $50.** The user funded the
   serving account with $50 and decided, verbatim: "can you just allow 50 dollars
   because i put that much in. tell it to keep the cap at 32 or 35 or whatever". So P5's
   balance is at most $50 and is a backstop, no longer held at or under M4's open cap.
   M4's cap stays $35 (CLAUDE.md's standing approval), the serving files'
   `monthly_cap_usd` stays 32.5 with both FP8 smoke caps held out, and the open-cap
   arithmetic (§3) is unchanged; those, the guard and `plan` bound M4's spend. C0's
   MANUAL half takes a balance of at most $50 (`SERVING_BALANCE_MAX_USD`, §7) and at least
   the session's plan; auto-pay and auto-reload must still be off (the user confirmed both off on
   2026-12-04). C18's balance-drop comparison is unchanged. No top-up during
   M4 without the user's yes (P5, C0's `no_top_up`), so $50 bounds the serving spend of
   all of M4, not of each session. The cost: the lost-manager case (§6) is no longer held
   under $35 by the balance. So that no step could cross $35 (CLAUDE.md), the driver's
   per-step rule and `plan` now count each create the driver starts for at least the
   reaper's tail, 2.5 h with one failed reaper run (§3; on the 70B no create once
   M4-to-date is above $13.95 at r = 0, or $12.70 at r = 1, at the $35 cap before
   2026-12-11; r = 1 after a pass since §9 answer 21). What is left are the creates the manager starts on its
   own, when the manager or the box is then lost before the new pod reaches `ssh_online`
   (§6, "Lost manager"): a second create after a failed bootstrap (M4 up to $37.81 on the 70B, $2.81 over the cap) and a replacement
   after a ready pod is lost mid-session (up to $21.05 over the cap on the 70B, so up
   to the backstop: the $50 balance plus $2.50 of smoke runs, **$52.50**). Each needs
   two failures in one session, and is held under $35 only by P11 and the operator
   watching the console. **Answered 2026-12-04: accepted.** The user, verbatim: "you can
   spend up to 50 dont worry about it. like its ok if it goes a bit over." M4 is still
   planned and guarded at $35 (the driver's rules and the 32.5 guard are unchanged); an
   overrun from these manager-started creates, up to the $50 balance, is accepted and is
   not a reason to stop M4. The operator still watches the console during the 70B session
   and terminates a stranded pod by hand. (Changed on 2026-12-11 by answers 23 and 24: the
   cap is $52.50 and the guard $29.50; the balance and this acceptance stand as given.
   The figures above are those of 2026-12-04, at the $35 cap, the 32.5 guard and the
   $7.98 row. From 2026-12-11, at the $8.78 row and the $9.24/h ceiling: on the 70B no
   create the driver starts once M4-to-date is above $29.40 ($52.50 − $23.10) at r = 0,
   or $28.15 ($52.50 − $1.25 − $23.10) at r = 1, and the guard holds one lost-manager
   case to at most $49.67 counted; §6, "Lost manager".)
9. **Answered 2026-12-04: weight download speed.** After the 2026-12-04 smokes (EU-NL-1
   downloaded at ~6 MB/s; the 70B FP8's 72.7 GB needs ~84-145 MB/s inside the 1200 s
   bootstrap), the user answered the four questions below:
   - (a) The 70B keeps `bootstrap_timeout_s` = `lease_ttl_s` = 1200 (not 1800); both M4
     serving files stay as they are.
   - (b) A session that fails because its pod landed on a slow-downloading host (the
     weights failed too slow or not in time) may be re-run at once under the standing
     $35 approval; after the second such failed bootstrap in M4, stop and ask the user.
     Asked again the same day, the user added a download that stalled through every
     restart (`weight download stalled`) to the same rule and the same limit of two.
     **The limit of two is lifted by decision 11 (2026-12-05):** re-runs go on within the
     user's $48 for M4 and the driver's $35 cap ($52.50 for both since 2026-12-11, answer
     23).
     Each re-run still passes C0 and the budget rule (§3); the worst case already prices
     two failed 70B bootstraps (§6).
   - (c) The FP8 smoke (`bench/experiments/runpod-smoke-fp8.yaml`) is pinned to US
     datacenters. A run that never got a pod (it only waited for GPU stock, about $0) is
     not one of the smoke's two allowed runs.
   - (d) M4 stays US-only ([phase1-runpod-plan.md](phase1-runpod-plan.md), decision 7),
     although RunPod listed no US L40S stock on 2026-12-04.

   Built with these answers (PR #67, merged as 076e3db, the M4 release, P16):
   both `serve_engine.sh` and the bench's `start_engine.sh` fail a download early when,
   at its measured rate, its bytes left need more than 5/4 of the time to the start's
   deadline less 60 s, after one restart on the other transport, and their deadline error
   now gives the bytes and the rate (§6, "A slow-download failure"); the FP8 smoke's
   `data_center_ids` and its 30 MB/s download floor, `weights_min_bytes_per_s`, since its
   cold start's deadline does not see the rest of the run (§3 step 3); the slow-download
   re-run rule (§3 stop rules) and CLAUDE.md's clause for it.
10. **Decided 2026-12-05: fix the gateway, and make C10 and C11 measure the right thing,
    never looser.** The 8B session on release 9cf1e8d missed C10 (TTFT p95 504-1090 ms
    against about 410 ms) and C11 (12.2 ms against 10 ms). The free investigation found a
    gateway bug: it opened a new TCP and TLS connection to the pod for every streamed
    request (3,433 connections for 3,438 streams, about 65-75 ms each and exposure to 1-2 s
    connect stalls), because it closed the upstream at `[DONE]` before the body's end and
    kept idle connections only httpx's 5 s. It also found the tests weak: C10's baseline
    was a Lab run on another host without our gateway or network path, its RTT term was
    read from an interpolated histogram bucket (39 ms against a real 29-34 ms), and C11
    compared two single connections whose routes differed by several ms. The user is
    "very against having explained misses if the test is not good": no gate is waived or
    loosened. Decided:
    - **The product fix** (branch `fix-gateway-conn-reuse`): after `[DONE]` the gateway
      reads the upstream body to its end and keeps the connection (idle 60 s), with a test
      that counts upstream connections, and logs each request's upstream split (time to
      the pod's headers, first byte, first token).
    - **C10 on two paths** (§4, §5): each repetition also runs straight to the pod from the
      poolmgr container, interleaved on the same pod. Gates: (c) the old rule unchanged,
      (a) the direct path against the Lab with its RTT from raw samples, (b) the gateway
      path within 10 ms of the direct path (§5's meaning of the "+10 ms"), (r) the
      gateway reusing its connections as the direct client does. Preflights catch a
      deterministic defect before any load. The bench client's own close at `[DONE]` is
      fixed the same way, so both paths are like-for-like.
    - **C11 on new connections** every 20 pairs on both paths, verified on the gateway's
      connection counter; the p50 limit is unchanged and nothing is subtracted; p99 is
      reported.
    - **No cause from an interpolated bucket**: the driver's "the engine, not the network"
      note is gone; a miss lists measured differences only.

    **Why the new C10 is never looser than the old one.** On the same data, a pass needs
    everything the old rule needed: the old rule (c) is checked first after §5's old
    invalid rules, which are unchanged. An attempt the old rule called invalid is invalid,
    and one it called a miss is a miss: the invalid rules added for the direct path come
    after (c), so they cannot turn an old miss into a re-run. (Decision 11 replaced this
    order and the re-run budget: a miss is not re-run at all, and each rule is judged on
    its own inputs; §5.) (a) and (b) alone would allow
    the gateway path Lab high + R_raw + 10 ms, looser than the old bound when the raw RTT
    term is above the histogram's; keeping (c) removes that case. TPOT, tok/s and errors
    are gated on both paths. C11 keeps its limit and adds two conditions.

    **What changes in what is measured, for the user's yes.** The theorem is about the
    judging on the same data; three things change the data itself. (1) The bench client
    now keeps its connection to the gateway (`http://gateway:8080`, plain TCP on the
    Docker bridge), where it opened one per request before. In production the gateway's
    client is Caddy, which keeps its connections (32 idle per host by default, so at the
    70B's 56-85 streams in flight it also opens some), so the old figure carried a test
    artifact; the investigation measured the client-to-gateway leg at 8-21 ms at p95 in
    the good reps, and part of that may have been this connect. This is the one change
    that can make a figure from the same product lower; C10 records the client's new
    connections per window and the client-to-gateway leg (the client's TTFT p95 less the
    gateway's own, from its log) so the change is visible. The alternative, one connection
    per request on the gateway path only, would make (b) compare a client handshake
    against none. (2) The gateway's pool starts cold at each gateway repetition (it idles
    out during the direct one before it; no gateway repetition follows another), which
    counts against the gateway, as the direct generator's cold start counts against it.
    (3) The gateway's own fix. **The user's yes on (1)** was given on 2026-12-07 (at
    00:01:12Z on 2026-12-08, "Yes, approve (1)", with B20's delivery-control answer;
    [PLAN.md](PLAN.md), Decisions, "B20 delivery control and C10's client connection
    (2026-12-07)"): the bench client keeps its connection to the gateway.

    **Not adopted, for the user to choose.** (b) compares the means of 3 repetitions' p95s
    per path, and a repetition's p95 varies by about ±10-15 ms, so a true 0 ms overhead
    can occasionally miss and a true 15 ms one occasionally pass; (c) bounds the second
    case as before. The report gives each pair's TTFT difference. A stricter (b), "every
    pair within 10 ms" or "the interval's high within 10 ms", is possible; it would likely
    fail a gateway whose true overhead is about 5 ms.

    **Expected result.** The fix removes the handshakes; the rest of the old gap (the pod
    proxy hop, the gateway's tail under load, possibly the engine) was never split out.
    (a) leaves no room for the pod proxy hop, so the most likely outcome of the paid 8B
    re-run is a clean result on (b) and (r) and possibly a miss on (a), now attributable.
    The FP8 smoke and the 70B still need every 8B gate passed (§3).

    **Time and cost.** C10 runs about twice as long (36 / 31.5 min an attempt), C11 3 / 4
    min (it stops at the first unverified rotation, so a gateway that keeps hung-up
    connections costs at most one rotation window, 60 s, more); the boxes are 157 and 135
    min; `plan` is $3.422 (8B) and $21.75 (70B; $23.87 from 2026-12-11, §6); M4's worst case is $30.08 with the
    2026-12-05 session spent, under the $35 cap (§6). Before the
    paid 8B re-run: the gateway fix merged first (done: PR #72, c501e90, on `main`
    2026-12-05; the rehearsal's C10 preflight fails on a gateway that does not reuse its
    connections, correctly), a new release, the `images` dispatch (the user's yes), and a fresh rehearsal on it (C0
    requires every rehearsal item in its report and passed, C10's two paths and C11
    included).
11. **Decided 2026-12-05: no explained misses; a miss is a fail; $48 for M4.** The user's
    rule: "i am very against having explained misses if the test is not good." A test
    may change only to measure the right thing at least as strictly: never waive, never
    accept a miss by explanation, never raise a limit because a run missed it, never let
    NOT RUN, invalid or missing data count as a pass. (2026-12-24: "A test may change only
    to measure the right thing at least as strictly" is replaced by item 36; the rest
    stands.) The user's decisions, in their
    words where they gave them:
    - **C10: "A miss is a fail".** Answer 3's re-run after a miss is gone. Re-runs only
      for an invalid measurement caused by the test client: the client fell behind, send
      lag, the `acceptance` container at its CPU limit, a missing stats sample. A gateway
      at its CPU limit is a miss, with the cause "gateway CPU-bound". (The implementation
      maps further reasons onto "test client or missing measurement", §5 step 3: no
      send-lag samples, a direct-script figure missing, the generator's CPU slices not
      covering the window, the direct path failing, the direct path's like-for-like
      rules, a metrics read failing on the client's side. These are the implementer's
      mapping, not the user's words. For (b), which compares the two paths, only the
      direct generator at its CPU limit, or its loop lagging more than the gateway
      client's, is known to make D slower: a (b) miss with only those stands; with any
      other direct-path client problem, D can move either way, so (b) is invalid.) Product events, a gateway that does not answer its
      metrics page among them, are misses.) (From 2026-12-14 one kind of C10 miss is INCONCLUSIVE instead, never a pass, and C10 may then be measured again in a new session on the same release: §9 item 30. Inside a session the first valid attempt still decides, an INCONCLUSIVE one included.)
    - **M4's budget: $48.** "i approve up to 48 dollar budget for this entire section so
      if somethings need reruns you can go ahead and do them, as long as the budget stays
      under that." It covers all of M4 (§6). The driver keeps its $35 cap and the 32.5
      guard; when it refuses at its cap, M4 stops and reports. (Changed on 2026-12-11 by
      answers 23 and 24: the total and the cap are one number, $52.50, and the guard is
      $29.50.) Re-runs within $48 need no
      new ask, which lifts answer 9(b)'s stop after the second slow-download failure. A
      code fix still stops for the user to merge and build. Decision 8 (the manager's own
      creates may overrun up to the $50 balance) stands as given; both decisions are
      quoted, neither reinterprets the other.
    - **C19 (M4-1's option A, restart gaps, or B, zero downtime): not chosen** that day
      (decided 2026-12-06: A, Q12 below). The tightening that holds under both: a C19
      client failure passes only if it is a 503 `model_unavailable` inside a measured
      manager-restart window (manager start to adoption done, §4 C19); anything else
      fails C19.

    How each gate changed, every one at least as strict on the same data (the PR's tests
    fail on the old code for each):

    | Gate | Before | Now |
    |---|---|---|
    | Session pass | Every item PASS or NOT RUN | Every item of the phase PASS (C15 on the 70B the one planned N/A); NOT RUN, missing or `--only`: exit 4, never a pass; `verdict` re-checks every report, the 70B's included (M4's `verdict`, deleted on 2026-12-21) |
    | C5b gate | A failed rehearsal C5b switched the paid C5b off (NOT RUN, passing) | It blocks both paid sessions until re-planned and rehearsed clean; the cut's bytes only from the gateway's log; no line or a cut at 6 MB fails C5b |
    | C10 re-runs | One after a miss and one after an invalid attempt; the last valid decides | One, only after an invalid attempt; the first valid decides (`c10_outcome`, tested over every sequence against the old loop) |
    | C10 `acceptance` container | Matched only `-acceptance-`: the box's `loom-m4-acceptance` was never seen (its CPU rule never applied) | Matched by its box name too; a sample without it is missing (invalid); under `--local` the driver's own CPU |
    | C10 gateway CPU | Invalid (re-run) | A miss |
    | C10 missing data | A missing stats sample a note; a missing send lag read as 0 | Invalid (never a pass) |
    | C10 (c)'s RTT term | Interpolated inside a histogram bucket | At most that: the log's raw p95, or the bucket's lower edge |
    | C10 preflights | A failed path tried once more | Once |
    | C19 | Failed only on trust markers in the final manager's log | Only a 503 inside a measured restart window passes; 30 s and 15 requests steady before and after; every manager's log, each read after its adoption and again before the next prompt, the last after the final steady stretch; the gateway's upstream failures; the pod proxy's log |
    | C18 | Any listed line items passed any gap | Typed, priced, bounded by an earlier session's recorded shortfall less every other report's claims (moved-aside ones included); the gap must close; none in the teardown, whose base is the balance at M4's start |
    | Verdict's teardown | Any `m4-teardown.json` with C18 PASS in mode m3 | Also checked after both sessions' C18 and reconciled from M4's baseline; else exit 4 |
    | C12 | No C13 size or a refused request not refused: notes | Both are failures; C12 needs C13 |
    | C15 | Gone ≥ epoch − 5 s (a fixed allowance), judged on the first refused round | The last answer + θ_lo ≥ the pod's epoch, θ measured over SSH; the old inequality kept |
    | C3 | Passed on the box half alone; a report without its IP accepted | The other-IP host's report required, with its IP = `--other-ip`; a rotated proxy log fails |

    Follow-up, not in this change (it needs `services/gateway`): put the TLS reason into
    the gateway's `upstream attempt failed` line; until it lands, C19 counts the failed
    attempts outside a window, not their reasons.
12. **Decided 2026-12-06: M4-1 option A, B scheduled; C19 checks `Retry-After`.**
    - **Option A.** The user's words: "A but add this to a later phase/milestone so it
      happens (B)". M4 runs the rollover with A's three manager-restart gaps, and C19's
      floor stays as Q11 wrote it: a failed request passes only as a 503
      `model_unavailable` inside a measured restart window. B (`loom-poolmgr
      reload-pki`, [m4-1-ca-rollover-spec.md](m4-1-ca-rollover-spec.md), "Decision for
      the user") is planned for M5 ([PLAN.md](PLAN.md), Decisions, "C19 / M4-1 option
      (2026-12-06)"; [issue #80](https://github.com/arulster17/jacamar/issues/80)); once it
      ships, the rollover check allows no failed request.
    - **A stricter C19 (approved by the user the same day).** Each 503
      `model_unavailable` inside a measured restart window must carry `Retry-After` with
      an integer of seconds, 1 ≤ value ≤ 240 (`Retry-After` tells a client how long to
      wait before it tries again). A missing header, a value that is not an integer (an
      HTTP date included), 0, or a value over 240 fails C19; the failure names the step
      and the value (§4 C19; `m4_items_load.retry_after_problem`). The request loop
      records each failure's header as sent. (2026-12-24: the maximum is now 120, the
      owner's decision of 2026-12-22, item 34, so the 8B's 240 below is over it too.)
    - **What the gateway sends** (read from the code on 2026-12-06). On release
      9cf1e8d, the one on the box, during a restart window the new manager publishes the
      pool as `cold` (the pod is not yet routable, nothing is creating, no hold), with
      `retry_after_s` = the model's `cold_start_estimate_s` (`manager.py`,
      `_pool_state`), and the gateway sends that value (`routing.py`,
      `check_routable`). In the M4 serving files that is 240 for the 8B
      (`deploy/serving.m4-8b.yaml`), inside the limit, and **450 for the 70B**
      (`deploy/serving.m4-70b.yaml`), over it: on that release C19 fails on the 70B. A
      hold (`unavailable`, 300 s) would fail it on either model. The product fix is PR
      #84 (§4, "C19's restart windows"): while a restarted manager adopts a `ready` pod
      the pool says `warming` with reason `adopting` and `Retry-After: 15` on both
      models, for at most the 120 s adoption deadline; a failed adoption or a true cold
      pool keeps the cold-start estimate. The limit is not raised. When this was
      written (2026-12-06) the fix was on no release yet. Since: release 24324b4 contains
      it (on the box from 2026-12-07 to 2026-12-10; so does a0f7154, on the box from then),
      and the 8B session of 2026-12-09 measured it live in C19 (`Retry-After` 15 on all
      four in-window 503s;
      [phase1-m4-acceptance.md](phase1-m4-acceptance.md)). A 70B session on 9cf1e8d or
      any release without the fix still fails C19.
      Lowering the 70B's `cold_start_estimate_s` is not a fix: a real 70B cold start
      takes 5-13.5 min ([phase1-runpod-plan.md](phase1-runpod-plan.md) §11), so a cold
      wake would then be told to retry too soon.
13. **Decided 2026-12-09 (D2): engine pause evidence, "Next full 8B session
    (Recommended)".** After the 8B session on release 24324b4 failed C10 and C18
    (2026-12-09 00:13Z to 01:23Z), with two engine pauses in gateway windows and no
    engine log kept, the user chose, in the question form, about 09:25Z: the next gate
    session runs on a release with a gateway fix (the measured cause, named before the
    run) plus logging on the pod; no separate diagnostic pod run. If the pause comes
    back, C10 fails again. Applied in §5 ("GPU (C9)", "Pod-side records"): the pod
    sampler, the engine and proxy logs and the sampler's files copied to the box (by the
    driver at the end of C9 and C12, by the manager before a termination it can reach),
    the gateway's event-loop lag line, and C9's samples stamped after their SSH call as
    well as before. They change no pass rule, no limit and no item's verdict, and they
    do nothing to the stored data of the 24324b4 session (its FAIL of C10 and C18
    stands). The gateway fix itself is a separate change. Changed on 2026-12-10 by the
    user's answer recorded in 19: its "no separate diagnostic pod run" no longer holds
    (the probe pod, cap $2.50 inside M4's $48).
14. **Decided 2026-12-09 (about 09:25Z), after the 8B session on release 24324b4 failed
    C10: C10's test (D3).** Chosen by the user in the question form, at the same time as
    D2 (answer 13); the option label as given.
    - **D3, the C10 test: "Both c3 and c2 (Recommended)".** c3: the gateway path's load
      client runs as its own process, the same program as the direct path's. c2: an
      extra rule next to (b), never replacing it: the time outside the pod round trip on
      the gateway path must be within 10 ms of the direct path's at p95. Rules (a), (b)
      and (c) stay as they are. Applied in §4 C10 and §5 ("One client program on both
      paths", "Rule c2", "What C10 stores"): both are at least as strict as before. c3
      adds no invalid trigger and changes none: the gateway path keeps its own invalid
      rules (its client's saturation and send lag, the `acceptance` container's CPU, the
      docker-stats record), and its client failing, printing no figure or starting more
      than 0.5 s after its planned start fails C10. c2
      adds a miss or nothing: its inputs' validity is (b)'s, and missing per-request data
      makes it not run (C10 NOT RUN), never a pass and never a re-run. (2026-12-24: (b) now
      reads the shared windows, and c2 has its own copy of those validity checks: item 37.) c2 combines the
      repetitions as (b) does (the geometric mean of each repetition's p95); the other
      aggregation, every request pooled into one p95 per path, is recorded only. Neither
      is stricter in general: which one is depends on the data (a question for the
      user, not decided here). On the stored data of the 24324b4 session c2's p95 form
      cannot be computed (no per-request client records); the mean form is 12.15 /
      11.13 / 11.16 ms against 10 (`scripts/m4_c10_c2_stored_data.py`), which is not a
      c2 verdict. The FAIL of C10 (and of C18) on 24324b4 stands: nothing here touches
      it.
    - **What D2 (answer 13) means for C10.** The next gate session's gateway fix is for
      the measured cause (the gateway path's time outside the pod round trip, 11.1-12.2
      ms over the direct path's at the mean in every pair), named before the run as the
      re-run rule asks. The engine pause's cause is not known; it may come back in that
      session, and if it does, C10 fails again ((c) keeps counting it: it is on the
      customer's path).
15. **Decided 2026-12-09: a new release.** After the 8B session on 24324b4 failed C10 and
    C18 (2026-12-09), the user chose "Allow a new release (Recommended)" (D1, the question
    form, about 09:25Z): fix pull requests may be written for a new release from `main`;
    each merge and the `images` build still need the user's own yes. The question was
    asked because of the user's decision of 2026-12-08 (no build or deploy before M4 is
    done, M4 on 24324b4) and because every fix of this diagnosis changes the devstack
    image. The FAIL of C10 and C18 on 24324b4 stands; under "Re-runs after a FAIL" the next
    8B session runs on a release that changes the measured cause.
16. **Decided 2026-12-09: C18's money check on a settled balance, and a later console
    look.** On 2026-12-09 the operator read the balance 93 s after the last pod was gone,
    while $0.0449 of the session's charge had not yet been taken from it; C18 failed on
    that read (drop $1.1908 against the accrual $1.2434). Three later reads gave the
    settled drop $1.2356692204, and RunPod's per-pod bill reached it only by 02:40:20Z,
    78 min after the stop. The console look at the billing page could not show the
    session's hours at C18 or 78 min later. The user's answers, each chosen in the
    question form about 09:25Z, with the option labels as given:
    - **D4, over-count side** (the driver counted more than RunPod charged): "Keep
      max($0.05, 2%) (Recommended)".
    - **D5, under-count side** (RunPod charged more than the driver counted): "max($0.005,
      0.5%) (Recommended)". Tighter than before, when one limit of max($0.05, 2%) held on
      both sides.
    - **D6, not settled**: "FAIL after 2 hours (Recommended)". Settled means the balance's
      drop equals RunPod's own per-pod bill within $0.0001; still unsettled 2 hours after
      the last pod is gone is a FAIL.
    - **D7, the data-transfer half**: "Later look + money identity (Recommended)". The
      console look at the RunPod billing page is made later, when the page shows the
      session's UTC day, and C18's verdict waits for it; the money identity (balance drop
      = per-pod bill) is added as a second check, never a replacement. Both must be clean
      for a pass.

    Built (§4 C0 and C18, §7; `m4_c18.py`, `m4_billing_ops.py`): (1) the driver reads the
    balance itself through RunPod's API (the operator no longer types it); (2) settled as
    D6 says, two separate RunPod pipelines agreeing (a spend rate of 0 or equal repeated
    reads are not settlement); (3) the driver reads every minute until settled, at most 2 h
    after the last pod is gone (its latest `terminated_at`, the manager's record, a few
    seconds after RunPod's own end: the driver reads no RunPod end time), then FAIL; a
    read taken after that bound never counts as settled, even when it agrees, so a C18
    that starts more than 2 h after its window's last pod cannot pass; (4) D4; (5) D5;
    (6) C0 reads a settled balance the same way (against M4's baseline; there the bound
    only ends the wait, since C0 needs a settled base, not a timely one), and refuses an
    unsettled one; with no baseline at all (M4 not started) its one read is recorded as
    not checked and C18's identity checks it; (7) the
    `earlier_session_lag` line items are retired, since both C0 and C18 now read settled
    balances. The full RunPod answers (the per-pod records, no key or token) go into the
    report. C18 then ends `PENDING`, never a pass, and `loom-m4-acceptance c18-look` takes
    the look's answer and writes PASS or FAIL. As first built, D7's "when the page shows
    the session's UTC day" was read as the whole UTC day (a look counted only from that
    day's end plus the page's hour of lag); the user's D8 replaced that (17). The 70B
    session and the teardown use the same rule.

    **Why it is at least as strict.** The over-count limit is unchanged; the under-count
    limit is tighter; an unsettled balance never passes (before, a read at any moment was
    judged as it stood); the identity adds a check that fails on any charge outside the
    per-pod bill, a data-transfer charge included; the look keeps its pass rule and moves
    only in time (17). Line items are gone, so no gap can be explained away. On the
    2026-12-09 session's stored reads the rule settles at 02:40:20Z (gap 6.2e-9, 78.3 min
    after the last pod, inside the 2 h bound), with the accrual $0.0077 above the drop
    (within $0.05) and RunPod charging nothing above it: the money half would pass. The
    looks on the corrected rule: 17. The recorded FAIL of C18 (and of C10) on 24324b4
    stands: a later judgement or look never turns a recorded FAIL into a pass ("Re-runs
    after a FAIL"). The accrual gap (the driver 0.6% to 1.4% high, the safe side) is not
    changed: the user kept the over-count limit.
17. **Decided 2026-12-09: who looks, when the look counts, M4's late re-read, and the
    teardown's money before the switch.** Three answers in the question form, with the
    option labels as given:
    - **Who makes the look** (about 11:01Z): "Yes, for all M4 checks (Recommended)" (option
      text: "My read of the billing page in your Chrome counts as the C18 look for today's
      teardown and for every later M4 session and teardown, until you say otherwise. Chrome
      and the PC must be on and signed in at those times."). The look and the late re-read
      may be the operator's own read of the RunPod console in the user's Chrome; each
      record says who looked (`looked_by`). This answer came after the teardown's look of
      09:36Z and after that teardown's driver had written PASS on the old rule.
    - **D8, look timing** (about 11:15Z). Asked: C18's later look counted only after the
      session's whole UTC day had ended plus 1 hour, so a session at 00:15 UTC would wait
      about 25 hours, and the 70B and the FP8 smoke with it. The user chose "When the page
      shows the hours (Recommended)" (option text: "The look counts once the page lists
      every hour RunPod billed for the session, each hour's total matching RunPod's own bill
      within $0.001, after the money has settled. Usually 1 to 9 hours. M4's final teardown
      adds one re-read a day later for items that post late (Global Volumes).").
    - **D9, teardown money** (about 11:15Z). Asked: the teardown runs with the box in mock
      mode, where the driver has no RunPod key, so C18 cannot read the balance there. The
      user chose "Check money before the switch (Recommended)" (option text: "The driver
      makes the settled money check while the box is still in M4 mode, then the box goes to
      mock mode and the teardown checks nothing is live. A driver change only.").

    Built (§3 step 5, §4 C18, §7, §8; `m4_c18.py`, `m4_acceptance.py`, `deploy.py`; no
    secret, key, Terraform or deploy-config change):
    1. **The look (D8).** A look decides C18 only if (i) the money half has settled and
       passed (C18 is `PENDING` only then, and the look is from the settled read on); (ii)
       it lists the hourly rows the page showed (UTC hour start and Total as shown, never
       the date picker's range: a row for an hour that starts after the look refuses the
       answer), and every hour for which RunPod's per-pod records hold an amount (not 0)
       for the window's pods is among them; (iii) each such hour's Total is within $0.001
       of RunPod's bill for that hour (every pod). Then PASS. A look before the page shows
       those hours in full (an hour missing, or a Total below the bill by more than $0.001)
       is "not made yet": it decides nothing, and a later look may be made. A Total above
       the bill by more than $0.001 is a charge the bill does not explain: FAIL, and so is
       a data-transfer line, on any look after C18. The first build's "mismatch" is mapped
       onto these two (below: not made yet; above: FAIL), with no third outcome that could
       pass; "refused" (an incomplete answer) decides nothing. No look, ever: C18 stays
       `PENDING` and the session is incomplete, never a pass.
    2. **M4's late re-read (D8).** A named part of the teardown's C18, which passes only
       when a look and the late re-read both passed (`c18-look --phase teardown --kind
       late`; M4's `verdict`, deleted on 2026-12-21, checked it again). It counts only if made at least 25 h after the
       last pod of the last session was gone (the Global Volumes tab says its usage is
       billed about a day after it happens: 24 h, plus the page's stated hour of lag), and
       shows no data-transfer line and no Global Volumes amount in M4's window, and the
       account balance unchanged from the money step's settled balance to the cent the page
       shows (the settled balance within half a unit of the last digit shown; the page
       rounds: on 2026-12-09 it showed $47.56 for 47.5586753462, which a cut would show as
       $47.55). A late re-read that shows a charge, or a changed balance, is a FAIL
       whenever it is made after the teardown's C18; one that shows none before the 25 h is
       "not made yet".
    3. **The teardown's money before the switch (D9).** `loom-m4-acceptance
       teardown-money`, its own recorded step (`m4-teardown-money.json`), runs while the box
       is still in an M4 mode (`loom-deploy` refuses it in any other mode; it checks the
       serving mode itself too): the stop, no live row, every terminated row marked,
       RunPod's pods and the lease prefix empty, then the settled money check for M4's
       whole window from `m4-start.json`'s baseline, with the same settled rule, limits D4
       and D5 and the 2 h bound D6, the driver reading the balance and the per-pod bill
       itself. The 2 h bound means it must start within 2 h of the last pod of the last
       session (the 70B's own C18 settles within that bound; run it right after); started
       later, no read counts and it fails, and the teardown then has no passed money step.
       The bound runs from the last pod RunPod can bill: a `serving_pods` row of the mock
       backend or the local provider (data center `local`, or a pod id `local` + 12 hex
       digits; either mark is enough) never moves it, so a rehearsal in mode m3 after the
       last session cannot make a late `teardown-money` pass (the record lists the window's
       mock rows under `mock_rows`). The same holds for every C18 money half and C0's wait.
       The late re-read's 25 h (2) runs from the later of that pod and the last row of any
       kind, which can only make it later.
       `teardown` in mode m3 then checks: mode m3; no live row; every terminated row has
       its `terminated_by` and `terminated_at`; the money step's record exists, is the
       driver's `teardown-money` report of this release and of this M4 start and baseline,
       passed, saw RunPod's pods and the lease prefix empty, and was made after the last
       pod row ended; and no `serving_pods` row was created after it or is missing from its
       window (a later row makes it stale). A failed record fails C18; none, or a record
       that does not cover the teardown, leaves C18 NOT RUN (never a pass). The teardown's
       look follows 1 for the hours billed in M4's window. The m3 run no longer takes
       RunPod's pods and the lease prefix from an earlier session's C18.

    **Why it is at least as strict.** Against 16 as first built: the look's pass rule is
    the same (every billed hour shown, each Total within $0.001, no data-transfer line) and
    may now be met before the UTC day ends (the user's choice); a Total above the bill is
    now a FAIL, not a `PENDING` "mismatch"; the late re-read adds a check a day later; the
    teardown's money is now checked (before: NOT RUN) and its RunPod and lease listings are
    made right before the switch, not taken from an earlier session's C18.

    **The stored data on the corrected rule.** The recorded FAIL of 24324b4 (C10 and C18,
    2026-12-09) stands whatever the corrected rule says.
    - The 8B session (window from C0 at 00:14:10Z, its last pod gone 01:21:59.68Z): the
      money half settles on the 02:40:20Z read (16). Its looks: 01:23:05Z and 02:39:29Z
      were before the settled read and listed none of the session's hours, 02:50:20Z
      listed none either: each "not made yet". At 09:30:30Z (`console-c18-look3.txt`) the
      page listed 00:00Z $0.824 and 01:00Z $0.412, and no data-transfer line. RunPod's
      per-hour bills are known from the first stored bill body that was not cut
      (`teardown-1/balance-v2-first.capture.json`, read 11:19:39Z): 00:00Z 0.8244366, 01:00Z
      0.4112326, both within $0.001 of the page. So this look meets (i)-(iii) and would
      have passed C18. Not known: the per-hour split at the settled read itself (the
      02:40:20Z body was cut at 800 characters); the 11:19Z split sums to the 02:40:20Z
      session sum within 1e-15, so it is inferred, not read.
    - The teardown of 2026-12-09 (09:35Z, mode m3, the old code, recorded PASS by the old
      rule; M4's verdict exited 1 on the 8B's FAIL): no money step was made in an M4 mode
      (the box went to m3 at 02:41Z, 79 min after the last pod, with no driver money
      step), and its own read at 09:36:41Z came 8 h 15 min after the last pod, past the 2 h
      bound. On the corrected rule its C18 is NOT RUN: not a pass. What can be computed: at
      02:40:20Z (mode m4-8b, an operator script's read, 78.3 min after the last pod) M4's
      window was settled (gap 9.7e-9) with the accrual $0.0249 above the drop (within
      $0.05); that read listed no lease prefix and is no money step. Its look at 09:36:06Z
      listed M4's five billed hours (2026-12-05 08:00Z $0.007, 13:00Z $0.822, 14:00Z
      $0.377; 2026-12-09 00:00Z $0.824, 01:00Z $0.412), each within $0.001 of the 11:19Z
      per-hour bill, and no data-transfer line: (ii) and (iii) hold, (i) does not, so it
      decides nothing. Its late read at 10:55:07Z (`console-c18-late.txt`) came 9 h 33 min
      after the last pod, before the 25 h mark (2026-12-10T02:21:59Z): "not made yet". It
      showed no data-transfer line, no Global Volumes row and $47.56, the API balance
      47.5586753462 to the cent, so no FAIL either. Not known: whether Global Volumes posts
      anything for 2026-12-09 (a re-read after 2026-12-10T02:22Z would show it), and the
      2026-12-05 sessions' per-hour bills at their own settled reads (none stored within
      2 h).

    **For the user.** The 25 h is the page's own "about a day" plus its hour of lag; the
    user may set it longer (never shorter). The money step's 2 h bound (D6, as the
    question named it) makes `teardown-money` a step to run right after the last session.
18. **Recorded 2026-12-10: the gateway fix named for C10's measured cause.** A record,
    not a user decision: answers 13 to 15 ask that the next 8B session run on a release
    whose fix for the measured cause is named before the run. This names it. Merging it
    and building the release still need the user's yes (15).
    Added later: on 2026-12-10 PR #123 merged at 11:29:33Z as a0f7154, and `images` run
    48535970988 built it ("Since (2026-12-10)" below).
    - **The measured cause.** On release 24324b4 (2026-12-09) C10 missed rule (b): the
      gateway path spent 11.1-12.2 ms more than the direct path outside the pod round trip
      at the mean, in every pair (14). A CI profile of the gateway under C10's load shape
      (harness `scripts/gw_profile`, draft PR #108) put about 98% of the gateway's CPU in
      per-chunk relay work on its one event loop, its own time per request growing with
      how busy that loop is. Reading from the pod (anyio, httpcore, h11, TLS in Python)
      was about 30% of it.
    - **The fix: PR #123, "gateway: cheaper relay per chunk (the named fix for C10 rule
      (b))".** The gateway's upstream pool reads pods through `loom_gateway.upstream_net`:
      httpcore over the event loop's own transports, TLS in the loop's SSL transport
      (uvloop's in production), no anyio cancel scope or Python TLS per read. A read of
      data already received still takes a loop turn once the reads since the last turn
      would pass 64 KiB, the bound anyio's reads gave, which the stream cut
      (`client_too_slow`) relies on. The wire contract is unchanged (§9 of
      [phase1-contracts.md](phase1-contracts.md), "Transport": TLS 1.3, HTTP/1.1, the same
      pool, timeouts and keep-alive), and so are the request log's timing fields. Three
      candidates were measured; only this one's gain was confirmed by an independent
      re-computation from the raw runs. The other two (per-chunk SSE and JSON fast paths,
      draft PR #120; a garbage-collector freeze and two gateway processes, draft PR #118)
      were not shown beyond the same-code noise and are not in it.
    - **The target, stated before any fix** (the profile's results, section 9): in the
      harness at `pinned-burn-2x` (twice C10's rate, a 25% CPU burner beside the gateway)
      on a Neoverse N2 runner, the c2-form gap (p95 of the time outside the pod round
      trip, gateway path minus direct path) at most 5.0 ms in every candidate run of a
      same-job A/B, against 11.1-13.9 ms on 24324b4's code.
    - **Measured** (workflow `gw-profile`, job `ab`, draft PR #124; base `main` d3f39f2,
      candidate `main` plus PR #123 at 76340aa, the final code; order base, candidate,
      candidate, base; every run valid). Three runs, six jobs: 48460260654 and 48460264557
      (both settings on N2), 48460262636 (`pinned` on N2, `pinned-burn-2x` on V3, not
      comparable to the target). `pinned-burn-2x`, the two N2 jobs, base mean -> candidate
      mean (candidate runs):

      | Job (run) | c2-form gap, ms | gateway CPU, % of a core | own p95 / p50, ms | loop lag p95, ms |
      |---|---|---|---|---|
      | 48460260654 | 14.39 -> 9.99 (9.78, 10.19) | 30.75 -> 24.20 | 11.94 -> 7.81 / 4.15 -> 2.91 | 3.10 -> 1.62 |
      | 48460264557 | 12.16 -> 8.96 (9.21, 8.72) | 27.75 -> 22.70 | 10.13 -> 7.14 / 3.78 -> 2.74 | 2.74 -> 1.49 |

      The (b) form there (one pair, noisy: up to 7 ms between runs of the same code) went
      9.11 -> 9.54 and 5.02 -> 6.11 ms. At C10's own rate (`pinned`), three N2 jobs: c2
      7.52 -> 5.55 (5.73, 5.38), 7.16 -> 5.57 (5.51, 5.62) and 8.83 -> 6.28 (6.73, 5.83)
      ms; gateway CPU 15.70 -> 12.45, 14.65 -> 12.05 and 17.55 -> 13.35%; own p95 6.55 ->
      4.43, 5.59 -> 4.57 and 7.07 -> 5.10 ms. The same-code A/A noise on N2 (the harness
      README) was up to 1.7 ms of c2 and 4.1 points of CPU at `pinned-burn-2x`, 0.74 ms of
      c2 at `pinned`: every c2, CPU and own-time gain above is larger. The longest gen-2
      collection (2x: 84.8 -> 74.4 and 61.1 -> 58.9 ms) is within the same-code spread.
      An earlier head (a4aa897, without the 64 KiB turn) measured the same in three N2
      jobs at 2x (runs 48448383330, 48448383988, 48448388197): c2 7.31-10.29 ms per
      candidate run.
    - **The target is NOT met.** The final code's candidate runs at `pinned-burn-2x` on
      N2 were 8.72 to 10.19 ms: 3.7 to 5.2 ms over 5.0 in every run. Even at C10's own
      rate, with the gateway at 12-13% of an N2 core, c2 was 5.38 to 6.73 ms. So, by these
      runs (an estimate, not measured), meeting the target at `pinned-burn-2x` would need
      the gateway's CPU per chunk cut by about half again. What is left in the candidate's
      profile at 2x (py-spy self time, the two N2 jobs): sending to the client 25-26%, the
      event loop's C code 25-27%, the SSE parse and rewrite 14-15%, httpcore and h11 about
      14%, the stream relay and asyncio hand-offs about 14%. The first two hold the
      socket writes and reads, which no Python change removes.
    - **What the runner cannot show.** When this was written, and for a0f7154's rehearsal
      below, the box was a Neoverse N1 (t4g.medium), slower per core than N2, and its
      gateway shared 2 vCPUs with the pool manager, billing, web,
      Prometheus, Grafana and the host agents; the harness stands in for those with a 25%
      CPU burner only. Its network to the pod is the internet (33-53 ms round trips), not
      loopback with a fixed 34 ms. How much of the runner's gain the box gets is not known
      (there is no box number at the rehearsal's C10 shape for 24324b4's code: 24324b4
      cannot run PR #113's rehearsal). Whether its c2 or (b) gap would be
      within 10 ms was not known when this was written: no mock rehearsal at C10's shape
      existed on the box then (the profile's results, section 9). By about 17:35Z on
      2026-12-10 one had run, and both its forms were over 10 ms ("Since (2026-12-10)"
      below).
    - **What this record is not.** It is no prediction that the next paid 8B session
      passes C10. That session is judged by C10's own rules, (b) and c2, and a miss is a
      FAIL. The FAIL of C10 and C18 on 24324b4 stands.
    - **Since (2026-12-10).** PR #123 merged as a0f7154, and that release's free
      rehearsal on the box (mode m3, mock pod, C10's shape) recorded, not gated, a (b)
      form of 14.502 ms and a c2 form of 16.163 ms, with the pair not like-for-like by the
      paid rule. Both are over 10 ms; the NO-GO at 17:27:07Z names them, and the pair not
      like-for-like, as its reason, and
      no paid 8B had run on a0f7154 by about 17:35Z that day
      ([phase1-m4-acceptance.md](phase1-m4-acceptance.md), "Release a0f7154
      (2026-12-10)"). There is no box number at the rehearsal's C10 shape for 24324b4's
      code to compare: 24324b4 cannot run this rehearsal (PR #113, which adds it, came
      after 24324b4). The box numbers that exist for 24324b4 come from other setups (the
      paid 8B on a real pod, and the 2026-12-08 rehearsal's older shape), so they are not
      comparable with a0f7154's rehearsal.
19. **Recorded 2026-12-10: after the 8B session on a0f7154 failed C10.** A record of the
    user's answers and of the fix named before the next run; it changes no pass rule and
    no limit. Results: [phase1-m4-acceptance.md](phase1-m4-acceptance.md), "The box-type
    trial (2026-12-10, free)" and "The 8B session on a0f7154 (2026-12-10, paid)".
    - **What happened.** The user's words of about 18:15Z, typed: "i want you to try m8g
      medium and if that doesnt work then c8g large. i approve whatever terraform stuff."
      The box moved from t4g.medium to m8g.medium and then to c8g.large in a free trial
      (18:42:41Z to 19:52:11Z). The user's words of about 19:44:46Z, typed: "yes on keeping
      c8g large for now. and yes on the paid run. C0 confirmation still holds, no auto pay
      or auto reload or top up as of this moment. is that all thats needed?" The paid 8B
      session on a0f7154 (20:09:42Z to 22:20:37Z, on c8g.large) FAILED: driver exit 1, 20
      items PASS, C10 FAIL, C18 PENDING (its console look not made). C10: (c) gateway TTFT
      p95 727.787 > 402.058 ms and TPOT p95 45.277 > 42.681 ms; (a) direct TTFT p95
      408.818 > 391.954 ms; (b) 727.787 > 418.818 ms; c2 9.528 <= 11.743 ms and (r) held;
      C11 4.454 ms. The FAIL stands for a0f7154.
    - **The measured causes, from the read-only diagnosis** (`m4ops/m4-a0f7154/evidence/
      8b-2/diag/DIAGNOSIS.md`; not a verdict). The engine stopped five times in C10, about
      2.5 to 6.8 s each, while it compiled vLLM 0.30.0's Triton sampling kernels
      (`_topk_topp_kernel`, the three `_topp_sb_*` split kernels, `_gumbel_sample_kernel`),
      each stop starting when the driver's once-a-minute sampled trickle request reached
      the pod during greedy load; `_topk_log_softmax_kernel` compiled earlier, at 20:22:13Z
      on C5b's logprobs request, outside the stops; vLLM 0.30.0's V2 model runner registers
      no warm-up for these kernels ("JIT kernel warmup finished in 0.00s"), and, read from
      code (not seen on a second pod), every pod starts with an empty compile cache. With
      no stop in any direct repetition, rule (a) still missed by 16.9 ms; no product fix
      for that part is known.
    - **The user's answers** (question form, read at about 23:34:04Z;
      `m4ops/m4-a0f7154/evidence/8b-2/user.txt`, its last section), exact: (1) "Build all
      of it now (Recommended)", for the fix of the engine stops (three pod changes: a
      pre-compile plugin, a warm-up and a must-be-clean probe before ready, a compile guard
      after ready; and more host records in the pod sampler); (2) "Both runs
      (Recommended)", for paid measurements before another full 8B session (option text:
      "Bench run first (about $1-1.50 with its smoke, cap $3, bench budget), then the probe
      pod (about $1.10, cap $2.50, inside M4's $48). Recommended because the bench run is
      the only one that separates a slow host from what our pod adds, and the probe is the
      only one that proves the freeze fix before a gate session."; the probe pod in it
      changes answer 13's "no separate diagnostic pod run", as the form's text for the
      option "Only the probe pod" said: "Reverses your 2026-12-09 choice of no separate
      diagnostic pod"); (3) "Yes, switch to m3
      now (Recommended)" (the box is in mode m3 since its poolmgr start at
      23:34:46.029Z); (4) "Write now, merge when green (Recommended)", for this record.
    - **The fix named before the next run.** For the engine stops: the work on branch
      `pod-freeze-fix`, PR #141 ("pod: compile the sampler kernels before ready (vLLM
      plugin, warm-up and probe, compile guard)"), opened on 2026-12-11 at 00:18:35Z. When
      this was written it was open, not merged, not in a release and not measured. For
      rule (a)'s miss without a stop, no fix is named.
    - **The box.** The decision the box's move changes: M3 spec §15 D3, "Instance
      architecture": "Keep `t4g.medium` (arm64), as plan §3." §5's and §6's statements
      about the t4g.medium hold up to 2026-12-10, as marked there.
20. **Decided 2026-12-11: a pod refused before its engine starts (PR #145).** The owner's
    message, read at about 2026-12-11T06:04:19Z (the PC clock), one pasted block of six
    numbered decisions with no other words; its item 4, exact: "PR #145: a create answer
    with a persistent volume fails the run, but first run one cheap L40S smoke on that
    code to see what a real create answer says, before any FP8 smoke. A pod refused before
    the engine starts is not one of the two FP8 smoke runs; record it with its cost and
    tell me before creating another. No automatic retry of a misplaced pod. Yes, count
    refused pods' money in the bench's spend." This changes §3 step 3 and answer 9(c),
    which kept out of the two runs only "a run that never got a pod". How PR #145 builds
    it (the operator's reading, not the owner's words):
    - **A persistent volume fails the run.** A create answer whose `mounts.persistent`
      names a volume: the pod is terminated, the run fails, and its `pod_refused` event
      names the volume (`reason` `persistent_volume`).
    - **The money.** Every pod the bench creates and refuses before its engine starts is
      in the bench's spend (`bench_spend`, which `max_spend`, the overall cap and the
      next `bench plan` read): at create, one row of the pod's rate (as any pod is
      accrued: the larger of its API `cost` and `bench/prices.yaml`, plus its disk) times
      its life, from just before the create to the terminate's answer; at start (the
      placement read in the pod), the pod is a host already and its own rows count it,
      so its refusal row holds 0. "At create" includes a pod a failed create made anyway
      (no answer, a 5xx, or a 2xx the bench cannot use), which the bench finds by its
      name and terminates (`reason` `create_failed`). An estimate: RunPod's billing is
      the record. For a persistent volume the estimate is known to leave out the
      volume's own charge, which bills apart and has no price in the bench: the event,
      the spend row and the record say so (`excludes`, `spent_excludes`); before the
      owner is told, the operator checks in RunPod that the volume is deleted and reads
      its charge in RunPod's billing; M4's C0 refuses such a record (its cost is known to
      be too low), so the owner decides how it counts. C0 refuses a record for the same
      reason when a pod refused at create was not terminated (its terminate failed,
      `terminated` not true): no teardown knows that pod, it can bill until its TTL
      watchdog or the reaper stops it, and the bench accrued it only up to the failed
      terminate. Each kept pod's `terminated` goes into `m4-start.json`.
    - **A create whose pod is not known** (added after review; the owner's answer in the
      question form read at about 2026-12-11T07:48Z, the option chosen: "Fix, then merge
      (Recommended)", to the question "PR #145 (bench: refused pods' money counted, the
      FP8 smoke count, your item 4 recorded) is green and reviewed with one finding left:
      a pod made by a failed create can go uncounted when the bench cannot find it (rare;
      up to about $1.18). It changes how M4 counts smoke runs, so it needs your own yes.
      Merge it?"; the option's description: "A worker fixes the finding: such a create is
      recorded and holds the next RunPod run until you are told."). When a create gets no
      usable answer and the search by its name raises or finds no pod, the bench cannot
      know whether RunPod made a billed pod. It records `pod_create_unknown` (the pod's
      name, the create's status and error, the search's error or "found no pod"), one
      spend row of $0 with the note "unknown pod: RunPod's billing is the record", and
      holds the next RunPod run until the pod's name is given with `--after-refused-pod`.
      Before that, the operator checks RunPod's pod list for a pod of that name and
      RunPod's billing for its charge, and tells the owner. Both of the run's records
      list it (`unknown_creates`), and M4's driver refuses such a record (as for
      `terminated: false`): its cost is not known to be complete.
    - **Not one of the two runs, decided by recorded facts.** The bench writes
      `refused-before-engine.json` only when the run's own events show a `pod_refused`
      (or a `pod_create_unknown`) and no `engine_started`; the 70B's C0 takes it as
      `--fp8-smoke-refused`, keeps it in `m4-start.json` with each pod's id and reason,
      adds its cost to M4-to-date and does not count it in `MAX_SMOKE_RUNS`. Without
      that file the run counts (given as `--fp8-smoke-record`, answer 21). `MAX_SMOKE_RUNS` (2), the $1.25 smoke cap, the $35 and
      the $48 are unchanged by PR #145 (PR #150 then made the cap and the total one
      number, $52.50, answer 23).
    - **Tell the owner before another.** After a RunPod run with a refused pod, `bench
      plan` (so `bench run` and `bench reproduce` too) refuses the next RunPod run, exit
      3, until each refused pod is named with `--after-refused-pod <pod id>`. Who needs
      it: the owner, who asked to be told before money goes to another pod. The flag is
      the operator's statement that the owner was told; the bench cannot check that,
      and records it in the run's events (`after_refused_pods`). It holds every RunPod
      run, not only the FP8 smoke (the operator's reading; the stricter one).
    - **No automatic retry.** A misplaced pod ends the provision; no other pod is created
      (a test counts exactly one create).
    - **The cap still holds by plan** ($35 when PR #145 was written; $52.50 since answer
      23; the check reads `M4_CAP_USD`). Refused runs are not held out of M4's open cap,
      so before each FP8 smoke run the driver checks M4-to-date + $1.25 x the counted
      runs still allowed ≤ the cap (§3, stop rules, "Before each FP8 smoke run").
    - **The L40S smoke first.** `runpod-smoke-lab-terms` (one Secure 1x L40S pod,
      `max_spend` $1.00) on a commit with PR #145's code, before any FP8 smoke: the
      steps and what each answer means are in `runbook-runpod.md`, "Before the FP8
      smoke: one L40S smoke that shows a real create answer". If its create answer names
      a persistent volume, that smoke fails by the rule above, and that answer goes to
      the owner before any FP8 smoke. Its cap: the owner's answer in the question form
      asked at about 2026-12-11T07:47Z and read at about 07:48Z (the PC clock), to the
      question "Your item 4 asked for one cheap L40S smoke on PR #145's code before any
      FP8 smoke, to see what a real create answer says. The spec is
      runpod-smoke-lab-terms: one L40S pod, cap $1.00 from the bench budget (planner
      estimate $0.30, worst case $0.83). It runs on the operator EC2 after #145 merges.
      Go, with that cap?", the option chosen: "Go, cap $1.00 (Recommended)". It still
      waits for PR #145's merge; this PR runs nothing and changes no cap.
21. **Decided 2026-12-11: one more FP8 smoke run after a pass (PR #145).** The owner's
    answer in the question form asked at about 2026-12-11T07:47Z and read at about
    07:48Z (the PC clock), the option chosen: "One more after a pass (Recommended)", to
    the question "A 70B retry after a failed 70B runs on a new release, and that release
    needs its own FP8 smoke run. As PR #145 is built, no FP8 smoke may start once one has
    passed, so the retry your $52.50 cap covers could not run. What should the FP8 smoke
    rule be?"; the option's description, exact: "A second counted run may start after a
    pass, only for a new 70B release; still two runs in all. Costs nothing beyond what
    $52.50 already prices. If run 1 fails, run 2 goes to the first 70B and no retry is
    left. It changes the recorded smoke rule in #145. Recommended because without it the
    70B retry you chose to cover cannot run at all." This changes §3 step 3 and the stop
    rules, which allowed no run once one had passed. How PR #145 builds it (the
    operator's reading, not the owner's words):
    - **The rule, by recorded facts only.** Before each FP8 smoke run
      (`plan --before-fp8-smoke`): fewer than `MAX_SMOKE_RUNS` (2) counted runs so far;
      and, if a counted run passed, the release on the box differs from the commit that
      run was made on. A refused run (answer 20) uses no run.
    - **Where the facts come from.** The bench writes `run-record.json` at the end of
      every run: its id, `git_sha` and `git_dirty` (the bench's `git_info`, the values its
      provenance carries), its status, its recorded spend, and the facts of §3 step 3's
      pass rule (which cells' engines started, which have a `quality` event, the `gate`
      events with their reasons, `quality_failed`, `divergence_failed`). The driver takes
      it as `--fp8-smoke-record` and applies the pass rule itself, plus the status
      `completed`. The commit counts only when the tree was clean. The facts of each run
      are never the operator's typing: a run given as `--fp8-smoke <run id>
      --fp8-smoke-usd <usd>` (no record) counts, but its result and commit are not
      recorded, so it lets no further counted run start and cannot be the 70B's smoke.
      The release on the box comes only from the acceptance directory's `release.json`
      (a typed `--release` must agree with it and never stands in for it).
    - **The driver's own list of runs** (added after the review of ad11717). Which runs
      exist is not a fact the bench can hand over by itself: a run whose record is never
      given would be missed. So the driver keeps its own list in `m4-start.json`. Each
      run is saved when its record is first given, by the check before a smoke run or by
      the 70B's C0 (a failed C0 too); later checks need no record again. When the check
      exits 0 it also adds the start it allowed (the box's release and the time) to the
      list of starts in `m4-start.json`, kept for good (added after the review of d884ea4:
      round 7 dropped a start once a record answered it, so a record given later was never
      compared with it). The next check, the 70B's C0 and `verdict` (M4's `verdict`, deleted on
      2026-12-21; the same below in this item) are refused until a
      run record (`run-record.json` or `refused-before-engine.json`) of a run that began
      at or after that time (and before the next start) is given; with no such record
      (the bench wrote none), the operator goes to the owner.
      A run's record now carries its `started_at` and `ended_at`, and `pods_seen`: a run
      that got no pod and spent nothing (it only waited for stock, or the bench's planner
      refused it, for which the bench now also writes a record) answers its start and is
      not one of the two. C0, the check and `verdict` also refuse a counted run on the
      commit of a passed run that began after that pass (or when either start time is
      not recorded). Each counted run is matched to the start it answered, the latest
      start at or before its recorded start time, and its recorded clean commit must be
      that start's release (added after the review of 9d6cca0). Otherwise a smoke run from
      a checkout at another commit C, while the box stays on release A, would read as a
      pass on an older release and allow a second counted run on A. A counted run with no
      recorded start time or no start before it, and a second run on one start, counted
      or not (started without its own check; one run of any kind per start is the
      operator's reading, the stricter one), are refused too (added after the review of
      d884ea4). All of this is read from the whole list of runs and starts, so the answer
      does not depend on the order the records are given in, nor on which command (the
      check, the 70B's C0, `verdict`) sees them first; each problem stays, and the next
      check, the 70B's C0 and `verdict` are refused until the owner decides. A run given
      again whose id is already kept is refused, and the kept run stays, unless it is the
      same entry or a bench record that replaces a typed `--fp8-smoke` entry at a cost at
      least as high (added after the review of d884ea4, where a typed cost of $0 had
      replaced a recorded $1.20). A run whose pods were all refused before any engine
      started has two bench records with one id (`refused-before-engine.json` and
      `run-record.json`); the driver takes it only by the first, and refuses the
      `run-record.json` of such a run (`refused_pods` or `unknown_creates` set, no
      `engine_started_cells`), so the order the two are given in cannot make it one of
      the two runs (added after the review of 0a79936, where the run-record given first
      made it a counted, failed run). What
      this still depends on, plainly: the driver sees only the runs
      whose records are given to it. If the operator starts a run without the check and
      then never gives that run's record, the driver cannot see it. Starting a run
      without the check is against the runbook; giving every record is the operator's
      duty, and the PR text says so.
    - **Stricter than before, for the 70B's C0.** C0 now needs a counted run recorded as
      passed on the release's commit (the spec's "on the M4 release's commit", which only
      the operator's MANUAL answer checked before); the MANUAL answer is still asked. A
      pass with no recorded commit allows no second run and is not this release's smoke.
      `verdict` asks the same of `m4-start.json`.
    - **The money.** Nothing changes in the caps here: `MAX_SMOKE_RUNS` 2, the $1.25 smoke
      cap, `M4_CAP_USD` (PR #150 changes it to $52.50, answer 23). Since one counted run
      may still start after a pass, r (§3, the open cap) is now the counted runs not yet
      used, so after a pass with one run used $1.25 stays held out, in the 70B's session
      too: there the open cap is the cap − M4-to-date − $1.25. Before a second run on a
      new release, §3's check still needs M4-to-date + $1.25 ≤ the cap (a test shows the
      arithmetic at $52.50: $51.25 + $1.25 = $52.50 may start, $51.26 may not; at the $35
      cap this was written for: $33.75 + $1.25 = $35.00 may start, $33.76 may not).

22. **Decided 2026-12-11: the 70B's price row.** The user's message, read at about
    2026-12-11T06:04:19Z, decision 1, exact: "70B price row: yes, update it to RunPod's real
    price for 2x H100 SXM. Read the price from the API, show me the number and what it does
    to the 70B's budget, and put it in the release the next 8B runs on." The API read
    (2026-12-11T06:05:17Z, a public `gpuTypes` query, no key): $8.78/h for a Secure Cloud
    2x H100 SXM pod, stock "High" (it was $7.98/h, read 2026-10-08). `bench/prices.yaml`
    holds it since (PR #150). What it does: the 70B's price ceiling $9.24/h (it was
    $8.42/h), its `plan` $23.87 (it was $21.75), the reaper's tail on the 70B $23.10 (it
    was $21.05), the guard's reservation per 70B create $2.9267 (it was $2.66) (§6).
23. **Decided 2026-12-11: M4's driver cap and the user's M4 total, one number, $52.50.**
    The user's answer in the question form (asked at about 07:29Z, read at about
    07:46Z). The question, exact: "M4's driver cap and your M4 total (one number for both;
    today $35 and $48). The 70B now plans $23.87 at RunPod's new price, so under $35 no 70B
    retry fits. Which number?" The option chosen: "$52.50 (Recommended)". Its description,
    exact: "Covers your whole list at the high estimates: one 70B, both FP8 smoke runs,
    one 70B retry on a new release (with its own 8B), and 2 more 8B tries before the
    first 70B. No top-up. Thin margins if all costs are high: $0.32 on the cap, $0.23 on
    the balance. Up to $4.50 more than today's $48. Recommended because it is the only
    option that covers the list, and the most the $50 balance plus $2.50 of bench-paid
    smoke can back." So `M4_CAP_USD` is $52.50 (it was $35 from 2026-12-01) and the
    user's total for all of M4 is $52.50 (it was $48 from 2026-12-05, answer 11). C0's
    MANUAL `cap_usd` answer is 52.50. The serving balance check is unchanged (at most $50,
    at least the session's plan). Answer 8's acceptance and answer 11's other parts stand
    as given. Note by the operator, not the user's words, recorded with the answers: as
    PR #145 was built, no FP8 smoke may start once one has passed, so the "one 70B retry
    on a new release" in the description needed a further rule change, which the user
    was asked next. The user's answer is answer 21 ("One more after a pass
    (Recommended)"), built and merged with PR #145. How it works at $52.50 (the operator's
    check, from the driver's formulas): the second run's $1.25 stays held out after a
    pass (r = 1), so before the first 70B the driver needs M4-to-date + $1.25 + the 70B's
    plan $23.87 ≤ $52.50, that is M4-to-date ≤ $27.38 (≤ $28.63 had r been 0); the 70B
    retry runs at r = 0 either way, so its check (M4-to-date ≤ $52.50 − $23.87 = $28.63)
    is the same as without the hold. The $1.25 held earlier is the money the second run
    then spends, so the hold takes nothing from the list the cap was chosen to cover.
24. **Decided 2026-12-11: the serving guard, $29.50, checked by C0.** The same form. The
    question, exact: "The pool manager's monthly spend guard (today 32.5). It is the only
    code that stops pods the manager creates on its own. Which value?" The option chosen:
    "$29.50, checked by C0 (Recommended)". Its description, exact: "Admits every pod your
    list needs. A lost manager after its own second pod then ends at $49.67 at most,
    inside the $50 balance. Cost: in a narrow case (the driver counting over 1.7% more
    than RunPod bills; measured 0.94%) a 70B start could be refused, which is recorded as
    a FAIL. Recommended because it is the only value that keeps the lost-manager case
    inside the money in the account." So both M4 serving files hold `monthly_cap_usd:
    29.5`, `m4_session.SERVING_GUARD_USD` is $29.50, and C0 and the probe refuse a
    serving file whose guard is not exactly $29.50, or is above $29.50 less M4's spend in
    earlier UTC months (both checks apply; before, any guard up to 32.5 less that spend
    passed). Where the number comes from: §6, "M4's money from 2026-12-11" and "Lost
    manager".
25. **Decided 2026-12-11: "Re-runs after a FAIL" confirmed for M4; a no-capacity stop.**
    The user's message, read at about 06:04:19Z, decision 3, exact: `"Re-runs after a
    FAIL": confirmed as written in CLAUDE.md, for M4.` So that rule (CLAUDE.md,
    "Acceptance gates: no explained misses", "Re-runs after a FAIL"), until then the
    operator's reading, is the user's rule for M4, as written. The user's answer in the
    second question form (asked at about 07:47Z, read at about 07:48Z). The question,
    exact: "If a paid 8B or 70B session stops because RunPod has no capacity (no pod made,
    $0), the driver records the session as FAIL. May the same release run again, or does
    it need a new release like any other FAIL?" The option chosen: "Same release may
    re-run (Recommended)". Its description, exact: "Read as the rule's own clause: a
    pre-defined, automatically detected invalid measurement. Nothing was measured and
    nothing was spent. The stop stays in the record as it is. Recommended because no
    release 'that changes the product for the measured cause' can be named when nothing
    was measured." So a paid session that stops on `no_capacity` (§3, "No capacity"),
    with no pod made and $0 spent, may run again on the same release; its stop stays
    recorded as it is. No code changed for it: the driver does not refuse a session on a
    release whose earlier session failed (C0 refuses a live row, a hold, a pod RunPod
    still lists, and the money and report checks of §4), so the rule is the operator's to
    follow.
26. **Decided 2026-12-11: the calendar, a smoke failure that leaves no run, refused or
    misplaced smoke pods, and the 70B's customer price.** The user's typed message, read
    at about 2026-12-11T07:56:21Z, items 1 to 4, exact:
    - 1: "The calendar: yes. Plan for the last 70B (a retry included) to be done with
      every M4 pod gone before 2027-01-01 00:00Z, and the teardown by 2027-01-03." So §3,
      "The calendar".
    - 2: "A smoke failure that leaves no run for a release that needs one: stop and ask
      me." So §3, stop rules, and §3 step 3.
    - 3: "Refused or misplaced FP8 smoke pods: count them in the bench's spend and in my
      M4 total, by hand, as you recommended." So §6, "FP8 smoke".
    - 4: "The 70B's customer price: I decide after M4. Record that the row is under my
      20% rule until then; change nothing now." So `config/models.yaml` records it
      beside the 70B FP8 row and in its header, with the arithmetic: the row's cost at
      the SLO, measured at $8.0156/h, is about $0.5230 / $0.7299 per 1M input / output at
      $8.8156/h ($8.78 + the 260 GB disk), so its prices ($0.571 / $0.797) are about cost
      plus 9.2% on each side. No price changed.
    Items 5 and 6 of the same message are operator actions, not rules for M4 (recorded in
    `docs/PLAN.md`, Decisions, "Money and rules after the price change (2026-12-11)").
    Nothing in this answer changes a limit, a price or the driver's code.
27. **Recorded 2026-12-12: rule (a) after the Lab-terms draws and the probe.** A record;
    it changes no pass rule and no limit. Four bare pods on the Lab's terms on 2026-12-11
    gave TTFT p95 geometric means 362.181 / 351.249 / 367.015 / 342.373 ms against the
    Lab's 338.9468 (high 360.854), read by their before-the-run note as bands C / B / C /
    A (`m4ops/m4-a0f7154/evidence/w3-lab-terms/`). The probe of 2026-12-11 on 2bf3a65
    (attempt 1, pod ta27y2xbmrnjqn, US-MO-1; `m4ops/m4-2bf3a65/evidence/probe-1/`): the
    freeze fix OPEN as the kit printed it (the compile guard's watch through the end of
    step (c) not shown; 3 of 15505 sweep requests answered 502); the sampler's TTFT and
    TPOT bands (A). The user's answer (a pasted block in the operator session, at
    2026-12-12T01:34:30Z), exact: "My answers to the direct-path decision: 1. Rule (a):
    unchanged, plus the RTT field in the records. Merge #151 when it is green and
    reviewed. 2. Speed check: not now. 3. Reading 1, used once. No correction of rule (a)
    is named. 4(iv). The OPEN result: Not held. 6. More draws: not now. Engine or config
    work: not now. The two free reads: after M4. 8. The pod proxy's 502: fix it in the
    next release. Item 5 is moot after the probe, so "do not build the next release until
    I have answered item 5" no longer blocks the next release.". Recorded: C10 rule (a),
    its code and the Lab row are unchanged. The C10 records hold each request's connection
    min_rtt (ms) at its response headers (direct path: the round trip to the pod; gateway
    path: the Docker-bridge round trip to the gateway, not to the pod), information only.
    How "Re-runs after a FAIL" (M4 spec §9 item 25, `main` f2234985) applies to rule (a)'s
    miss of 2026-12-10: reading 1, "3. Reading 1, used once. No correction of rule (a) is
    named.": the next counting 8B may run on a release that changes the product for the
    FAIL's measured cause (the engine freezes, #141); rule (a) is measured again there.
    Used once: after a second rule (a) miss with no measured cause, no counting 8B runs
    until a release changes the product for a measured cause of it, or rule (a) is
    corrected to measure the right thing at least as strictly. Whether a correction
    measures the right thing is the user's own decision, recorded by name, never the
    operator's reading. Corrections of rule (a) the user judges, by name, to measure the
    right thing at least as strictly: none, "No correction of rule (a) is named.". (Its
    used-once hold does not stop the next counting 8B after f6ed82b: the user's own
    decision A of 2026-12-14, §9 item 30.) (2026-12-24: "to measure the right thing at least
    as strictly" is replaced by item 36; no correction of rule (a) is named by that, and no
    hold is lifted.) The
    probe of 2026-12-11 on 2bf3a65 (attempt 1) read the freeze fix OPEN, as the kit
    printed it, and the sampler's TTFT and TPOT bands (A) (BEFORE-PROBE §3). OPEN, and any
    print that is not one of BEFORE-PROBE §2's readings, is never "shown" and holds a
    counting 8B until the user decides that case (the operator's reading, not the user's
    words). For this OPEN: not held: the next counting 8B does not wait for a second
    probe; this OPEN stays OPEN in the record and is never read as shown, "4(iv). The OPEN
    result: Not held.". A fix for the pod proxy's 502 in the case a free CI test
    reproduces (the probe's three 502s, 3 of 15505 sweep requests; their cause not
    measured, and the fix may not remove them) goes into the next release, "8. The pod
    proxy's 502: fix it in the next release.". The cases the probe did not give (freeze
    fix "shown", "not shown" or "not measured", or no probe result; a sampler band (B),
    (C) or "not measured") have no answer here (the operator's reading, not the user's
    words). The FAILs of 2026-12-09 and 2026-12-10 stand.
28. **Decided 2026-12-12 (18:42Z), the user, by name: C10's rules (a) and (c) are judged against a bare-engine arm on the same pod, not against the October Lab row.** The user's words, exact (user.txt lines 218-235: the rule change and the answers to CHOICES.md; the message's opening lines and its closing paragraphs on B1, merges and the session are not repeated here):
    "Rule change for C10 (mine, by name): judge the platform against the bare engine on the same pod, not against the October Lab row.
    - Each C10 run also measures a bare-engine arm on the same pod (the note's choice 3 arm: loopback client on the pod, the Lab's request body).
    - Every C10 limit that today compares against the Lab row (TTFT p95, TPOT p95 and tok/s, on the direct path in rule (a) and on the gateway path in rule (c)) becomes a comparison against that same-pod bare arm plus an allowance. The Lab row's numbers and the bare arm's reading against the Lab are recorded next to them as information only, never a pass rule.
    - Rule (b), c2, (r) and the error limits stay as they are. (2026-12-25: (b)'s and c2's
      direct figures leave the direct client's own handshakes out: item 43.) (2026-12-24: replaced for
      rule (b) only, by item 37.)
    - I know this drops the October number as a pass limit, so it is not "at least as strict" as the old rule. I decide it anyway: three sessions showed the old rule measures which machine RunPod hands out, not what the platform adds. I judge that the same-pod comparison measures the right thing.
    - The FAILs of 12-09, 12-10 and 12-12 stand. Sessions without a bare arm are NOT RUN under the new rule, never a pass.
    - Before you build anything, bring me one package for one yes: the exact wording (CLAUDE.md, the spec's C10 row and item), each allowance with who needs it and where the number comes from, how often a perfect product would fail it by noise alone, what it costs per C10 run, and the same for the 70B's arm. The allowances are fixed before any bare-arm data and never moved after a run.
    - Yes to one trial pod for the arm, cap 2.50 of M4 money. Tell me before anything would make the 70B retry give way.

    1. Measured cause: (b) no. The correction above is what opens the next counting 8B for rules (a) and (c).
    2-A1. Speed check: not now.
    2-A2. Same-pod bare arm: named, in the changed form above (I say it is necessary).
    2-A3. Pod records: not now.
    2-A4. More draws: not now.
    2-A5. Engine or config work: not now.
    2-A6. Ask RunPod: no.
    3. Rule (b): B1 measure first, I say it is necessary, without the pre-dispatch split. A fix for the pause B1 measures in the rehearsal counts as the product change for rule (b)'s miss.
    3b. Minute waits: nothing now."
    The package approved on 2026-12-13T03:39:01Z ("Yes to the C10 bare-arm package of 2026-12-12 as written, new-connection rule, rehearsal reading and order included; record PR may merge when green and freshly reviewed.") fixed what follows before any bare-arm data. None of it is moved after a run, the trial pod's run included. (Except by the user's own decision by name: the TTFT allowance of (a) and (c) moved from 10 ms to 20 ms on 2026-12-14, the user's decision A, §9 item 30.) (2026-12-24: by the owner's own decision by name, the order gains three shared windows and the rehearsal's (b) is read from one: item 37.)
    - The arm: as in §4 C10. Two departures from the note's choice 3, approved with the package: the pod sampler stays on in B, so its stall sign keeps watching B's window and its cost falls on all three arms alike; B opens one loopback connection per request (the Lab's way), so it cannot race uvicorn's 5 s keep-alive. B's client holds its output until its window and drain end. It is started from the SSH session's stdin by a small loader (§4 C10), because plain `python3 -` reads stdin to its end before it runs and so cannot keep the stop line open; no rule changes with that. B's send is stamped before its connect (the Lab's client), so its TTFT holds the loopback connect (its wire − sent is reported per bare repetition, information only); it leaves each connection at `[DONE]`; a body cut short is an error, recorded as `IncompleteReadError` (the bench's client calls it `RemoteProtocolError`; the same status). B's client needs CPython 3.12 or newer, the version the repository assumes for the serving pod's interpreter (services/podproxy/src/loom_podproxy/bundle.py, TARGET_PYTHON "3.12": "vLLM images ship CPython 3.12 on x86_64 Linux"; config/serving-artifacts.lock's python "3.12" is the proxy bundle's wheel target, not a check of the pod's python3); an older one refuses before it runs, a test-client fault (1) (`m4_c10_bare.MIN_PYTHON` (3, 12); CI installs 3.11 and 3.12, so the client's process tests show both the run and the refusal). Whether the pod's python3 is 3.12 or newer is NOT KNOWN until a B preflight records it (the trial pod's is the first); if it is older, every B session refuses and C10 is "not measured", a failure. The order G0 D0 B0 | B1 D1 G1 | B2 D2 G2 (the operator's choice, approved with the package) keeps the gateway and direct repetitions in today's order (G D | D G | D G), so rule (b)'s exposure to an engine that drifts during C10 is unchanged on a straight-line drift (G − D slot distance −1, +1, +1 per repetition, as today), and puts each bare repetition next to its paired direct one (D0 B0, B1 D1, B2 D2); it never runs two gateway repetitions in a row, and each gateway repetition is first or comes right after a direct one. Its cost: B's mean slot is 4.67 of 9 against D's 5.00 and G's 5.33, so on an engine that slows steadily during C10, as in all three stored sessions, B reads faster than D and G, and (a) and (c) are stricter by about 0.34-0.63 ms and 0.68-1.26 ms on the engine mean (COMPUTED on an INFERRED straight-line drift from the three stored sessions; at the p95 NOT KNOWN); an engine that sped up during C10 would loosen them by as much.
    - Allowances (the user needs each; source named):
      - TTFT 10 ms in (a) and in (c): copied from §9 Q3's 10 ms gateway budget (the pod hop gets the same budget as the gateway hop). (c) keeps its own + 10 ms, and both rules keep their RTT terms unchanged. From 2026-12-14 it is 20 ms, no longer copied: the user's decision A on the pod-hop figures of the f6ed82b 8B (§9 item 30).
      - TPOT 1.0 ms on both paths: the operator's choice of about 4 × 0.237 ms. The 0.237 ms is the same-pod noise between two arms in a 3-repetition difference (COMPUTED from 12-10's and 12-12's per-repetition G − D). The factor was chosen so that a 0.3 ms shift fails under 0.2%. At 12-10's stall-free shift (0.465 ms, COMPUTED from the MEASURED per-repetition TPOT, m4-8b.json of 12-10) a product fails 1.19% (COMPUTED); that target is not met there.
      - tok/s 1% on both paths: copied from the 1% error limit.
      - The 70B uses the same values, copied from the 8B on this date.
    - B's validity numbers (the user needs each, so that a B that is slow for a reason other than the platform cannot loosen (a) and (c)):
      - Copied from today's direct-path checks: send lag p99 50 ms; 95% of a core for 3 slices of 5 s; loop lag p99 over the paired direct repetition's + 1 ms; cached share gap 0.01; the 20 s start lead. The loop-lag limit is copied from a check that compares two clients on the same host (the box). B runs on the pod, so here it compares clients on two hosts.
      - New: zero rise of the engine cgroup's `cpu.stat` `nr_throttled` (as the pod sampler reads it) in B's window. Zero because any throttling in B's window could slow B. The pod sampler records that counter today, but no C10 check uses it. Throttling outside that cgroup is not seen, and whether B's client runs inside it is NOT KNOWN (docs/m4-c10-bare-arm-package.md, section F6).
      - New: vLLM's TTFT mean in B's window at most 5 ms above the paired direct window's. Source: the largest stored same-pod gap between two arms' vLLM TTFT means in a repetition without a gateway pause or stall, 3.594 ms (COMPUTED: G − D of vLLM's TTFT means, 12-09 repetition 2, MEASURED in m4-8b.json; the three repetitions with the gateway's pause or stall, 47.48-277.341 ms, are left out, because a gateway pause bunches the gateway path's requests and so moves its engine mean (INFERRED)), plus a margin the operator chose. The mean alone lets B's p95 rise by up to about 40 ms per repetition (COMPUTED under an INFERRED pause model), which is why the next check exists.
      - New: B's longest all-stream chunk gap at most 50 ms above the paired direct repetition's. The gap is the longest time in the window when no measured stream got a chunk while at least one measured stream had its first token and was not done. 50 ms is copied from the send-lag p99 limit, another check. How long the gap is normally is NOT KNOWN.
      - New: for every measured request id, B's scheduled time, prompt tokens and completion tokens equal the paired direct row's. This is an identity, so it needs no number. G and D already match exactly on 12-10 and 12-12 (MEASURED).
      - New: a free CI test runs the bench's client (as `m4_c10_direct` runs it) and `m4_c10_bare` on one scripted stream with known first-token and token times, on a virtual clock that only the stub engine moves (the socket replaced; every other part of each client runs), so every stamp is the scripted time. Each client must give the scripted figures, and their TTFT, TPOT and tok/s percentiles must agree within 0.5 ms (`BARE_CLIENT_AGREE_MS`; the note's proposal, not measured). So the 0.5 ms agreement of the two clients is shown on a virtual clock, where every stamp is the scripted time. On real loopback sockets under CI's load the two clients' TTFT p95 differed at the median by 0.5 to 1.3 ms in 5 of 20 runs, B lower (MEASURED, CI run 49045144205 on d136d2c: failing medians −0.545 to −1.251 ms; the operator's folder on the PC (not in the repository): `m4ops/m4-2bf3a65/evidence/decisions/bare-arm-rule/work/final/agree-evidence.txt`), which is not gated: that real-socket form was removed from the build, because a 0.5 ms wall-clock bound cannot be held under CI's load, no timing-flaky test is kept, and a bound is never widened to make a test pass. A B that reads lower makes (a) and (c) stricter by as much; a B that reads higher would make them looser. The difference on a pod is NOT KNOWN. The real-socket tests of the two clients check behaviour, not that bound.
    - How B's validity is read (from the build; each new number's source in docs/m4-c10-bare-arm-package.md, section F8; none is a pass limit, and a reading that failed is a reason, never a pass):
      - Start: before each B repetition the driver reads the pod's clock against the box's over the manager's SSH and sends B its planned start in the pod's time (the box's planned start plus the measured offset). B's start more than 0.5 s from it (its lateness or earliness on the pod's clock plus half the width of the measured offset's bounds), or the offset not measured, or no start time printed: a test-client fault (1). 0.5 s is copied from the gateway client's start bound (GATEWAY_START_LATE_MAX_S, m4_items_load.py, for the same reason: an observer anchored to the planned start); B's consequence is (1), not the gateway's C10 failure.
      - B's window and drain: for the throttling count, B's chunk gap, the guard's and the sampler's cover and the signs, B's window runs from B's start + the warm-up to B's start + its duration + the drain timeout (8B 255 + 60 s, 70B 180 + 90 s, the Lab window), so it holds every measured request to its end (measured requests are aborted at the drain's end). Signs count when stamped up to that end + 6.0 s (Signs' latency, below); the cover and the throttling count stay on the window itself. The window read is made 2.0 s after that, at the window's end + 8.0 s, so a sign stamped by then and the sampler line that closes the window exist, but never later than 8.0 s past the later of the planned drain's end + 0.5 s (B's start bound) and the end of the driver's SSH call, so a pod clock stepped forward never makes the driver wait for it. A window that ends later (B started more than 0.5 s late and its call ended sooner) is read as it stands: its missing end line does not cover (2), and B's start is then a (1) fault as well. The wait runs in slices of at most 1 s, each through the session's checkpoint, so a stop or the time box is seen within a second. vLLM's TTFT mean and B's send lag, CPU and loop lag stay on the measured window, like the paired direct figures. B's chunk gap over its window and drain is compared with the paired direct repetition's over its measured window.
      - Signs in every B repetition: they are read for every B repetition whose pod the driver reached, whether or not B printed a result. With no start time from B they are counted from the driver's planned start on the pod's clock (the box's planned start plus the middle of the measured offset, or the box's time when the offset was not measured; B's warm-up included) to the later of the planned drain's end (that start + the duration + the drain timeout: 8B + 315 s, 70B + 270 s) and the end of the driver's SSH call (moved to the pod's clock), plus the signs' 6.0 s latency (below), because B's real start is then not known. No number defines that span. It holds all of B's load: B waits for its planned start, its client stops when the call ends (its stdin closes), and the driver makes this read before it starts anything else. With the offset not measured the span may be off by that offset (NOT KNOWN), and the repetition then also has that (1) reason. A sign is a product event, judged before any test-client reason; the repetition's test-client fault is recorded as well. For a repetition with no result only the signs are judged: its cover and throttling are not, so a hole in the sampler or the guard there, or a window read that failed (likely when the SSH link to the pod is the reason B printed nothing), can hide a sign; that repetition already makes the attempt invalid by its (1) reason, and the whole guard and sampler files stay in the pod-log archive. A repetition that printed a result without a start time has its cover and throttling judged over that planned span, warm-up included (stricter); it already has its (1) reason.
      - The signs are those `loom_poolmgr.podlogs.compiles_after` counts in the compile guard's and the pod sampler's lines: a guard `sign` line; a stall second (between two sampler readings: requests running, generated tokens flat, every GPU at 0%); a compiler process; a newly written compile file, or files the guard counted but did not list. The engine log is not read for B. Signs read but not counted: (2).
      - Signs' latency: on both branches (with B's start time or without it), a sign counts when it is stamped up to the checked window's end + 6.0 s (`BARE_SIGN_LATENCY_S`), the compile guard's own detection latency: its file walk every 5 s plus its look every 1 s (`WALK_EVERY_S` 5.0 and `LOOK_EVERY_S` 1.0 in services/poolmgr's pod_compile_guard, copied into the judge as `BARE_GUARD_WALK_EVERY_S` and `BARE_GUARD_LOOK_EVERY_S` and pinned to the guard's values by a test; not a choice). The guard stamps a sign line with the time it writes the line, not the time of the compile: it finds a written compile file only on its walk, and a compiler process or a monitor line only on its look. Every sign `compiles_after` finds stamped after the window's start and up to that end + 6.0 s counts: the guard's sign lines, the sampler's stall seconds and compiler processes, and new files (dated by their mtime). A sign stamped in the extra 6 s counts as B's: the stricter side, and that span carries no B load. The cover and the throttling count stay on the window itself. The read records the end it counted to (`signs.until`).
      - Cover: the sampler covers B's window when it wrote at least 0.9 lines a second in it and no gap between its lines, the window's edges included, is over 2.0 s; a paused sampler writes no lines, so it does not cover. The compile guard covers it when it started before the window, did not stop in it (a stop not known counts as a stop), wrote at least one summary per 60 s of it, and no gap between its summaries, the window's edges included, is over 120 s. A window read that failed, was cut or timed out, or found no guard file, no sampler file or no python3 on the pod does not cover. Each of these is (2). (2026-12-24, audit finding F30: a sampler line on which the stall sign cannot be read does not count as cover: one without a GPU utilisation or without the `vllm` reading (requests running and generated tokens), or whose line before it has no generated tokens, repeats the same scrape, or is no reading line at all (the first line, or the first after a start, pause or stop line). The window needs at least 0.9 a second of lines on which it can be read: the same fraction, `BARE_SAMPLER_MIN_LINES_FRACTION`, copied from the line count. A window with fewer, or a read whose count is missing or not a finite number, is "not measured" (2), never zero stalls. Item 38. Known gap: the 2.0 s limit is on missing lines only, and nothing limits how many lines in a row cannot be read. So a blind run of up to about a tenth of the window (about 27 s in the 8B's 270 s, about 24 s in the 70B's 240 s, COMPUTED from the 0.9) still reads as covered, and a stall inside it raises no sign. The sampler's own retry of a failed probe is product code and is not in this change.) On the 70B, B's checked window is exactly 240 s (180 + 90 − 30), so 4 summaries are wanted, and the guard writes them slightly more than 60 s apart (gaps 60.005-61.015 s, medians 60.027-60.031 s, MEASURED in four stored 8B guard files: probe-1's three and 12-12's C9 file): a window then holds only 3 in about 0.1-0.6% of windows, about 0.4-1.8% of 70B attempts, a perfect product's NOT RUN (COMPUTED by simulation on those timestamps, the operator's folder on the PC (not in the repository): `m4ops/m4-2bf3a65/evidence/decisions/bare-arm-rule/work/reconcile/package-fix-r1/gperiod.py` and gperiod_out.txt; the 70B's guard and the guard with B on the pod not measured, INFERRED to be the same). The 8B window, 270 s, held 4 in every simulated window. The count stays as it is: changing it is the user's decision.
      - Throttling: the rise is read from the sampler's last line at or before the window's start to its first line at or after the window's end, so a throttle inside the window never escapes and one just outside it may count; a missing line or field is "not read" and a fall "not one counter": both (2), never a zero rise. B's client's own cgroup `cpu.stat` is recorded, information only.
      - Same load: B's measured request ids must be exactly the paired direct repetition's and the plan's (the repetition's requests arriving at or after the warm-up); an id found more than once counts as missing; scheduled times are compared at the 0.001 ms both clients round to, and prompt and completion tokens on every id found once in both tables, whatever its status. B's or the direct rows not readable, or no paired direct repetition: (2).
      - Chunk gap: a chunk is one carrying generated content (the first token and each later token as the bench times them); a stream is done at its end (`[DONE]`), so the wait after its last token counts; the figure is in ms to the µs.
      - B's window is observed through the engine's page only: vLLM's TTFT mean is the TTFT histogram's sum over count between snapshots at the planned start + the warm-up and + the duration on the box's clock, as for the direct path. B's windows have no per-window docker-stats or gateway check (B's load runs on the pod; the whole item's docker-stats timeline still runs), and C8 and C9 read only the gateway and direct windows.
      - Missing inputs. A test-client fault (1): a gateway or direct repetition with no B repetition; a B repetition that did not run or printed no result; any figure B's client must print missing (summary, saturated count, send lag p99, start time, CPU slices, counts, connections, loop lag, rows, cgroup reading, chunk gap, python version, sha256); B's CPU slices not covering its window as the direct generator's must; B's or the paired direct loop lag missing; B complete with one of its three figures missing; a stop that came after B's run had ended. Not measured (2): B's or the paired direct cached share missing (no ok request reported cached tokens); the paired direct chunk gap missing; no measured B stream with a first token; vLLM's TTFT mean missing for either window.
      - The pod: no ready replica for a B repetition, or none in `serving_pods`, is the pod missing (a product event); B's repetitions count towards "the pod changed or missing"; a ready pod whose SSH endpoint is not in `serving_pods` is a test-client fault (1).
      - B's preflight runs once, after the gateway's and the direct path's. Its test-client causes (the SSH call or session failed or ended early, its output cut, the client refused or never ready, the client not this release's sha256, the python version or sha256 not recorded, the pod not reachable over SSH, no result, a stop) count on the first attempt only (the one that follows it): that attempt is invalid unless a miss stands (the existing single re-run), and the re-run attempt is judged on its own B repetitions; its other causes (not every stream answered 200, a stream without a first token, `cache_salt` refused or not known to be accepted, cached prompt tokens not reported on every stream) make (a) and (c) not measured on every attempt unless a miss of them stands. With no record of it, the first attempt has a test-client cause and later ones another cause. No ready replica, or none in `serving_pods`, at B's preflight is the pod missing, a product event, as in a B repetition (the stricter of the two readings; the pod not reachable over SSH stays a test-client cause). To tell a refused salt, the client sends one more request without it after a salted one got a 400.
      - Bounding, with B incomplete: each repetition's figures are recomputed from its rows (the bench's definitions; p95 by linear interpolation), each failed or missing request (not ok, its id absent or not found exactly once, or its times or token count missing) placed above every value, so there is no TTFT or TPOT bound once the p95 reaches one, plus the rows' 0.001 ms rounding, never below the repetition's own summary figure; tok/s is the answered tokens over the window, never above the summary's. A short request (ok, fewer tokens than asked) counts with its measured times (its TPOT when it has 2 tokens or more) and its actual tokens, and stays a (2) reason on its own. The 3 repetitions combine by geometric mean, as G's and D's; a repetition with no bound gives no bound. B's figures "as read" exist only when every B repetition printed its summary; a repetition with no result bounds nothing, so no miss of (a) or (c) against B can stand from it, and the attempt is invalid unless a product event or another rule's miss stands.
      - B's operational bounds (deadlines, waits and size limits, docs/m4-c10-bare-arm-package.md, section F8) are not pass limits: a breach is a test-client fault (1), or for the window read "not covering" (2), never a pass.
    - No bare-arm fault makes a pass:
      - Test-client faults, and a B preflight failed for a test-client cause, make the attempt invalid (for the preflight: the first attempt only; the re-run attempt is judged on its own B repetitions) unless a miss stands (the existing single re-run).
      - Other faults, and a B preflight failed for any other cause, make (a) and (c) not measured unless a miss of them stands. C10 is then NOT RUN, with no re-run, and G and D still run.
      - An engine stall or compile sign in B's window and drain is a product event: a miss, read for every B repetition whose pod was reached, whether or not B printed a result, and judged before any test-client reason.
      - With B incomplete, a miss stands if it holds when each failed or missing B request is counted the way that most favours the platform. A short B request is not counted so: it counts with its measured times and tokens, and stays a (2) reason.
      - If both attempts are invalid, C10 is "not measured", which the driver records as a FAIL.
    - The free rehearsal: the operator read "Sessions without a bare arm are NOT RUN" as covering the paid sessions (8B and 70B, stored and future). The user confirmed that reading with this yes. The rehearsal on mock pods cannot run B. Its C10 keeps today's rule: errors, (r) and the preflights are gated, and (a) and (c) are labelled "not measured: no bare arm", never "pass".
    - The "never looser" tests are rewritten so that every part of C10 other than the Lab terms of (a) and (c) and (a)'s new-connection term stays never looser, on 6,144 combinations of raw facts (today's 1,536 and two more facts, a path's error rate over 1% on the gateway and on the direct path, so the error limits with B present are in the loop itself). Those terms are exempt by this item only. In those loops the direct repetitions carry no request rows, so (a) reads D as measured there; a separate test shows the new-connection term exempt by this item only: the same data misses (a) without the term and passes with it, still misses when the qualifying requests' handshake took 2 × RTT + 30 ms or an earlier connection sat idle at their send, and (b) reads D as measured in every case. The c2-only-adds and B-only-adds loops run on the 1,536 combinations without the two error facts; the error limits are in the never-looser loops. The frozen old-rule file is not edited.
    - The stored sessions: the C10 FAILs of 2026-12-09, 2026-12-10 and 2026-12-12 stand. Those sessions have no bare arm, so their (a) and (c) are NOT RUN under this item (an error-limit miss would still stand), never a pass. `scripts/m4_c10_c2_stored_data.py` prints that reading (information only): (a) and (c) "not measured: no bare arm" unless their error limit was missed (a miss) or a path input was invalid (invalid); every other rule, product event and invalid reason as stored. Given a records file as its second argument, it also prints rule (a)'s new-connection reading per direct repetition (information only; docs/m4-c10-bare-arm-package.md, section F9).
    - The trial pod:
      - One 8B pod, cap $2.50 of M4 money (the user's yes). It checks only that the arm works.
      - It runs `m4_probe --bare-trial`: the wake; every arm's C10 preflight once (B's recorded by cause; a failed one does not stop the trial); then direct, bare, bare, direct on the one fixed repetition (repetition 2), each with a fresh salt; then the pod-log copy. Planned 2360 s of steps (wake 420 s; preflights 120 s + B's 60 s, the builder's estimate, not measured; 4 × 365 s; pod logs 300 s) in a 90-minute time box (the tool's default); planned money $2.1267 ((5400 s + 1200 s lease) × $1.16/h, COMPUTED) inside the cap; about $1.10 expected (ESTIMATE).
      - Its plumbing checks (the kit's `trial-check.py`, the builder's judgement): the report is the trial's, for the release, in the planned order; it ended without a stop; every planned step recorded, with no error; every arm's preflight recorded, B's all 200 with first tokens, its python and sha256 recorded and no fault; every bare repetition with no fault and no measurement problem, B's client this release's, its start within 0.5 s of its planned start (through its faults: a start further off, or not checked, is one of them; the kit does not read the start record itself), the guard and sampler read and covering, and the throttling rise read; every direct repetition with its three figures; both arms' combined figures; a records file named with its sha256.
      - It is never a C10 run, never a pass or a FAIL, and its numbers never set or move a value above. Its report holds D, B and D − B side by side (information only); beside the TTFT it also carries D' and D' − B, always null, because the trial judges no rule (a).
      - After it, `m4_c10_bare` and the judge's B parts change only to fix a fault that the trial's plumbing checks found, each fault named in the record with its evidence. Nothing changes because of the trial's TTFT, TPOT or tok/s figures, and the 0.5 ms stub test runs on the client as it ships.
      - A second trial pod needs a new yes. (From 2026-12-14, during M4, a release that changes only test, driver or doc code needs no trial pod and no release scan: the user's B4, §9 item 30.)
      - No 70B trial fits in $2.50 (the 1200 s lease reserve alone is $2.93), so the 70B's arm first runs inside the first counting 70B session.
    - Items 3, 10, 11, 14 and 27 stand as history. Where they say C10 is judged against the Lab row, this item replaces that for every C10 judged from 2026-12-13T03:39:01Z, on any release: a session whose release has no bare arm has (a) and (c) NOT RUN, never a pass.
    - The direct test client's own new connections in rule (a). The user's answer of 2026-12-12T23:41:01Z (user.txt line 263 onward), exact: "1. Take the test client's own new-connection cost out of rule (a). Design it and put it on the same page, so there is still one yes." So rule (a) reads D' (§4 C10): a direct request that had to open its own connection counts its TTFT less two of that connection's min_rtt, the round trips of the TCP and TLS 1.3 handshakes, which the protocols fix (RFC 9293, RFC 8446 §2; client and pod proxy allow TLS 1.3 only); everything else on such a request stays in (a): the pod proxy's accept and TLS work, the client's own share of the TLS work (from the client side it cannot be split from the pod proxy's), and all after the handshake. A request that opened a connection while an earlier one sat idle (closed by the other end, or not yet back in the pool) keeps its whole TTFT; the 60 s is copied from the client's keep-alive expiry. The per-request min_rtt, recorded as information only since PR #151, becomes an input of (a) for these requests only. This is the user's own exception, for rule (a)'s D TTFT figure only, not at least as strict; (b), c2, (r), the error limits, B, (a)'s TPOT and tok/s, and (c) (which keeps the gateway's own new upstream connections: the customer pays them) are unchanged. The direct client sends exactly what it sent before; it records nothing new.
29. **Decided 2026-12-13 (09:51:27.958Z), the user: B plus D, after the bare-arm trial pod could not read the engine cgroup's `nr_throttled`.** The trial pod of 2026-12-13 on release 8b8a19c (pod umdra4xbfd6eda, US-TX-4) ran the bare arm, but its pod sampler found none of the engine's cgroup files (start line `"cgroup": {}`, `"cg_cpu": null` in every `s` line read; operator evidence `m4ops/m4-8b8a19c/evidence/trial-1/FINDING.txt`), so B's validity input "the engine cgroup's `nr_throttled`" was not read in either bare repetition. The cause the read-only diagnosis gave, likely and not proven: a cgroup v1 (or hybrid) host whose container has no cgroup namespace, a layout the sampler's search never reached (`trial-1/diag/OPTIONS.txt`). The user's words (user.txt lines 315-318; lines 319-322, this release's yeses for the merge, `images`, the deploy, the pod CA, the operator files and the rehearsal, the go and "Then stop and report.", are operational and not repeated here), exact:
    "B plus D. No pin. The rule for an unread counter stays as approved.
    B: fix the sampler's search and record the cgroup facts in its start line.
    D: stop the session right after the wake when no cgroup counter is found. My rule for recording such a stop: the session never started measuring, so it is NOT RUN, not a pass and not a FAIL; its money counts in M4's total; a new session may start at once on the same release, like the slow-download case; after two such stops in a row, stop and ask me. Put that wording in the PR. If you see a problem with it, tell me before you build on it.
    Yes to a second trial pod on the new release, cap 2.50, same overrun terms as the first."
    The operator's four readings of D, as sent at about 2026-12-13T09:55Z (user.txt lines 327-330; the operator's words, not the user's), exact:
    1. "The session never started measuring." C0 and C7 (the wake's cold-start record) will already have results in that session's report. My reading: nothing from a stopped session counts for any item, and the next session measures everything again.
    2. "A new session may start at once." C0 refuses a start until RunPod's bill for the stopped pod has settled. That took 59 minutes on 12-12, and today's trial pod was still not settled 39 minutes after it ended. My reading: "at once" means no new ask, as soon as C0's money check allows.
    3. "No cgroup counter is found." My test would be the one the judge uses: after the wake, the sampler's lines hold no `nr_throttled` number. Your wording does not cover a counter that is found but can never rise because the CPU quota sits on a parent cgroup. Under the approved package that reads as a zero rise. My reading for that case: B records the quota, the report shows it, and I tell you when it happens; no stop unless you say so.
    4. Scope. My reading: D applies to the 8B, the 70B and the trial pod alike. A trial pod stopped by D would not use up "the second trial pod", under the same two-in-a-row limit. On the 70B each such stop costs about $1.10 to $2.93 (an estimate from its cold-start time and price); on the 8B about $0.10.

    The user's answer, typed at 2026-12-13T10:04:16.998Z (user.txt line 325), exact: "Yes to all four readings as you wrote them. Record that, then tell me and I will clear you." So the four readings are the operator's readings that the user said yes to; they are not the user's words.
    - "No pin": `deploy/serving.m4-8b.yaml` keeps `placement.data_center_prefixes: ["US-"]`.
    - "The rule for an unread counter stays as approved": item 28's class (2) for an unread `nr_throttled` (the package's rule 4: "C10 is NOT RUN, never a pass, and not re-run", docs/m4-c10-bare-arm-package.md) and every text, allowance and B validity number of the package are unchanged; a new session after a D stop is a new session, not a re-run of C10 within one.
    - B, as built (the operator's): §5, "Pod-side records" (`pod_sampler.py`, `version` 3, `cgroup_facts`, with the quota of each visible level above the engine's cgroup; the engine user's view only).
    - D, as built (the operator's): §3 stop rules, "No cgroup counter after the wake (D)"; §4 C0; §7 exit codes and verdict. The two-in-a-row count is read from the session and probe reports; a session's D stop exits 4, or 1 when its cleanup failed or its report is not on disk; the trial pod's `probe` exits 1 on every stop, this one included. It adds no pass limit; its only number from the user's rule is "two"; its waits are bounds of the build's choosing, and the user's answer on the no-line case below names the 60 s one.
    - The no-line case: the operator's question, first sent at 2026-12-13T11:11:42.941Z and repeated at 2026-12-13T14:20:29.946Z (user.txt lines 334-367; the operator's words, not the user's), asked what D does when the pod sampler wrote no line at all within 60 s after the wake; as sent the second time: "Should a pod sampler that wrote no line at all within 60 s after the wake stop the session as a D stop?" The user's answer, typed at 2026-12-13T14:39:32.669Z (user.txt line 333), exact: "Yes: a sampler that wrote no line within 60 s after the wake stops the session as a D stop. Your four design choices stand." In the build (the operator's): outcome `no_sampler_lines` from a read that started 60 s or more after the check's first read (made right after C7, or right after the trial pod's wake) is a D stop (`m4_items_pod.NO_LINES_STOPS` True; stop reason `no_cgroup_counter`), counted like any D stop toward two in a row; a read that failed is still `not_read` and no stop (§3 stop rules). The user's words are "no line within 60 s after the wake"; counting the 60 s from the check's first read, and stopping only when a read that started 60 s or more after that first read still finds no line, is the operator's reading, not the user's words: a sampler whose first line comes a little after 60 s but before that last read is not stopped. The operator chose it so that a slow SSH read cannot cause a stop; it can only make D stop less often, never more. Of the operator's four design choices the answer says, exact: "Your four design choices stand." The four, as sent in the operator's first message (user.txt lines 345-348; the operator's words, not the user's), exact:

      - The sampler uses a cgroup directory only if that directory lists the engine's process. If the list cannot be read, it is "not read" — stricter, so D could stop more often.
      - The driver itself enforces two in a row: after two stops, every paid start refuses until I enter your exact words and their time.
      - D checks the wake pod only, not a replacement pod made later.
      - If C7 recorded a FAIL but a pod was ready, and D then stops, reading 1 sets that FAIL aside. I tell you if it happens.

    - The second trial pod: item 28's "A second trial pod needs a new yes." is answered by the user's line "Yes to a second trial pod on the new release, cap 2.50, same overrun terms as the first."; a trial pod stopped by D is not that second trial pod (reading 4).
30. **Decided 2026-12-14, the user: decisions A and B (the pod-hop allowance 20 ms; the noise rule and the M4 process rules), with the user's yes of 2026-12-14T04:28:36.556Z and its B8.** The C10 FAIL of the counting 8B of 2026-12-13/14 on f6ed82b (rule (a): D' TTFT p95 456.018 > 455.886 ms) came first; its record is a separate PR. The user's message at 2026-12-14T00:44:10.460Z (user.txt lines 410-427, the session transcript's time; one pasted block, sent while that 8B waited for its money to settle), exact and in full:
    "You are at about 750k context, so keep this session small from here.

    Now, while you wait for the settle: record everything below word for word and write the next handoff with it in it.
    After the driver exits: do the after-run reads, switch back to m3, give me the short result, and say the handoff is ready. Then I clear you. Start no diagnosis and build nothing in this session.

    Decision A (mine, by name): the pod-hop TTFT allowance in C10 rules (a) and (c) changes from 10 ms. Reason: 10 was copied from the gateway budget and never derived for a pod hop; today's run measured the hop at about 10.1 ms, on the line and inside noise. New value: 15 ms if the pod-hop figure (direct D' minus bare minus the RTT term) is at most 12 ms in each of today's three repetitions, otherwise 20 ms. Today's FAIL stays recorded as a FAIL under the old number. One more 8B runs on the new release.

    Decision B, new standing rules replacing the stricter ones:
    1. A C10 miss smaller than the run's own measured noise is INCONCLUSIVE, not FAIL, and may be measured again on the same release. A pass still needs a run under the limit.
    2. My answers stand across releases until I change them. Do not re-ask.
    3. Constants that are not pass rules: decide them yourself and list them in the report. Do not stop to ask.
    4. A release that changes only test, driver or doc code needs no scan key and no trial pod. Rehearsal still runs.
    5. One fresh review per change. Wording nits get fixed without another round and never block a merge or a live step.
    6. A second scan attempt counts when the first only lacked a searchable word. Do not ask.
    7. Tell me what it would take to let the serving account be topped up before the 70B.
    "Only M4-path PRs until M4 is done" stays as it is.

    For the next session: first show me the CLAUDE.md wording for A and B, and I say yes once. After that yes, in advance: merge the PR when CI is green and one fresh review has no finding open, then the images build, the deploy, the rehearsal, and the counting 8B when the rehearsal passed and every go/no-go line is yes. Then stop and report."
    Decision A's figures (the 8B's report, `m4ops/m4-f6ed82b/evidence/8b-1/m4-8b.json` on the operator's PC; computed by `m4ops/m4-next-notes-ab/pod_hop.py`, recorded in `numbers.txt` and WORDING.md §4; repetitions 1 to 3, 0 to 2 in the report): D' TTFT p95 451.341, 460.489 and 456.272 ms; B TTFT p95 421.266, 407.661 and 412.474 ms; the rule's one RTT term for the run 32.124 ms (all MEASURED). The pod-hop figure, D' minus B minus that RTT term, per repetition: −2.049, 20.704 and 11.674 ms (COMPUTED). The second is over 12 ms, so the user's test gives 20 ms (with each repetition's own RTT instead: −2.148, 21.339 and 12.106 ms; also 20 ms). On the geometric means the figure is 10.132 ms, the user's "about 10.1 ms". The outcome: 20 ms in rules (a) and (c), for the 8B and the 70B (`m4_c10_judge.BARE_TTFT_ALLOWANCE_MS`, `TTFT_ALLOWANCE_DECIDED_ON` 2026-12-14T00:44:10.460Z). Information only, the FAIL stands: the stored run's (a) bound at 10 ms was 455.886 ms (missed by 0.132 ms); at 20 ms it would have been 465.886 ms.
    The approved wording, the operator's (shown to the user as `m4ops/m4-next-notes-ab/WORDING.md`, sha256 d9bb5c1823c947bc7a7a3d6f40b0e65bde915b89822e503708fe1c178d6166b1 when the user answered; copied here from CLAUDE.md, where it stands with the time of the yes filled in): the readings below are the operator's readings, which the user's yes made the rule (the bullet Kept PASS sessions excepted: its reading is the operator's and was not shown to the user; the M4-path and top-up bullets are records, with no reading); text in quote marks inside them is the user's. CLAUDE.md's noise bullet has, since the review of PR #160, one sentence more in its item (1), the operator's addition after the yes and marked there as such (a term whose rule has any flagged input is never inconclusive); it is not part of the approved wording, so it is not in the copy below, and it is given after the copy (the builder's choices).
    - M4 C10 pod-hop allowance (the user, by name, 2026-12-14T00:44:10.460Z, exact: "Decision A (mine, by name): the pod-hop TTFT allowance in C10 rules (a) and (c) changes from 10 ms. Reason: 10 was copied from the gateway budget and never derived for a pod hop; today's run measured the hop at about 10.1 ms, on the line and inside noise. New value: 15 ms if the pod-hop figure (direct D' minus bare minus the RTT term) is at most 12 ms in each of today's three repetitions, otherwise 20 ms. Today's FAIL stays recorded as a FAIL under the old number. One more 8B runs on the new release."). The pod-hop figure in each repetition of the 8B of 2026-12-13/14 on f6ed82b (D' minus B minus the rule's one RTT term, 32.124 ms; computed from the report's own figures) was -2.049, 20.704 and 11.674 ms. The second is over 12 ms, so the value is 20 ms: (a) D' TTFT p95 ≤ B + 20 ms + the direct RTT term; (c) G TTFT p95 ≤ B + 20 ms + the gateway RTT term + 10 ms. One constant (`BARE_TTFT_ALLOWANCE_MS`) serves (a) and (c), the 8B and the 70B (the operator's reading of "the pod-hop TTFT allowance in C10 rules (a) and (c)"). The gateway's own 10 ms in (c), rule (b), c2, (r), TPOT's 1.0 ms, tok/s 0.99 and the error limits are unchanged. Who needs 20 ms and where it comes from: the user, from that run's three pod-hop figures; it is no longer copied from the gateway budget. This is not *at least as strict*: it is the user's own exception, by name, to *a limit is never raised because a run missed it* and to the user's own words of 2026-12-12T18:42Z, "The allowances are fixed before any bare-arm data and never moved after a run.", as the bare-arm rule itself was the user's own exception. It is also the user's own exception to two holds on the next session: *Re-runs after a FAIL*'s condition (a release that changes the product for the measured cause, or a test corrected to be at least as strict) and reading 1's used-once hold (no counting 8B after a second rule (a) miss with no measured cause). f6ed82b's miss has no measured cause and 20 ms is not at least as strict; the user wrote "One more 8B runs on the new release.". The FAIL of f6ed82b stands under 10 ms ("Today's FAIL stays recorded as a FAIL under the old number."): *Re-runs after a FAIL*'s *applied to the failed run's stored data* is done for information only (at 20 ms the stored run would pass) and never changes that verdict.
    - M4 C10 noise (the user, 2026-12-14T00:44:10.460Z, exact: "1. A C10 miss smaller than the run's own measured noise is INCONCLUSIVE, not FAIL, and may be measured again on the same release. A pass still needs a run under the limit."). Not *at least as strict*: the user's own exception, "Decision B, new standing rules replacing the stricter ones:", to *at least as strictly* and *treat its verdict as final* in the bullet *The rule* above, and to *A miss is a fail*. The user's words give no formula. The rest of this bullet is the operator's proposal, made the rule by the user's yes of 2026-12-14T04:28:36.556Z (the user's message of that time; its first line, exact: "Yes to A and B as written in your message and in WORDING.md, with your readings and your five choices as they are. B7: agreed, not in this release."; WORDING.md is the operator's file of this wording, M4 spec §9 item 30). (1) Terms: only the TTFT and TPOT terms of rules (a), (b), (c) and c2, on the 8B and the 70B. Never a product event, an error-rate limit, rule (r), tok/s, or anything NOT RUN or invalid. (2) A term's noise: d_i is the term's left figure minus its right figure in repetition i (i = 1 to 3; each repetition's own figures; the rule's fixed additions left out): (a) TTFT: D'_i − B_i (each direct repetition's rule-(a) figure); (a) TPOT: D_i − B_i; (c): G_i − B_i; (b): G_i − D_i, D as measured; c2: G2_i − D2_i. With B incomplete, B_i are the per-repetition figures of the B figure the miss stands on: of B as read and B with each failed or missing B request counted the way that most favours the platform, the one that gives the smaller miss. Noise = the standard error of d_1 to d_3: their sample standard deviation (n−1) divided by the square root of 3. It needs no new measurement: the judge already has the three repetitions. If a repetition's figure is missing, there is no noise figure, and the miss is a FAIL. (3) A term's miss is the judge's combined left figure (3 decimals, as the judge records it) minus the rule's bound. It is inconclusive only when it is smaller than the noise and also smaller than the term's own fixed allowance (20 ms for (a)'s TTFT, 20 + 10 ms for (c)'s TTFT, 1.0 ms for TPOT, 10 ms for (b) and c2). The noise is computed from the judge's unrounded per-repetition figures; the two are compared with no more rounding, and a miss equal to the noise is not smaller. The allowance condition is the operator's addition, stricter than the user's words: without it, one wild repetition widens the noise and hides its own miss. (4) C10's verdict, in this order: a product event: FAIL; else a term missed on valid inputs that is not inconclusive: FAIL; else an inconclusive miss: INCONCLUSIVE; else an invalid input: invalid (re-run once, as before); else a rule not run: NOT RUN; else PASS. So an INCONCLUSIVE miss ends the session's C10 even when an input elsewhere was invalid or a rule was not run; there is no re-run inside the session. INCONCLUSIVE is never a pass, so that session cannot be the passing one: "A pass still needs a run under the limit." (5) Status words and exits: the item status is INCONCLUSIVE; the driver exits 6 when no item failed, no stop fired and C10 is INCONCLUSIVE (any FAIL or stop still exits 1; 6 comes before 4); the verdict script prints `M4 NOT PASSED: C10 INCONCLUSIVE` and exits 6; the kit's report check (`check-report.py`) exits 6. (6) Measured again: a new full session on the same release, with no product change and no new ask while M4's total stays within its cap, only when no other item of that session is FAIL; a session with any FAIL follows *Re-runs after a FAIL*. The row: on one release, each session whose C10 is INCONCLUSIVE adds one; only a C10 PASS or FAIL ends the row; any other session (C10 NOT RUN or not measured, a D stop, a no-capacity stop, a slow-download re-run, any stop before C10's verdict) neither ends nor extends it. The D stop's own two in a row is counted apart. At two in the row (the number is copied from the D stop's two in a row) the operator stops and asks the user before another session on that release; the kit's go/no-go list counts the row from the release's earlier reports (the driver does not enforce it). Each INCONCLUSIVE session stays recorded with its figures, and its money counts in M4's total. (7) Not applied backwards: the FAILs of 12-09, 12-10, 12-12 and 12-14 (f6ed82b) stand.
    (2026-12-24: for (b), "G_i − D_i" in this wording is replaced by the shared windows' figures, item 37; the formula stays.)
    The readings of B2 to B6 and the M4-path line (CLAUDE.md, the section M4 process rules):
    - Answers: "2. My answers stand across releases until I change them. Do not re-ask." The operator's reading: answers about how a step is done carry to every later M4 release and are not asked again: the box back to m3 after the reads, the operator EC2 update and C19's gate check, the helper's page reads and terms, scan keys pasted in chat when a scan is needed, PC copies of pod logs, no-capacity and slow-download re-runs, and the lists of names and limits the user said yes to. If a figure such an answer named has changed and that figure is a pass rule or money, the operator asks; any other changed figure is stated in the report, with no ask. A yes to merge a PR that needs the user's own yes, to an `images` build, to a deploy or to a paid start counts only for the release and the run it named, and does not carry to a later release; the user's message of 2026-12-14T00:44:10.460Z names them in advance for the next release. *Merging into `main`* and *Spending money: ask first* are unchanged.
    - Constants: "3. Constants that are not pass rules: decide them yourself and list them in the report. Do not stop to ask." The operator's reading: a pass rule is any number or text that can change an item's verdict (PASS, FAIL, NOT RUN, INVALID, INCONCLUSIVE) or a record's verdict; pass rules and money (caps, the spend guard, the time box) stay the user's. Waits, timeouts, poll periods, retry counts and the like that cannot change a verdict or money are the operator's to set; each is listed in the report with who needs it, why, and where the number comes from. One that can change a verdict is a pass rule (for example the invalid re-run count, the bare arm's validity numbers, the D stop's 60 s, C18's 2 hours).
    - Scan key and trial pod: "4. A release that changes only test, driver or doc code needs no scan key and no trial pod. Rehearsal still runs." The operator's reading: test, driver or doc code is docs, `CLAUDE.md`, tests, the M4 driver with its judges (`services/devstack/src/loom_devstack/m4_*.py`) and the operator's kit, judged on the source diff from the last release on the box that passed its release scan (and, where the spec asks for one, its trial pod). Anything else that ships in the images, runs as one of the box's services, or runs on the pod (gateway, billing, poolmgr and its pod scripts, podproxy, platform_common, the web app, `config/`, `deploy/`, `infra/`) is product: it keeps the release scan and, where the spec asks for one, the trial pod. The session's own key scan after a paid session (it needs no key from the user) stays.
    - Reviews: "5. One fresh review per change. Wording nits get fixed without another round and never block a merge or a live step." The operator's reading: one fresh review per PR, and CI still runs on its final head. A wording nit (text that changes no behaviour, no number, no rule's meaning and no verdict) is fixed with no new review, inside a batch too (*Batch merges* steps 1 and 4 (f)). Any other finding is fixed, and a reviewer that did not write the fix checks it once (a check of the fix, not a new full review) before no finding is open. If that check finds a problem, it is a finding: fixed and checked again.
    - Scan attempts: "6. A second scan attempt counts when the first only lacked a searchable word. Do not ask." The operator's reading: the second attempt counts when the first found nothing in everything it could search and lacked only a searchable word in the mock answer; the first stays recorded as NOT PASS (no fragment). A third attempt is not covered: the operator asks.
    - The message of 2026-12-14T00:44:10.460Z, decision B's last line: '"Only M4-path PRs until M4 is done" stays as it is.' This is the first time the rule is written in the repository. The rule is the user's own, of 2026-12-10 (typed at about 17:45Z). Its first wording is not in the operator's record of the user's words for M4; the M4 spec's §9 item 30 copies it from the operator's memory note of 2026-12-10 (`memory/post-m4-efficiency.md`, line 17), marked as that note's record, not the user's record.
    The user's yes, typed in a new session at 2026-12-14T04:28:36.556Z (user.txt lines 430-432, the session transcript's time), in answer to the operator's message of 2026-12-14T02:24:24.664Z (user.txt lines 434-486), exact and in full:
    "Yes to A and B as written in your message and in WORDING.md, with your readings and your five choices as they are. B7: agreed, not in this release.
    One addition, B8: a release that changes only test, driver or doc code (B4's definition) keeps the PASS sessions of the release it came from, unless the change alters a pass rule that session was judged by. Add it to the wording without showing me again.
    Go ahead with the PR and everything after it."
    The user's "your five choices" are the five the operator's message listed (user.txt lines 461-466; the operator's words, in short): 1. 20 ms also for the 70B (one constant); 2. the noise is the standard error of the three per-repetition differences; 3. "measured again" is a new full session, not a second attempt inside the session; 4. B4 counts `m4_c10_bare.py`, `m4_pod_checks.py` and `m4_c10_direct.py` as driver code, although the first two run on the pod and the third in the pool manager's container; 5. B2 to B6 are written as M4 rules and the general merge rule stays as it is.
    B8, added to the wording without a further showing, as the user asked; its reading is the operator's and was not shown to the user (CLAUDE.md, the section M4 process rules):
    - Kept PASS sessions: the user, 2026-12-14T04:28:36.556Z (the second line of the yes), exact: "One addition, B8: a release that changes only test, driver or doc code (B4's definition) keeps the PASS sessions of the release it came from, unless the change alters a pass rule that session was judged by." The same line ends "Add it to the wording without showing me again.", so the operator's reading below was not shown to the user before it was written here. The operator's reading: Only a session whose every item is PASS is kept (N/A only where the M4 spec plans it, such as C15 on the 70B, as in *Re-runs after a FAIL*). A FAIL, INCONCLUSIVE, NOT RUN or stopped session is never kept, and single PASS items of such a session are not kept. Its "the release it came from" is the release the new one was built from (the previous release in the chain); a session is kept only while every release-to-release diff along the chain from the session's own release to the new one changes only test, driver or doc code (B4's definition, the bullet Scan key and trial pod) and alters no pass rule that session was judged by. B4's diff base (the last release on the box that passed its release scan) stays only for the scan and trial-pod question. Its "a pass rule that session was judged by" is any number or text that can change the verdict of an item of that session (B3's definition of a pass rule, the bullet Constants): if any diff along the chain alters one, that model's session is run again on the new release. Each time a session is kept, the record names the session's release and the new one, the kept session and the file list of each diff along the chain. The release that ships is then the new one, with the kept session counted for it (*Re-runs after a FAIL*). A fact: the release built from this change alters C10's pass rules (the allowance of 20 ms and the noise rule), and f6ed82b has no PASS session, so nothing is kept for it.
    B7 (CLAUDE.md, the section M4 process rules):
    - The top-up question (B7; a record, not a rule): the user, 2026-12-14T00:44:10.460Z, exact: "7. Tell me what it would take to let the serving account be topped up before the 70B." The operator answered at 2026-12-14T02:24:24.664Z that today any top-up makes every later paid start refuse at C0 (the no-top-up flag, the balance at most 50, and the money identity), and recommended building nothing for it in this release (notes: the operator's kit folder m4-next-notes-ab, topup.txt). The user's answer, 2026-12-14T04:28:36.556Z, exact: "B7: agreed, not in this release." Nothing is built for a top-up in this release.
    The operator's choices where the user's words left a point open (WORDING.md §3, all 15, in short; the user's yes covers them, "with your readings and your five choices as they are"): 1. 20 ms for the 70B too. 2. The noise is the standard error (6.615 ms on f6ed82b's (a) TTFT, against 11.457 for the standard deviation and 28.460 for a 95% interval, COMPUTED); a product exactly at the bound fails about 21% of the time instead of 50% (an estimate, assuming normal noise). 3. The cap: an inconclusive miss must also be smaller than the term's own allowance (without it, the 308.969 ms (b) miss of 2026-12-10, noise 632.113 ms, would be INCONCLUSIVE). 4. Terms: only TTFT and TPOT of (a), (b), (c) and c2. 5. "Measured again" is a new full session on the same release (about 1.5985 USD by the driver plus about an hour's money settle, MEASURED on the f6ed82b session), not a second attempt inside it (about 0.85 USD, COMPUTED, but it needs a longer time box and a larger money plan). 6. The verdict order: product event FAIL, a miss that is not inconclusive FAIL, INCONCLUSIVE, invalid, NOT RUN, PASS. 7. Two INCONCLUSIVE sessions in a row on one release: stop and ask (copied from the D stop's two in a row); only a C10 PASS or FAIL ends the row. 8. B2's scope: answers on how a step is done carry over; a changed figure is told, or asked when it is a pass rule or money; a yes to a merge, an `images` build, a deploy or a paid start counts only for the release and run it named. 9. B3's line: anything that can change a verdict, and money, stays the user's. 10. B4's paths: docs, tests, `m4_*.py` and the kit are test, driver or doc code, judged on the diff from the last release on the box that passed its release scan; everything shipped to the box or the pod is product. 11. B5: a real finding's fix is checked once by a reviewer that did not write it; a nit fix keeps a PR in a batch. 12. B6: a third scan attempt is not covered: ask. 13. These are M4 rules. 14. INCONCLUSIVE has its own exit code, 6. 15. The noise of (a)'s TTFT uses D'; the miss is the judge's 3-decimal figure minus its bound; the noise comes from unrounded figures; equal is not smaller; with B incomplete both use the B figure the miss stands on.
    The builder's choices where the approved wording was not enough (the code's, confirmed by the operator; C1 to C8 are in §5, the paragraph The noise rule): C9 the verdict script lists an INCONCLUSIVE item as incomplete (`rerun the session` only when no other item of that session FAILed; with a FAIL its line says that *Re-runs after a FAIL* applies, the approved item (6)) and exits 6 before 4, D-stopped reports not counted, and the 70B refuses after it; C10 an INCONCLUSIVE item counts as complete, never as passed; C11 the probe withholds the status like other verdict words. The operator's addition after the yes (the review of PR #160; CLAUDE.md's noise bullet, item (1), carries it marked as such): a term whose rule has any flagged input is never inconclusive: the stricter reading, the operator's (§5, the paragraph The noise rule, C7). Not built: the two-in-a-row INCONCLUSIVE stop (the operator's kit counts it from the release's reports); the verdict script's acceptance of a session kept under B8 (§7, the paragraph M4's verdict: it requires the reports of one release), and the same in the 70B's start check (`check_before_70b`: the 8B report of the same release); anything for a top-up (B7).
    The M4-path rule. The user's line of this message, exact: '"Only M4-path PRs until M4 is done" stays as it is.' Its first wording is not in user.txt. The operator's memory note of 2026-12-10 (`memory/post-m4-efficiency.md`, line 17) records it as the user's typed words of 2026-12-10, at about 17:45Z. As that note records it (the note's record, not the record of the user's words):

    > for the next few days there is a rule that only stuff necessary to finish m4 gets merged in. keep that in mind so dont open unrelated PRs

    - History: `docs/m4-c10-bare-arm-package.md` is not changed. Where it differs, this item overrides it: its line 208, `A miss is a fail, and noise is no reason to re-run` (a miss inside the noise can now be INCONCLUSIVE), and its 10 ms TTFT allowance (F1, F2 and line 274; now 20 ms). The sha256 the judge quotes for the approved package, d9e080408e6815126b7aeeb01581c354ca6775555466dfc115b22826f9be26bf, is of the approved kit text `m4ops/m4-2bf3a65/evidence/decisions/bare-arm-rule/PACKAGE-FULL-TEXTS.md`, not of the repository copy (the judge's docstring says so since this change).
    - Items 3, 11, 27 and 28 stand as history; where they say a C10 miss always fails, that the allowance is 10 ms or never moved, that no counting 8B runs after a second rule (a) miss with no measured cause (item 27's used-once hold), or that a second trial pod needs a new yes, this item adds its exception for every C10 judged on a release that carries it. The FAILs of 2026-12-09, 2026-12-10, 2026-12-12 and 2026-12-14 (f6ed82b) stand.
    The user's notes for the M4 record PR, typed later on 2026-12-14 (user.txt lines 518-532, the session transcript's times; notes, not answers to a question), exact and in full. At 2026-12-14T20:26:43.419Z (line 519):
    "Note for the owed M4 record PR, no action now: an outside reader saw the C10 pod-hop allowance move from 10 to 20 ms in PR #160 and could not find the reason. In the acceptance record, next to the ac675c6 8B result, add a short plain section: what changed, why (10 was copied from the gateway budget, never derived), the three per-repetition figures, my test for 15 vs 20, that the f6ed82b FAIL stands, and that the ac675c6 pass measured 11.64 ms so it would have missed the old 10 ms by 1.64 ms. Link it to spec §9 item 30."
    At 2026-12-14T21:10:46.220Z (lines 522-529):
    "Addition to my record-PR note of 20:26Z, no action now, save it with that note. In the plain section on the 10 to 20 ms allowance, also:
    1. Say openly that 20 was chosen from the failed run's three repetitions, and that both outcomes of my 15-or-20 test loosened the bar.
    2. Show the ac675c6 8B under both numbers: PASS at 20 ms, would have missed 10 ms by 1.64 ms.
    3. Say what 20 ms is as a share of the measured TTFT.
    4. Put the evidence in the repo: the f6ed82b and ac675c6 8B reports and pod_hop.py, so the figures can be reproduced.
    5. Add the derivation, recomputed by a checker from the two reports first: over the six repetitions of those two 8Bs (two pods) the pod-hop figure averages about 10.9 ms, and a 3-repetition average has a standard error of about 5.7 ms. 20 ms is the measured hop plus a one-sided 95% guard band (10.9 + 1.6 x 5.7). At 10 ms a healthy product fails about 1 run in 2, at 15 about 1 in 4, at 20 about 1 in 12 to 18 (estimates). Say it was computed after 20 was chosen, that three of the six repetitions come after the choice, and add the 70B's three when they exist.
    6. My decision: 20 ms is fixed for the 8B and the 70B and will not be raised again. It changes only downward, and only from an independent measurement of the pod hop.
    Also add the "copied from the gateway budget, never derived" sentence to PR #160's description."
    At 2026-12-14T21:14:17.217Z (line 532):
    "For that allowance section: keep it to about 15 lines and one small table. The full detail stays in spec §9 item 30."
    Item 6 is the user's decision ("6. My decision: ..."): the allowance of 20 ms (`m4_c10_judge.BARE_TTFT_ALLOWANCE_MS`) is not raised again, for the 8B and the 70B, and moves only down, and only from an independent measurement of the pod hop. It changes no pass rule today. The short section is in [phase1-m4-acceptance.md](phase1-m4-acceptance.md), "Why the C10 pod-hop allowance moved from 10 ms to 20 ms". The full detail, as the note of 21:14:17Z asks (the reports, item `c10`, `numbers.attempts[-1]`: `m4ops/m4-f6ed82b/evidence/8b-1/m4-8b.json` sha256 5cf9076d...b56512d8, `m4ops/m4-ac675c6/evidence/8b-1/m4-8b.json` f8834579...a5379dfc and `m4ops/m4-ac675c6-70b/evidence/70b-2/m4-70b.json` 10718f79...ee4ed116; `m4ops/m4-next-notes-ab/pod_hop.py`, sha256 4d5b0379...40e61d32, gives the same per-repetition figures, and its "miss" line uses 10 ms; item 4's repo copies, byte for byte with the 70B attempt 2's report, are in `docs/evidence/m4-c10-allowance/`, sha256 in its `SHA256SUMS`):
    - The pod-hop figure per repetition, D' TTFT p95 minus B TTFT p95 minus the run's one RTT term (inputs MEASURED, figures COMPUTED). The f6ed82b 8B (RTT term 32.124 ms; judged at 10 ms; C10 FAIL): −2.049, 20.704 and 11.674 ms; on the geometric means 456.018 − 413.762 − 32.124 = 10.132 ms. The ac675c6 8B (RTT term 31.188 ms; judged at 20 ms; C10 PASS): 0.338, 13.251 and 21.400 ms; on the geometric means 396.609 − 353.781 − 31.188 = 11.640 ms. 70B attempt 2 (RTT term 37.857 ms; judged at 20 ms; C10 FAIL): 21.152, 27.247 and 21.286 ms; on the geometric means 353.161 − 292.140 − 37.857 = 23.164 ms. Each session's three repetitions ran on one pod (qmc81y9gu1e75w, r3gaavp1t1e7lm, 308qywf9jk19ud). The rule judges the geometric means, not each repetition.
    - The ac675c6 8B under both numbers: rule (a)'s bound at 20 ms 353.781 + 20 + 31.188 = 404.969 ms, D' 396.609 ms, PASS; at 10 ms the bound would have been 394.969 ms, a miss by 1.640 ms (information only; at 10 ms its rule (c) would have held, 401.125 ≤ 404.877 ms).
    - Share of the measured TTFT: 20 ms is 5.04% of the ac675c6 8B's D' TTFT p95 (20 / 396.609) and 5.66% of the 70B attempt 2's (20 / 353.161).
    - The derivation, computed after 20 was chosen (the ac675c6 8B's three repetitions, half of the six, came after the choice; recomputed from the two 8B reports): the six repetitions sum to 65.318 ms, a mean of 10.886 ms; their sample standard deviation is 9.917 ms, so a 3-repetition mean has a standard error of 9.917 / √3 = 5.726 ms; 10.886 + 1.6 × 5.726 = 20.047 ms (the user's "10.9 + 1.6 x 5.7"). The chance that a healthy product's 3-repetition mean is over the allowance (estimates, from mean 10.886 and standard error 5.726): with a normal curve 0.5615 at 10 ms, 0.2362 at 15 ms and 0.0557 at 20 ms (1 in 1.8, 4.2 and 17.9); with Student's t at 5 degrees of freedom 0.5585, 0.2523 and 0.0862 (1 in 1.8, 4.0 and 11.6). That the user's "1 in 12 to 18" spans these two 20 ms figures is the operator's reading.
    - With the 70B's three added (information only; two models on two GPU setups): nine repetitions, sum 135.002 ms, mean 15.000 ms, standard error of a 3-repetition mean 5.847 ms. By the user's decision 6 they change no limit.
31. **Decided 2026-12-15, the user: stop M4's 70B, and close M4 with the 70B recorded as failed.** 70B attempt 2 on release ac675c6 (2026-12-15) FAILED C10 on three TTFT p95 rules, each miss larger than the run's own noise ([phase1-m4-acceptance.md](phase1-m4-acceptance.md), "The 70B, attempt 2 (2026-12-15, paid)"); its free read-only diagnosis (`m4ops/m4-70b-notes/diag-70b-2/DIAGNOSIS.txt`, not a verdict) put its questions to the user in its part 7. The user's message at 2026-12-15T08:51:36.731Z (user.txt lines 565-570, the session transcript's time; one pasted block after the typed line "ultracode as needed"), exact and in full:
    "Read .claude/m4-8b-handoff-25.md and DIAGNOSIS.txt part 7 in m4-70b-notes/diag-70b-2; my answers are:
    1. D, stop M4's 70B here. My decision: no new 70B, no limit change, no fix release inside M4. Record attempt 2 as it is: every item PASS but C10; C10 FAIL with the measured figures and what the diagnosis found. Then close M4 with the 70B recorded as failed: the final teardown and its look, the late money re-read, the verdict script, the record PR, deleting the operator EC2. The README, the resume note and the other presentability work may go ahead with the 70B's C10 open, the same way I let M4 run before B7. Coming back to the 70B (the fixes the diagnosis points at, then one paid 70B to re-measure) is the next step after M4's closing and presentability; it is written in .claude/post-m4-efficiency-handoff.md, section 7 and "Suggested order".
    2. No top-up and no top-up change now: no next 70B is planned inside M4.
    3. Yes, make this session's billing-page look in the next window.
    Questions 4, 5, 7 and 8 of part 7 need no answer now. If closing M4 this way conflicts with a rule or the run sheet, tell me which line before doing anything."
    The operator's message of 2026-12-15T09:35:05.906Z (user.txt lines 578-604; the operator's words, not the user's) named the lines that conflict (the operator's run sheet's order R11, its "then STOP / no merge" lines after a failed 70B, its line on deleting the operator EC2, the merge rule for a PR that sets a record's verdict, and the "only M4-path PRs" rule; details `m4ops/m4-70b-notes/close-m4/CONFLICTS.txt`) and asked four questions. The user's answer at 2026-12-15T10:03:11.333Z (user.txt lines 572-577), exact and in full:
    "Yes: record my words in user.txt and make the billing-page look now.
    1. Yes. My message replaces R11 and the "then STOP / no merge" lines for attempt 2, and the kit's teardown script may be changed to match, with a fresh check before use.
    2. Not now. Do not delete the operator EC2: the 70B comes back right after M4's closing and presentability and needs it. Stop the instance (not terminate) once no closing step needs it, if that is safe; otherwise leave it running and tell me. No bench/budget.yaml change now.
    3. Merge the record PR when it is green and freshly reviewed with no finding open. Keep the allowance section to my notes of 12-14.
    4. The "only M4-path PRs" freeze ends at the verdict."
    What changes in this spec: nothing in §1-§8. No pass rule, limit or verdict logic changes ("no limit change"); the 70B's C10 is a FAIL until a session measures a pass, and M4 does not pass. The closing's steps are those §3 step 5 and §7 already name (the final teardown and its look, the late money re-read, the verdict).
    The operator's readings (the operator's, not the user's words):
    - R11 ("TD starts only after the 70B's look made every driver item PASS") and "then STOP / no merge" are lines of the operator's run sheet, an order and not a pass rule; line 574 replaces them for attempt 2 only. The kit change (`m4ops/m4-70b-notes/close-m4/KIT-CHANGE.md`, with three rounds of fresh checks) changed or removed no pass rule, limit or need of the final steps. The release's driver never needed a passed 70B for its teardown and verdict; that the verdict script would print "M4 FAILED (exit 1)" was read from its code before it ran, and on 2026-12-16 it printed that line and exited 1 (the record, "Closing M4 (2026-12-15 on)").
    - Line 575 replaces line 567's "deleting the operator EC2": the operator EC2 is not deleted inside M4.
    - The record PR merges only after the verdict: a reading of line 567's order ("the verdict script, the record PR").
    - Stricter: the final teardown waits for C18 PASS from attempt 2's billing-page look; a C18 FAIL, or a look that cannot be made, stops the closing and goes to the user. (It waited: C18 PASS at 2026-12-15T17:14:35Z, TD from 17:23:37Z.)
    - The user's wording is "every item PASS but C10" (line 567). By the driver attempt 2 had 19 items PASS, C10 FAIL, C15 N/A (planned: the 8B only) and C18 `PENDING` at its exit, and C18 PASS after its look (L70); the record gives the driver's tally.
    - Item 26's calendar: "a retry included" no longer applies, since no new 70B runs inside M4; the final teardown was due by 2027-01-03 (it ran 2026-12-15T17:23:37Z to 17:24:43Z).
    - M4 ends no earlier than its late money re-read, which needs the serving account untouched until then (line 568: no top-up).
    Owed after M4, by the user's earlier words (user.txt): line 62, "4. The 70B's customer price: I decide after M4. Record that the row is under my 20% rule until then; change nothing now."; line 133, "6. More draws: not now. Engine or config work: not now. The two free reads: after M4."; line 537, "The fix for a slow RunPod start waits until after M4: open an issue then, no work on it now."

    Item 31's closing steps, as [phase1-m4-acceptance.md](phase1-m4-acceptance.md), "Closing M4 (2026-12-15 on)", records them: L70, attempt 2's billing-page look, on the user's words of 2026-12-15T17:12:02.092Z (user.txt line 607): "1. Yes: place those names as not charge lines for this look and the two later ones, and send the look answer from the read already made."; the driver: "look: pass; m4-70b.json's C18 is now PASS" (17:14:35Z). TD, the final teardown (2026-12-15T17:23:37Z to 17:24:43Z): exit 4, C18 `PENDING`, its MANUAL half 0 volumes, reaper dry run 0 targets, P1a and P1b OK. LT, its look (read taken 17:26:17Z): all 23 billed hours, each Total within $0.001 of the bill, no data-transfer line; "look: pass; m4-teardown.json's C18 is now PENDING". LL, the late money re-read (read taken 2026-12-16T08:06:26Z): balance $29.28, no Global Volumes rows, no data-transfer line; "look: pass; m4-teardown.json's C18 is now PASS". V, the verdict (2026-12-16T08:13:09Z to 08:13:12Z): its printed last line "M4 FAILED (exit 1)", exit 1. The operator EC2 (line 575): stopped, not terminated, at 2026-12-16T09:58:03Z by the steps of `m4ops/m4-70b-notes/close-m4/EC2-STOP-CHECK.md` (its condition (1) by the main session's reading in `ec2-stop-1/times.txt`), its root volume kept and attached, nothing deleted; a start needs the user's own yes.

32. **Decided 2026-12-20, the owner: the return to the 70B is new work; its 8B track's cap and
    guard; B timed from the wire; the deposit count.** Asked one at a time by the questions
    session; recorded in the operator's notes (`.claude/return-to-70b.md` §9, 9b, 9c). The
    owner's answers that this release builds, exact (an "option chosen" is a question-form
    label; "typed" is the owner's own text):
    - Context, typed by the owner before question 1: "Correction to the context: I do not
      need the 8B and the 70B to go live together. The 8B launches on its own first; the 70B
      joins later. I have not decided anything else about go-live. Use that in your picks."
    - Question 1 (M4 reopened or new work): option chosen "New work (Recommended)". Its
      description as shown: "Its own cap, calendar and money start point; M4's record stays
      closed as FAILED. Cost: $0 paid, plus a driver change of unknown size (the top-up part
      alone was estimated at 150-300 lines). Recommended because M4's cap is about $0.02
      short of the plan and M4's money checks stop working in January, and the 70B joining
      later needs no rush into M4's last 11 days. Loses: M4's standing approval for paid
      runs; each paid start needs your yes."
    - Question 2 (does "before 2027-01-01" still bind): option chosen "No, January is fine
      (Recommended)".
    - Question 3 (top-up), typed: "i can add 20, tell me when to add it".
    - Question 4 (a new serving-account statement): option chosen "Yes, standing
      (Recommended)".
    - Question 5 ("time B from the wire"): option chosen "Yes, time B from the wire
      (Recommended)". The question as asked: "In C10, should the in-pod reference client
      (the bare arm B) be timed from the moment its request is on the wire, instead of from
      when the client decides to send? This makes rules (a) and (c) a little stricter."
    - Question 8 (a trial pod if the spec asks): option chosen "Yes, standing
      (Recommended)".
    - Question 9 (do B1-B8 and "Re-runs after a FAIL" carry): option chosen "Yes, both carry
      (Recommended)".
    - The owner's message after the twelve answers, pasted as one message, exact: "1. Cap
      and guard: propose them, I will not guess. Give me a form with numbers for the 8B
      track only (track 1): the cap and the spend guard, each with where the number comes
      from (the plan's cost, retries allowed, the trial pod), and what the driver refuses at
      that number. The 70B track's cap is decided later, when its hold lifts. 2. The $20:
      not now. Tell me when the deposit-counting change has shipped; I add it then. 3. End
      date: ask me once the work is sized. 4. Wifi: the Mac paid-run prep session will write
      that report; not yours. 5. Yes, open the slow-start GitHub issue. After I answer the
      cap form: you may build track 1 step 2 (the driver PR for the new work: cap, guard,
      money start point, January, deposit count, wire timing) in a worktree, with a fresh
      review. It needs my own yes to merge; do not touch files the rename PR #174 changes
      until it is merged, or tell me the overlap first."
    - The cap, question as asked: "8B track only: what is the driver's money cap for the new
      work's 8B track (a trial pod and the paid 8B sessions on the rename release)? One 8B
      session is planned at $4.13 (it cost $1.59 last time); a trial pod is capped at $2.50
      (it cost $0.51)." Option chosen "$11 (Recommended)". Its description as shown: "From:
      trial pod at its cap 2.50 + one 8B at full plan 4.13 + one retry at full plan 4.13 =
      10.76, rounded up. The driver refuses a start once spend so far plus $4.13 is over
      $11, so a first retry is always admitted and, at the usual costs (0.51 + 1.59 each),
      more than one. Recommended because a session lost to dropped wifi spends money and
      cannot pass, and a retry then needs no code change. Loses: tightness; up to $11 can be
      spent before the driver stops." (2026-12-24: the 8B's plan is $6.1673 since item 37, so
      a first retry is no longer always admitted; the cap stays $11.)
    - The guard, question as asked: "8B track only: what is the pool manager's monthly spend
      guard in the 8B serving file? It is the only code that stops pods the manager creates
      on its own (a second pod after a failed start, a replacement for a lost pod). It
      counts the calendar month; December already holds $20.84 from M4." Option chosen
      "Equal to the cap (Recommended)". Its description as shown: "With an $11 cap: $11.00
      if the release is built for January, $31.85 if for December (20.84 already counted +
      11; re-read before it is written). The manager refuses its own create once the
      month's spend plus $0.39 is over it. Worst case with a lost manager: about $2.58 over
      the guard, inside the $29.28 balance. Recommended because the manager can then never
      out-spend what the driver itself may spend. Loses: a replacement pod late in the last
      admitted session could be refused, which fails that session."
    What changes in this spec: §3 (serving files, the new work's calendar), §4 C10 (B timed
    from the wire), §6 (the new work's money), and the driver (`m4_session`,
    `m4_acceptance`, `m4_c18`, `m4_probe`, `m4_c10_judge`) with deploy/serving.m4-8b.yaml.
    The operator's readings (the operator's, not the owner's words):
    - This release is built for January 2027, as the form shown to the owner allowed (the
      option's description, the operator's wording: "$11.00 if the release is built for
      January"); the December figure is not built, so C0 and the probe refuse in December.
    - Question 5's yes is the owner's decision, by name, that the correction measures the
      right thing; the change is at least as strict (wire ≥ send). The rows' rounding is
      taken off each wire-timed value (the strict side).
    - The trial pod may be the new work's first paid start (question 8's yes and the order
      "trial pod before a counting session"): its preflight then records the new work's
      start and baseline, as an 8B C0 would.
    - Deposits: the driver refuses a recorded total above the owner's $20, a deposit time in
      the future or not after the baseline, and the same deposit twice (strict choices,
      listed for the owner). The MANUAL key is renamed so that an answer written for M4
      never counts.
    - `verdict` is M4's (it ran 2026-12-16); for the new work it refuses (exit 2) and writes
      nothing, so M4's `m4-verdict.json` is never rewritten. (Superseded by item 33: the
      command is deleted.)
    - The 70B serving file keeps M4's 29.5 (a positive number is required, and the owner has
      set none): no C0, plan or probe admits it. (Item 33: `loom-deploy apply` now
      refuses the mode m4-70b.) (Until 2026-12-24, item 39: the file holds $50.00 and the
      mode is taken.)

33. **Decided 2026-12-21, the owner: PR #177's review findings and the worker's open
    questions.** Asked in the question form after the fresh review of PR #177 at head
    925a9e5. Each question, the option chosen and its description are exact (an option's
    description is the operator's wording in the form, shown to the owner):
    - Question: "PR #177, finding 1: an 8B session started late in January can run into
      February. In February the pool manager's month count restarts at 0, so the $11 guard
      no longer limits pods the manager creates on its own. Should the driver refuse such a
      start?" Option chosen: "Refuse near month end (Recommended)". Its description: "C0
      refuses a start when now + the session's plan (12,810 s, about 3.6 h) + the reaper's
      tail passes the end of January. Recommended because it is the only way the guard you
      chose keeps working for the whole session. Cost: the last 4 hours or so of January
      cannot start a session. A new gate, so it is yours. No money, a few lines of code and
      tests."
    - The month-end window, asked again later on 2026-12-21 because the cost line above was
      wrong: its cost (the last 4 hours or so of January) was the operator's error, not the
      owner's words (it left the reaper's tail out). Question: "PR #177, month-end rule: my
      form told you the cost was "the last 4 hours or so of January". That was wrong. The
      rule as I worded it (plan + lease + the reaper's tail = 21,810 s) refuses the last 6 h
      3 min 30 s; the last admitted 8B start is 2027-01-31T17:56:30Z. It is built that way
      now. Which window do you want?" Option chosen: "Keep as built, about 6 h
      (Recommended)". Its description: "No code change; CI is already running on this head.
      Recommended because the extra 2.4 h also covers a pod left billing by a lost manager
      and the wait after the session (C18's settle, teardown-money), and it costs only two
      more hours on one evening of January. A reviewer notes it is about 20 minutes stricter
      than strictly needed (lease and tail are added, not the larger of the two)." So the
      month-end rule stays as built (below, "Month end").
    - Question: "PR #177, finding 4: the PR refuses every paid start outside January 2027
      and calls that M4's rule. It is a new, stricter gate; you said "January is fine",
      not "January only". What should the rule be?" Option chosen: "January only,
      labelled mine (Recommended)". Its description: "Keep the refusal, but the PR says it
      is the operator's gate with your yes. A February run then needs a small PR with your
      yes that sets the new month and guard (one CI run, free, about an hour). Recommended
      because your guard choice (the manager can never out-spend the driver's $11) only
      holds inside one month."
    - Question: "PR #177, finding 2: the old M4 `verdict` command was kept as history, but
      after this PR it reads the new work's files, no longer reproduces M4's verdict, and
      exits 2. What should happen to it?" Option chosen: "Delete it (Recommended)". Its
      description: "Remove the M4 verdict command from the driver and from loom-deploy
      (this also closes finding 3), and say in the spec that only release ac675c6's code
      reproduces M4's verdict. Recommended because M4's verdict is already on record with
      its sha256, and a second money path is more code to keep right. Cost: M4's verdict
      can only be re-run from a checkout of ac675c6."
    - Question: "PR #177, worker's question 5: the new work has no `verdict` command,
      because what passes the new work as a whole (the 8B track alone, or both tracks) is
      not decided. Decide now or later?" Option chosen: "Later, with the 70B track
      (Recommended)". Its description: "No verdict command now; each session's report still
      judges every item. Recommended because the 70B track's cap and rules are not set yet,
      so a whole-work pass rule written now would be a guess. Cost: none now; one more PR
      with your yes later." (2026-12-24: decided, item 40: both
      models, on the release that ships.)
    - Question: "PR #177, worker's question 1: the driver lets recorded deposits total at
      most $20 (the amount you named); a larger total needs a code change. Keep that
      limit?" Option chosen: "Keep $20 (Recommended)". Its description: "Recommended
      because a mistyped deposit record (200 for 20) would otherwise hide real spend in the
      money check. Cost: a second deposit later needs a small PR with your yes (one free CI
      run)."
    - Question: "PR #177, worker's question 4: the 70B serving file still holds M4's 29.5
      guard. No driver start admits the 70B, but `loom-deploy apply --serving m4-70b` would
      still start the manager with that guard. Should loom-deploy refuse mode m4-70b until
      you set the 70B track's cap?" Option chosen: "Yes, refuse it (Recommended)". Its
      description: "loom-deploy refuses mode m4-70b until the 70B track has its numbers.
      Recommended because 29.5 is M4's number and was never chosen for the new work. Cost:
      a few lines and a test; lifting it is part of the later 70B PR."
    - Question: "PR #177, three readings the worker built the strict way: (a) a deposit's
      stated time must be after the new work's baseline, not in the future, and not a
      repeat of the same amount and time; (b) the trial pod may be the new work's first paid
      start and then records the money baseline; (c) the bare arm B is taken 0.001 ms below
      its wire figure, so a result exactly on the bound misses. Accept them as built?"
      Option chosen: "Yes, all three". Its description: "They stay as built and are
      recorded as the operator's readings with your yes. No code change."
    What changes (the operator's build, not the owner's words):
    - Month end: `m4_acceptance.guard_month_problems` refuses an 8B C0 and the trial pod's
      preflight (the trial pod: the operator's reading of the owner's answer, which names
      C0; stricter) when now + the time box + `lease_ttl_s` + `REAPER_TAIL_S` is later than the
      end of the guard's month (`guard_month_end`, 2027-02-01T00:00Z); exactly at the end is
      admitted. It runs at the start and again right before the start is recorded (after
      the MANUAL step and the balance read). Every figure is an existing constant:
      `TIME_BOX_S["8b"]` 11,610 s (or the probe's own time box), the serving file's
      `lease_ttl_s` 1,200 s, and `REAPER_TAIL_S` 9,000 s (`SERVING_MIN_AGE` 2 h + 15 min to
      the reaper's next run + one failed run's 15 min, §6 "Lost manager"). The last 8B start
      admitted is 2027-01-31T17:56:30Z, 6 h 3 min 30 s before the end: the option's cost
      line ("the last 4 hours or so") left the reaper's tail out. §3, "The new work's
      calendar". (2026-12-24: with item 37's time box of 17,940 s the last start is 7 h 49 min
      before a month's end, 2027-01-31T16:11:00Z for January.)
    - The February refusal (`TRACK_GUARD_MONTH`) is described everywhere as the operator's
      gate with the owner's yes of 2026-12-21, not M4's rule.
    - `verdict` is deleted from the driver (`cmd_verdict`, `m4_verdict` and its
      teardown-order check) and from `loom-deploy` (`M4_COMMANDS`): `loom-deploy acceptance
      --driver m4 -- verdict` is refused before anything is moved aside, so M4's
      `m4-verdict.json` is never moved. Only release ac675c6's code reproduces M4's verdict
      (§7). The tests of the deleted code that read live checks through it now call those
      checks themselves (`test_devstack_m4_driver_reports.py`).
    - `loom-deploy apply` refuses the serving mode m4-70b (`deploy.SERVING_REFUSED`), any
      apply whose mode would be m4-70b, before anything is written (until 2026-12-24, item
      39).
    - No code change for the $20 limit or the three readings. The $20 limit stays by the
      owner's answer ("Keep $20 (Recommended)"), recorded in §6, "Deposits". The three
      readings are the operator's, with the owner's yes ("Yes, all three"): (a) and (b) in
      §6, (c) in §4 C10 and in `m4_c10_judge`'s comment on `BARE_ROW_ROUNDING_MS`.
    Also fixed with these answers (review findings 5 to 9, the operator's): C0's baseline is
    dated at the balance read, not at C0's start (finding 6); the caution against a deposit
    inside a teardown window or during a C0 is in §6, "Deposits" (finding 7); wording that
    put the operator's words in quote marks as the owner's is relabelled, stale M4 figures
    in the driver's docstrings and C18's prompts are corrected, and the $2.58/$2.60
    difference is explained in §6 (findings 5 and 8); and the guard test's lowered-guard
    case is restored (finding 9).

34. **Decided 2026-12-22, the owner: the limits the next 8B judges are kept, each now with
    a written reason.** The sitting that the owner asked for on 2026-12-21 ("go through only
    the limits the next 8B judges, in one sitting before its start"; [PLAN.md](PLAN.md),
    Decisions, "Housekeeping, rules and the rules review (2026-12-21)") was held on
    2026-12-22, over the operator's sheet of 24 rows (an untracked note of the operator's,
    `.claude/housekeeping-2026-12-21/limits-sheet-next-8b.md`; some rows have parts, a to
    e). The owner's answers, exact (the message's last sentence, about copying the
    operator's sheet and naming this record's PR before opening it, is left out):

    "1: yes, keep 10 ms at p95 for (b) and c2, with the reason as you wrote it. 2: yes, the rehearsal stop binds the new work, the invalid pair included. 3: yes, review c8g.large right after the next 8B's result. 4: yes, ask me when it happens. 5: yes, 120 s in a later release, not the one this 8B runs on; its PR needs my own yes. 6: yes, from when the reason is written, never for stored runs. Rows 2 to 24: keep all."

    The six questions it answers, as put to the owner (the operator's words, not the
    owner's):
    1. Row 1: keep 10 ms at p95 with the reason given?
    2. Row 1: does the rehearsal stop (over 10 ms or an invalid pair means no paid 8B) bind
       the new work?
    3. Row 1: review c8g.large right after the next 8B?
    4. Row 6: after two broken measurements in one session, may the same release run again?
       (CLAUDE.md says a broken-measurement re-run is not a gate FAIL; the spec has the
       driver record it as a FAIL.) The operator's pick: ask the owner when it happens.
    5. Row 11a: 120 s in the next release that is built anyway?
    6. Question A: does "at least as strictly" bind a limit once its reason is written? The
       operator's pick: yes, from then on and never for stored runs.

    No number changes, and no release is needed for this item. Every recorded FAIL stays a
    FAIL; nothing here is applied to a stored run.

    **The reasons.** Most of them were written on 2026-12-22, after the numbers were chosen.
    They say who needs a number and why it is kept; they do not say that it was derived that
    way. The third column says where each number came from. The wording is the operator's;
    the owner's words are the answers above. "The tracked reports" are the three in
    [evidence/m4-c10-allowance/](evidence/m4-c10-allowance/) (the 8Bs on f6ed82b and
    ac675c6, and 70B attempt 2); other measured figures are in
    [phase1-m4-acceptance.md](phase1-m4-acceptance.md).

    | Row | Limit | Where the number came from | The reason now written |
    |---|---|---|---|
    | 1 | The gateway's added time at p95: rule (b) and c2, 10 ms (`GATEWAY_BUDGET_MS`) | A copy of the plan's median figure (PLAN.md, Stack table: "p50 overhead well under 10 ms"), copied to p95 on 2026-12-01 in (c) and 2026-12-05 in (b), and into c2 on 2026-12-09. The number was never derived. Owner: PR #72's approval of 2026-12-05 named the corrected C10 test; c2 chosen 2026-12-09 ("Both c3 and c2 (Recommended)"); both kept 2026-12-12 | The text below the table |
    | 2 | The gateway's share in rule (c), +10 ms (the same `GATEWAY_BUDGET_MS`) | The operator's proposal of 2026-12-01, "the gateway's overhead budget" (question 3); owner: "Accepted as written", 2026-12-01. No reason for p95 was written | Who and why: as row 1. (c) is the bare engine + 20 ms for the pod hop + the measured round trip + the gateway's 10 ms; this 10 must be the same number as rule (b)'s, or the two rules would disagree about what the gateway may cost. Where from: row 1's copy |
    | 3 | Tokens per second at least 0.99 of the bare engine's (`BARE_TOK_S_FRACTION`) | Copied from the 1% error limit; approved with the bare-arm package, 2026-12-13. No reason of its own | Who: a customer whose stream hangs or is cut short without an error. Why: requests cancelled at the run's deadline are not in the error rate; this rule sees their lost tokens. Where from: the same 1% as the error limit, on purpose: a lost token and a lost request are the same harm |
    | 4 | New pod connections at most the direct path's + max(5, 2% of requests), rule (r) (`REUSE_SLACK_MIN`, `REUSE_SLACK_FRACTION`) | The operator, 2026-12-05, after 9cf1e8d opened 3,433 connections for 3,438 streams (item 10). Why a rule: written then; why 5 and 2%: not. Owner: (r) kept 2026-12-12 | Who: customers, who wait for each new connection. Why: it detects a broken connection pool; it is not a speed limit. 2% is far below a broken pool (about one connection per request) and above the excess measured (at most 1 connection on the 8B and 3 on the 70B, the three tracked reports). Where from: the operator's numbers |
    | 5a | The test client sends at most 50 ms late at p99 (`SEND_LAG_P99_MS`; B's copy `BARE_SEND_LAG_P99_MS`) | The operator, 2026-12-01. No reason for 50 was written. Owner, 2026-12-05: named the kind of cause (send lag), not the number | Who: the C10 verdict, so that every arm puts the same load on the engine. Why: 8B requests come about every 452 ms (computed: 1 / 2.2134 a second), so 50 ms late barely changes the pattern, and TTFT is timed from the real send (B's from the wire). Where from: the operator's number, never derived |
    | 5b | CPU at 95% of one core for 3 slices of 5 s in a row (`CPU_AT_LIMIT`, `CPU_AT_LIMIT_RUN`; `GEN_CPU_AT_LIMIT_PCT`, `GEN_CPU_RUN`; B's copies) | The operator, 2026-12-01. Why one core: written then; why 95% and why 3: not. Owner, 2026-12-05: a gateway at its CPU limit is a miss | Who: the C10 verdict, to tell a slow test client from a slow product. Why: each program is one process, so 100% of a core is its ceiling; 95% leaves room for reading error; three slices are 15 s, so one short burst does not count. Known gap: slices at the ceiling that are not in a row pass. Where from: the operator's numbers |
    | 5c | The comparison client's loop lag p99 at most 1 ms above its partner's (`LOOP_LAG_ASYM_MS`; B's copy `BARE_LOOP_LAG_ASYM_MS`) | The operator, 2026-12-05; B's is a copy (approved with the package, 2026-12-13). Why only that direction: written then; why 1 ms: not | Who: rules (a), (b) and (c), so that a slow stopwatch cannot help a pass. Why: 1 ms is a tenth of (b)'s 10 ms and a twentieth of the 20 ms pod hop; if row 1 changes, this reason is read again. Where from: the operator's number |
    | 6 | One re-run in the session after a broken measurement (`INVALID_RERUNS` = 1) | The operator's question 3 of 2026-12-01 ("Accepted as written"); since the owner's decision of 2026-12-05 only for an invalid attempt, never after a miss. No reason for one was written | Who: whoever pays: a re-run costs less than a new session. Why not two: a second broken attempt in a row points to a fault that repeating will not fix. Where from: kept from question 3 |
    | 7a | B: vLLM's TTFT mean at most 5 ms above the direct window's (`BARE_VLLM_TTFT_MEAN_GAP_MS`) | The largest gap on file then, 3.594 ms, plus a margin the operator chose (item 28); approved with the package, 2026-12-13. The margin had no reason | Who: rules (a) and (c), which a slow B would loosen. Why: the six 8B gaps measured since are -1.915 to +1.610 ms, so 5 leaves room for normal variation; a false NOT RUN stays possible, and six values are few. Where from: one measurement plus the operator's margin, checked against later data |
    | 7b | B: longest silence at most 50 ms above the direct run's (`BARE_CHUNK_GAP_MS`) | Copied from row 5a's 50, another check (item 28); approved with the package, 2026-12-13. No reason for 50 was written | Who: rules (a) and (c). Why: well above the difference measured (at most 13.385 ms on the 8B, 21.553 ms on the 70B) and far below the engine stops seen (seconds). Known gap: the direct run's own longest silence is 168 to 216 ms on the 8B, so a pause of about that plus 50 ms in B passes. Where from: copied from row 5a |
    | 8 | B's two watchers were alive: the compile guard, one line per 60 s and no gap over 120 s (`BARE_GUARD_SUMMARY_EVERY_S`, `BARE_GUARD_MAX_GAP_S`); the pod sampler, 0.9 lines a second and no gap over 2.0 s (`BARE_SAMPLER_MIN_LINES_FRACTION`, `BARE_SAMPLER_MAX_GAP_S`) | 120 s and 2.0 s: twice each program's own period, the operator's factor; 0.9: the probe's own choice, not measured (item 28); approved with the package, 2026-12-13 | Who: rules (a) and (c), so that a dead watcher cannot hide trouble. Why: one missed line passes, a second in a row does not. Where from: each program's own period, doubled; the 8B's longest gaps in the tracked reports are 60.061 s and 1.003 s. (2026-12-24, audit finding F30: a sampler line without a GPU utilisation or a `vllm` reading does not count as cover, since no stall can be seen on it; the fraction is the same 0.9, copied from the line count; a window with fewer is "not measured". Known gap: "a second in a row does not" holds for missing lines only; lines in a row on which no stall can be seen still pass, up to about a tenth of the window, and can hide a stall from the stall sign; the sampler's own retry of a failed probe is product code and is not in this change) |
    | 9a | C11: the gateway's added time at p50 under 10 ms (`C11_P50_MS`) | **A reason was already written:** the plan's promise and its trigger, "Revisit Go only if the p50 overhead test (< 10 ms) fails" (PLAN.md, 2026-10-08). Why 10 and not another number: not found | Who: API customers (the public README states this limit) and the choice of Python for the gateway. Why and where from: the plan. It gives no reason for row 1, whose number was copied from here |
    | 9b | C11 samples 400 pairs in 20 rounds of 20 (`C11_PAIRS`, `C11_ROTATE_EVERY`) | 400: copied from the M1 and M3 checks. New connections each round: the operator, 2026-12-05, reason written then (item 10); why 20: not | Who: whoever reads C11's verdict. Why: 20 fresh connections on each path, so that one lucky or unlucky network route cannot decide the median. Where from: the operator's choice |
    | 10a | C15: the pod is not gone more than 5 s before its lease, box time (`OLD_RULE_SKEW_S`) | Carried over from the first driver (2026-12-01). Why the line stays: written 2026-12-05 (item 11); why 5: not | Who: customers with a request running on that pod. Why: it catches a pod clock more than 5 s fast, which the main test (in the pod's own time) would miss. Where from: the first driver; 5 was never derived |
    | 10b | C15: the pod is gone within 120 s after its lease (`C15_GRACE_S`) | In the spec since 2026-12-01. No reason was written | Who: the owner's money: a pod that nobody manages must stop by itself. Why: room for the pod's own lease check, a stop call that fails and is tried again, and RunPod's shutdown; measured 4.1 to 26.7 s in five 8B sessions. Where from: the operator's number |
    | 11a | C19: `Retry-After` 1 to 240 s (`C19_RETRY_AFTER_MIN_S`, `C19_RETRY_AFTER_MAX_S`; 2026-12-24: the maximum is now 120 s, below) | The operator's proposal, approved by the owner 2026-12-06 (item 12). No reason for 240 was written. It equals the 8B's `cold_start_estimate_s`; that this is its source is a guess, not a record | Who: a customer's program that obeys the number. Why, until 120 s replaced it (2026-12-24, below): no restart answer should ask for a longer wait than a full 8B cold start. Where from: the number approved 2026-12-06 |
    | 11b | C19: 30 s with every request answered before and after the rollover (`C19_STEADY_S`) | The operator, 2026-12-05. What it is for: written then; why 30: not | Who: customers, who must see the service fully back. Why: 15 requests in a row, one every 2 s, over about two of the manager's 15 s rounds. Known gap: a fault that shows only later than 30 s is not covered. Where from: the operator's choice |
    | 12 | The D stop: no sampler line within 60 s after the wake (`CGROUP_CHECK_WAIT_S`) | The sampler's first line may take 30 s, doubled by the operator; approved by the owner by name, 2026-12-13 (item 29) | Who: the owner's money: the session stops before the load is paid for. Why: by then the sampler has normally been writing for minutes, so 60 more seconds of silence is a fault. Where from: the sampler's 30 s, doubled |
    | 13a | C18: our count at most max($0.05, 2%) above RunPod's (`OVER_USD`, `OVER_SHARE`) | The operator, 2026-12-01; owner, 2026-12-09: "Keep max($0.05, 2%) (Recommended)" (item 16). Not derived | Who: the owner and the driver: every cap is checked against our own count. Why: over-counting is the safe side; settled 8B sessions were $0.0077 to $0.0090 over, so $0.05 leaves room and is still small beside a session's plan; the 2% grows with the spend. Where from: the operator's number; the measurements only show that it fits |
    | 13b | C18: our count at most max($0.005, 0.5%) below RunPod's (`UNDER_USD`, `UNDER_SHARE`) | The operator's proposal; owner, 2026-12-09: "max($0.005, 0.5%) (Recommended)" (item 16). $0.005: a reason only in the operator's notes; 0.5%: no source | Who: the owner: a cap protects real money only if we never count too little. Why: this is the dangerous side, so it is tighter than 13a; no settled session on record was under. Where from: $0.005 from the operator's diagnosis of 2026-12-09; 0.5% is the operator's number, not derived |
    | 13c | C18 and C0: "settled" means the balance and the bill agree within $0.0001 (`IDENTITY_USD`) | The operator, 2026-12-09 (item 16, D6). The reason was only in the operator's notes | Who: C0 and C18, which must not judge a balance that is still moving. Why: far above the rounding seen once settled (under $0.0000001 in the sessions on record) and far below a real charge. Where from: the diagnosis of 2026-12-09 |
    | 13d | C18's look: each billed hour within $0.001 (`PAGE_USD`) | Owner, 2026-12-09, D8: the option's text held the $0.001 (item 17). A short reason is in the code (the page's last digit) | Who: the owner: this is the only check that the visible bill holds no surprise line. Why: the page rounds, so a correct hour can differ in its last digit; the largest difference on record is $0.000767 in the 23 hours of the final look. Where from: the page's own rounding |
    | 13e | C18: FAIL if not settled 2 h after the last pod (`SETTLE_BOUND_S`) | Owner, 2026-12-09: "FAIL after 2 hours (Recommended)" (item 16, D6). It rested on one session then | Who: C18, which needs an end to the wait. Why: RunPod states about an hour of lag; 2 h is that hour and one spare. Six sessions settled in 57.7 to 60.8 min (computed from the record's seconds); a seventh (24324b4) was seen settled at 78.3 min (item 16; its reads were sparse). Where from: RunPod's stated lag and those sessions |
    | 14 | C6: a killed pod is noticed within 105 s (2 x `pod_state_every_s` + `reconcile_every_s` + 30, `m4_items_usage.py`) | 75 s from the manager's own periods; the extra 30 s: no reason was written | Who: customers: a dead pod must leave the routing. Why: two pod checks, one manager round, and 30 s for a slow RunPod answer; measured 16.2 to 21.2 s. Where from: the settings; the 30 s is the operator's |
    | 15 | C14: the lease record at most 345 s old (`lease_renew_every_s` + `reconcile_every_s` + 30, `m4_items_pod.py`) | 315 s from the settings; the extra 30 s: no reason was written | Who: running customers: on a stale record the clean-up job could end the pod. Why: one renewal, one round, and 30 s for a slow storage or SSH call. Where from: the settings; the 30 s is the operator's |
    | 16 | C10: the load clients start at most 0.5 s off plan (`GATEWAY_START_LATE_MAX_S`, `BARE_START_ALIGN_MAX_S`) | The operator, 2026-12-09; B's is a copy (approved with the package, 2026-12-13). Why a bound: written then; why 0.5: not | Who: the C10 verdict: the measuring window and the load must line up. Why: 0.5 s is a tenth of one 5 s reading; in the tracked reports B's figure that this limit judges (`start.align_max_s`: lateness plus half the clock-offset width) was at most 0.037 s on the 8B and 0.041 s on the 70B, and the gateway client was at most 0.002 s late on both models. Where from: the operator's number |
    | 17 | C10: at most 2% cached prompt tokens on a path, and at most 1 point apart (`CACHE_FRACTION_MAX`, `CACHE_FRACTION_GAP`, `BARE_CACHE_FRACTION_GAP`) | The operator, 2026-12-05. 2%: partly ("M4's 8B session measured 0-0.5%", the code); 1 point: no reason was written | Who: the C10 verdict: no arm may get more help from the cache. Why: the same requests should get the same cache share, so a real gap means the arms were not alike; the tracked reports show at most 0.73%, the same on every arm. Where from: the operator's numbers |
    | 18 | C10: the direct path opens at most 0.25 new connections a request (`DIRECT_NEW_CONN_MAX`) | The operator, 2026-12-05. The two ends were written (a broken pool 1.0, a correct one at the 70B's peaks about 0.1); why 0.25 between them: not | Who: rule (b), which needs a sound yardstick. Why: 0.25 lies between healthy and broken; the tracked reports show at most 0.047 on the 8B and 0.121 on the 70B (computed). Where from: the operator's number |
    | 19 | C10: no gap over 10 s in the CPU readings (2 x `STATS_EVERY_S`, `stats_missing`) | Owner, 2026-12-05: the kind of cause (a missing stats sample; item 11); the factor 2: no reason was written | Who: row 5b, which needs complete readings. Why: a reading may come late, but a whole one may not be missing. Where from: the reading's own 5 s, doubled |
    | 20 | C19 and C15: ready again within 180 s (`ADOPT_WAIT_S`); C19's request loop never pauses over 30 s (`C19_MAX_IDLE_S`) | The operator, 2026-12-01 and 2026-12-05. No reason for either size was written; why the pause limit exists: written (it would miss a restart window) | Who: customers, who need the pod back. Why: 180 s is the manager's own 120 s (`ADOPTION_DEADLINE_S`) and 60 s for the container to start; the pause limit is a backstop beside the rule that each restart window holds a request. Where from: the operator's numbers |
    | 21 | C15: gone after 3 rounds in a row without an answer (`C15_GONE_STREAK`); C17: the reload inside the stream, give or take 2 s (`CLOCK_SKEW_S`) | The operator, 2026-12-01. No reason for 3 or for 2 s was written; what the 2 s is for (pod clock against box clock): written | Who: the C15 and C17 verdicts. Why: one lost packet must not read as gone, and three rounds add only seconds to a 120 s limit; 2 s is generous for the clock difference. Where from: the operator's numbers |
    | 22 | C18: RunPod's list and the lease records empty within 120 s (`SETTLE_S`); C12: 20 pieces of 40 characters of prompt text searched for (`SUBSTRINGS`, `SUBSTRING_LEN`) | The operator, 2026-12-01. No reason was written for any of the three | Who: the owner, who must know that no pod is left and that no customer text is logged. Why: 120 s waits for two outside services; 40 characters are too long to match by chance; 20 pieces set the coverage (the rule is 0 hits). Where from: the operator's numbers |
    | 23 | The driver's waits: a person's answer 300 s (`MANUAL_TIMEOUT_S`), no capacity 30 min (`NO_CAPACITY_WAIT_S`), a log line 30 s (`LOG_SETTLE_S`), a usage row 60 s (`ROW_WAIT_S`), the engine idle 30 s (`IDLE_WAIT_S`), a ledger post 140 s (`POSTED_WAIT_S`), a gateway counter 5 s (`METRIC_WAIT_S`) | The operator, 2026-12-01. What each waits for: written; no reason for the sizes was found (M3's driver waits 900 s for a person) | Who: the owner, so that a stuck step does not burn pod time. Why: each is meant to be longer than the thing it waits for, so that a step that is only slow does not end a good session. For the 300 s: stable power and network for the machine that drives the run, and someone present for the whole run. Where from: the operator's numbers; the actual waits were not collected |
    | 24 | C7: a pod's download is too slow when the bytes left need more than 5/4 of the time to the start script's deadline less 60 s (`wait_weights` in `serve_engine.sh`; `WEIGHTS_ENGINE_ALLOWANCE_S` in the pool manager's `bootstrap.py`) | The operator, 2026-12-04 (PR #67; item 9). 60 s: a reason was written (under every engine start measured then). 5/4: what it is for was written (a download only a little short may run on); why that size: not | Who: the owner, so that a hopeless pod stops early. Why: the slack keeps it from stopping a download that could still finish. Known gap: a slow download can pass this check and still miss the start's deadline; that is a failed start too. Where from: the operator's numbers |

    **Row 1's reason** (the operator's wording, to which the owner said "yes, keep 10 ms at
    p95 for (b) and c2, with the reason as you wrote it"; last point reworded for this
    record):
    - Who needs it: the owner and the operator, as an alarm for gateway faults that the
      median misses. On t4g.medium the median passed at 6.348 ms while the p95 forms read
      14.502 and 16.163 ms (the rehearsal of 2026-12-10 on a0f7154, whose pair was also not
      like-for-like). It is not a promise to customers: the README promises only the median.
    - Why 10: a healthy gateway on this box (c8g.large) costs about 3 to 5 ms and noise adds
      a few more, so 10 leaves room without hiding a fault.
    - Where from: the plan's median figure, copied to p95 on 2026-12-01 and 2026-12-05. The
      number was never derived.
    - The risk that stays: a healthy 8B may still read over 10 ms on (b) roughly 3 to 15% of
      the time (a rough estimate, the operator's note, not in the record). Such a reading is
      judged by C10's rules like any other; this line excuses no miss.
    - (2026-12-24, item 37: (b) is now read from shared windows, so this reason was read
      again. "Noise adds a few more" stands: the new form's random noise is estimated at 3.0
      to 3.9 ms on the combined figure. "Roughly 3 to 15%" was written for the old form.
      The estimates for the new form are 1 to 9% at a true cost of 3 to 5 ms if that cost is
      a constant shift, and 3 to 15% by a model of the engine's queue. None is measured.)

    **What the other answers mean** (the operator's reading):
    - **The rehearsal stop binds the new work** (answer 2). If the free rehearsal on the
      release that the 8B is to run on reads either form, (b) or c2, over 10.0 ms, or its
      pair is invalid, no paid 8B starts. The operator's reading of "invalid", not the
      owner's words: anything the kit's forms check (`rehearsal-forms.py`) calls invalid or
      missing, for example a pair not like-for-like by the paid rule, an attempt whose
      verdict is not pass or that has an invalid reason, a form not measured on valid inputs,
      an incomplete c2 join, an unreadable report, or a form missing. The first half is the
      owner's standing answer of 2026-12-10 (§5, "The rehearsal's C10"). (2026-12-24: the (b)
      form now comes from one shared window, and "its pair" also means that window: item
      37. 2026-12-25: both forms leave the direct client's own handshakes out: item 43.) The invalid-pair
      half was the operator's addition; the owner's yes of 2026-12-22 covers "the invalid
      pair included". The forms stay recorded, not gated, by the driver (§7): the operator
      applies the stop before the paid start.
    - **c8g.large** (answer 3) stays through the next 8B and is reviewed right after that
      8B's result.
    - **Two broken measurements in one session** (answer 4, row 6). Two texts disagree.
      CLAUDE.md, "Re-runs after a FAIL": an INVALID (test-client) re-run is not a gate FAIL,
      and the same release may be re-measured after an invalid measurement. This section,
      item 28 (item 3 says the same in other words): "If both attempts are invalid, C10 is
      "not measured", which the driver records as a FAIL." Whether the same release may then run a new session is asked of the
      owner when it happens. Whatever the answer, a "not measured" that was recorded as a
      FAIL stays a FAIL.
    - **C19's `Retry-After` maximum** (answer 5, row 11a) goes from 240 to 120 s in a later
      release, not the one the next 8B runs on, by its own PR with the owner's own yes. This
      change (2026-12-24) is that PR. From which release: the limit is in the driver, which
      runs from the release's own image, so 120 applies from the first release built from
      `main` with this change. Sessions on earlier releases were and stay judged at 240, and
      stored verdicts do not change. Why 120 (the operator's): a restarted manager gives
      itself 120 s to take a pod back (`ADOPTION_DEADLINE_S`), so a longer "try again" is
      wrong by our own rule; on the 8B, 240 is the answer from before PR #84, which the old
      limit could not catch. It is stricter. That constant's comment named "half of the 240 s
      ceiling" and changes in the same PR.
    - **Question A** (answer 6). "A test changes only to measure the right thing at least as
      strictly" binds a limit from when its reason is written, never for stored runs. For the
      rows above that is from this item on. (2026-12-24: the quoted sentence is replaced by
      item 36's; the owner's answer now applies to the words "measures the right thing
      better", the operator's reading.)

    **Corrections the sheet made** (facts, no rule):
    - B's guard and sampler cover (row 8) judge the 8B too. The operator's list of
      2026-12-21 (part 1 of the untracked `rules-review.md`) named only the guard's 120 s,
      and only for the 70B.
    - The loop-lag limit (row 5c) did fire; that list said no cost was found. In 70B attempt 2
      (2026-12-15) B's loop lag was over it in 2 of 3 repetitions (+1.230 and +1.290 ms over
      the direct client's), flagged inputs beside three misses that stand. In the NO-GO of
      2026-12-10 the pair was not like-for-like by it (9.469 against 7.981 + 1 ms), and the
      m8g.medium rehearsal of that day was invalid by it (7.056 against 5.73 + 1 ms). Before a
      paid 70B this needs work on the test client, not a looser number (the operator's note).
    - Rows 14 to 24 were not in that list; the next 8B judges them too.

35. **Decided 2026-12-22, the owner: the 8B guard is $50 in any month; the month pin and the
    earlier-months ceiling are removed; the month-end refusal stays for the current month.**
    The owner's message, typed at about 17:00Z in the main session, exact:

    "Change of plan: I want the paid 8B in December, as soon as it can be done properly, and I do not want a month-pinned guard any more. Proposal for you to check in the code first: keep the driver's $11 track cap as it is (it counts from the money start point, not the month); set the manager's monthly guard to $50 and remove the month check, so the release can start in any month; the prepaid balance stays the hard ceiling, as I accepted for a lost manager on 2026-12-04. Tell me if any check depends on the guard equalling the cap, and what the worst case is in dollars. If it holds, build that gate PR; my own yes to merge it when CI is green and the fresh review is clean, if it changes only the guard value, the month check, and their tests and spec lines."

    The owner's answers in the question form, at about 17:07Z (each question in short, the
    operator's summary, not its exact text; each option label exact):
    1. The earlier-months ceiling (C0 and the probe refuse when the file's guard is above
       `TRACK_GUARD_USD` less the new work's spend in earlier UTC months, so with an exact
       $50 any December spend would refuse every January start): "Yes, remove it
       (Recommended)".
    2. The month-end refusal (item 33's "Refuse near month end (Recommended)"; removing the
       month pin would have turned it off without a word): "Keep, for the current month
       (Recommended)". A start whose session (time box + `lease_ttl_s` + the reaper's tail)
       could pass the end of the current UTC month is refused, in every month; it no longer
       reads a pinned month.
    3. The guard's value: "$50, as I proposed".

    The worst case, as the operator told it to the owner with the questions (the operator's
    estimates, from the code's constants, not measured): today's design (guard $11,
    January only) about $13.60; with the guard at $50, one orphaned pod about $13.97 (the
    $11 cap and one reaper tail of $2.90, × 1.005); repeated manager creates after the
    driver is lost about $31.86 of the new work's in December 2026 (the month already holds
    M4's $20.84) and, in a fresh month, the whole prepaid balance ($49.28 after the owner's
    $20, $29.28 without). December needs a guard of at least about $28.10 for the wake to
    be admitted. **Not measured:** nothing in the code has measured that RunPod stops pods
    at a $0 balance (§6, "Lost manager"); the auto-pay and auto-reload settings are the
    operator's confirmation at C0's MANUAL step, not read by code.

    What the code showed for "any check depends on the guard equalling the cap" (the
    operator's reading of the code at 5b9e3c6): no runtime check compares the guard with
    the cap; two tests asserted it, and comments and this spec built their arithmetic on
    it. Removing the month pin also needed two more changes, which answers 1 and 2 cover:
    the month entry carried the 70B refusal (now keyed on `TRACK_GUARD_USD` alone, the
    same refusal), and the month-end refusal read the pinned month.

    What this replaces and what stays: item 32's "Equal to the cap (Recommended)" ($11.00
    for January 2027) and item 33's "January only, labelled mine (Recommended)" are
    replaced by this item, and so is item 33's earlier-months check; item 33's month-end
    rule stays, re-anchored to the current UTC month. The 8B track's cap of $11
    (`TRACK_CAP_USD`, counted from the new work's start, not the month), the $20 deposit
    limit (`DEPOSITS_MAX_USD`), the $50 balance maximum at C0 (`SERVING_BALANCE_MAX_USD`)
    and the 70B refusal (`TRACK_70B_NOT_SET`; `loom-deploy apply` still refuses mode
    m4-70b) stay (the 70B refusal until 2026-12-24, item 39). Items 32, 33 and 34 stay as written, as the record of those days.

    What changes (the operator's build, not the owner's words): `deploy/serving.m4-8b.yaml`
    holds `monthly_cap_usd: 50.0`; `m4_session.TRACK_GUARD_USD["8b"]` is $50.00 and
    `TRACK_GUARD_MONTH` is removed; `m4_acceptance.check_guard` checks the value only
    (exactly $50.00) and `earlier_months_micros` is removed; `guard_month_end(phase, now)`
    gives the end of the UTC month that holds `now`, and `guard_month_problems` is checked
    where it was (C0's start and end, the probe's preflight and before its wake). For the
    8B the last admitted December 2026 start is 2026-12-31T17:56:30Z (computed in
    `test_devstack_nw_answers.py` from the constants; 2026-12-31T16:11:00Z since item 37's
    time box, 2026-12-24, and December then needs a guard of at least about $26.06). §3 ("Serving files", "The new
    work's calendar"), §4 C0 and §6 ("The new work's money") are brought to this item.
    A calendar limit that stays in the code (no rule; §3, "The new work's calendar"):
    RunPod's per-pod bill, as the driver reads it, starts about one month back, and C0's
    settled balance refuses once the new work's baseline is older than that; a first paid
    start in December 2026 sets the baseline then.

36. **Decided 2026-12-24, the owner: when a test may change.** Wording only: no limit's
    number and no stored verdict changes by this item. The owner's request, exact in part:
    'replace the blanket phrase "at least as strictly" in CLAUDE.md, "Acceptance gates: no
    explained misses", bullet "The rule". Reason: when a test changes what it measures, old
    and new often cannot be ranked as more or less strict, so the phrase cannot be answered
    and it has stalled test fixes. What must stay: a miss is never accepted by explanation;
    a limit is never raised because a run missed it; NOT RUN, invalid or missing data never
    count as a pass; a PR that touches a pass rule needs my own yes.' The owner's yes to
    the wording: "Wording P1 to P14 as shown, with the optional sentence." (2026-12-24T03:55:34.677Z).

    The new text (CLAUDE.md, "Acceptance gates: no explained misses", bullet "The rule"): "A
    test may change only when it measures the right thing better, and whether it does is the
    owner's own decision, recorded by name, never the operator's reading. The PR says what the
    old test could catch and the new one cannot, with an example. The limit's number does
    not move with it, the change is fixed before the next run's data exists, and stored
    verdicts stay as recorded. A miss is never accepted by explanation; a limit is never
    raised because a run missed it; NOT RUN, invalid or missing data never count as a pass.
    A PR that touches a pass rule, or changes what a pass
    rule measures, needs the owner's own yes." It replaces "A test changes only to measure the
    right thing at least as strictly" there, and "corrected to be at least as strict" in
    "Re-runs after a FAIL". Items 11, 27 and 34 keep their text, each with a dated note.

    The operator's readings:
    - The owner's yes to the PR that makes the change, with the change named in the ask, is
      the decision by name. It is not a second question.
    - "The limit's number does not move with it" is about a change of the test. A limit
      changes only by the owner's own decision, in its own right (item 34, answer 5).
    - Item 34's Question A applies to the words "measures the right thing better" only. The
      rest of the rule binds every limit.
    - "Re-runs after a FAIL" still applies a corrected test to the failed run's stored data
      where it can be: if that still fails, the FAIL stands for that release. If it passes,
      or the stored data cannot show what the new test measures, the recorded verdict stays
      as it is too.

    What the new wording no longer catches: a change that keeps the number but can miss some
    faults that the old test saw. Under the old phrase the operator had to show that no such
    fault exists; now the owner's judgement decides. The unmoved number does not stop this
    either: a change of the statistic, the requests, the repetitions or the validity rules
    can make the same number easier to meet. Only the owner's own yes stops that. Example,
    from the change of rule (b) in the same PR (item 37): in the shared windows the gateway
    carries about half its requests. A gateway fault that adds 15 ms only at the full rate
    could miss the old rule (b) and can pass the new one, still at 10 ms. Rule c2 and rule
    (c) still run at the full rate and may catch it, not always. What stops a bad change:
    the owner's own yes, the unmoved number, and the change fixed before the run.

37. **Decided 2026-12-24, the owner: C10 rule (b) from shared windows.** The owner's
    decision, 2026-12-24T03:55:34.677Z, exact:

    "My decision, by name: Rule (b) reads the gateway and the direct path from shared windows, on three new request traces, each sent twice with the paths swapped. This replaces, for (b), my words of 2026-12-12 that (b) stays as it is, and, for the order and the rehearsal's reading, my yes of 2026-12-13. The gateway carries about half its rate there, so it is not shown to be at least as strict. I decide it anyway, because the old form also measured what changed between two windows. The 10 ms does not move, and stored verdicts stay."

    The same message on the money, exact:

    "Option 1. Yes to the new time box and plan, and to changing the test that pins "a first retry always fits"."

    The operator's reading of that yes: "Option 1" is the design below, three added shared
    windows with passes of 420 s, as the operator's plan showed it; "the new time box and
    plan" are 17,940 s and $6.1673 for the 8B, and 6,765 s for the rehearsal. It names no
    other number. The rest of this item is the operator's text.

    **The order.** `G0 D0 B0 S0 | B1 D1 G1 S1 | B2 D2 G2 S2`. G, D and B are the nine
    separate windows as they were (item 28): the same requests, clients and relative order.
    S is a shared window, one after each repetition. Rule (b) reads only the three shared
    windows.

    **The shared window.** It lasts 885 s: 45 s of warm-up, pass 1 of 420 s, pass 2 of 420 s
    with no pause between them; then up to 60 s of drain. It plays one new trace twice. In
    pass 2 every measured request takes the path it did not take in pass 1. So each path
    carries the same measured requests in the same window, about 930 in each window (420 s
    at 2.2134 a second), against 452 to 490 in a separate window.

    | Number | Who needs it, and why | Where it comes from |
    |---|---|---|
    | 420 s a pass | The owner: it brings (b)'s noise to an estimated 3.0 to 3.9 ms | New, from the design study: twice the Lab's 210 s measured window |
    | 45 s of warm-up, 60 s of drain, 2.2134 requests a second for both paths together | Rule (b): the engine is in the same state as in the other windows | Copied from the Lab's window and rate (`LAB_WINDOW`; the set's rate) |
    | 3 shared windows | Rule (b) and the noise rule, which needs exactly 3 figures | Copied: C10's 3 repetitions |
    | 65 s with no gateway load before a shared window, and before the first gateway repetition of a re-run, which follows one (`GATEWAY_IDLE_S`) | Rule (b): both connection pools start cold; a warm gateway pool would flatter the gateway. The one-a-minute trickle does not count: it runs through all of C10, as before | The gateway's own 60 s idle expiry (`loom_gateway.routing.UPSTREAM_KEEPALIVE_S`) plus 5 s; the 5 s is the operator's pick |
    | 20 s of start lead | The client's program, which must be loaded before its first send | Copied from the direct path (`DIRECT_START_LEAD_S`) |
    | 60 s in the plan for the wait (`SHARED_WAIT_PLANNED_S`) | C0's plan and the re-run's budget check | The approved plan figure, the design's estimate, on the safe side: at most 45 s is waited after the last gateway load request (65 s less the 20 s start lead) |

    **The traces.** A second file for the 8B, `chat-sharegpt-8b-shared.jsonl`: 3 traces of
    465 s (45 s of warm-up and 420 s measured), the workload, profile and rate of the
    existing set, with the seeds the bench's own function gives for repetitions 3, 4 and 5:
    1125582137, 26932932 and 883457933. No other window sends them. The existing traces
    could not serve: they are 210 s long, and the gateway windows already send their prompts
    through the gateway without a salt.

    **The assignment** (`loom-m4-c10-shared/1`, `m4_requests.assign_paths`). Warm-up and
    measured requests are numbered apart, each from 0, in arrival order. Pair k holds
    requests 2k and 2k + 1.

    ```
    bit = sha256("loom-m4-c10-shared/1:<trace seed>:<warmup|measured>:<k>")[0] & 1
    bit 0: in pass 1 the first of the pair goes by the gateway, the second direct
    bit 1: the other way round
    pass 2: every measured request takes the path it did not take in pass 1, 420 s later
    an unpaired last request is the first of its pair; warm-up requests are sent once
    ```

    Nothing is drawn at run time. No path gets more than two requests in a row within the
    warm-up or within a pass, so a slow spell of many seconds meets both paths. The build
    prints each trace's balance as information; the rule is not changed after seeing it.

    **The client.** One process, one event loop and one clock (`m4_c10_direct`, mode
    `c10-shared`) in the poolmgr container, with two of the bench's open loops, one per
    path. Each loop has its own address, credential, connection pool and request list. The
    tenant's key never goes to the pod; the pod's token never goes to the gateway. The
    gateway's address is `http://gateway:8080`. The bodies are as in the separate windows.
    The TTFT that (b) reads is this client's own, first token less send, on both paths (since
    item 43 the direct path's without this client's own handshakes). The
    gateway's own timer is recorded beside it and never enters (b). One preflight more
    (`c10-shared-preflight`): one short request per path before any load; a failure fails
    C10 there, as the gateway's and the direct path's do.

    **The cache.** The direct path sends a fresh `cache_salt` in each shared window; the
    gateway path sends none (the gateway refuses the field). So neither path can use the
    other's cached prompts, and each prompt goes once by each path.

    **When a shared window is valid** (`m4_c10_judge.shared_checks`, `judge_shared`). None of
    these checks can make a pass. "Easier": a miss of (b) stands as a FAIL, and a would-be
    pass becomes invalid. "Invalid": the attempt runs again, once, unless a miss on valid
    inputs stands. (b) has two kinds of miss, its TTFT miss and a path over the 1% limit (V6),
    and they do not have the same inputs: see "The two misses" below the table.

    | # | Check | Effect | Who needs it, and why | Where the number comes from |
    |---|---|---|---|---|
    | V1 | Each measured request appears once per path, on the path and in the pass the assignment gave it | Else, or not recorded: (b) is not run, C10 NOT RUN | Rule (b): else the two p95s cover different requests | No number: exact. As built: on each path the count and the sha256 of the request ids sent, against those given, for the warm-up, pass 1 and pass 2; so a warm-up request not sent counts too |
    | V2 | The two loops started within 50 ms of each other | Over, or missing: easier | Rule (b): both passes must see the same arrivals; 8B requests come about every 452 ms, so 50 ms barely changes the pattern | Copied from the send-lag limit, with its reason (item 34, row 5a) |
    | V3 | The process started at most 0.5 s late | Else C10 FAILs | The observer's window must cover the load | Copied from `GATEWAY_START_LATE_MAX_S`, with its effect |
    | V4 | The process finished and printed every figure | Else C10 FAILs | The owner: without it there is no gateway measurement | No number: the gateway client's rule |
    | V5 | The client was not saturated; send lag p99 at most 50 ms; its CPU not at 95% of a core for 3 slices of 5 s in a row, the slices covering the window | Else, or a figure missing: invalid | Rule (b): a slow client blurs both paths | Copied from the existing client checks |
    | V6 | Measured requests that did not end ok: at most 1% on each path over the 3 windows, those cancelled at the drain's end included | Over: a miss, made invalid only by V5 or V11. A path's measured requests not counted in a window: (b) is not run, C10 NOT RUN | The owner: a path that hangs its slowest requests must not look fast | 1%: copied from the error limit of (a) and (c). Counting the cancelled ones is new: no tokens-per-second rule reads these windows |
    | V7 | Cached prompt share at most 0.02 on each path, and the gateway's at most 0.01 above the direct path's | The gateway's side: easier. The direct side, or missing: invalid | Rule (b): cache hits on one path make it faster | Copied from the separate pair's checks |
    | V8 | The direct path's new connections at most the gateway's + max(5, 2% of the requests), and at most 0.25 per request | Over: easier. A connection count or a request count missing: invalid | Rule (b): extra handshakes slow the direct path and hide the gateway's cost | Copied from the separate pair's checks |
    | V9 | No gateway load for at least 60 s before the window | Less, or missing: easier | Rule (b): a warm gateway pool. The driver waits 65 s, so this should not fire | The gateway's 60 s idle expiry |
    | V10 | The client's loop lag p99 (the larger of the figures reported for its two paths) at most 1 ms above the same repetition's separate direct window's | Over: easier. Missing: invalid | Rule (b): a gateway that starves the box slows both paths and hides itself. A guard, not a proof | Copied from the loop-lag check |
    | V11 | The gateway container's CPU record is complete (the window's docker-stats record, by the gateway windows' rule) | Else, or not recorded: invalid | The product event "the gateway at its CPU limit" | Copied from the gateway windows |
    | V12 | All 3 shared windows ran | A window that did not run (no ready pod): a product event, a miss. A client fault: V4. A count of windows other than 3: (b) not run | Rule (b) needs 3 figures | The existing rule for the other windows |

    V3 and V4 keep the hard side the gateway client has today. The price: a crash of the
    test client costs the session, about $2.55 (ESTIMATE).

    (2026-12-25, item 43: V5 has one more reason, a direct request whose own handshake is not
    known, with the effect "easier". No number changed.)

    *The two misses.* A path over the 1% limit is a miss. When every window ran, sent what
    it was given and has its counts, it is a miss even without a TTFT figure on that path
    (none of its requests ended ok, for example). Only a reason of V5 (the client) or V11
    (the gateway container's CPU record) makes this miss invalid, as only the client and
    missing measurements do for the error misses of (a) and (c); a reason of V7, V8 or V10
    never does. (b)'s TTFT miss is judged against the whole list of invalid reasons. When
    the error miss stands and the TTFT inputs are invalid, the attempt's `misses` name only
    the error miss. An error miss is never inconclusive.

    *What the code does where the design was silent.*
    - A cached share, a CPU slice, a send lag, a loop lag, a start gap or an idle time that is
      not a finite number (NaN) counts as missing, never as within its limit (the operator's
      choice, the strict side).
    - The error miss without a TTFT figure, and its two cancelling checks, as above (the
      operator's choice, the strict side). With V1 broken, (b) is not run whatever else
      happened.
    - The count of windows: any count but 3 (1 in the rehearsal), or summaries that do not
      pair one to one with the windows, and (b) is not run (the operator's choice, the strict
      side).
    - The client at its CPU limit is invalid for (b), as V5 says, because one client times
      both paths. For c2 the separate direct generator at its limit stays "easier", as
      before.
    - V5's missing figures (send lag, CPU slices) are invalid, as in the separate direct
      windows' checks.
    - V8 with no request count is invalid (the operator's choice, the strict side).
    - V10 reads the larger of the two paths' loop-lag p99 (the operator's choice, the strict
      side); one event loop reports its lag once per path.
    - V6 is judged over the 3 windows together. A window's own entry shows that window's
      counts.
    - A window that ran but whose record has no count of a path's measured requests is not
      read as 0 of 0: (b) is not run, as when V1 is not recorded (the operator's choice, the
      strict side: missing data never counts as a pass). The driver always records the counts.
    - The rehearsal records V7 and V10 and does not apply them, because the pair's cache and
      loop-lag guards are treated so there. It does not gate V6's 1% limit; a path over it
      goes into `like_for_like`. A path whose measured requests are not counted does make
      the rehearsal's (b) not run. Every other check applies there. With no TTFT figure in
      its window, (b) is NOT RUN, where before it was "not recorded" (the operator's choice,
      the strict side).

    **Report and records.** The report's `attempts[].shared` holds one entry per window: the
    trace's seed, the assignment's name and hash, both loops' starts and their gap, the idle
    time before the window, and per path the figures, counts, errors, cancelled requests,
    connections, cache share and the p95 of each pass; and every check above. The fields, as
    built:
    - `attempts[].shared[].checks.V1` to `.V12`: each `{ok, found: [{effect, why}]}`. V3 and
      V4 also have `by` (the driver fails C10 before the judge); V6 has `not_ok`, this
      window's counts per path, and `judged`; V7 and V10 have `applied: false` in the
      rehearsal. A window that did not run has only V12; the others' `ok` is null.
    - `gates.b`, from the shared windows, always present: `value` and `bound` (null when not
      run), `direct` (only with a value), `pass` (the TTFT and the error limit together),
      `gated`, `windows` (how many ran), `errors` (`gateway` and `direct`, each `{not_ok,
      measured, rate}`, then `bound` and `pass`), and `not_run`, the reasons, only when there
      are any.
    - `gates.b_separate_windows`, the separate windows' G less D, never judged: `{judged:
      false, gateway, direct, diff_ms, budget_ms, over}`, with a `note` when a path has no
      TTFT.
    - `gates.b_beside`, never judged: per window the gateway's own timer
      (`gateway_own_ttft_ms`) and each path's p95 per pass (`pass_ttft_p95_ms`), and c2's form
      from the shared windows (`c2_form`).
    - `gates.shared_gateway_5xx_rate`, beside `gates.gateway_5xx_rate`, when the attempt has
      shared windows.
    - `gates.noise.terms["b.ttft_p95_ms"].d_ms`: still three figures, the shared windows'.
    - `attempts[].pairs[].c2_guards` (`b_guards` until this item), in the rehearsal only: what
      the pair's cache and loop-lag guards would have said.
    - `numbers.shared_windows`: what was run, with `judged` true in a paid session and false
      in the rehearsal; for a phase with no shared set, `run: false` and why.
    - The rehearsal's `c10_forms`: §5, "The rehearsal's C10".

    The records file keeps its nine entries of an attempt and
    gains two per shared window, `shared-gateway` and `shared-direct`, whose rows have one
    more field, `pass` (0 warm-up, 1, 2); its format name stays `loom-m4-c10-records/1`. The
    file about doubles (ESTIMATE).

    **The rehearsal and the stop.** Free, on the mock engine: G2, D2, then one shared window
    with the first new trace. (b)'s form comes from the shared window, c2's from G2 and D2
    as before; the old (b) form is shown beside them. The owner's stop reads the same words
    (item 34, answer 2): (b) or c2 over 10.0 ms, or an invalid pair, and no paid 8B starts.
    "The pair" now means the pair and the shared window. What counts as invalid is still the
    operator's reading.

    **The 70B.** No shared set is built for it, so its (b) is "not run", which is never a
    pass. The driver refuses the 70B today anyway. The owner sets its pass length when its
    hold lifts. This item lifts no hold on the 70B, names no measured cause for rule (a) or
    (b) and closes none of their open causes. (Later on 2026-12-24 the owner set the pass
    length, 150 s: item 41 builds the 70B's shared set.)

    **What it touches in the other rules.**
    - (a), (c), (r), the error limits and the bare arm: nothing. They keep the separate
      windows, the full rate and their texts, and they keep their noise.
    - c2: its text and windows stay. The validity checks it borrowed from (b), those of the
      separate pair, are now its own list, with the same numbers and effects; they guard c2
      and (r) only.
    - The noise rule: the same formula, exactly 3 figures and the same 10 ms cap. For (b)
      the three differences come from the shared windows.
    - Product events: a gateway at its CPU limit, a restart, a TLS reload or a metrics page
      that does not answer, in a gateway or a shared window; the ready pod changed or missing
      on any arm, the shared windows included; a shared window that did not run. The 1%
      limit on the gateway's 5xx is read for the three gateway windows, as before, and again
      for the three shared windows.

    **What is lost.** What the old (b) could catch and the new one cannot: a gateway fault
    that shows only at the full request rate. In a shared window the gateway carries about
    1.1 requests a second, not 2.2.
    - If that time is spent outside the pod round trip, c2 still catches it: at the full
      rate, at 10 ms.
    - If it hides inside the pod round trip, only (c) can catch it, and (c) had 2.069,
      12.856 and 13.752 ms of room in the three stored 8B sessions with a bare arm (the
      12.856 is f6ed82b's at today's 20 ms allowance, for information; its FAIL stands). The
      70B's one stored session with a bare arm (attempt 2 on ac675c6) had none: its (c)
      missed, and that FAIL stands. A fault between 10 ms and that room fails no rule.
      Example: at the full rate the gateway sends the request's head on time and its body
      12 ms late.
    - The separate-window figure still shows such a fault, unjudged.

    One effect to know, which follows from the decision: a separate-window G less D over 10
    ms no longer gives C10 a miss by itself. It is recorded (`gates.b_separate_windows`) and
    named in a note of its own among C10's notes, "C10 <verdict>; the separate windows'
    gateway TTFT p95 is ... ms over the direct path's ...", whatever the verdict is. It is
    also in the attempt's `observations`.

    What it sees that the old form did not: the gateway's cost while the engine, the network
    or the pod has a slow spell, which can no longer fail or save a release by hitting one
    window.

    A limit of any swap: if one pass is slower than the other as a whole, the two p95s do
    not cancel exactly. On stored traces, 10 ms added to one whole window moved
    one repetition's figure by -8.1 to +6.7 ms (the design study). The report prints each path's
    p95 per pass so that it can be seen.

    **The estimates.** Every figure below is an ESTIMATE, from stored windows cut again or
    from a small model of the engine. None is measured: no stored run has a shared window.
    - The noise of (b)'s combined figure: 3.0 ms (windows of one session), 3.9 ms (windows
      of two sessions), 3.4 ms (the model), against about 5.6 ms for the old form. The gain
      comes from twice the requests. The swap itself does not lower the scatter of a single
      request (14 to 21 ms for the same request on the same path).
    - A burst still hurts. With one like that of the first session on 547bffd (13 slow
      requests on the gateway path in one repetition), at a true cost of 4 ms, that
      repetition still reads over 10 ms in about 5% of draws.
    - (a) and (c) stay as noisy as before. For all TTFT terms of (a), (b) and (c) together,
      at a true 5 ms: about 75% pass with the old (b), about 87% with the new one (rough).
    - Rule (b)'s odds, PASS / INCONCLUSIVE / FAIL in %, by the gateway's true cost:

    | ESTIMATES | 0 ms | 3 ms | 5 ms | 8 ms | 10 ms | 12 ms | 15 ms |
    |---|---|---|---|---|---|---|---|
    | New, a constant shift, windows of one session (3.0) | 100/0/0 | 99/1/0 | 95/4/1 | 76/16/8 | 50/30/20 | 24/33/43 | 5/18/77 |
    | New, a constant shift, windows of two sessions (3.9) | 99/1/0 | 96/3/1 | 91/7/3 | 71/19/10 | 50/29/21 | 29/33/38 | 10/23/67 |
    | New, the engine model, the cost inside the queue | 100/0/0 | 97/3/0 | 85/11/3 | 62/24/14 | 36/32/31 | not run | 8/25/67 |
    | Old, from real sessions (5.6) | 97/3/1 | 90/8/2 | 82/13/5 | 65/23/12 | 51/28/21 | 37/32/31 | 19/31/50 |
    | Old, the same engine model, a quiet pod | 99/1/0 | 95/4/1 | 87/10/3 | 67/21/12 | 51/28/21 | not run | 14/26/60 |

    By the engine model, in a quiet pod, the new form is no better than the old one at 5 to
    8 ms, and a true 10 ms reads about 11.7. At a true 10 ms any such test passes about half
    the time (36% by the model): that is the limit's form, not noise. The old form's 5.6
    rests on four sessions.

    **The free tests of what the rule sees.** The design asked for three tests on the dev
    stack, in CI, with the delay put into the running gateway and mock engine: 15 ms in the
    gateway must put (b) over 10; the same 15 ms in the engine must not; 15 ms only above 1.5
    requests a second must not be seen by the shared form and must be seen by the
    separate-window figure. They were built differently. A new Docker test needs an edit of
    the CI workflow, and a delay inside the real gateway needs a change of the gateway; the
    operator's reading is that both would make the release count as product. Built instead,
    in CI as it is:
    - `test_devstack_m4_c10_shared_sees.py`: the real driver's C10, the real assignment and
      the real judge, at the 8B's pinned rate, seeds and shared windows, over modelled times
      (no request is sent). 15 ms in the gateway is a miss of (b) and of no other rule. The
      same 15 ms in the engine is not a miss. 15 ms in the gateway only above 1.5 requests a
      second is not seen by (b), and C10 passes, while the separate-window figure is over 10
      ms and is named. The third test is the loss above, written down: a later change that
      makes the shared form see such a fault must change it knowingly.
    - `test_devstack_m4_c10_shared_wire.py`: the first two facts only, with the real client
      over loopback sockets against a stand-in engine and a stand-in gateway. It measures
      real time, so it is a `perf` test.

    One test of the design's list was not built as a repo test: "(a), (c), c2, (r) and the
    error limits give the same results on the stored 547bffd facts, before and after." That
    session's figures are in no tracked record. What stands in for it:
    - `test_nothing_in_the_shared_windows_moves_another_rule`
      (`test_devstack_m4_c10_shared_rule.py`) and the never-looser loop
      (`test_devstack_m4_load_c10_gates.py`), which compare on made-up facts.
    - A one-off comparison of 2026-12-24, the operator's report, not a repo test: the stored
      report of 547bffd's first session, re-judged from its per-request records with the
      code before and after this item's change (without item 38's). The gates of (a), (c),
      c2, (r), the error limits and the bare arm, every noise term but (b)'s, and those
      rules' states were identical. The comparison is between the two versions of the code
      on the same rebuilt inputs: the gates rebuilt from the rounded per-request rows did
      not all equal the stored report's own gates ((a), (c) and the bare arm's differed;
      expected to be the rows' rounding, not traced). (b) is "not run" for that report under
      the new code, because it has no shared window; its stored verdict stays.

    What no free test shows: the real gateway process under a fault that depends on the
    request rate, or whether it has one; the real pod network with TLS; vLLM.

    **The owner's recorded words and the numbers it replaces, by name.**

    | Words | Where | Replaced for |
    |---|---|---|
    | "Rule (b), c2, (r) and the error limits stay as they are" | Item 28 (2026-12-12) | (b) only |
    | "Rule (b) itself is unchanged" (the record's words) | CLAUDE.md, the bullet on rule (b)'s miss of 2026-12-12 | (b) |
    | "Yes to the C10 bare-arm package ... rehearsal reading and order included", and "None of it is moved after a run" (the record's words) | Item 28 (2026-12-13) | The order (3 windows added) and the rehearsal's reading |
    | "(b): G_i − D_i", the noise rule | CLAUDE.md, the noise bullet; §5 and item 30 (the yes of 2026-12-14) | (b)'s inputs only |
    | "20 ms and 3 repetitions stay for the next 8B" (the questions session's wording) | CLAUDE.md, "The new work's holds" (question 10) | Not replaced: still 3 repetitions; each now holds a shared window as well, on new traces |
    | "yes, the rehearsal stop binds the new work, the invalid pair included" | Item 34, answer 2 | The same words, read on the new (b) form and one window more |
    | Row 1's reason, "roughly 3 to 15% of the time" | Item 34 | A dated note there; the 10 ms stays |
    | The $11 cap's reason: a first retry is always admitted | Item 32; §6 | No longer true; the cap stays |
    | The 8B's time box of 193.5 min and plan of $4.1277 | §3, §6 | 299 min and $6.1673 |

    **The money and the time.** One shared window plans 20 + 60 + 885 + 60 + 30 = 1,055 s
    (start lead, the planned wait, the window, its drain, the overhead of any repetition).

    | | Until this item | From this item |
    |---|---|---|
    | The 8B's C10 step | 3,255 s | 3,255 + 3 × 1,055 = 6,420 s |
    | The 8B's time box (its steps + one C10 re-run + 120 s) | 11,610 s (193.5 min) | 11,400 + 6,420 + 120 = 17,940 s (299 min) |
    | C0's plan for the 8B, (box + 1,200 s of lease) at $1.16/h | $4.1277 | $6.1673 |
    | An 8B session without a C10 re-run | $1.68 (547bffd's first session, the operator's evidence) | about $2.55 (ESTIMATE: 48 more pod minutes, $0.88) |
    | An 8B session with one | about $2.53 (ESTIMATE) | about $4.28 (ESTIMATE) |
    | The last December start the driver admits | 2026-12-31T17:56:30Z | 2026-12-31T16:11:00Z |
    | The rehearsal's C10 step, and all its steps | 740 s; 1,760 s | 1,795 s; 2,815 s |
    | The rehearsal's box (free; it only bounds a hung run) | 3,600 s | 2,815 + 2 × 1,795 + 360 = 6,765 s; the 360 s is the slack it had |

    The $11 cap does not move. Its written reason, "a first retry is always admitted", no
    longer holds: after a trial pod at its cap one full plan fits (2.50 + 6.1673 = 8.6673)
    and a second does not (14.8347). With the $1.6777 of 547bffd's first session counted and
    no trial pod, $9.3223 is open: after one more session a further start is admitted only
    if that session cost at most $3.155. The test that pinned the promise
    (`test_devstack_nw_money.py`) is changed with the owner's yes above. The 70B's step, box
    and plan stay (until item 41).

    **Stored verdicts stay.** The first session on 547bffd stays C10 INCONCLUSIVE. The
    stored FAILs that missed (b) stand: 24324b4, a0f7154, e231259 and the 70B on ac675c6.
    The new form cannot be computed on any of them: none has a shared window.

    **From which release** (2026-12-24, the operator's reading). The new rule (b), the shared
    windows, the 17,940 s box, the $6.1673 plan and the earlier last start apply from the
    first release that carries this change. A session on 547bffd or on any earlier release,
    whenever it runs, is run and judged by the rule (b) and the numbers of its own release
    (nine windows, (b) from the separate windows, the 11,610 s box, the $4.1277 plan, its own
    last start), and that verdict stands. This rests on the owner's order of
    2026-12-24T03:55:34.677Z, exact in part: "a second 8B runs on 547bffd as is first and if
    it passes the PR waits for the next release".

    **Not established.**
    - How a real pod behaves with both paths in one window. The first real shared window is
      the paid 8B itself; no free tool shows it on a real pod.
    - Whether pass 2 is regularly slower than pass 1.
    - Whether the engine model's lean (a true 10 ms reads about 11.7) is real.
    - The cause of the 13 slow requests in the first session on 547bffd.
    - The box's CPU and the client's loop lag with one client on both paths beside the
      gateway. The free rehearsal reads them first.
    - Whether the changed tests fit `flake-session`'s 7 minutes.
    - Whether "3 repetitions stay for the next 8B" (question 10) still binds after 547bffd;
      this design keeps 3.
    - Whether the c8g.large review (item 34, answer 3) is already due after 547bffd's
      result. A box change between runs would change what (b) reads.
    - Whether the row of INCONCLUSIVE sessions starts again on a new release in the owner's
      words. Only the per-release definition says so (item 30).

    Established since the design was approved: the real dataset gives enough prompts for the
    new traces. On 2026-12-24 the network test
    `test_the_8b_sets_with_the_real_dataset_and_tokenizer` built the 8B's sets and the
    shared set from the pinned ShareGPT file, and they verified (1 passed).

38. **Decided 2026-12-24, the owner: audit finding F30, the driver-only half.** The owner's
    instruction, 2026-12-24T03:55:34.677Z, exact in part, two fragments of one sentence: "also
    fix audit finding F30 in the PR if it is driver-only" and "and tell me if it is not". The
    rest of this item is the operator's text.

    **What F30 is.** A finding of the operator's audit of 2026-12-24 (not in this
    repository): when the pod sampler's GPU reader ends after one failed probe, C10's
    bare-arm check reads "could not see" as zero stalls. If one `nvidia-smi` probe at pod
    start does not answer within 30 s or cannot start, the sampler's GPU thread ends for the
    pod's life, while its lines, one a second, go on without GPU data. The stall sign (item
    28, "The signs") needs a GPU utilisation, so it can never be raised. An engine stop inside
    a bare window then left the window "covered" with 0 signs, and the product event was
    lost. By the audit's reading C10 would then normally end NOT RUN through another check of
    B, but could pass. The same holds when the engine's metrics do not answer.

    **What this PR changes** (driver code only; both models).
    - `m4_pod_checks.bare_window_summary` also counts the sampler's lines in the window that
      hold a GPU utilisation (`gpu_util_lines`), those that hold the engine's metrics
      (`vllm_lines`), and those on which the stall sign could be read
      (`stall_readable_lines`; item 28, "Cover", says what it needs).
    - `m4_c10_judge._coverage` reports the window as not covered when `stall_readable_lines`
      is fewer than 0.9 a second, or is missing or not a finite number. The other two counts
      go into the reason's text only.
    - The number: who needs it, rules (a) and (c), whose B must not hide a stall that nobody
      could see. Why 0.9: the readings come once a line, so a window needs as many lines that
      can show a stall as it needs lines at all. Where from: no new number; it is the same
      constant, `BARE_SAMPLER_MIN_LINES_FRACTION`, copied from the line count (item 34, row
      8). It changes a pass rule: B's validity.

    **Which verdicts can differ.** Only to the stricter side. "Not covered" is a reason of B's
    class (2).
    - A PASS can become NOT RUN: (a) and (c) are then not measured.
    - An INCONCLUSIVE miss of (a) or (c) can become a FAIL, because a rule with a flagged
      input is never inconclusive (§5, the noise rule).
    - Nothing becomes a pass. A miss stays a miss, a product event stays one, and an invalid
      attempt stays invalid. Stored verdicts are not recomputed.

    **What is not in it, and why.** The other half of the finding's fix is that the sampler's
    `GpuReader` tries a failed probe again instead of ending. The sampler is a pod script of
    the pool manager (`services/poolmgr`), which is product code under B4 (CLAUDE.md, "M4
    process rules", Scan key and trial pod): a release with it needs the release scan and,
    where the spec asks for one, a trial pod. It is in a separate pull request, #204
    ("poolmgr: the pod sampler tries nvidia-smi again after a failed probe (audit F30,
    product half)"), opened 2026-12-24 and merged into `main` the same day with the batch
    pull request #206, before this change merged. Its release scan and trial pod are the
    owner's own decisions.

    **The consequence on a release without that retry.** One failed probe at pod start makes every B window of that
    pod "not covered". C10 then ends NOT RUN, unless a miss stands or the attempt is invalid
    for another reason, so a paid session's money is spent without a C10 verdict.

    **Known gap.** It is a count only. A blind run of up to about a tenth of the window still
    reads as covered, and a stall inside it raises no sign (item 28, "Cover", has the
    seconds). The 2.0 s limit is on missing lines only. Closing this gap would be a new check,
    for the owner to decide.

39. **Decided 2026-12-24, the owner: one counting 70B on the next release; the 70B track's
    cap, guard and smoke runs.** The owner's decision, exact in part:

    "Change of plan for the hold: one counting 70B may run on the next release, verdict stands either way (my decision, by name; nothing in the product is named as a fix for rule (a)). Before it: the phase stamps go into that release, so a fail still shows where the time goes."

    The operator then described two pull requests (the phase stamps; this one) and asked six
    questions. The questions (the operator's words, not the owner's):

    1. "The cap: $33.50 or $30.25?"
    2. "The guard: $50 in any month, as the 8B's?"
    3. "The FP8 smoke: M4 used one of its two runs. Is the next one the last, or does the
       new work get its own two?"
    4. "Should the driver itself refuse a second 70B once one session of this release has a
       FAIL or a C10 verdict? About 30 lines and tests; it makes "one" a code rule, not only
       arithmetic."
    5. "Before PR 1 merges, run the stamped proxy beside the released one in the A1 harness
       on CI (free, about 2 h of CI, never merged)? It shows the stamps do not slow the
       proxy."
    6. "C0 refuses a start whose session could run past the month's end. Is a January 70B
       fine if December is missed?"

    The owner's answers, exact:

    "Answers: 1: $33.50. 2: yes, $50 in any month. 3: the new work gets its own two FP8 smoke runs. 4: no, the cap's arithmetic is enough. 5: yes, run the stamped proxy beside the released one on CI before PR 1 merges. 6: yes, January is fine. PR 1 (stamps) may merge under the standing yes. Build PR 2 and bring it to me for my own yes; no merge before that. One correction: the $25.98 balance is after today's 8B, not before. Tell me when to add the $20."

    **What the decision is.** The owner's own exception, by name, for one counting 70B
    session on the next release, to two holds: question 7's of 2026-12-20 ("no paid 70B runs
    until a release changes the product for a measured cause of rule (a)") and *Re-runs
    after a FAIL*'s condition for the session after a FAIL (a release that changes the
    product for the measured cause, or a corrected test). Nothing in the product is named as
    a fix for rule (a), so no cause is recorded as measured. No pass rule and no limit
    changes, and every stored verdict stays.

    **The operator's readings, not the owner's words.** (a) "verdict stands either way": a
    PASS counts for that release as any session's would; a FAIL stands, and after it the
    hold and the rule apply again as before. (b) A session stopped before C10's verdict (a
    slow-download bootstrap failure, a no-counter stop, a no-capacity stop) is not the
    counting one, as those rules already say. (c) A C10 INCONCLUSIVE session falls under the
    noise rule; a further session then needs the owner's word, as every paid start does. The
    cap refuses a second full start only above a spend (item 41, "What the cap admits"). (d) The 70B's preconditions are unchanged: its release's 8B with
    every item PASS, and a passed FP8 smoke on the release. (e) Each paid start still needs
    the owner's yes.

    **What each answer set.** (1) The 70B track's cap, $33.50 (replaced the same day by $43.00,
    item 41). (2) The 70B serving
    file's guard, $50.00 in any month (§6). (3) The new work's own two FP8 smoke runs. (4)
    No code rule against a second 70B is built. (5) The stamped proxy runs beside the
    released one on CI before the stamps' pull request merges. (6) A 70B in January 2027 is
    fine; the month-end refusal applies to the 70B as built. `loom-deploy apply` no longer
    refuses the mode m4-70b (item 33's refusal waited for these numbers). These stay: the 8B
    track's $11 and its guard, the $50 balance maximum at C0 and the $20 deposit limit. The
    $20 is not made: the owner makes it when the operator says so.

    **The owner's answers to four more questions, 2026-12-24.** The questions (the operator's
    words, not the owner's), exact:

    "1. PR #207: merge as it is, or the larger run first? 2. From before: may I start the free design of the 70B's shared windows? Without them a 70B cannot pass C10. 3. From before: count each track's money apart in PR 2, about 20 to 40 lines? Without it the first 70B start is refused at $33.50. 4. New, from the record step: your reading says both models pass "on the release that ships", while the records still say '"Both models on one release" stays put off'. Does the new decision settle that, and should the records say so?"

    The owner's answer, exact:

    "1: merge #207 as it is (my yes; the side-by-side result stays on record). 2: yes, start the free design of the 70B's shared windows and bring me two or three lengths, each with its noise, plan, cap and the deposit it needs; include one that fits my $20 deposit limit if the noise allows. 3: yes, build the per-track money counting into PR 2; $33.50 is on hold until the design is in. 4: yes, my M4 decision settles it: both models pass on the release that ships; say so in the records where "stays put off" stands."

    **Decided: each track's money apart (answer 3).** Until this answer the driver had one
    to-date for the whole new work, as M4 had one cap, while the cap's sum has no 8B money in
    it: the first 70B start would have been refused once the 8B's pods had cost more than
    $3.089683 (smoke at 0.362317) or $2.202 (smoke at 1.25), and by the balance the new work had
    spent about $3.30 when the cap was set (29.28 − 25.98, the operator's subtraction, not
    RunPod's bill). Now each track's cap counts only that track's money; how a pod's track is
    told, and what stays one account: §6, "Each track's money apart". **$33.50 was put on hold**
    until the design of the shared windows was in. The design came the same day, and the owner
    then chose $43.00 (item 41). At the $33.50 the cap's own sum, a smoke at 1.25 and a stop
    and then a full plan, would not have fitted: after one counted smoke run $1.25 stays held
    out for the second, which that sum did not price. The $43.00 prices it. What the code
    admits now: the table in item 41.

    **The 70B's shared windows (answer 2).** Item 37 built no shared set for the 70B, so its
    rule (b) was "not run", which is never a pass. The owner said yes here to a free design
    ("two or three lengths, each with its noise, plan, cap and the deposit it needs"), and then
    chose from it: item 41.

    **The phase stamps, facts (answer 1).** PR #207 (the pod proxy's phase stamps) merged into `main` on 2026-12-24T11:43:30Z as
    43993f6eae3879027b0e306884b9d6f7b31ae58d, at its head 11b8fad874c958a1d8a723fa6dc322b8cc09c533,
    with CI green on that head and a fresh review with no finding open; the merge built and deployed
    nothing. Its side-by-side CI run 51567407191 (the stamped proxy beside the released one) read
    "slower beyond noise" by the rule fixed before its data: proxy CPU per chunk +2.3 µs (95%
    interval 0.4 to 4.2) with chunks 160 µs apart, +0.9 µs (−0.8 to 2.6) back to back, and no
    measured change in the client's time to first token. That result stays on record (the owner,
    2026-12-24, exact: "1: merge #207 as it is (my yes; the side-by-side result stays on record).").

    **The free checks A1 and A2** ran on 2026-12-24, facts only. A1 (CI run 51531787288):
    the released pod proxy on CI runners at the 70B's and the 8B's shape. A2 (CI run
    51516076051): vLLM v0.30.0's per-chunk usage code timed on CPU, 2.2 to 4.2 µs a chunk
    over six runners. Neither names a cause. Question 10 of 2026-12-20 (the 20 ms allowance
    of C10 (a) and (c)) was brought back to the owner with them, and nothing changed.

40. **Decided 2026-12-24, the owner: M4 is recorded as passed when both models pass.** The
    owner's words, exact:

    "when 8b and 70b both pass i want it recorded as m4 has passed now and i dont want the failure coming up anywhere but history"

    The reading the owner agreed to, exact:

    'M4 is recorded as passed when the 8B and the 70B have each passed every item in a full session on the release that ships, with the date and the release named. The 2026-12-16 verdict is not rewritten; it stays in the M4 acceptance record and the history sections only, and no current-status line carries it after the pass. Until both pass, the docs keep saying M4 is not passed. This replaces "what passes the new work as a whole is decided later". Nothing changes in any pass rule.'

    **What it changes.** What passes the new work as a whole is no longer left for later: it
    replaces the owner's answer of 2026-12-21, "Later, with the 70B track (Recommended)"
    (item 33), which stays there as history.

    **It settles "both models on one release" (2026-12-24).** The owner had put that off on
    2026-12-21 ('"Both models on one release" stays put off, as I answered on 12-20.';
    [PLAN.md](PLAN.md), Decisions, "Housekeeping, rules and the rules review (2026-12-21)"),
    which stays there as history. Asked whether this decision settles it, the owner, exact:
    "4: yes, my M4 decision settles it: both models pass on the release that ships; say so in the records where "stays put off" stands."
    So both models pass on the release that ships.

    **What it does not change.** No pass rule, limit, judge or stored verdict.
    [phase1-m4-acceptance.md](phase1-m4-acceptance.md) is not touched: the 2026-12-16
    verdict "M4 FAILED (exit 1)" stays there as recorded. Nothing reads as passed today: M4
    is closed as not passed, and the 70B's C10 is a FAIL until a session measures a pass.
    The two rules it sits beside stay as they are: "M4 passes only when, for each model (the 8B and the 70B), one full session on the release that ships has every item PASS"
    (CLAUDE.md, *Re-runs after a FAIL*), and the kept-PASS rule B8 (CLAUDE.md, "M4 process
    rules", the bullet Kept PASS sessions).

    **The operator's readings, not the owner's words.** (a) The "current-status lines" are
    the status summaries. Those that state M4's result today: CLAUDE.md, "Branches and
    docs"; docs/PLAN.md, Status and the paragraph on M4's closing steps under it; the
    opening of this spec; the README's line on the 70B's latency check; docs/README.md's
    line on the M4 record; docs/status.md, M4; and the status notes in docs/writeups. None
    of them is changed now. (b) The pass is recorded, once both sessions exist, by a docs PR
    that needs the owner's own yes (an acceptance record's verdict).

41. **Decided 2026-12-24, the owner: the 70B's shared windows for C10 rule (b), and its cap.**
    The operator brought the design that item 39's answer 2 had asked for (three pass lengths,
    each with its noise, plan, cap and deposit) and asked four questions (the operator's
    words, not the owner's), exact:

    "1. The pass length: 150, 240 or 420 s? Three windows as for the 8B, 10 ms unchanged, and the cap and deposit that follow from the table. 2. The shared windows change what rule (b) measures for the 70B, and the cap must land with the longer time box. May I build both into #208, so there is one PR for your own yes? It adds an estimated 300 to 600 lines, mostly tests and docs. 3. May I start a free look at why the bare arm's client lagged on the 70B? No money, and no limit is touched. 4. Do you want the gateway pool for rule (c) described as a PR for this release (it changes the transport contract, so your own yes), or does the one counting 70B run without it?"

    The owner's answer, exact and whole (its date only; no time was recorded):

    "1: 150 s passes, three windows, 10 ms unchanged, cap $43.00. 2: yes, the 70B's shared windows and the cap go into #208, one PR for my own yes. 3: yes to the free look at the bare arm's client lag. 4: build the gateway pool for rule (c) now, as its own PR from origin/main in its own worktree, separate from #208: the contracts doc, loom_platform and its tests in the same change; a fresh review; CI green; then my own yes, no merge before it. The PR says what the pool changes for a client, what it is expected to do to rule (c) on the stored 70B data, and what could go wrong (C5, C6, C19, the 8B's numbers). No paid 70B is asked for until the pool is in the release and the lag look has reported; January is fine."

    The rest of this item is the operator's text.

    **What changes for rule (b), and by whose decision.** For the 70B too, rule (b) is now read
    from three shared windows. That changes what a pass rule measures, so CLAUDE.md's *The
    rule* applies (item 36). The operator's reading: the answer's items 1 and 2 are the owner's
    decision by name that this measures the right thing better; the owner's own yes to the pull
    request that makes the change, #208, confirms it. The limit's number does not move: 10 ms
    at p95. The change is fixed before the next run's data exists. Stored verdicts stay as
    recorded: the 70B's FAIL of 2026-12-15 on ac675c6 stands, and the new form cannot be
    computed on it, because that session has no shared window. No other rule, limit, validity
    check or judge logic changes, and no 8B number.

    **The window.** Everything not in this table is item 37's: the order, the assignment, the
    client, the salts, the 65 s wait, the checks V1 to V12, the noise rule.

    | Number | Who needs it, and why | Where it comes from |
    |---|---|---|
    | 150 s a pass | The owner: it sets rule (b)'s noise against the plan's money | The owner's answer 1, from the design's 150, 240 and 420 s. It is as long as the Lab's 150 s measured window |
    | 30 s of warm-up, 90 s of drain, 2.0 requests a second for both paths together | Rule (b): the engine is in the same state as in the other windows | Copied from the 70B's Lab window and rate (`LAB_WINDOW`; the set's rate) |
    | 3 windows | Rule (b) and the noise rule, which needs exactly 3 figures | The owner's answer 1; copied from the 8B's |
    | Repetitions 3, 4, 5; seeds 1435412897, 851590322, 18418030 | `build_set`, which derives them again and refuses others | The bench's own `derive_seed` for the repetitions after the Lab's three |

    A window lasts 330 s and then drains for up to 90 s. The traces are in
    `fixed-1k-1k-70b-shared.jsonl`: 49, 61 and 61 warm-up requests and 295, 301 and 283 measured
    ones. Each path sends every measured request once, so a window's p95 rests on about 15
    requests a path. C0 checks the file as it does the 8B's.

    **What is lost.** What the old (b) could catch and the new one cannot: a gateway fault that
    shows only at the full rate. In a shared window the gateway carries about 1 request a second
    and about 27 open streams, not 2 and about 55.
    - Example (INFERRED, no such fault is known): the gateway sends the body 12 ms late once
      more than 40 streams are open. The old (b) would read about 12 ms and miss. The new (b)
      would read about 0.
    - c2, at the full rate, may still catch it if the time is outside the pod round trip. If it
      is inside, only (c) can.
    - The separate-window figure still shows it, and C10's result line names it, unjudged.
    - `test_devstack_m4_c10_shared_sees.py` writes this loss down at the 70B's rate too.

    **The estimates.** All are ESTIMATES from the one stored 70B session with a bare arm
    (attempt 2 on ac675c6). No shared window has ever run on a 70B pod, and the free rehearsal
    runs the 8B's shape only.
    - The noise of (b)'s combined figure: 5.6 to 5.9 ms from the stored windows, 7.9 ms by the
      engine model. The 8B's estimate is 3.0 to 3.9 ms.
    - Rule (b) alone passes about 83% of the time at a true gap of 5 ms and about 66% at 8 ms
      (stored windows; 68% and 51% by the engine model). At a true 10 ms, about half.
    - A session without a C10 re-run: about $11.18, the last one's $8.23 plus about 20 pod
      minutes. With one: about $19.47.

    **The money and the time.** One window plans 20 + 60 + 330 + 90 + 30 = 530 s (start lead,
    the planned wait, the window, its drain, the overhead of any repetition).

    | | Until this item | From this item |
    |---|---|---|
    | The 70B's C10 step | 2,850 s | 2,850 + 3 × 530 = 4,440 s |
    | The 70B's time box (its steps + one C10 re-run + 450 s) | 10,020 s (167 min) | 8,310 + 4,440 + 450 = 13,200 s (220 min) |
    | C0's plan for the 70B, (box + 1,200 s of lease) at $9.24/h | $28.798 | $36.96 |
    | The 70B track's cap | $33.50, on hold | $43.00 |
    | The last December start the driver admits | 2026-12-31T18:23:00Z | 2026-12-31T17:30:00Z |

    The cap is the plan 36.96 + the first smoke at its cap 1.25 + 1.25 held out for the second +
    one stop before the verdict at its most 3.08 = 42.54, up to the next $0.50. With each
    track counted apart no cap bounds the two caps' sum, $11 + $43.00 = $54.00; only the prepaid
    balance does. The 70B's guard stays $50.00 and the deposit limit stays $20.

    **What the cap admits** (`test_devstack_nw_money.py`, by the driver's own functions; "room" is
    what is left over the plan of 36.96). 8B money of any size changes none of these rows, and
    70B money none of the 8B track's (both tested):

    | Counted FP8 smoke runs | 70B spend before | Room | A full 70B start |
    |---|---|---|---|
    | one at 0.362317 (M4's run's cost) | none | 4.4277 | admitted |
    | one at its cap, 1.25 | none | 3.5400 | admitted |
    | one at 1.25 | a stop at 2.35 (M4's attempt 1) | 1.1900 | admitted |
    | one at 1.25 | a stop at its most, 3.08 | 0.4600 | admitted |
    | two at 1.25 | none | 3.5400 | admitted |
    | two at 1.25 | a stop at 3.08 | 0.4600 | admitted |
    | one at 0.362317 | two stops at 2.35 | −0.2723 | refused |
    | two at 0.362317 | two stops at 2.35 | 0.6154 | admitted |
    | two at 0.362317 | two stops at 3.08 | −0.8446 | refused |
    | one at 0.362317 | a session that reached C10, 8.278 (M4's attempt 2) | −3.8503 | refused |
    | two at 0.362317 | a session that reached C10, 8.278 | −2.9626 | refused |
    | one at 0.362317 | a session whose C10 failed at a preflight, about 2.91 (ESTIMATE, below) | 1.5177 | admitted |

    So one or both smokes at their cap, one stop and then one full start fit. Whether the cap
    stops a second full start after a session that reached C10 depends on what that session
    cost, not on its verdict. It is refused once the 70B track's pods have cost more than:

    | Counted FP8 smoke runs | 70B spend above which a further full start is refused |
    |---|---|
    | one at 0.362317 | $4.4277 |
    | one or two at 1.25 | $3.5400 |
    | two at 0.362317 | $5.3154 |

    A session that ran C10's whole load costs more than that, at the last one's 8.278. A session
    whose C10 failed early (at a preflight, before any load) can cost less: M4's attempt 2
    without its C10 item cost about $2.91 (ESTIMATE, from that session's budget lines: 8.278 −
    (20.2425 − 14.8739)). The cap then still admits a second full start. What stops it then is
    *Re-runs after a FAIL* and the owner's yes for each paid start, not the cap.

    **Not established.** How a real 70B pod behaves with both paths in one window; whether the
    stored session was typical; whether pass 2 is regularly slower than pass 1. Two of the
    shared window's own checks have little room at the 70B's shape. Neither can make a pass; each
    can make a would-be pass invalid, and C10 then repeats once.
    - V10 (the client's loop lag, at most 1 ms over the separate direct window's): in the
      stored session the gateway path's client was already 0.80, 0.39 and 0.77 ms over the
      direct one.
    - V8 (new connections, a slack of 6 or 7 at 283 to 301 requests a path): by a replay of
      the three real traces with the stored session's request times drawn at random, it fires
      in about 2% of attempts (ESTIMATE).

    **Owed, not done here.**
    - The free look at the bare arm's client lag (answer 3). In the stored session the in-pod
      client's loop lag p99 was 1.23, 0.79 and 1.29 ms over the direct client's, against the 1
      ms limit: 2 of 3 repetitions were flagged. A flagged bare arm makes the attempt invalid
      unless a miss stands. The limit is not touched.
    - The gateway pool for rule (c), as its own pull request (answer 4).
    - "No paid 70B is asked for until the pool is in the release and the lag look has reported"
      (the owner, above). Each paid start still needs the owner's yes, and item 39's other
      preconditions stand.

43. **Decided 2026-12-25, the owner: C10's rule (b) and c2 without the direct test client's own
    handshakes.** The operator's question, exact:

    "Should (b) and c2 leave out the direct client's own handshakes once the pool is in? This is a driver PR with your own yes, one review and one CI run. On the stored 70B with the pool's "what if", (b) would read +9.711 and c2 +8.717 against 10. I recommend yes, decided before the 70B's paid start; otherwise c2 passes on the 70B almost whatever the gateway does."

    The owner's answer, exact (its date only; no time was recorded):

    "1: yes, build the driver PR that leaves the direct client's own handshakes out of (b) and c2 once the pool is in; my own yes before merge, and say in it what the old test could catch and the new one cannot."

    The rest of this item is the operator's text. "The pool" is PR #210, the gateway's spare
    connections to a busy pod. Item 42 is that pull request's; it merges first.

    **By whose decision.** This changes what two pass rules measure, so CLAUDE.md's *The rule*
    applies (item 36). The operator's reading: the answer is the owner's decision by name that
    the new forms measure the right thing better, and the owner's own yes to the pull request
    that makes the change confirms it. The limits do not move: 10 ms at p95 in both. The change
    is fixed before the next run's data exists. Stored verdicts stay as recorded.

    **Why.** (b) and c2 ask what the gateway costs, by comparing it with a client that talks to
    the pod directly. That client opens connections of its own, and each costs it two round
    trips before its request can leave. With the pool, a gateway request under load no longer
    waits for that. So the direct side carries a cost that the gateway side does not, and it
    hides the gateway's: on the stored 70B session the direct figure of c2 is 78.827 ms, nearly
    all of it handshakes.

    **What changes.** Only the direct figures. The mechanism and both its constants are rule
    (a)'s (item 28); there is no new number (`m4_c10_judge.own_handshakes`, one place for the
    three rules).
    - A direct request that had to open its own connection counts its time less min(2 × its
      connection's `min_rtt_ms`, its time before the wire). "Had to" is told as in (a).
    - **(b)**: D_S' is the p95 of those TTFTs in each shared window, never above the p95 as
      measured (`direct_b_ttft`). G_S ≤ D_S' + 10 ms. (a) adds the rows' 0.001 ms rounding to
      its figure, which is its strict side; here that would be the easy side, so it is not
      added.
    - **c2**: the direct client's time outside the pod round trip is (wire − send) + (first
      token − first byte). Its handshakes sit whole in the first part, so the same amount
      comes off there (`out_of_pod`). (a)'s mechanism fits as it is. G2 ≤ D2' + 10 ms.
    - The noise rule reads the same new figures: G_S,i − D_S',i and G2_i − D2'_i.
    - The separate windows' (b) form (never judged), c2's form in the shared windows and both
      forms of the rehearsal read the direct path the same way. Every figure as measured stays
      beside them in the report (`direct_as_measured`, `as_measured_ms`).
    - Not changed: the gateway's figures, which keep every connection a gateway request waited
      for (a customer pays those); (a), (c), (r), the error limits, TPOT, tok/s, the bare arm
      and every limit.

    One direct request of the 70B, in round numbers: it is sent at 0, its request leaves at 79
    ms (two round trips of 36 ms, and 7 ms of TLS work), the pod's first byte comes at 379 and
    the first token at 380. (b) counted 380 and now counts 308. c2 counted 80 and now counts 8.

    **When a handshake is not known.** (a) counts the whole TTFT when `min_rtt_ms`, the wire time
    or the rows are missing, and when it cannot tell whether the client had to open the
    connection: an earlier request failed before its headers, less than 60 s before or with no
    end, so its connection is not named;
    an earlier connection's request has no end; or the request's new connection had already
    carried an earlier request. In (a) that is the strict side. In (b) and c2 it is the easy side.
    So there the missing data is named as the test client's fault: a miss stands, and a would-be
    pass is invalid, never a pass (V5 of a shared window, effect "easier"; the same for c2's
    pair). Such a rule is never inconclusive either: it is a flagged input. A connection that
    the client did not have to open (an earlier one, with a known end, was idle for less than
    60 s) keeps its whole time, as in (a). There the client did record what happened, so it is
    no fault; the report counts it by reason.

    c2 has one more case. It needs a value for every measured request. When a separate direct
    repetition's rows do not give one, c2 is not run instead, with no fault for that repetition
    (`pair_checks`): C10 is then NOT RUN and not run again, unless a miss or an invalid input
    elsewhere decides first.

    Every reason `own_handshakes` can give for taking nothing off, and what each does. "Fault"
    is the test client's fault above. "Not run" is c2 not run instead, no fault:

    | Reason | (a) | (b) | c2 |
    |---|---|---|---|
    | No rows; a short row; a warm-up flag not true or false; a measured request with no send time; the field for the status, the warm-up flag, the send, wire or first-token time missing | D as measured | Fault | Not run |
    | The field for the end, the new connection, the connection's number or `min_rtt_ms` missing; a send time that is not finite on a request that is not measured | D as measured | Fault | Fault |
    | A count of measured requests that is not the summary's | D as measured | Fault | Not checked: c2 takes its requests from the rows alone |
    | No record of whether the request opened a connection | Whole TTFT | Fault | Fault |
    | Its new connection not named | Whole TTFT | Fault | Fault |
    | Its connection used before | Whole TTFT | Fault | Fault |
    | No `min_rtt_ms` | Whole TTFT | Fault | Fault |
    | A wire time before the send, on a new connection | Whole TTFT | Fault | Fault |
    | No wire time, on a new connection | Whole TTFT | Fault | Not run |
    | An earlier request failed on a connection not named, less than 60 s before, or with no end | Whole TTFT | Fault | Fault |
    | An earlier connection idle, with no end | Whole TTFT | Fault | Fault |
    | An earlier connection idle for less than 60 s, its end known | Whole TTFT | Whole TTFT, no fault | Whole time, no fault |
    | A reused connection | Nothing to take off | Nothing to take off | Nothing to take off; not run if it has no wire time |

    The last reason but one is the only one that keeps a handshake in without a fault: the
    client did not have to open that connection. A measured request's time that is not a number
    (NaN) stops C10 with an error, as before this item.

    *What the fault costs.* One such row is enough to make a would-be pass of (b) or c2
    invalid, and C10 then repeats once. One earlier request, warm-up included, can do it when a
    later measured request opens a connection: one that failed before its headers less than
    60 s before or with no end, or one on a named connection with no end. So can a new connection that had carried a request before. No stored session has
    such a row: read again on 2026-12-25 on the direct repetitions of the 70B on ac675c6 and
    the 8B on a0f7154, e231259, f6ed82b, ac675c6 and 547bffd (both), where no direct request
    failed and every one has an end.

    *A C10 that was NOT RUN can now be run again, and pass.* The verdict's order puts an
    invalid input before a rule not run (the noise rule's point (4)), and this fault is one
    more invalid input. Example: a shared window did not send what it was given (V1), so (b)
    is not run; if a direct handshake in it is also not known, the attempt is "invalid", not
    "not run", and runs once more. The other "easier" checks (V2, V9 and so on) already act this
    way; the order is not changed. The second attempt is a whole C10, judged only on its own
    windows: it passes only with every rule run and passed in it, and is NOT RUN if a rule is
    not run in it.

    V8 (the direct path opened far more connections than the gateway) keeps its text and
    numbers. The handshakes' round trips no longer slow the direct figure, but their TLS work
    does, and so does a connection the client did not have to open.

    **"Once the pool is in"** (the operator's reading): this goes into the same release as PR
    #210 and is merged with it or after it, never before. Without the pool the gateway still
    waits for its own handshakes, and the 70B's c2 would miss by about 66 ms (the table below).
    No flag switches it, and the judge does not look at whether the gateway has spares: with
    them turned off, the new form is simply harder on the gateway than the old one.

    **What the old test could catch and the new one cannot.** On the same measurements, nothing
    that ends in a pass. The new direct figure is never above the old one, so the bound can only
    fall: a run that the old form failed cannot pass the new one
    (`test_leaving_the_handshakes_out_is_never_looser`). Three things are lost:
    - *A FAIL can become INCONCLUSIVE*, in a rare shape. The noise rule reads the new figures.
      If the client's handshakes sit at c2's p95 in only one of the three repetitions, taking
      them out moves that one alone and the noise grows. Example: a gateway 6.03 ms over the
      direct client in each repetition, with direct figures of 10, 100 and 100 ms. The old c2
      misses (noise 0). Without the handshakes the direct figures are 10, 100 and 50: a miss of
      9.6 ms inside a noise of 16.7, so C10 is INCONCLUSIVE and is measured again
      (`test_an_old_miss_can_only_become_inconclusive_never_a_pass`).
    - *A FAIL can become NOT RUN*, in a contrived case. If nearly every direct request opens
      a connection, the cap takes off all its time before the wire, and its first byte is its
      first token, c2's direct p95 falls to 0. A figure of 0 has no geometric mean, so c2 is not
      run. Example: 70 ms before the wire, a min_rtt of 40, the gateway at 150: the old c2
      misses (150 against 80). NOT RUN is never a pass. On the 70B no handshake of 85 reached
      the cap.
    - *The question itself.* The old forms compared two whole paths as a client meets them, each
      with its own cost of connecting. The new ones no longer say whether a customer is better
      off through the gateway than by connecting to the pod. Example: a gateway that adds 12 ms
      but saves most new requests an 80 ms handshake is faster for the customer. The old c2
      passes it on the 70B; the new one fails it.

    Not lost, because the old form did not catch it either: a pod proxy that takes 40 ms longer
    for each TLS handshake. It raised the direct figure, so it made the old (b) and c2 easier,
    not harder. It still does: only the round trips come off, not the handshake's work. Rule (a)
    is the one that sees it, against the bare arm.

    **What the new test sees and the old one could not.** A gateway fault of tens of ms that the
    client's own handshakes hid. Example: the 70B with the pool, and 40 ms lost in the gateway
    outside the pod round trip. The gateway's c2 figure goes from about 10 to about 50 ms. The
    old bound is 78.827 + 10 = 88.8 ms: a pass. The new one is 6.867 + 10 = 16.9 ms: a miss.

    **The stored sessions, for information only.** No verdict changes. Computed with the judge's
    own functions from each session's per-request rows, without the pool. (b) here is the
    separate windows' form, because no stored session has a shared window; since item 37 it is
    judged by nothing. Each figure is gateway less direct, in ms, against 10.

    | Stored session | C10 on record | (b) old | (b) new | c2 old | c2 new |
    |---|---|---|---|---|---|
    | 70B, ac675c6, attempt 2 | FAIL | +15.092 | +25.309 | +4.151 | **+76.111** |
    | 8B, a0f7154 | FAIL | +318.969 | not known: its rows have no `min_rtt_ms` | +7.785 | not known, the same |
    | 8B, e231259 | FAIL | +10.606 | +10.901 | +7.321 | +7.321 |
    | 8B, f6ed82b | FAIL | +5.738 | +6.853 | +6.769 | +6.769 |
    | 8B, ac675c6 | PASS | −0.428 | +4.517 | +7.916 | +7.916 |
    | 8B, 547bffd, first | INCONCLUSIVE | +13.981 | +18.811 | +6.990 | +6.990 |
    | 8B, 547bffd, second | PASS | +4.206 | +5.116 | +7.073 | +7.073 |

    One figure crosses 10: the 70B's c2. There the gateway's own handshakes sit at its p95 too,
    and the pool is what takes them away. 24324b4 stored no per-request rows.

    *With the pool's "what if"*, a counterfactual from the pool's design note and not a
    prediction: each gateway request that opened a pod connection gets the median wait of the
    others.

    | | (b), the question's figure | (b), as built | c2, the question's figure | c2, as built |
    |---|---|---|---|---|
    | 70B, ac675c6, attempt 2 | +9.711 | +9.711 | +8.717 | **+3.254** |
    | 8B, ac675c6 | +0.540 | +0.161 | +5.530 | +5.024 |

    The two c2 figures of the 70B differ, and the owner's answer was given on the first. The
    design note gave each new direct connection the median wait of the reused ones, which takes
    the whole handshake out (1.403 ms is left at the p95). Rule (a)'s mechanism takes out two
    round trips and leaves the handshake's own work (6.867 ms is left). So as built, c2 on the
    70B can still miss a gateway cost of up to about 5.5 ms more than the design note's form
    would. Taking out the whole handshake would be a new formula, which rule (a) does not have;
    it was not built.

    (b)'s +9.711 is 0.289 ms from the limit. By item 41's estimate, a true gap that close to 10
    ms passes about half the time.

    **The rehearsal and the stop.** The stop keeps its words (item 34, answer 2; item 37). Its two
    forms can only get harder. On the seven stored rehearsals whose rows have `min_rtt_ms`
    (e231259, 8b8a19c, f6ed82b, ac675c6 twice, 547bffd, e70ea84) they move by 0.000 ms: the
    mock pod is on the same box, its round trip is about 0.01 ms, and 3 or 4 of 490 requests
    open a connection. Those are the separate pair's figures; the shared window's, which (b)
    reads since item 37, are NOT KNOWN (no stored rehearsal has one). A handshake that is not
    known makes the rehearsal invalid, and so the stop holds.

    **From which release** (the operator's reading): the first one built from `main` with this
    change. Sessions on earlier releases are judged by their own release's rules.

    **Not established.** How often a direct request opens a connection in a real shared window;
    the real gateway figures with the pool; what a 70B handshake spends beyond its two round
    trips (55 of the 85 on file took under 9 ms more, 3 took 30 to 40).

The questions as first asked:

1. **One yes for M4's infrastructure.** The prerequisites need one `terraform apply` on
   the live stack and one `images` dispatch. The apply adds two secret containers (P6,
   P7), or three with Q2(b), about $0.80 or $1.20 a month, a new kind of spend; the lease
   route (Q2; with (b) an IAM user); the site keys `elastic_ip` and `lease_bucket`; the
   reaper and P1 alarms live. Per use: CPU surplus credits (under $0.10) and egress
   (cents). M4's standing approval covers RunPod spend only. *Recommendation:* one yes for
   that apply and dispatch, whichever Q2 option is picked, and leave the reaper and P1
   live after M4.
2. **Lease writes under IMDS hop limit 1.** (a) Hop limit 2: every container gets the
   instance role and m3-x changes. (b) A narrow IAM user (`s3:PutObject`, `GetObject`,
   `DeleteObject` on `serving/leases/*` only, `ListBucket` on that prefix), its key
   created by the operator and stored in its own Secrets Manager container
   (`poolmgr-lease-writer`, +$0.40 a month) like the SES SMTP user, rendered 0400 with
   `AWS_SHARED_CREDENTIALS_FILE`. (c) A host-side writer. *Recommendation:* (b), the
   pattern M3 already uses.
3. **The load-test pass rule** (C10's default). TTFT p95 ≤ Lab high + RTT p95 + 10 ms
   (the gateway's overhead budget); TPOT p95 ≤ Lab high (the RTT does not add to
   inter-token time); output tok/s ≥ Lab low; error rate ≤ 1% (the Lab's SLO). Faster than
   the Lab passes. 3 repetitions, as the Lab. A miss is reported with its likely cause and
   re-run once; it does not stop the session. *Recommendation:* accept it.
4. **"Exactly" on a client abort.** *Recommendation:* as M1 and contracts §9: prompt
   tokens equal the counter delta; billed completion tokens lie between what the client
   saw and the engine's delta (the contract's "usage on the last forwarded chunk"); the
   engine may have made a few more after the hang-up, which are reported, not billed.
5. **CA rollover (C19) in M4.** Not in plan §13's row; proposed by
   [m4-1-ca-rollover-spec.md](m4-1-ca-rollover-spec.md). *Recommendation:* yes, on the 8B
   only (≤ $0.37): it is the only live proof of M4-1 before customers.
6. **The other-IP check without a client certificate.** The proxy checks the source
   address before TLS (`proxy.py:238-242`), so a cert-less probe proves what a valid
   certificate would, and no key leaves the box. *Recommendation:* accept it as meeting
   "refuses a request from another IP"; `test_podproxy_proxy.py:193-209` already proves
   the strict form in code.
7. **The smoke rule for M4.** CLAUDE.md asks for the smoke spec on the same commit before a
   real run. M4 has no paid smoke: the free rehearsal covers the driver and control plane,
   and the 8B session is the real-pod smoke for the 70B's shared paths. The 70B-only paths
   (§3 step 2) are not smoked; Lab run 9f0853d7 ran TP=2, NCCL and the FP8 checkpoint
   through the bench. The runbook's `runpod-smoke-fp8` (about $0.93, bench account) would
   cover the FP8 checkpoint load, not the manager. *Recommendation:* accept rehearsal plus
   8B-first as M4's smoke, with the 70B's failed-bootstrap worst case ($5.62) priced in §6.
8. (No question: the user's own decision of 2026-12-04, recorded above as 8.)
9. **Weight download speed** (2026-12-04, after the download analysis). (a) Raise the
   70B's `bootstrap_timeout_s` and `lease_ttl_s` to 1800 (worst case ~$26.02 instead of
   $23.22), only together with an early failure of a download too slow to finish? (b) May
   a session that failed on a slow datacenter be re-run at once under the $35 approval,
   and how many failed bootstraps before asking? (c) Pin the FP8 smoke to US datacenters,
   and does a run that only waited for stock (no pod) count as one of its two runs?
   (d) Keep M4 US-only although US L40S stock was empty on 2026-12-04?
   *Recommendation:* the early failure and the US pin before the release, both M4 files
   at 1200 s with `["US-"]`.
10. (No question: the user's own decision of 2026-12-05, recorded above as 10.)
11. (No question: the user's own rule and decisions of 2026-12-05, recorded above as 11.)
