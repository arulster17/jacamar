# Waitlist (removed)

The waitlist was dropped on 2026-12-20 (the owner's decision), together with the results
site it was part of ([site.md](site.md)). There is no waitlist form and no backend. Its
code (`add_waitlist_signup`, the `bench waitlist count` command and its tests) were removed
in the change that cut this page down.

What remains: the `waitlist_signups` table in the bench results store, its model
(`bench/src/loom_bench/store/models.py`) and its migration are kept as they are; nothing
writes to the table.
