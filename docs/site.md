# Results site (dropped)

**Not published, and out of scope (the owner's decision, 2026-12-20).** The static
results site was built and tested in Phase 0 but never published, and it will not be.
Its waitlist form was dropped with it ([waitlist.md](waitlist.md)). Benchmark results
are in [benchmark-lab.md](benchmark-lab.md) and the reports under `reports/`; the product
site is the web app in `apps/web`.

This page says what the code that still sits in the repository does. Whether that code
is removed is not decided yet (an open question to the owner). Nothing below is a plan to
publish.

## What is still in the repository

| Path | What it is |
|---|---|
| `bench/src/loom_bench/site/` | The builder: `export_snapshot`, `build_site`, `load_snapshot`, the page templates, and the waitlist helpers `waitlist_count` and `record_count` |
| `bench` CLI: `bench site export`, `bench site build`, `bench waitlist count` | The commands that drive it |
| `site/config.yaml`, `site/data/` | The builder's settings (its `waitlist` block has `action_url: null`; `publish.experiments` is empty) and the last snapshot it exported (2026-12-06), which holds no results (no experiments, `run_count` 0) but does carry price tables: competitors' public list prices (`competitiveness.json`, checked 2026-10-04), cloud instance prices (`prices.json`, checked 2026-11-03), the platform's own per-token prices (also in `competitiveness.json`) and the model registry entries (`models/`) |
| `.github/workflows/site.yml` | Builds the site on pushes to `main` that touch the site or report code, or when run by hand; its deploy job runs only if the repository variable `LOOM_PAGES_ENABLED` is `true`, which is not set (`gh variable list`, 2026-12-20) |
| `waitlist_signups` table, `add_waitlist_signup` | The bench results store's table and helper for signups; nothing writes to it |
| `bench/tests/site/` | The builder's tests |

## What the builder did

It exported a snapshot of chosen experiments from the bench results store to JSON
(`site/data/`), then rendered static HTML from it (`site/_build/`, gitignored): an index,
one page per model, a methodology page, a pricing page and a harness page. The
experiments were pinned by full id in `site/config.yaml`; `bench site build
--require-pinned` refused any other snapshot. With nothing pinned the build said there
were no results.

A local build is still possible and stays on the machine:

```bash
uv run bench site export -e <experiment id> --out /tmp/site-data
uv run bench site build --data /tmp/site-data --out /tmp/site-build
```

## Publishing results after runs

None: publishing was dropped with the site (the owner's decision, 2026-12-20). Results
are written up in [benchmark-lab.md](benchmark-lab.md).

## Deployment

None. GitHub Pages is not enabled on the repository (its Pages API answers 404,
2026-12-20) and `LOOM_PAGES_ENABLED` is not set, so the workflow's deploy job is skipped.
Removing the workflow and the builder is not decided yet (an open question to the owner).

## Waitlist endpoint

None. The waitlist was dropped (the owner's decision, 2026-12-20; [waitlist.md](waitlist.md)).
