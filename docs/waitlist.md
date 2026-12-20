# Waitlist (dropped)

The waitlist was dropped (the owner's decision, 2026-12-20), together with the results
site it was part of ([site.md](site.md)). There is no waitlist form, no backend and no
signups to count.

The bench test `test_repo_waitlist_doc_has_an_empty_table`
(`bench/tests/site/test_site_waitlist.py`) still reads this file: it looks for the words
"No waitlist backend is live yet" and the empty table below. Both stay because that test
reads them; they are not a plan. Whether the leftover waitlist code (and this test) is
removed is not decided yet (an open question to the owner).

| Date | Count | Source |
|---|---|---|
