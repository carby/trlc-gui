+++
id = "test-every-master-commit"
title = "Implement and verify Test_Every_Master_Commit"
bucket = "now"
rank = 3
filed = 2026-12-14
gate = "a direct commit and a merge on master were each seen to get a full test run, with its result recorded in that commit's git note"
milestone = ["minimal"]
depends_on = ["continuous-integration", "run-ci-locally"]

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

Implement and verify `TRLC_GUI.Test_Every_Master_Commit` (Must), from `requirements/process.trlc`:

> Every commit that lands on the master branch, whether committed directly or merged, shall have the full automated test suite run on that exact commit, and the result shall be recorded against the commit.

Why: Checking only the newest commit, as hosted CI often does for a push of several commits, lets a broken commit hide behind its fix. Testing every commit keeps every point in master's history working, which git bisect and reverting a single commit rely on.

A development process requirement, derived from Continuous_Integration. It adds three things to that one: the run is on that exact commit, it is the full suite (UI and system tests run under `xvfb-run` where there is no display, never skipped), and its result is kept. A merge commit counts as its own commit, since the merged result can fail when neither parent does.

Not implemented yet. Locally, the `post-commit` and `post-merge` hooks from continuous-integration already run once per commit, so every commit gets its own run. Each run records its result with `git notes`, so `git log --notes` shows which commits passed. A hook runs after the commit is made, so it reports a broken commit but can't stop it; that is for the later merge gate.

Verification method from the test plan, section 5: Inspection and Demonstration. Done when the gate has been seen to hold.
