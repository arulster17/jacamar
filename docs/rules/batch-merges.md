# Batch merges: the procedure

`main`'s branch protection requires a PR to be up to date with `main` before it merges, so each merge puts every other open PR behind, and each then needs a new full CI run. A batch merges several ready PRs with one CI run. The short rule and the standing yes to merge are in `CLAUDE.md` ("Batch merges" and "Merging into `main`"). This file is the procedure. `scripts/batch_merge_check.py` and its output cite the step numbers and the letters (a) to (f) below, so keep them.

## The steps

### Step 1. Which PRs may join

- A PR may join a batch when, on its own final commit, CI is green and a fresh review has no finding open. It need not be up to date with `main`.
- Its base branch must be `main` (not another PR's branch, whose own commits would come along unreviewed), and it must not be a draft.
- It must already have every yes it needs on its own: a batch changes how PRs are merged, never who must approve them, and grants no permission to merge.
- A PR leaves the batch when its head moves after that green CI and review. It needs CI and a fresh review on its new head first. Three exceptions (`CLAUDE.md`, "Merging into `main`"), each with CI green on the new head, which the batch PR lists:
  - a move that holds only wording-nit fixes needs no new review;
  - a move that holds only fixes of findings, not all of them wording nits, needs each fix that is not a wording nit checked once by a reviewer that did not write it. A problem found by that check is a new finding;
  - a move that only takes in the newest `main`, with no conflict and no other change, needs no new review when the new `main` changed none of the files the PR changes. When it changed some of them, a reviewer that did not write the PR checks those files only (a check of the overlap, not a new full review). A problem found by that check is a finding.
- A PR also leaves the batch when a later review of its listed head has a finding open, even before any fix is pushed.

### Step 2. The batch branch

- The batch branch is made from the current `origin/main` and holds only `git merge --no-ff <sha>` commits, one per PR, in PR-number order, each of the full SHA listed for that PR in step 3 (never of the branch name, which may have moved). Nothing else is committed on it.
- A PR that conflicts (with `main` or with a PR merged before it in the batch) leaves the batch: it is updated on its own branch, with its own CI and review again. No conflict is resolved on the batch branch.

### Step 3. The batch PR

- One PR for the batch lists every PR in it, each with the full SHA of the head commit that had the green CI and the fresh review (or, under step 1's exceptions, the new head that had green CI and, where step 1 asks for it, the check of the fix or of the overlap).
- Full CI runs on it, and branch protection requires it to be up to date with `main`. If `main` moves first, the batch branch is made again from the new `origin/main` by step 2 (never updated with a merge of `main`), and CI runs again.

### Step 4. The pre-merge check

The pre-merge check runs after CI is green on the batch head and immediately before step 5's `gh pr merge`; if any part of it fails, nothing is merged. It starts with `git fetch origin`, names the full SHA of the batch head it checked (`<head>` below, the batch PR's head on GitHub at that moment, on which CI must be green), and its commands and output go in the batch PR. Its git commands are written for Git Bash ((a) pipes to `head`); the script (below, after (f)) runs them as argument lists.

- (a) The first-parent line starts at the current `origin/main`: `git rev-parse "$(git rev-list --first-parent --reverse origin/main..<head> | head -1)^1"` prints the same SHA as `git rev-parse origin/main` (it errors if the line is empty). A batch branch made from an older `main`, or updated with a merge of `main` with the batch as that merge's first parent, fails (a); merged the other way round (`main` as first parent, the old batch head as second), it fails (c).
- (b) The commits between `origin/main` and the batch head on the first-parent line are only merge commits of two parents: `git rev-list --first-parent --max-parents=1 origin/main..<head>` and `git rev-list --first-parent --min-parents=3 origin/main..<head>` print nothing.
- (c) The second parents are exactly the listed SHAs, one merge each, in PR-number order: `git log --first-parent --format='%H %P' origin/main..<head>` prints each merge with its two parents, newest first, and its third column holds every listed SHA once and nothing else (a listed member missing from the branch, or an extra merge, fails); read oldest to newest (from the last line up), that column holds the listed SHAs in ascending PR-number order (step 2), so a batch that merges a higher-numbered member before a lower one fails.
- (d) Each merge's tree is what a clean merge of its two parents gives: `git merge-tree --write-tree <merge>^1 <merge>^2` exits 0 and prints the same tree id as `git rev-parse '<merge>^{tree}'` (`--write-tree` needs git 2.38 or later).
- (e) Each member PR is open, not a draft, based on `main`, and its head on GitHub is still its listed SHA: `gh pr view <n> --json headRefOid,state,baseRefName,isDraft --template '{{.headRefOid}} {{.state}} {{.baseRefName}} {{.isDraft}}'` prints `<listed SHA> OPEN main false` (the same in Git Bash and PowerShell 5.1). A member that fails this (a new push after a finding, a force-push, a close, a draft, another base) leaves the batch (step 1), and the batch is built again by step 2.
- (f) No review finding is open on any member's listed SHA. This one is a judgement, not a command's output: the operator states it in the batch PR member by member. A member with a finding open, with no green CI run on its listed SHA, or without a yes it needs, leaves the batch (step 1), and the batch is built again by step 2. The statement names, for each member:
  - the review that cleared that SHA and any later review of it. For a listed SHA that only fixed findings after its review: the review of the SHA before the fix, each finding and its fix, and, for each finding that is not a wording nit, the check of that fix. For a listed SHA that only took in the newest `main` after its review: the review of the SHA before that, and either that the new `main` changed none of the files the PR changes, or the check of those it changed;
  - the CI run that was green on that SHA (steps 1 and 3);
  - whether the member needs the owner's own yes (the list in `CLAUDE.md`, "Merging into `main`") and, if it does, that yes with its date (step 1).

The script is the check for (a) to (e):

- The operator runs `uv run python scripts/batch_merge_check.py --batch <N> --member <n>=<listed full SHA>` (one `--member` per PR, copied from the batch PR's list of step 3: one for each PR listed there and no others) and puts its whole output in the batch PR.
- It runs the fetch, reads `<head>` from GitHub and runs (a) to (e). Its docstring says how it differs from the commands above.
- It also fails (exit 1) when the batch PR is not open, is a draft or is not based on `main`, or when `<head>` is not a full 40-hex SHA or not a commit in the local checkout after the fetch.
- A batch is merged only when the script exits 0 on the head that is merged (the `<head>` its output names); exit 1 (a check failed) or 2 (a usage or tool error) means nothing is merged.
- (f) stays the operator's stated judgement: the script prints one line per member for it and checks nothing of it.
- The script does not read the batch PR's list or its CI either: it prints a line where the operator states that the `--member` arguments are that list, and a line where the operator names the CI run green on `<head>`, and checks nothing of them.
- Its tests are `services/devstack/tests/test_devstack_ci_batch_merge_check.py`.

### Step 5. The merge, and the read after it

It is merged with a merge commit of exactly that head, never squash or rebase: `gh pr merge <N> --merge --match-head-commit <head>` (GitHub refuses the merge if the PR's head is no longer `<head>`). If the batch head moves after the check (a rebuild by step 3, or any push), CI and the check are done again on the new head first.

GitHub's docs page "Pull request merges" (https://docs.github.com/en/pull-requests/reference/pull-request-merges, formerly "About pull request merges"), under "Indirect merges", says: "A pull request can be marked as merged if its head branch commits become reachable from the base branch outside that pull request." It does not say that a PR is always marked so, or that a PR whose head commits are not in its base stays open.

Afterwards the operator reads each member again with (e)'s command. A member that did not change between the check and the merge is expected to print `<listed SHA> MERGED main false` once the batch puts its head commits in `main`. Four changes in that short time are named below; that they are the only ones is not confirmed.

- Its head moved: the listed SHA is in `main`, but the PR's newer head commits are not reachable from `main`, so it is expected to stay open (not confirmed). It goes on as an ordinary PR, with its own CI and review.
- Its base branch was changed: its commits are in `main`, and it is expected to stay open against the other base and to show as merged only once its head commits reach that base (not confirmed).
- It was closed: its listed SHA is in `main`; what GitHub shows for it (closed, or merged) is not confirmed, because that page says nothing about closed PRs.
- It was made a draft (which (e) also checks): its listed SHA is in `main`; what GitHub shows for it is not confirmed.

What the operator does then:

- For a member with one of these four changes, whatever GitHub shows for it, or one that does not read as merged for any other reason, the operator tells the owner in the after-merge note, and says in a comment on that PR, that its listed SHA went into `main` with batch PR #N. For a member whose head moved, both also say that only the listed SHA is in `main` and that its newer commits go on as an ordinary PR.
- The read shows such a change as a head other than the listed SHA, a base other than `main`, `true` for draft, or the state `CLOSED`; a member closed in that time that reads `<listed SHA> MERGED main false` cannot be told apart from an unchanged one by this read.
- A review finding on a member's listed SHA may be raised in that time or after the merge. If the operator sees it before the merge, nothing is merged and the member leaves the batch (step 1). If it is seen after the merge, the code is already in `main`: the operator tells the owner at once, and the finding is closed by an ordinary PR (a fix, or a revert of that member's merge) with its own CI, review and yes where one is needed; it is never left open because the member was already merged.

### Step 6. If the batch's run fails

Find the cause, drop the PR that caused it, and build a new batch. Never re-run until it passes (`CLAUDE.md`, "Checks CI runs").

### Step 7. What a batch does not do

`images`, `terraform apply`, deploys and paid runs keep their own yes; merging a batch builds and deploys nothing.

## A batch and the standing yes to merge

- A batch may be merged under the standing yes (`CLAUDE.md`, "Merging into `main`"), each checked by the script as step 4 says.
- A member qualifies when its own final commit is green and reviewed as step 1 says, and the batch PR is up to date with `main` and green. The operator merges such a batch without asking and tells the owner what merged.
- A member that needs the owner's own yes (the list in `CLAUDE.md`, "Merging into `main`") still needs it before it joins.
- This yes covers nothing else.
- The combined change of a batch gets CI and the pre-merge check (step 4), but no review of its own: each member was reviewed alone.
