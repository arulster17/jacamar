# CLAUDE.md

In this file the owner is the user, and the operator is Claude's main session. The M4 spec is `docs/phase1-m4-spec.md`. The driver is the M4 acceptance driver with its judges: the files `m4_*.py` in `services/devstack/src/loom_devstack/`.

## Branches and docs

- Where things stand: `docs/status.md`. Decisions: `docs/decisions/`; older ones in `docs/PLAN.md`, "Decisions so far", and `docs/phase1-m4-spec.md` §9. Acceptance records: `docs/phase1-m3-acceptance.md`, `docs/phase1-m4-acceptance.md`. Plans: `docs/PLAN.md`, `docs/phase1-runpod-plan.md`.
- The live site stays up: no teardown.
- M3's item B7 stays "partly" until every close item in its row of `docs/phase1-m3-acceptance.md` is measured: no early pass. Paid 8B and 70B sessions do not wait for that.
- M4 is recorded as passed only when the 8B and the 70B have both passed on the release that ships, as "Re-runs after a FAIL" says. That record names the date and the release and needs the owner's yes. Until then every doc says M4 is not passed. Afterwards the old failure stands only in the acceptance record and in history, and its verdict is not rewritten.
- "The new work" is the return to the 70B after M4 was closed: the 8B and 70B sessions, their trial pods and the FP8 smoke. It is not M4 reopened: it has its own caps, counted from its own start.
- Public name Jacamar, domain `jacamar.dev`; both are single settings (`brand_name`, `domain`). Internal `loom` names stay. Names a client sees are fixed: key tag `jac_sk_` (`loom_sk_` keys are refused), response headers `X-Jacamar-*`, `JACAMAR_API_KEY` in samples, `owned_by` `jacamar`, `jacamar-usage-*.csv`. `X-Loom-Pod-Token` and the `X-Loom-Request-Id` sent to the pod stay internal.
- Interfaces between platform services are fixed in `docs/phase1-contracts.md`. Changing one means changing that doc, `services/platform_common` (`loom_platform`) and its tests in the same change.

## Writing a decision down

- Write each owner decision once, as a short entry in the right file of `docs/decisions/` (its README says which): date, state, the owner's exact words, one line of why, and a link to the rule. One entry is one thing that could be replaced on its own.
- Put the rule only where it is used: this file if every session needs it, else a spec, a runbook or a constant. This file holds rules and guidelines only: no decision dates, quotes, history or PR numbers. Status goes in `docs/status.md`. A yes for one merge, deploy or run goes in that PR or run record. Section 9 of the M4 spec takes no new items.
- In the same PR, delete the entry it replaces and name it under "Replaces". Search the tree for the old number or phrase, and fix every hit that is not a record. A quote stays whole or goes whole.

## Python

- Always go through uv: `uv sync`, `uv run <tool>`. Add a dependency only to the member package that needs it.
- Tests: `uv run pytest -q`; settings are in `pytest.ini`. Tests marked `network`, `acceptance`, `podroot` or `perf` are off unless you ask for them with `-m <marker>`, which replaces the default `-m`.
- Postgres and Redis tests skip silently when no server is reachable: check the `s` count. With no Docker here, CI is where they run.
- Under `services/*/tests`, name test files `test_<svc>_*.py`, with no `__init__.py`. A test file's name must be unique in the repository unless its folder has an `__init__.py` (some `bench/tests` folders do). Reuse the `loom_platform.testing` fixtures (`pg`, `pg_url`, `redis_client`).
- Ports in tests come from `loom_platform.testing_ports`: `reserved_port()` for a port a service binds itself, `refused_port()` for one that must refuse, `block_port()` for a Docker-published one. Or hand the server a socket already bound to port 0. Never bind port 0, close the socket and hand out the number.
- Stop every `mock_aws()` a test starts, and keep no moto data after it.

## Checks CI runs

