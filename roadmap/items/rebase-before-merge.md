+++
id = "rebase-before-merge"
title = "Implement and verify Rebase_Before_Merge"
bucket = "now"
rank = 2
filed = 2026-12-17
gate = "a merge of a branch based on an older master was seen to rebase the branch, run the CI run on each rebased commit and complete, and a merge whose rebase conflicts was seen not to complete, with the branch unchanged"
depends_on = ["merge-gate-skip-ff-run"]

[refs]
files = ["requirements/process.trlc", ".githooks/ci-gate", ".githooks/reference-transaction", "docs/test-plan.md", "docs/process/activity-diagrams.md"]
+++

Implement and verify `TRLC_GUI.Rebase_Before_Merge` (Must), from `requirements/process.trlc`:

> When the commit at the tip of master is not an ancestor of the tip of the branch being merged into master, the merge gate shall first rebase the branch onto master, so that the branch points at the rebased commits, and shall then run the CI run on every rebased commit before the merge completes. If the rebase stops on a conflict, the merge shall not complete and the branch shall be left as it was.

Why: a branch based on an older master was checked against code master no longer has. Its rebased commits have different trees, so their earlier runs say nothing about them. Today `ci-gate` checks the merge result of an out-of-date branch, but the commits it brings in keep their old notes, which were made against the old master.

Done looks like:

- When the commit at the tip of master isn't an ancestor of the tip of the branch being merged, the merge rebases the branch onto master, moves the branch to the rebased commits, and merges the rebased tip with `--no-ff`. Every rebased commit gets a CI run and a note. The merge result then falls under the fast-forward skip from `merge-gate-skip-ff-run`, so it gets no run of its own.
- A conflict in the rebase stops the merge, leaves master and the branch as they were, and says how to rebase by hand.
- `docs/test-plan.md` and diagram 1 in `docs/process/activity-diagrams.md` describe the rebase.

Open points for the implementation:

- Where the rebase happens. `prepare-commit-msg` runs inside a merge that is already in progress against the old head, so the rebase may need to abort that merge and start a new one, or move to a wrapper command that `scripts/setup-hooks` installs. Rebasing in a separate worktree keeps the developer's working tree out of it.
- What happens when `git merge` names a commit rather than a branch, so there is no branch to move.
- An octopus merge, with more than one head.

Depends on `merge-gate-skip-ff-run`: without the skip, every rebased merge would also run the merge result, a repeat of the tip's run.

Verification method from the test plan, section 5: Inspection and Demonstration, in a throwaway clone.
