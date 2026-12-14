+++
id = "merge-gate"
title = "Implement and verify Merge_Gate"
bucket = "now"
rank = 4
filed = 2026-12-14
gate = "a commit made directly on master was seen to be refused, and a merge bringing in one failing commit was seen not to complete"
milestone = ["minimal"]
depends_on = ["test-every-master-commit", "run-ci-locally"]

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md", "docs/process/activity-diagrams.md"]
+++

Implement and verify `TRLC_GUI.Merge_Gate` (Must), from `requirements/process.trlc`:

> Changes shall reach the master branch only through a merge from another branch, a commit made directly on master shall be refused, and a merge into master shall complete only when the CI runs of the merged result and of every commit it brings onto master have passed.

Why: A check that runs after a commit lands can only report a broken master, not prevent it. Checking before the merge keeps every commit on master working, and refusing direct commits leaves the merge as the only way in.

A development process requirement, derived from Continuous_Integration and Test_Every_Master_Commit. Activity diagram 1 in `docs/process/activity-diagrams.md` shows the flow.

Not implemented yet. continuous-integration added the `prepare-commit-msg` hook and `.githooks/ci-gate`, which already check the merge result and stop a failing merge. test-every-master-commit added the checks and notes for each commit a merge brings in, but a failing one only gives a warning. This item adds the rest: `ci-gate` stops the merge when a brought-in commit failed, it refuses a commit on master unless it concludes a merge (MERGE_HEAD exists), and `branch.master.mergeOptions --no-ff` makes every merge into master create a merge commit, so the hook always runs. `--no-verify` doesn't skip `prepare-commit-msg`, but a clone without `core.hooksPath` has no hooks; a hosted merge gate closes that later.

Once this lands, work on this repository happens on branches and reaches master through `git merge`.

Verification method from the test plan, section 5: Inspection and Demonstration. Done when the gate has been seen to hold.