```
uv run ruff format --check . && uv run ruff check .
uv run mypy bench/src
uv run mypy services/platform_common/src services/gateway/src services/billing/src
uv run mypy services/platform_common/src services/podproxy/src services/devstack/src
uv run mypy services/platform_common/src services/poolmgr/src
uv run pytest -q -n auto
uv run pytest -q -n 0 -m perf   # timing tests, alone
```

Web app, from `apps/web`: `npm ci`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run test:integration` (needs Postgres), `npm run build`.

- Never re-run CI until it passes, or to look for flakes: find the cause. Never re-run a cancelled run that a newer one replaced.
- CI's heap gate fails job `bench` when a test process holds more than 1,200,000 objects or has no reading; "not measured" is never a pass. Remove what keeps the objects alive. Never raise the limit because a run missed it. Raising it, removing the step's variables, unloading a plugin or moving tests out of the step is the owner's decision.
- Change `main` only through a PR, admins included: up to date with `main`, every required check green. Changing that protection is the owner's decision.
- Test files that a PR adds or changes run 20 times in CI, and one failed run fails the PR. If they hit the time limit, split the PR or add sessions, never fewer runs. Never make pytest-randomly a dependency: once installed, it shuffles every run.
- Read `docs/rules/ci.md` when a CI job, the port guard or a test plugin fails, when you need a test database or a marker that is off by default, or before you change or add a CI job, a test plugin, `infra/aws/*`, the pod proxy bundle or an acceptance suite.

## No WSL or Docker on the user's PC

This section binds every agent and subagent; put it in every workflow brief.

- Never use WSL or Docker on the owner's machines, Windows PC or Mac: no `wsl.exe`, no local `docker` or `docker compose`, never start Docker Desktop.
- Heavy or Linux-only test runs go to GitHub CI: push the branch, open a PR, read the result there. On the PC run only light commands: git, gh, ruff, `uv run mypy --platform linux ...`, and single test files that work on Windows. A bare `uv run pytest` fails there, because the gateway needs `fcntl`.
- Live operator work that needs Linux runs on the operator EC2, `loom-m4-operator`. The operator may start it without asking shortly before a paid step of the new work that needs it, and stops it right after. Any other start, any change to it and any other use of it needs the owner's yes. So does terminating or deleting it.

## Web app

- Next.js 16 differs from your training data: read `apps/web/AGENTS.md` and the docs in `node_modules/next/dist/docs/` before you write web code. `next dev` re-adds the AGENTS.md block, so don't remove it.
- The web app has no ORM; its schema comes from `uv run loom-migrate`. To run it locally, read `apps/web/README.md`.

## Merging into `main`

- Standing yes: the operator may merge a PR without asking, except the kinds listed below, when CI is green on its final commit, a fresh agent that did not write the change has reviewed it and no finding is open, and it is up to date with `main`. Then tell the owner in a few lines what merged.
- **Wording nits, for every PR:** one fresh review per PR. A wording nit (text that changes no behaviour, no number, no rule's meaning and no verdict) is fixed with no new review and never blocks a merge or a live step. Any other finding is fixed, and a reviewer that did not write the fix checks that fix once; a problem found there is a new finding. A reviewed PR whose head moves only because it took in the newest `main`, with no conflict and no other change, needs no new review when the new `main` changed none of the files the PR changes. When it changed some of them, a reviewer that did not write the PR checks those files only; a problem found there is a finding. CI still runs on the final head and must be green. All of this holds inside a batch too.
- The owner's own yes is needed for a PR that touches any of these, even in part:
  - an acceptance gate: a pass rule or what it measures, a limit, the driver's verdict logic, an acceptance record's verdict;
  - the owner's decisions on record: a rule in `CLAUDE.md` or `docs/rules/` (not a command, a file name or a description of a CI job), and any entry in `docs/decisions/`, `docs/PLAN.md` or section 9 of the M4 spec that states, quotes or interprets the owner;
  - CI strictness: the heap limit, the gated step's variables and plugins, moving tests out of a gate, the branch protection on `main` and its required checks, the size limit of `CLAUDE.md`;
  - money: caps, `bench/budget.yaml`, the serving spend guard (`monthly_cap_usd` in `config/serving.yaml` and `deploy/serving.*.yaml`, and `TRACK_GUARD_USD`);
  - `infra/aws/*` and `docs/phase1-contracts.md`.
- A merge builds and deploys nothing. The `images` workflow, `terraform apply` and every deploy each need the owner's yes, for that release or that change. Paid runs: "Spending money: ask first".
- An ask for an `images` yes lists every PR merged since the last successful `images` run (its commit: `gh run list --workflow images.yml --status success --limit 1 --json headSha`).
- A change to the live box (the AWS machine that runs the live site) needs the owner's yes. A read-only look does not.

## Batch merges

- Several ready PRs may be merged with one CI run, through one batch PR. Each member needs, on its own final commit, green CI, a fresh review with no finding open, and every owner's yes it needs. Only the batch PR must be up to date with `main`.
- A batch may go under the standing yes above. Merge it only when CI is green on the batch PR's head, the operator's statement for each member is written in the batch PR, and `uv run python scripts/batch_merge_check.py --batch <N> --member <n>=<full SHA>` (one `--member` per PR) exits 0 on that exact head. Merge with a merge commit of exactly that head, never squash or rebase.
- Before you build, check or merge a batch, read `docs/rules/batch-merges.md` (steps 1 to 7, checks (a) to (f)).

## Spending money: ask first

- `bench run` and `bench reproduce` on RunPod or AWS specs, and `bench reap` without `--dry-run`, start or stop paid cloud resources. Never run them without the owner's yes for that run and its cap. Free: `bench plan` (it only estimates), everything under `bench/experiments/mock-*`, and the local compose stack (it needs Docker, so it runs in CI).
- Also ask first for anything over a cap and for any other paid run or new kind of spend that no line below allows. Stop and report before a run that could cross a cap.
- The bench's caps are in `bench/budget.yaml` ($399.75 overall, $50 per experiment). `overall_cap` moves only on the owner's word. Before a billable run against another results DB, follow the rules at the top of that file.
- Before any real sweep, run its smoke spec on the same commit with a clean git tree (`docs/runbook-runpod.md`, "Smoke test"; AWS: `docs/runbook.md`). If `bench plan` refuses a plan (exit 3), lower the load points or the TTL, never raise the cap.
- The new work has no standing approval: each paid start needs the owner's yes, except the restarts and standing yeses below. After the yes to a 70B start, the session may run while the owner is away.
- **Restarts without asking:** a paid 8B or 70B session that stopped before it measured anything, because RunPod had no capacity (no pod made), the weights downloaded too slowly, or the pod showed no CPU counter, may start again on the same release, while its track stays within its cap and C0 lets it. If a no-counter stop exited 1, read the report first: it is not a restart. After two no-counter stops in a row, counted over 8B, 70B and trial pod together, stop and ask. Every other new 8B or 70B session needs the owner's yes, also after an INCONCLUSIVE one.
- Caps (`TRACK_CAP_USD` in `m4_session.py`): 8B track $11, for the trial pod and the 8B sessions; 70B track $43.00, for the 70B sessions and the FP8 smokes. Each cap counts only its own track's money; only the prepaid RunPod balances bound the sum. The pool manager's monthly guard is $50.00 in both M4 serving files, in any month (`TRACK_GUARD_USD`).
- The FP8 smoke: two counted runs in all for the new work (`MAX_SMOKE_RUNS`). A run that never got a pod, or whose pods were all refused before the engine started, is not one of the two. After a refused pod, tell the owner before creating another. If a failed smoke leaves no run for a release that needs one, stop and ask. A refused or misplaced pod's cost still counts in the bench's spend and the 70B track; what the code does not count, add by hand from RunPod's billing.
- Standing yeses: a trial pod when the spec asks for one (at most $2.50 each), and the operator EC2 start for a paid step. The RunPod account statement stands too: ask for it again only once, right after the $20 deposit.
- Tell the owner when to add the $20 to the RunPod serving account; it is not added before that. At most $20 in all. Never from `teardown-money` to the late re-read (at least 25 h after the last pod), nor while a C0 or a trial pod's preflight is running. Record it with `record-deposit` before the next start (M4 spec §6, "Deposits").
- The M5 acceptance window may start without asking while its total, retries included, stays within $35 and the pool manager's guard or `bench plan` enforces that.
- Before you plan, start, judge or repeat a paid session, a trial pod, an FP8 smoke or a deposit, read the M4 spec: §2 (every prerequisite must hold), §3 (order and stop rules), §4 to §6, and the §9 items they name. For caps, guards and who must say yes, this file and the constants in `m4_session.py` count, not the older M4 amounts there.

## Acceptance gates: no explained misses

- **The rule.** A test may change only when it measures the right thing better, and whether it does is the owner's own decision, recorded by name, never the operator's reading. The PR says what the old test could catch and the new one cannot, with an example. The limit's number does not move with it, the change is fixed before the next run's data exists, and stored verdicts stay as recorded. A miss is never accepted by explanation; a limit is never raised because a run missed it; NOT RUN, invalid or missing data never count as a pass. A PR that touches a pass rule, or changes what a pass rule measures, needs the owner's own yes.

  A limit may be dropped or merged by the owner's decision, by name, fixed before the next run's data; stored verdicts stay. Never offer "accept" or "waive the miss" as an option: fix the product, or correct the test as this rule allows and treat its verdict as final.
- Do not recommend an option because it is stricter. A looser test is an ordinary choice the owner makes by name.
- A record says pass only when every check its pass rule names was made; a row that names a missing check is "partly". `test_devstack_records_honest.py` checks part of this; it cannot read a pass rule, so a green test is not proof.
- A RunPod console check may be skipped. Record it as not run; an item whose pass rule needs it is then NOT RUN, never a pass.
- C18 stays `PENDING`, never a pass, until RunPod's billing page has been read and lists every billed hour, each within $0.001 of RunPod's own bill, with no data-transfer line. A data-transfer line, or an hour above RunPod's bill by more than $0.001, is a FAIL. Network volumes must be none. The final teardown also needs the late re-read. The operator's own read of both pages, in the owner's Chrome, counts. Limits and steps: M4 spec §4, C18.
- **M4 C10** (the speed check). The rules are `RULES` and the constants beside it in `services/devstack/src/loom_devstack/m4_c10_judge.py`, explained in the M4 spec §4 (row C10) and §5; why the limits have their numbers: §9 items 28, 30, 34, 37 and 41. A session is judged by the code of the release it ran on, and `main` can be ahead of it: read that release's rules before you judge or explain a result, and those on `main` before you change one.
- A C10 miss is a fail and is not re-run. Inside a session C10 is re-run only after an invalid measurement, once. If both attempts are invalid, C10 is recorded as a FAIL ("not measured") and stays one; ask the owner before the same release runs again.
- **M4 C10 noise.** One exception to "a miss is a fail": a TTFT or TPOT miss is INCONCLUSIVE, not a fail and never a pass, when it is smaller than the run's own noise, smaller than that term's own allowance, and no input of its rule is flagged as doubtful. Any other miss on valid inputs, or a product event, still fails C10. A miss with a flagged input stays what it is without this exception: a FAIL, or invalid (the bullet above), as `RULES` says. The formula: `RULES["noise"]` and M4 spec §5, "The noise rule".
- After an INCONCLUSIVE C10 the same release may be measured again in a new full session, if no other item of that session is FAIL. After two INCONCLUSIVE in a row on one release, stop and ask (how to count: M4 spec §9 item 30, item (6)).
- The 20 ms pod-hop allowance in C10's rules (a) and (c), for the 8B and the 70B, is not raised again. It changes only downward, and only from an independent measurement of the pod hop.
- Leave C10's check V8 and rule (r) as they are: a redesign of C10 decides them.
- **Bench quality gate:** mean KL over 0.05 nats or top-1 agreement under 95% is a FAIL. REVIEW blocks: a config in REVIEW is neither ranked nor quoted until the owner signs it off by name, with a date. Details: `docs/quality-gate.md`.
- **Re-runs after a FAIL:** a re-run never turns a recorded FAIL into a pass. After a FAIL, the next session of that model runs on a release that changes the product for the measured cause, named before the run, or with the test corrected as *The rule* allows; the one exception is in "The new work's holds". Apply a corrected test to the failed run's stored data too, where that can be done: if it still fails, the FAIL stands for that release. On the same release, measure a gate again only after an invalid measurement that a pre-defined check detected, or after an INCONCLUSIVE C10. The first valid measurement that is not INCONCLUSIVE decides; record every invalid or INCONCLUSIVE one with its cause and figures. This is the owner's rule for M3, M4, the new work and the bench; whether it binds M5 is decided at M5.

  M4 passes only when, for each model (the 8B and the 70B), one full session on the release that ships has every item PASS, never items combined from several sessions of a model. N/A counts only where the M4 spec plans it. A PASS session may carry over to a later release only by "Kept PASS sessions" below.

  An INVALID (test-client) re-run, a slow-download bootstrap re-run and a C10 INCONCLUSIVE session are not gate FAILs, and none of them is a pass. A session that stopped before it measured anything stays in the record as it is, its money counts in its track, and nothing else of it counts for any item.
- **The new work's holds:** no paid 70B runs until a release changes the product for a measured cause of C10 rule (a). One exception to this and to "Re-runs after a FAIL", by the owner's decision by name: one counting 70B may run on the next release, and its verdict stands either way. Nothing in the product is named as a fix for rule (a). If it FAILs, the hold and that rule apply again. A session that stops before C10 has a verdict does not use up the exception. The 8B is not held.

  Do not ask for a paid 70B until the gateway's spare pod connections are in the release and the free look at the in-pod client's lag has reported. The release must also hold the pod proxy's phase stamps. The FP8 smoke runs only after that release's 8B session has every item PASS, and the 70B only after both have passed on that release. For a 70B start the driver accepts only an 8B report of the same release, not a kept one.
- No paid 8B starts if the free rehearsal on its release reads C10's rule (b) or c2 over 10.0 ms, or if its pair or its shared window is invalid. The driver records these figures but does not stop on them: check before the start. What counts as invalid: M4 spec §9 item 34.

## M4 process rules

These bind M4 and the new work. Whether they bind M5 is decided at M5. Other docs call them B2 to B6 and B8.

- **Answers (B2):** the owner's answers about how a step is done stand across releases until the owner changes them; do not ask again. If a figure in such an answer has changed, ask when it is a pass rule or money, and otherwise say so in the report. A yes to merge a PR that needs the owner's own yes, to an `images` build, to a deploy or to a paid start counts only for the release and run it named. The exceptions are the restarts and the standing yeses under "Spending money: ask first".
- **Constants (B3):** a pass rule is any number or text that can change an item's verdict or a record's verdict. Pass rules and money (caps, the spend guard, the time box) are the owner's. Set every other constant yourself (waits, timeouts, poll periods, retry counts), without asking, and list it in the report: who needs it, why, and where the number comes from.
- **Scan key and trial pod (B4):** a release that changes only test, driver or doc code needs no scan key and no trial pod; the rehearsal still runs. Everything else that ships in the images, runs on the box or runs on a pod is product (`config/`, `deploy/` and `infra/` too) and keeps the release scan, and the trial pod where the spec asks for one. The session's own log scan after a paid session always stays. Before you decide: `docs/runbook-platform.md` §5 and M4 spec §9 item 30.
- **Reviews (B5):** see "Merging into `main`", "Wording nits, for every PR".
- **Scan attempts (B6):** a second release scan counts when the first found nothing and only lacked a searchable word in the mock answer; do not ask. The first stays recorded as NOT PASS. For a third, ask.
- **Kept PASS sessions (B8):** a release that changes only test, driver or doc code (B4) keeps the PASS sessions of the release it came from, unless the change alters a pass rule that session was judged by. Only a session with every item PASS is kept, and only while every release in between meets this too. What the record must name: M4 spec §9 item 30.
