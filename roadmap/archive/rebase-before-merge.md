+++
id = "rebase-before-merge"
title = "Implement and verify Rebase_Before_Merge"
filed = 2026-12-17
gate = "a merge of a branch based on an older master was seen to rebase the branch, run the CI run on each rebased commit and complete, and a merge whose rebase conflicts was seen not to complete, with the branch unchanged"
depends_on = ["merge-gate-skip-ff-run"]
closed = 2026-12-18
outcome = "shipped"
shipped_as = "branch rebase-before-merge"
reason = "changed"

[refs]
files = ["requirements/process.trlc", "scripts/merge", ".githooks/ci-gate", "docs/test-plan.md", "docs/process/activity-diagrams.md"]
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

**2026-12-18: shipped in branch rebase-before-merge, changed from the plan.** Shipped as scripts/merge <branch> plus a backstop in ci-gate, which settles the open points. A hook runs inside a merge whose heads git already holds, so it can't swap in rebased commits: scripts/merge rebases the branch onto master in a clean detached worktree, moves the branch with a compare-and-swap update-ref, and runs git merge --no-ff refs/heads/<branch>. ci-gate refuses any merge of a head that master's tip isn't an ancestor of, so a plain git merge, a merged commit rather than a branch, and an octopus merge with an out-of-date head are refused and rebased by hand. Beyond the plan, from the DevOps review: the rebase copies no CI notes (notes.rewrite.rebase off), and ci-gate now reuses a brought-in commit's note only if it names the current master's check command, so a note copied by a hand rebase doesn't skip a run; the branch is merged by full ref name so a same-named tag can't win; the rebase ignores rerere, rebase.updateRefs, autosquash and rebase-merges settings; a branch checked out or mid-rebase in another worktree isn't moved. Open for the requirement text: it says the merge gate rebases, and here scripts/merge is the part of the gate that does. Demonstrated 2026-12-18 in a throwaway clone with a stub check on master and notes.rewriteRef=refs/notes/ci: a two-commit branch based on an older master, with a tag of the same name, was rebased, each rebased commit got its own run and note, and the merge completed with no merge-result run, its note taken from the rebased tip; a branch whose rebase conflicted was refused with master and the branch unchanged and no runs; a plain git merge of an out-of-date branch was refused before any run; a hand-rebased commit carrying a copied note was run again; a failing rebased commit stopped the merge; a commit instead of a branch, a dirty tree, running off master, and a branch checked out or mid-rebase in another worktree were each refused.
