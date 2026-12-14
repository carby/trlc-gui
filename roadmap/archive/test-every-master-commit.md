+++
id = "test-every-master-commit"
title = "Implement and verify Test_Every_Master_Commit"
filed = 2026-12-14
gate = "a merge that brings two commits onto master was seen to give each of them, and the merge commit, a full test run, with its result recorded in that commit's git note"
milestone = ["minimal"]
depends_on = ["continuous-integration", "run-ci-locally"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch test-every-master-commit"

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

Implement and verify `TRLC_GUI.Test_Every_Master_Commit` (Must), from `requirements/process.trlc`:

> Every commit that lands on the master branch, whether committed directly or merged, shall have the full automated test suite run on that exact commit, and the result shall be recorded against the commit.

Why: Checking only the newest commit, as hosted CI often does for a push of several commits, lets a broken commit hide behind its fix. Testing every commit keeps every point in master's history working, which git bisect and reverting a single commit rely on.

A development process requirement, derived from Continuous_Integration. It adds three things to that one: the run is on that exact commit, it is the full suite (UI and system tests run under `xvfb-run` where there is no display, never skipped), and its result is kept. A merge commit counts as its own commit, since the merged result can fail when neither parent does.

`.githooks/ci-gate`, run by `prepare-commit-msg`, lists the commits a merge brings onto master (`git rev-list --reverse MERGE_HEAD ^HEAD`) and checks each one that has no CI note yet, oldest first, in a clean worktree at exactly that commit, using that commit's own `scripts/check`. Then it checks the merge result. Each result is recorded as a git note under `refs/notes/ci`: `result: pass` or `fail`, the failed steps, and the time. The merge result is checked before the merge commit exists, so `.githooks/ci-note-merge`, run by `post-merge` and `post-commit`, puts its note on the merge commit once its tree matches the one that passed. `git log --notes=ci` shows them. A commit with a note isn't checked again, so retrying a merge only checks what's new. A failing brought-in commit only gives a warning: stopping the merge for it is merge-gate's part.

Verification method from the test plan, section 5: Inspection and Demonstration. Done when the gate has been seen to hold.

**2026-12-14: shipped in branch test-every-master-commit.** Demonstrated on 2026-12-14 in a throwaway clone with the hooks enabled. Merging a branch with two passing commits ran a full check of each commit in its own worktree and then of the merge result, and left a pass note on both commits and on the merge commit. A branch whose commit added a failing test was stopped (merge result failed) with that commit noted as failed; after a fix commit, the retried merge skipped the already-noted commit, checked only the fix, warned about the failed commit, and noted the merge commit. A merge that stopped on a conflict and was concluded with git commit got the same checks and notes. No temporary worktree or pending result was left behind.
