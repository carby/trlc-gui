+++
id = "merge-gate-skip-ff-run"
title = "Skip the merge result's run when the merge could fast-forward"
filed = 2026-12-17
gate = "a merge that could have been a fast-forward, of a commit with a passing CI note, was seen to complete without a new run and with that note on its merge commit"
depends_on = ["merge-gate"]
closed = 2026-12-17
outcome = "shipped"
shipped_as = "branch skip-ff-run-hooks"
reason = "changed"

[refs]
files = ["requirements/process.trlc", ".githooks/ci-gate", ".githooks/ci-note-merge", "docs/test-plan.md", "docs/process/activity-diagrams.md"]
+++

Implement and verify the amendment to `TRLC_GUI.Merge_Gate` (Must) and `TRLC_GUI.Test_Every_Master_Commit` (Must), from `requirements/process.trlc`:

> When the commit at the tip of master is an ancestor of the one commit being merged, so that the merge could have been a fast-forward, and that commit already has a passing CI run recorded against it, the merged result shall not be run again: the merge shall complete on that recorded run.

> A merge commit whose tree is the same as that of the one commit it merges, because the commit at the tip of master was an ancestor of that commit, may instead take over the result recorded for that commit.

What is wrong: `.githooks/ci-gate` runs `scripts/check` on every merge result. When master hasn't moved since the branch was checked, that result has exactly the tree of the branch tip, so the run only repeats one that already passed and makes the merge slower for nothing.

Done looks like:

- `ci-gate` sees that the merge has one head, that the commit at the tip of master is an ancestor of it, and that the head has a `result: pass` note in `refs/notes/ci`. It then skips the run of the merge result, says so, and leaves the head's note as the pending result. Any other merge is checked as now. A run by hand doesn't count, only a CI note.
- `ci-note-merge` puts that note on the merge commit, saying it was taken over from the head (for example a `taken from: <commit>` line), so the note shows it wasn't a run of its own.
- `reference-transaction` still lets master move only to the merge commit that the gate passed. Merges stay `--no-ff`.
- `docs/test-plan.md` section on the merge gate and diagram 1 in `docs/process/activity-diagrams.md` describe the skip.

Open point for the implementation: a note made with an older check command than master's current one. The gate already trusts such notes on brought-in commits; decide whether the skip should too, and say so in the docs.

Verification method from the test plan, section 5: Inspection and Demonstration, in a throwaway clone. A merge that could have been a fast-forward, of a tip with a passing note, completes without a new run and its merge commit gets the tip's result; the same merge after master moved on still runs the check; a tip with no note still gets checked.

**2026-12-17: shipped in branch skip-ff-run-hooks, changed from the plan.** Shipped in ci-gate, stricter than the plan in three ways. The skip also needs the merge result to have exactly the head's tree, so a merge changed with --no-commit is still run. It needs the head's note to name the current master's check command, so a note from a branch's own check command or written by hand doesn't skip (from the architecture review; this settles the open point: older check commands are not trusted for the skip). A failing brought-in commit now stops the merge before the merge result is run. The decision comes after the brought-in commits are checked, so a head with no note is run once and that run counts. Demonstrated 2026-12-17 in a throwaway clone with a stub check on master: a head without a note was run once and the merge result not at all, the merge commit's note carrying taken from: <head>; a head with a hand-written pass note without a check command line still got a merge-result run; after master moved on, the merge result was run; a branch whose middle commit failed was refused with no merge-result run.
