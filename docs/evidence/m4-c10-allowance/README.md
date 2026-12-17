# Evidence for the C10 pod-hop allowance (10 ms to 20 ms)

Byte-exact copies of files from the operator's folder, put here by the user's note of
2026-12-14T21:10:46.220Z, item 4: "Put the evidence in the repo: the f6ed82b and ac675c6
8B reports and pod_hop.py, so the figures can be reproduced." Item 4 names only those three
files. The 70B attempt 2's report was added by the operator, for item 5's "add the 70B's
three when they exist" (the same note, `user.txt` line 527). The three reports are copied
as they are, with pod ids, pod IPs, the serving account's balances and RunPod's per-hour
billing records, and the box's and the operator EC2's IPs (already public or on `main`), by
the user's yes of 2026-12-15T17:12:02.092Z (`user.txt` line 608): "2. Yes: push the three
reports as they are." The section they back:
[phase1-m4-acceptance.md](../../phase1-m4-acceptance.md), "Why the C10 pod-hop allowance
moved from 10 ms to 20 ms"; full detail in [phase1-m4-spec.md](../../phase1-m4-spec.md)
§9 item 30.

| File here | Copied from (operator folder `m4ops/`) |
|---|---|
| `f6ed82b-8b-1-m4-8b.json` | `m4-f6ed82b/evidence/8b-1/m4-8b.json` (the f6ed82b 8B, 2026-12-13/14, C10 FAIL) |
| `ac675c6-8b-1-m4-8b.json` | `m4-ac675c6/evidence/8b-1/m4-8b.json` (the ac675c6 8B, 2026-12-14, before its C18 look) |
| `ac675c6-70b-2-m4-70b.json` | `m4-ac675c6-70b/evidence/70b-2/m4-70b.json` (the 70B attempt 2, 2026-12-15, C10 FAIL; before its C18 look) |
| `pod_hop.py.txt` | `m4-next-notes-ab/pod_hop.py` (stored as `.txt` so the repo's linters skip it) |

The sha256 of each is in `SHA256SUMS` (`sha256sum -c SHA256SUMS`). `.gitattributes` turns
off line-ending conversion here, so a checkout keeps the bytes. To print a report's figures:
`python pod_hop.py.txt <report>.json` (read-only; its "miss" line uses 10 ms).
It prints, for that one report: its RTT term, rule (a)'s bound, the bare estimate, the three
per-repetition pod-hop figures (numbered 0 to 2) as in the record's table, the user's
15-or-20 test, the run figure as in the table with its miss against 10 ms, and noise figures
and a D' interval for that report's own three repetitions (its "sd/sqrt(3)" is one report's,
not the derivation's 5.726 ms). It does not compute the derivation over the six 8B
repetitions (their mean 10.886 ms, the standard error 5.726 ms or the estimates), which the
record's method line recomputes from the table's six 8B figures.
