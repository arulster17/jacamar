# CLAUDE.md

## Branches and docs

Where things stand on 2026-12-21, in short. Full records: M3 in `docs/phase1-m3-acceptance.md`; M4 in `docs/phase1-m4-acceptance.md`, with the user's answers to its questions in `docs/phase1-m4-spec.md` §9; the user's decisions in `docs/PLAN.md`, "Decisions so far"; the releases and live reads after M4 in `docs/PLAN.md`, "After M4 (2026-12-16 to 2026-12-21)".

Full narrative (milestone status, M4 prerequisite P1, every per-date decision on releases and deploys, the operator EC2, the post-M4 releases, what is owed): `docs/claude-md-branches-and-docs.md`.

Summary:
- M1 and M2 merged into `main`. M3 Stage A merged; Stage B: B7 stays partly (only the resend-limit measurement is left). M4 closed as not passed (verdict "M4 FAILED (exit 1)" on 2026-12-16; the 70B's C10). The return to the 70B is new work, not M4 reopened. M4 is recorded as passed when the 8B and the 70B have each passed every item in a full session on the release that ships.
- Public name Jacamar, domain `jacamar.dev`, both single settings (`brand_name`, `domain`); internal `loom` names stay, except the names a client sees, which are fixed public names since the owner's decision of 2026-12-20 (`docs/PLAN.md`, Decisions, "The Jacamar rename, option A (2026-12-20)"): the API key tag `jac_sk_` (old `loom_sk_` keys are not accepted; migration 0013 revokes them), the five client response headers `X-Jacamar-*`, `JACAMAR_API_KEY` in samples, `owned_by` `jacamar` in `/v1/models` and the usage download `jacamar-usage-*.csv`; `X-Loom-Pod-Token` and the `X-Loom-Request-Id` the gateway sends to the pod stay internal. Plan: `docs/phase1-runpod-plan.md`; overall plan and user decisions: `docs/PLAN.md`.
- RunPod REST v2 migration merged (PR #53); no end-to-end smoke pass yet (the vLLM path only can be closed by `runpod-smoke-fp8`; the SGLang path needs a full `runpod-smoke`). Details in `docs/runpod-v2-migration-spec.md` §9.
- The last release is 0725962 (2026-12-21), mode m3. A release older than 576347a fails at its migrate step (migration 0013).
- Interfaces between platform services are fixed in `docs/phase1-contracts.md`. Changing one means changing that doc, `services/platform_common` (`loom_platform`) and its tests in the same change.

## Python (uv workspace; members in root `pyproject.toml`)
- Always go through uv: `uv sync`, `uv run <tool>`. Add a dependency only to the member package that needs it.
- Tests: `uv run pytest -q` (`-n auto` for parallel, as CI does). Pytest settings (testpaths, markers, default `-m`, 120 s timeout) live in `pytest.ini`.
- `network`, `acceptance` and `podroot` are deselected by default; opt in with `-m network` / `-m acceptance` / `-m podroot` (a later `-m` replaces the default one). The first two take minutes; `network` downloads wheels and datasets. `podroot` needs Linux Docker (CI only, job `pod-scripts`); it skips without Docker unless `LOOM_TEST_REQUIRE_DOCKER=1`.
- Postgres/Redis tests skip silently when no server is reachable, so a green run can hide them (check the `s` count). Platform tests use `LOOM_TEST_DATABASE_URL` / `LOOM_TEST_REDIS_URL`, else the compose servers: `docker compose up -d postgres redis`. Bench `-m postgres` tests run only when `LOOM_TEST_DATABASE_URL` is set (e.g. `postgresql+psycopg://loom:loom@localhost:5432/loom`). Setting the variable turns an unreachable server into a failure.
- Test files are named `test_<svc>_*.py` with no `__init__.py`: pytest imports them by base name, so names must be unique across the repo. Reuse `loom_platform.testing` fixtures (`pg`, `pg_url`, `redis_client`).
- Ports in tests come from `loom_platform.testing_ports`: `reserved_port()` for a port a service binds itself, `refused_port()` for a port that must refuse connections, `block_port()` for Docker-published ports; or hand a socket bound to port 0 to the server itself. Never bind port 0, close the socket and hand out the number: another socket can take the port in between.
- `services/platform_common/tests/test_platform_port_guard.py` fails CI on that shape, on a literal port of the held block (27000-32767) given to a bind, a server or a `--port` flag, and on the old helper names (`free_port`, `_free_port`, `closed_port`). The Linux rules the module relies on are tested in `services/platform_common/tests/test_platform_m3_held_port.py`.
- `pytest.ini` loads three `loom_platform` plugins in every run:
  - `testing_gcwatch` times each process's garbage collections and prints those of `LOOM_TEST_GC_PRINT_S` seconds (default 0.2) or longer. `LOOM_TEST_GC_REPORT=1` (any value but empty or `0`) adds heap readings and prints a full report instead; `LOOM_TEST_GC_JSON=<path>` writes all records as JSON.
  - `testing_gcfreeze` runs `gc.collect()` then `gc.freeze()` in each test process after test collection, so later collections skip those objects. `LOOM_TEST_GC_FREEZE=0` turns it off (unset or `1`: on; other values: a usage error).
  - `testing_moto` clears two moto caches that keep EC2 backends alive after each test with no `mock_aws()` started, and points `MOTO_AMIS_PATH` at moto's base AMI list unless the environment sets its own. It fails the run if a `mock_aws()` is still started at session end, or moto holds backends after a test with no mock started (`remove_data=False`, or use outside a mock): stop every mock a test starts and keep no moto data past it. After a moto upgrade, a RuntimeError saying "moto changed" or an AttributeError on `MockAWS`, `_nested_count` or `_mock_init_lock` means: update `loom_platform.testing_moto`.
  - Not a plugin: `bench/tests/conftest.py`'s `_drop_store_engines` drops cached results-store engines after each bench test.
- `uv sync --all-packages --extra lmeval` adds the lm-eval extra; a later plain `uv sync` removes it.

## Checks CI runs (`.github/workflows/ci.yml`)
```
uv run ruff format --check . && uv run ruff check .
uv run mypy bench/src
uv run mypy services/platform_common/src services/gateway/src services/billing/src
uv run mypy services/platform_common/src services/podproxy/src services/devstack/src
uv run mypy services/platform_common/src services/poolmgr/src
uv run pytest -q -n auto   # includes the pool manager's tests (services/poolmgr/tests)
```
- The heap gate: only job `bench`'s `pytest -n auto` step sets `LOOM_TEST_GC_REPORT=1`, `LOOM_TEST_GC_JSON=gc-watch.json` and `LOOM_TEST_GC_HEAP_LIMIT=1200000` (the operator's proposal, confirmed by the owner on 2026-12-09). A reading is a process's tracked plus frozen objects at the first test boundary after a full collection; readings vary between runs because `--dist loadgroup` hands tests to workers as they become free. It fails if a reading is over the limit, a worker sent no record, a process has no reading, or the gate errors; it only turns exit 0 into 1.
- Over the limit, the gate's block lists each such worker's grown types and the tests with the largest allocated-block growth (more in artifact `gc-watch`). Remove what keeps objects alive across tests: module-level caches, exception instances in parametrize lists, moto state, results-store engines.
- "not measured" fails, never passes, and has its own cause: xdist's error text or "came up but never reported back" is a lost or crashed worker; "record failed", "unreadable" or "(None)" (ended normally without the plugin's record) is the plugin. With the freeze on, every worker has a reading (the freeze's `gc.collect()`, read at the "after freeze" checkpoint); with `LOOM_TEST_GC_FREEZE=0`, a worker with no full collection but the plugin's own has none and fails, so the gated step keeps the freeze.
- Never re-run CI until it passes, or raise the limit because a run missed it; removing the step's variables, unloading a plugin or moving tests out of the gated step equals raising it: the owner's decision.
- Garbage-collection times depend on the runner; the gateway's Redis failures under `-n auto` stay open (Refs #74, Refs #86).

Superseded PR runs are cancelled (ci.yml's top-level `concurrency`, since PR #136). Each pull request has one group, keyed by its number. A newer run of a PR cancels that PR's older run. A push to `main` is never cancelled and cancels nothing: its group is its own commit SHA. A cancelled run's checks stay on the superseded commit. Required checks count only on the PR's latest commit. The newer run waits, pending, until the cancelled run's `if: always()` steps and job `acceptance` have ended (not measured). Inferred, not in GitHub's docs: re-running a cancelled older run would put it back in the PR's group, and it would then cancel the newer run. So never re-run a cancelled, superseded run.

Branch protection on `main` (set on GitHub on 2026-12-09 with the user's yes to "Merging into `main`" below; before it there was no protection and no ruleset, so "CI green" was checked only by the operator):
- Required status checks (GitHub Actions): `bench`, `web`, `acceptance`, `podproxy-bundle`, `pod-client-env`, `pod-scripts`, `terraform (infra/aws/platform)`, `terraform (infra/aws/state)`, `m3-prod-stack`, `flake-files`, `flake-check`.
- The branch must be up to date with `main` before a merge. The protection applies to admins too, so a direct push to `main` is refused as well. Force pushes and branch deletion are off. No review is required.
- `flake-session` is not itself required, because its check name changes with the matrix; `flake-check` fails when a session job failed. A skipped `flake-check` (no test file changed) counts as passed on GitHub.
- A new CI job is not required until it is added to that list.
- Changing or removing the protection is a CI-strictness change: the user's decision.

Job `podproxy-bundle` (needs the network) rebuilds the pinned pod proxy bundle and checks it against `config/serving-artifacts.lock`. After `uv sync --frozen`, `scripts/prefetch_podproxy_wheels.py` (the runner's python3, standard library only) downloads every locked wheel into the builder's cache, up to 4 tries each, and stores a wheel only if its sha256 is uv.lock's. Then `--check` runs with the step's `env:` setting `https_proxy` to a dead port, `UV_NO_SYNC` and `UV_OFFLINE`, so `uv run` neither syncs nor goes online (the environment must already be synced) and the builder must take every wheel from that cache. The network tests run last, with the network, and read the same cache:
```
uv sync --frozen
PYTHONPATH=services/podproxy/src python3 scripts/prefetch_podproxy_wheels.py
https_proxy=http://127.0.0.1:9 UV_NO_SYNC=1 UV_OFFLINE=1 uv run loom-podproxy-bundle --check --out "$RUNNER_TEMP/podproxy-bundle"
uv run pytest -q -m network services/podproxy/tests/test_podproxy_bundle.py services/podproxy/tests/test_podproxy_bundle_dirty.py
```
Job `acceptance-suite` is a matrix of four legs, `m1`, `m2-pool`, `m2-idle` and `m4-rehearsal`, run in parallel, each on its own runner and its own stack: `docker compose up -d --build --wait --wait-timeout 600`, then one suite, `uv run loom-m1-acceptance`, `uv run loom-m2-acceptance --only <checks>` or `uv run loom-m4-acceptance rehearse --local` (M4's free rehearsal on the dev stack), then the compose logs, artifact `acceptance-<leg>` and teardown. M2 runs on two legs with the driver's `--only`: `m2-pool` runs cold_wake_ready, pod_kill_replaced, no_capacity and spend_cap; `m2-idle` runs idle_stop. Every M2 check runs exactly once per run, with the same driver, stack settings and pass rule; `services/devstack/tests/test_devstack_ci_acceptance_split.py` fails if the two lists overlap or miss a check of the driver's `CHECKS`. M2's result is the two M2 legs' artifacts together: neither JSON alone covers every check, and neither marks itself as a part. Each leg passes only if its own suite's step ran and passed. Every leg sets `LOOM_POOLMGR_IDLE_STOP_S=300`; compose's default stays 600. Job `acceptance` is the verdict and the required check: it needs `acceptance-suite`, runs with `if: always()` (never skipped), and fails unless the legs' result is exactly `success` (a failed, cancelled or skipped leg fails it). M2 and the rehearsal no longer run on a stack an earlier suite has used. The history of the `acceptance` split and its measured job times: `docs/PLAN.md`, Decisions, "Batch merges and the `acceptance` split (2026-12-09)"; the M2 split (PR #136) and its measurements: `docs/local-dev.md`, "CI".

Job `terraform` (no AWS credentials; needs the network and docker) runs for each of `infra/aws/platform` and `infra/aws/state`, with Terraform 1.16.7 (pinned in the job's `env`; locally, run the `hashicorp/terraform:1.16.7` image, digest in the comment above the job):
```
terraform fmt -check -recursive -diff
terraform init -backend=false -input=false -lockfile=readonly
terraform validate
terraform test        # mock providers; infra/aws/platform must have tests/*.tftest.hcl
```
then fails on inline `trivy:ignore`/`tfsec:ignore`/`tflint-ignore` comments (accept a trivy finding only in `.github/terraform/trivyignore.yaml`, with its reason in `infra/aws/platform/README.md`), and runs `tflint` (config `.github/terraform/tflint.hcl`) and `trivy config` from digest-pinned docker images. Each stack's `.terraform.lock.hcl` must hold the hashes of every platform (`terraform providers lock -platform=linux_amd64 -platform=linux_arm64 -platform=windows_amd64 -platform=darwin_arm64`), or `init` passes in CI and `validate` fails.

Job `m3-prod-stack` (free; needs Linux, Docker with compose 2.24+ and the network) starts the production compose stack (`deploy/compose.prod.yml`, local images, TLS Postgres, throwaway CA) as project `loom-m3prod` and checks M1 acceptance items 0, b and d against it. The test starts and removes the stack itself:
```
uv run pytest -q -m acceptance --timeout 3000 services/devstack/tests/test_devstack_m3_prodstack.py
```
Job `pod-scripts` (free; needs Linux and Docker) runs the serving pod's `serve_bootstrap` and `serve_engine` as root with the pod's real uids (loomproxy, loomengine) in a throwaway container, with stand-ins for the proxy, engine and GPU. It sets `LOOM_TEST_REQUIRE_DOCKER=1`, so a missing Docker fails it:
```
uv run pytest -q -m podroot services/poolmgr/tests/test_poolmgr_scripts_pod_root.py
```

Workflow `images` (`.github/workflows/images.yml`, not part of `ci`, manual dispatch only) builds the arm64 images, pushes them to ECR and uploads the release to the releases bucket, using AWS credentials from OIDC (environment `platform-images`, `main` only). It is Stage B (item B5): never dispatch it without the user's yes.

Flaky tests (plan R15). Don't re-run CI to look for flakes:
- On PRs, the test files the PR adds or changes (under `bench/tests` and `services/*/tests`) run 20 times. That is 10 parallel jobs `flake-session (1..10)`. Each job runs pytest twice with `--count 2 --repeat-scope session` (pytest-repeat; `podroot` tests included, `network` and `acceptance` not): first every test but `perf`, with `-n auto` under CPU load and a 7-minute limit, then the `perf` tests alone (`-n 0`, no load) with a 4-minute limit. Separate sessions are needed because pytest-repeat's copies share module-scoped fixtures. A failing test does not fail a session job. A run that hits its limit does, after both runs and the upload (split the PR or add sessions, never fewer runs), and so does a pytest exit other than 0, 1 or 5; a failed `--collect-only` (it writes the job's lists of selected and excluded tests) fails it before either run starts. The job's own 18-minute limit fails it too, and a job cancelled at that limit uploads nothing. Job `flake-check` then runs `scripts/flaky_report.py --repeat-count 2 --expect-runs 20 --require-pass` over all their JUnit files and test lists. It fails if any run of a test failed (flaky, or failing every time); if a test ran fewer than 20 times (a skip is not a run; a selected test that no JUnit file holds ran 0 times); if no test in scope ran (also when every changed test is `network` or `acceptance`); if the sessions' test lists differ, a test in the JUnit files is in none of them, or a file cannot be read; if fewer than 10 JUnit files, perf JUnit files or selected-test lists reached it; or if a session job failed. The report lists `network` and `acceptance` tests as not flake-checked. `flake-session` and `flake-check` are skipped when no test file changed.
- Workflow `flake-hunt` (`.github/workflows/flake-hunt.yml`, Mondays, or run it by hand) runs the full suite 3 times in shuffled order and opens or updates the issue labelled `flaky-tests`. It adds pytest-randomly with `uv run --with`. Never make pytest-randomly a dependency: once installed, it shuffles every run.
Web app, from `apps/web`: `npm ci`, `npm run lint`, `npm run typecheck`, `npm test`, `npm run test:integration` (real Postgres, migrated with `uv run loom-migrate`), `npm run build`.

## Batch merges

A batch merges several ready PRs with one CI run, working around `main`'s up-to-date requirement. The procedure is checked by `scripts/batch_merge_check.py` and merged with `gh pr merge <N> --merge --match-head-commit <head>`. Batches may be merged under the standing yes ("Merging into `main`"), each checked by the script. `images`, `terraform apply`, deploys and paid runs keep their own yes; merging a batch builds and deploys nothing.

Full procedure (steps 1-7, pre-merge check commands, edge cases, the standing-yes grant, history): `docs/claude-md-batch-merge-procedure.md`.

## Native Windows
- Code is POSIX-first (`fcntl`, `os.killpg`, signals). A bare `uv run pytest` fails at collection: the gateway's conftest imports `fcntl`. Run gateway tests on CI; elsewhere pass the other test dirs explicitly, e.g. `uv run pytest -q bench/tests services/billing/tests`.

## No WSL or Docker on the user's PC (user, 2026-12-05)
This binds every agent and subagent, workflow agents included; put it in every workflow brief.
- Never use WSL or Docker on the user's Windows PC: no `wsl.exe`, no local `docker` or `docker compose`, never start Docker Desktop (it restarts WSL).
- Linux-only or heavy test runs go to GitHub CI on a pushed branch (CI runs on pull requests), and the result is read there. On the PC only light, Windows-safe commands: git, gh, ruff, `mypy --platform linux`, and single-file pytest runs that work on native Windows.
- Live operator work that needs Linux (the bench's `runpod-smoke*` runs, M4's C3 probe from another IP) runs in the cloud: the operator EC2 instance `loom-m4-operator` (us-east-1, t4g.small, reached only through SSM Run Command; created 2026-12-05 with the user's yes; stopped (not terminated) on 2026-12-16 at 09:58:03Z, with its root volume kept). A start needs the owner's own yes, except the standing yes of 2026-12-20 for paid steps of the new work (the owner, question 11 of `.claude/return-to-70b.md` §9, option chosen "Yes, standing (Recommended)": starts for a paid step of the new work only, not free work).
- Since 2026-12-17 the operator's machine is a Mac (`.claude/return-to-70b.md` §0). The owner, 2026-12-21: "Docker on the Mac: no for now." No local `docker` or `docker compose` on the Mac either; heavy and Linux-only runs still go to GitHub CI on a pushed branch.
- mypy reports false `fcntl`/`signal` errors on Windows. Use `uv run mypy --platform linux ...` to match CI.

## Web app (`apps/web`)
- Next.js 16 differs from your training data. Read `apps/web/AGENTS.md` and the docs in `node_modules/next/dist/docs/` before writing web code. `next dev` re-adds that AGENTS.md block, so don't remove it.
- Local `npm run dev` needs `LOOM_ENV=dev` and `AUTH_SECRET` (see `apps/web/README.md`). The schema comes from `uv run loom-migrate --create-database`. The web app has no ORM.

## Merging into `main` (the operator's proposal, with the user's yes, 2026-12-09)
The user's question of 2026-12-09 that led to this rule is quoted in `docs/PLAN.md`, Decisions, "Merging into `main` (2026-12-09)". The operator proposed the rule below and the user answered "ok. sure.". The rule's wording is the operator's.
- Standing yes to merge: the operator may merge a PR into `main` without asking when all three hold: CI is green on the PR's final commit; a fresh agent that did not write the change has reviewed it and no finding is open (a finding is closed when it is a wording nit fixed after that review, or another finding fixed and its fix checked once by a reviewer that did not write it: the bullet Wording nits, for every PR, below); the PR is up to date with `main` (a PR inside a batch: "Batch merges", "A batch and the standing yes to merge" in `docs/claude-md-batch-merge-procedure.md`). After the merge the operator tells the user what merged, in a few lines.
- Wording nits, for every PR (the owner, 2026-12-21, exact: "B5's nit line applies to every PR: yes." and "The B5 change goes in a PR that needs my own yes."; `docs/PLAN.md`, Decisions, "Housekeeping, rules and the rules review (2026-12-21)"). B5 is the owner's rule of 2026-12-14 (section M4 process rules, bullet Reviews), exact: "5. One fresh review per change. Wording nits get fixed without another round and never block a merge or a live step." It now holds for every PR, with its reading, word for word (the operator's reading of 2026-12-14, which the owner's yes of that date made the rule for M4): one fresh review per PR, and CI still runs on its final head. A wording nit (text that changes no behaviour, no number, no rule's meaning and no verdict) is fixed with no new review, inside a batch too (*Batch merges* steps 1 and 4 (f)). Any other finding is fixed, and a reviewer that did not write the fix checks it once (a check of the fix, not a new full review) before no finding is open. If that check finds a problem, it is a finding: fixed and checked again. Taking "B5's nit line" as the whole of item 5, as question 16 quoted it, is the operator's reading. Nothing else of this rule changes: the standing yes's three conditions (the second read with this bullet) and the list below of PRs that need the owner's own yes stay as they are.
- The user's own yes is still needed for a PR that touches any of these (a mixed PR counts):
  - an acceptance gate: a pass rule, a limit, the driver's verdict logic, or an acceptance record's verdict;
  - the user's decisions on record: `CLAUDE.md` and `docs/PLAN.md` entries that quote or interpret the user;
  - CI strictness: the heap limit, the gated step's variables, moving tests out of a gate, the required checks on `main`;
  - money: caps, `bench/budget.yaml`, the serving spend guard (`config/serving.yaml`);
  - `infra/aws/*` and `docs/phase1-contracts.md`.
- Unchanged: a merge into `main` builds and deploys nothing. The `images` dispatch, `terraform apply`, deploys and paid runs keep their own yes exactly as before.
- When the operator asks for an `images` yes, it lists every PR the release carries since the last release (the last `images` run, 50750601477 on 2026-12-21, built 0725962).
- `main`'s branch protection, set the same day with the same yes: "Checks CI runs".

## Spending money: ask first

- `bench run` / `bench reproduce` on RunPod or AWS specs, and `bench reap` without `--dry-run`, start or stop paid cloud resources. Never run them without the user's explicit go-ahead for that run and cap.
- Bench `overall_cap`: $399.75 (`bench/budget.yaml`), with $142.40 and $3.90 carried over. RunPod bench spend also bounded by the prepaid bench balance (about $139 after 2026-12-04; bench runs since: the Lab-terms runs of 2026-12-11, the L40S smoke of 2026-12-11 and FP8 smoke run 1 of 2026-12-14).
- The new work's caps (the owner, 2026-12-20/21/24; `docs/PLAN.md`, Decisions, "The new work after M4"):
  - 8B track cap: $11, one number for the trial pod and the 8B sessions (`TRACK_CAP_USD`); 8B serving file guard: $11.00 for January 2027 (`TRACK_GUARD_USD`); C0 and the probe refuse in any other month (`TRACK_GUARD_MONTH`); a February run needs a small PR with the owner's yes. Last 8B start: 2027-01-31T17:56:30Z (since the PR of 2026-12-24).
  - 70B track cap: $43.00; 70B serving file guard: $50.00 in any month. The new work has its own two FP8 smoke runs; their money counts in the 70B track.
  - Each track's cap counts only its own track's money; a pod row of neither model counts against both (M4 spec §9 item 39). The $20 deposit is still to be made, on the operator's word (the owner, 2026-12-24: "Tell me when to add the $20.").
  - No standing approval for paid runs: each paid start needs the owner's yes. Standing yeses: a trial pod when the spec asks, the operator EC2 start for a paid step, and the account statement.
- Before any real sweep, run the smoke spec on the same commit with a clean git tree (`docs/runbook-runpod.md`, "Smoke test"; AWS: `docs/runbook.md`). If `bench plan` refuses a plan (exit 3), lower the load points or TTL, never the caps.
- The whole local stack (`docker compose up -d --build`, then `uv run loom-m1-acceptance`) is free: it uses mock pods and a Stripe stub.
- Still ask first for: anything over a cap, any other paid run or new kind of spend, and dispatching the `images` workflow.

Full M4 spending history, standing approvals, per-date cap decisions, the M4 calendar, and the money identity: `docs/claude-md-spending-history.md`.

## Acceptance gates: no explained misses (user, 2026-12-05)

- The rule: "i am very against having explained misses if the test is not good." A test may change only when it measures the right thing better, and whether it does is the owner's own decision, recorded by name, never the operator's reading. The PR says what the old test could catch and the new one cannot, with an example. The limit's number does not move with it, the change is fixed before the next run's data exists, and stored verdicts stay as recorded. A miss is never accepted by explanation; a limit is never raised because a run missed it; NOT RUN, invalid or missing data never count as a pass. A PR that touches a pass rule, or changes what a pass rule measures, needs the owner's own yes. (Until 2026-12-24 the first of these sentences was "A test changes only to measure the right thing at least as strictly"; older bullets that name *at least as strictly* mean that sentence. M4 spec §9 item 36.) A record says pass only when every check its pass rule names was made; a row that names a missing check is "partly" (`services/devstack/tests/test_devstack_records_honest.py` fails a pass row that names a missing check in its word list, and a v2 status claim or a full Stage B pass claim while a Stage B row is open; it cannot read a row's pass rule, so it is a floor, not proof that a record is honest). Never offer "accept" or "waive the miss" as an option: fix the product, or correct the test as this rule allows and treat its verdict as final.
- A limit whose reason was written later (the owner, 2026-12-22, exact: "6: yes, from when the reason is written, never for stored runs."; M4 spec §9 item 34): "at least as strictly" in *The rule* above binds a limit from when its reason is written, never for stored runs. The operator's wording, not the owner's: the rest of *The rule* (a miss is never accepted by explanation; a limit is never raised because a run missed it) binds every limit, with or without a written reason.
  - 2026-12-24: *The rule* no longer says "at least as strictly". The operator's reading: the owner's answer above now applies only to the words "measures the right thing better", which stand in its place. Every other part of *The rule* binds every limit, with or without a written reason: the owner's own yes, the number that does not move, the change fixed before the next run's data, and stored verdicts as recorded.
- M4 C10: "A miss is a fail" (user, 2026-12-05), reversing M4 spec §9 Q3's re-run once after a miss. Since 2026-12-14 one kind of miss is INCONCLUSIVE instead (see the C10 noise rule in the details doc); every other miss is still a fail.
- Bench quality gate: "Old limits, and REVIEW blocks" (user, 2026-12-05). KL 0.05 nats and top-1 95% are hard FAIL limits again; the measured noise floor is reported for information only; REVIEW blocks (`review_blocks: true`) and is neither ranked nor quoted until the user signs off that config by name with a date. Both eval configs set `review_blocks: true` since PR #79, and `gate.py` fixes it true (`Literal[True]`).
- C19 option A (restart gaps): a client failure passes only if it is a 503 `model_unavailable` inside a measured manager-restart window; each such 503 must carry `Retry-After` with an integer of seconds from 1 to 120 (was 240 until the PR of 2026-12-24). Option B (zero downtime) is scheduled for M5 (issue #80). The limit is not raised.
- Re-runs after a FAIL (confirmed for M4 on 2026-12-11; applies to the new work too): a re-run never turns a recorded FAIL into a pass; on the same release a gate is re-measured only for a pre-defined, automatically detected invalid measurement, or, for C10, in a new session after an INCONCLUSIVE one, and the first valid measurement that is not INCONCLUSIVE decides; after a FAIL, the next session runs on a release that changes the product for the measured cause, named before the run, or with the test corrected as *The rule* allows; M4 passes only when, for each model, one full session on the release that ships has every item PASS, or on a release it came from by a change of only test, driver or doc code that altered no pass rule that session was judged by (B8), never items combined from several sessions.

Full C10 rules (bare arm, pod-hop allowance, noise formula, records, B from wire, shared windows, connection guard), the new work's holds, the limits sitting, D stop rules, probe readings, re-run details: `docs/claude-md-c10-and-gate-details.md`.

## M4 process rules (user, 2026-12-14)

The user, 2026-12-14T00:44:10.460Z: "Decision B, new standing rules replacing the stricter ones:". These rules are for M4 and the new work (the owner, 2026-12-21: "The M4 process rules cover the new work only; M5 is decided at M5."); the B rules (B1-B6, B8) carry over to the new work (the owner, 2026-12-20, question 9). B5 (Reviews) holds for every PR since 2026-12-21.

- B2 Answers: "My answers stand across releases until I change them. Do not re-ask." Answers about how a step is done carry forward; a yes to merge, to `images`, to a deploy or to a paid start counts only for the release and run it named.
- B3 Constants: "Constants that are not pass rules: decide them yourself and list them in the report." A pass rule is any number or text that can change a verdict; pass rules and money stay the user's.
- B4 Scan key and trial pod: "A release that changes only test, driver or doc code needs no scan key and no trial pod. Rehearsal still runs." Product code (gateway, billing, poolmgr, podproxy, platform_common, web app, `config/`, `deploy/`, `infra/`) keeps both.
- B5 Reviews: "One fresh review per change. Wording nits get fixed without another round and never block a merge or a live step." (This is now the rule for every PR: "Merging into `main`", bullet Wording nits.)
- B6 Scan attempts: "A second scan attempt counts when the first only lacked a searchable word. Do not ask." A third attempt: the operator asks.
- B8 Kept PASS sessions: a release that changes only test, driver or doc code (B4's definition) keeps the PASS sessions of the release it came from, unless the change alters a pass rule that session was judged by. Only a session whose every item is PASS is kept. Each time a session is kept, the record names the session's release and the new one, the kept session and the file list of each diff along the chain.

Full readings, provenance, the M4-path rule (ended), the top-up question, and B1 (the user's own exception for the cgroup counter stop): `docs/claude-md-c10-and-gate-details.md`.
