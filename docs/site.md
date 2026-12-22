# Results site (removed)

The static results site was built in Phase 0, never published, and dropped on
2026-12-20 (the owner's decision); its waitlist form went with it
([waitlist.md](waitlist.md)). The builder (`bench/src/loom_bench/site/`), its commands
(`bench site export`, `bench site build`), its tests and `.github/workflows/site.yml` were
removed afterwards, in the change that cut this page down.

What remains: the snapshot directory `site/data/` (the last export, 2026-12-06, with no
results) and the settings file `site/config.yaml` are still in the repository; nothing
reads them. Benchmark reports are made with `bench report` ([benchmark-lab.md](benchmark-lab.md)).

## Publishing results after runs

None: publishing was dropped with the site. Results are written up in
[benchmark-lab.md](benchmark-lab.md) and the reports under `reports/`.

## Deployment

None. GitHub Pages was not enabled on the repository (its Pages API answered 404,
2026-12-20), and the workflow that built the site is removed.

## Waitlist endpoint

None. The waitlist was dropped too ([waitlist.md](waitlist.md)).
