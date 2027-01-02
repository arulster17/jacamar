# Decisions: the service and what the public sees

The live service, its AWS box and bill, customer prices, the name and the site. Older decisions on this topic are still in [PLAN.md](../PLAN.md), "Decisions so far". The form of an entry is in the [README](README.md).

## 2027-01-01: In mode m3 the RunPod key is in a file for C18's late read only

- **State:** in force, from the first release built from `main` with this change.
- **Owner's words** (typed, whole): "build it now sure", to the plan for C18. How the late read gets the key was a question in that plan; the file was the operator's pick.
- **What it does** (the operator's wording): in mode m3 `loom-deploy` places the serving RunPod key in a file for the one command `c18-late`, and removes it after.
- **Why** (the operator's wording): the other way was to switch the box to an M4 mode for the read, and in that mode a request can start a paid pod.
- **Rule lives in:** M4 spec section 7, "The late re-read's key"; `docs/security.md`, "Secrets as files"; `late_key_file` in `deploy.py`.
- **Replaces:** for that one command, the rule that no container holds the serving RunPod key in mode m3.

## 2027-01-01: A change to the live box needs the owner's yes; a read-only look does not

- **State:** in force, but `docs/runbook-platform.md` (the paragraph on a full root disk, about lines 389-390) still asks for the owner's yes before any box action, with no exception for a read-only command. That line is to be fixed with the runbooks' clean-up.
- **Owner's words** (typed, answer 4 of a longer message, whole): "4) im fine with read only looks and my approval needed for write". The question: must the operator ask before anything is done on the live box, even a read-only command?
- **Why** (the operator's wording, shown with the question): a read-only command changes nothing.
- **Rule lives in:** `CLAUDE.md`, "Merging into `main`".
- **Replaces:** for a read-only look, that runbook line. Nothing else on record.
