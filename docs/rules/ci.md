# CI: jobs, test plugins, the port guard and the heap gate

This file describes the jobs of `.github/workflows/ci.yml`, the test plugins, the port guard and the heap gate in detail. Read it when a CI job, the port guard or a test plugin fails, when you need a test database or a marker that is off by default, or before you change or add a CI job, a test plugin, `infra/aws/*`, the pod proxy bundle or an acceptance suite. The rules that every session needs, and the commands of jobs `bench` and `web`, are in `CLAUDE.md` ("Python" and "Checks CI runs").

## Tests: markers, servers and file names

- `-n auto` runs the tests in parallel, as CI does. Pytest settings (testpaths, markers, default `-m`, 120 s timeout) live in `pytest.ini`.
- `network`, `acceptance`, `podroot` and `perf` are deselected by default; opt in with `-m network` / `-m acceptance` / `-m podroot` / `-m perf` (a later `-m` replaces the default one). The first two take minutes; `network` downloads wheels and datasets. `podroot` needs Linux Docker (CI only, job `pod-scripts`); it skips without Docker unless `LOOM_TEST_REQUIRE_DOCKER=1`.
- `perf` marks timing benchmarks. Run them alone in one process: `uv run pytest -q -n 0 -m perf`. CI does this in the last step of job `bench`, which fails unless every selected test ran and passed (a skip is not a pass).
- Platform tests use `LOOM_TEST_DATABASE_URL` / `LOOM_TEST_REDIS_URL`, else the compose servers: `docker compose up -d postgres redis`. Bench `-m postgres` tests run only when `LOOM_TEST_DATABASE_URL` is set (e.g. `postgresql+psycopg://loom:loom@localhost:5432/loom`). Setting the variable turns an unreachable server into a failure. The owner's machines run no Docker, so these tests run in CI.
- pytest imports a test file by its base name when its folder has no `__init__.py`. Eight folders under `bench/tests` have one (`analysis`, `aws`, `deps`, `profile`, `quality`, `report`, `runner`, `runpod`); the other test folders have none.

## The port guard

The rule for ports in tests is in `CLAUDE.md`, "Python". Its reason: once a socket bound to port 0 is closed, another socket can take the port before the test uses it.

- `services/platform_common/tests/test_platform_port_guard.py` fails CI on a port that is picked with port 0, closed and then used, on a literal port of the held block (27000-32767) given to a bind, a server or a `--port` flag, and on the old helper names (`free_port`, `_free_port`, `closed_port`). The Linux rules `loom_platform.testing_ports` relies on are tested in `services/platform_common/tests/test_platform_m3_held_port.py`.

## Test plugins

- `pytest.ini` loads three `loom_platform` plugins in every run:
  - `testing_gcwatch` times each process's garbage collections and prints those of `LOOM_TEST_GC_PRINT_S` seconds (default 0.2) or longer. `LOOM_TEST_GC_REPORT=1` (any value but empty or `0`) adds heap readings and prints a full report instead; `LOOM_TEST_GC_JSON=<path>` writes all records as JSON.
  - `testing_gcfreeze` runs `gc.collect()` then `gc.freeze()` in each test process after test collection, so later collections skip those objects. `LOOM_TEST_GC_FREEZE=0` turns it off (unset or `1`: on; other values: a usage error).
  - `testing_moto` clears two moto caches that keep EC2 backends alive after each test with no `mock_aws()` started, and points `MOTO_AMIS_PATH` at moto's base AMI list unless the environment sets its own. It fails the run if a `mock_aws()` is still started at session end, or moto holds backends after a test with no mock started (`remove_data=False`, or use outside a mock): stop every mock a test starts and keep no moto data past it. After a moto upgrade, a RuntimeError saying "moto changed" or an AttributeError on `MockAWS`, `_nested_count` or `_mock_init_lock` means: update `loom_platform.testing_moto`.
  - Not a plugin: `bench/tests/conftest.py`'s `_drop_store_engines` drops cached results-store engines after each bench test.

## The heap gate (job `bench`)

