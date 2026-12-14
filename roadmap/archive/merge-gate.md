+++
id = "merge-gate"
title = "Implement and verify Merge_Gate"
filed = 2026-12-14
gate = "a commit made directly on master was seen to be refused, and a merge bringing in one failing commit was seen not to complete"
milestone = ["minimal"]
depends_on = ["test-every-master-commit", "run-ci-locally"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch merge-gate"
reason = "changed"

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md", "docs/process/activity-diagrams.md"]
+++

Implement and verify `TRLC_GUI.Merge_Gate` (Must), from `requirements/process.trlc`:

> Changes shall reach the master branch only through a merge from another branch, a commit made directly on master shall be refused, and a merge into master shall complete only when the CI runs of the merged result and of every commit it brings onto master have passed.

Why: A check that runs after a commit lands can only report a broken master, not prevent it. Checking before the merge keeps every commit on master working, and refusing direct commits leaves the merge as the only way in.

A development process requirement, derived from Continuous_Integration and Test_Every_Master_Commit. Activity diagram 1 in `docs/process/activity-diagrams.md` shows the flow.

`.githooks/ci-gate`, run by `prepare-commit-msg`, refuses a commit on master unless it concludes a merge (MERGE_HEAD exists), and stops a merge when the merge result or any commit it brings onto master failed its CI run. `scripts/setup-hooks` sets `core.hooksPath` and `branch.master.mergeOptions --no-ff` in a clone, so every merge into master makes a merge commit and the hook runs.

A `reference-transaction` hook was added beyond the plan: `prepare-commit-msg` never sees a fast-forward, `git reset`, `git branch -f` or `git update-ref`, so the hook guards master's ref itself and lets it move forward only to a merge commit whose tree `ci-gate` just passed. Moving master back to an ancestor is allowed. Git updates the index and working tree before the ref, so a refused move can leave the other commit's files behind; the refusal points at `git reset --merge`, which puts them back and keeps unstaged changes. `--no-verify` skips neither hook, but a clone without `scripts/setup-hooks` has none, and `git -c core.hooksPath= ...` turns them off for one command; a hosted merge gate closes that later.

Once this lands, work on this repository happens on branches and reaches master through `git merge`.

Verification method from the test plan, section 5: Inspection and Demonstration. Done when the gate has been seen to hold.

**2026-12-14: shipped in branch merge-gate, changed from the plan.** Shipped as planned, plus a reference-transaction hook the plan didn't have: prepare-commit-msg never runs for a fast-forward, git reset, git branch -f or git update-ref, so without it master could still move past the gate.

Demonstrated on 2026-12-14 in a throwaway clone after scripts/setup-hooks. A commit on master was refused, also with --no-verify and with --amend, and so was a cherry-pick. A merge whose result passed but which brought in a commit adding a failing test was stopped, naming that commit; the same change squashed into one passing commit merged. A plain git merge of a one-commit branch made a merge commit. A fast-forward merge, git reset --hard, git update-ref and git branch -f that would move master forward were all refused, master unchanged; after the refused fast-forward, git reset --merge removed its files and kept an unrelated unstaged change. Moving master back to its parent was allowed. A merge that stopped on a conflict, concluded with git commit, passed both hooks and was noted.