- The heap gate: only job `bench`'s `pytest -n auto` step sets `LOOM_TEST_GC_REPORT=1`, `LOOM_TEST_GC_JSON=gc-watch.json` and `LOOM_TEST_GC_HEAP_LIMIT=1200000`. A reading is a process's tracked plus frozen objects at the first test boundary after a full collection; readings vary between runs because `--dist loadgroup` hands tests to workers as they become free. It fails if a reading is over the limit, a worker sent no record, a process has no reading, or the gate errors; it only turns exit 0 into 1.
- Over the limit, the gate's block lists each such worker's grown types and the tests with the largest allocated-block growth (more in artifact `gc-watch`). Remove what keeps objects alive across tests: module-level caches, exception instances in parametrize lists, moto state, results-store engines.
- "not measured" fails, never passes, and has its own cause: xdist's error text or "came up but never reported back" is a lost or crashed worker; "record failed", "unreadable" or "(None)" (ended normally without the plugin's record) is the plugin. With the freeze on, every worker has a reading (the freeze's `gc.collect()`, read at the "after freeze" checkpoint); with `LOOM_TEST_GC_FREEZE=0`, a worker with no full collection but the plugin's own has none and fails, so the gated step keeps the freeze.
- What counts as raising the limit, and who decides it: `CLAUDE.md`, "Checks CI runs".

## Superseded runs

Superseded PR runs are cancelled (ci.yml's top-level `concurrency`). Each pull request has one group, keyed by its number. A newer run of a PR cancels that PR's older run. A push to `main` is never cancelled and cancels nothing: its group is its own commit SHA. A cancelled run's checks stay on the superseded commit. Required checks count only on the PR's latest commit. The newer run waits, pending, until the cancelled run's `if: always()` steps and job `acceptance` have ended (not measured). Inferred, not in GitHub's docs: re-running a cancelled older run would put it back in the PR's group, and it would then cancel the newer run. So never re-run a cancelled, superseded run.

## Branch protection on `main`

- Required status checks (GitHub Actions): `bench`, `web`, `acceptance`, `podproxy-bundle`, `pod-client-env`, `pod-scripts`, `terraform (infra/aws/platform)`, `terraform (infra/aws/state)`, `m3-prod-stack`, `flake-files`, `flake-check`.
- The branch must be up to date with `main` before a merge. The protection applies to admins too, so a direct push to `main` is refused as well (not tested for a green, up-to-date commit). Force pushes and branch deletion are off. No review is required.
- `flake-session` is not itself required, because its check name changes with the matrix; `flake-check` fails when a session job failed. A skipped `flake-check` (no test file changed) counts as passed on GitHub.
- A new CI job is not required until it is added to that list.
- Who decides a change to the protection: `CLAUDE.md`, "Checks CI runs".

## Job `podproxy-bundle`

Job `podproxy-bundle` (needs the network) rebuilds the pinned pod proxy bundle and checks it against `config/serving-artifacts.lock`. After `uv sync --frozen`, `scripts/prefetch_podproxy_wheels.py` (the runner's python3, standard library only) downloads every locked wheel into the builder's cache, up to 4 tries each, and stores a wheel only if its sha256 is uv.lock's. Then `--check` runs with the step's `env:` setting `https_proxy` to a dead port, `UV_NO_SYNC` and `UV_OFFLINE`, so `uv run` neither syncs nor goes online (the environment must already be synced) and the builder must take every wheel from that cache. The network tests run last, with the network, and read the same cache:
```
uv sync --frozen
PYTHONPATH=services/podproxy/src python3 scripts/prefetch_podproxy_wheels.py
https_proxy=http://127.0.0.1:9 UV_NO_SYNC=1 UV_OFFLINE=1 uv run loom-podproxy-bundle --check --out "$RUNNER_TEMP/podproxy-bundle"
uv run pytest -q -m network services/podproxy/tests/test_podproxy_bundle.py services/podproxy/tests/test_podproxy_bundle_dirty.py
```

## Jobs `acceptance-suite` and `acceptance`

Job `acceptance-suite` is a matrix of four legs, `m1`, `m2-pool`, `m2-idle` and `m4-rehearsal`, run in parallel, each on its own runner and its own stack: `docker compose up -d --build --wait --wait-timeout 600`, then one suite, `uv run loom-m1-acceptance`, `uv run loom-m2-acceptance --only <checks>` or `uv run loom-m4-acceptance rehearse --local` (M4's free rehearsal on the dev stack), then the compose logs, artifact `acceptance-<leg>` and teardown. M2 runs on two legs with the driver's `--only`: `m2-pool` runs cold_wake_ready, pod_kill_replaced, no_capacity and spend_cap; `m2-idle` runs idle_stop. Every M2 check runs exactly once per run, with the same driver, stack settings and pass rule; `services/devstack/tests/test_devstack_ci_acceptance_split.py` fails if the two lists overlap or miss a check of the driver's `CHECKS`. M2's result is the two M2 legs' artifacts together: neither JSON alone covers every check, and neither marks itself as a part. Each leg passes only if its own suite's step ran and passed. Every leg sets `LOOM_POOLMGR_IDLE_STOP_S=300`; compose's default stays 600. Job `acceptance` is the verdict and the required check: it needs `acceptance-suite`, runs with `if: always()` (never skipped), and fails unless the legs' result is exactly `success` (a failed, cancelled or skipped leg fails it).

## Job `terraform`

Job `terraform` (no AWS credentials; needs the network and docker) runs for each of `infra/aws/platform` and `infra/aws/state`, with Terraform 1.16.7 (pinned in the job's `env`; locally, on a machine where Docker is allowed, run the `hashicorp/terraform:1.16.7` image, digest in the comment above the job):
```
terraform fmt -check -recursive -diff
terraform init -backend=false -input=false -lockfile=readonly
terraform validate
terraform test        # mock providers; infra/aws/platform must have tests/*.tftest.hcl
```
then fails on inline `trivy:ignore`/`tfsec:ignore`/`tflint-ignore` comments, and runs `tflint` (config `.github/terraform/tflint.hcl`) and `trivy config` from digest-pinned docker images. Each stack's `.terraform.lock.hcl` must hold the hashes of every platform (`terraform providers lock -platform=linux_amd64 -platform=linux_arm64 -platform=windows_amd64 -platform=darwin_arm64`), or `init` passes in CI and `validate` fails.

An accepted trivy finding needs three places: `.github/terraform/trivyignore.yaml`, "Accepted findings" in `infra/aws/platform/README.md` with its reason, and `.github/terraform/trivy-findings.json`, once per resource. CI also runs trivy without the ignore file, and a finding on a resource that `trivy-findings.json` does not list fails the job.

## Job `m3-prod-stack`

Job `m3-prod-stack` (free; needs Linux, Docker with compose 2.24+ and the network) starts the production compose stack (`deploy/compose.prod.yml`, local images, TLS Postgres, throwaway CA) as project `loom-m3prod` and checks M1 acceptance items 0, b and d against it. The test starts and removes the stack itself:
```
uv run pytest -q -m acceptance --timeout 3000 services/devstack/tests/test_devstack_m3_prodstack.py
```

## Job `pod-scripts`

Job `pod-scripts` (free; needs Linux and Docker) runs the serving pod's `serve_bootstrap` and `serve_engine` as root with the pod's real uids (loomproxy, loomengine) in a throwaway container, with stand-ins for the proxy, engine and GPU. It sets `LOOM_TEST_REQUIRE_DOCKER=1`, so a missing Docker fails it:
```
uv run pytest -q -m podroot services/poolmgr/tests/test_poolmgr_scripts_pod_root.py
```

## Job `pod-client-env`

Job `pod-client-env` (needs the network) rebuilds the GPU hosts' client environment from `uv.lock` as RunPod and AWS hosts install it, and runs every task of every eval suite at 2 items against the mock backend:
```
uv run pytest -m network -q -s bench/tests/deps
```

## Workflow `images`

Workflow `images` (`.github/workflows/images.yml`, not part of `ci`, manual dispatch only) builds the arm64 images, pushes them to ECR and uploads the release to the releases bucket, using AWS credentials from OIDC (environment `platform-images`, `main` only). Who may dispatch it: `CLAUDE.md`, "Merging into `main`".

## Flaky tests

- On PRs, the test files the PR adds or changes (under `bench/tests` and `services/*/tests`) run 20 times. That is 10 parallel jobs `flake-session (1..10)`. Each job runs pytest twice with `--count 2 --repeat-scope session` (pytest-repeat; `podroot` tests included, `network` and `acceptance` not): first every test but `perf`, with `-n auto` under CPU load and a 7-minute limit, then the `perf` tests alone (`-n 0`, no load) with a 4-minute limit. Separate sessions are needed because pytest-repeat's copies share module-scoped fixtures. A failing test does not fail a session job. A run that hits its limit does, after both runs and the upload (split the PR or add sessions, never fewer runs), and so does a pytest exit other than 0, 1 or 5; a failed `--collect-only` (it writes the job's lists of selected and excluded tests) fails it before either run starts. The job's own 18-minute limit fails it too, and a job cancelled at that limit uploads nothing. Job `flake-check` then runs `scripts/flaky_report.py --repeat-count 2 --expect-runs 20 --require-pass` over all their JUnit files and test lists. It fails if any run of a test failed (flaky, or failing every time); if a test ran fewer than 20 times (a skip is not a run; a selected test that no JUnit file holds ran 0 times); if no test in scope ran (also when every changed test is `network` or `acceptance`); if the sessions' test lists differ, a test in the JUnit files is in none of them, or a file cannot be read; if fewer than 10 JUnit files, perf JUnit files or selected-test lists reached it; or if a session job failed. The report lists `network` and `acceptance` tests as not flake-checked. `flake-session` and `flake-check` are skipped when no test file changed.
- Workflow `flake-hunt` (`.github/workflows/flake-hunt.yml`, Mondays, or run it by hand) runs the full suite 3 times in shuffled order, and after each of them the `perf` tests alone, not shuffled. It adds pytest-randomly with `uv run --with`. It keeps its report in one open issue, found by the label `flaky-tests` and the exact title "Flaky tests (weekly flake hunt)". It opens or rewrites that issue when a test had mixed results or a `perf` test failed; otherwise it only comments on the issue, if one is open.
