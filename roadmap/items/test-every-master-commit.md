+++
id = "test-every-master-commit"
title = "Implement and verify Test_Every_Master_Commit"
bucket = "now"
rank = 3
filed = 2026-12-14
gate = "two commits pushed to master at once, and a merge, were each seen to get a full test run with its result recorded against that commit"
milestone = ["minimal"]
depends_on = ["continuous-integration", "run-ci-locally"]

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

Implement and verify `TRLC_GUI.Test_Every_Master_Commit` (Must), from `requirements/process.trlc`:

> Every commit that lands on the master branch, whether committed directly or merged, shall have the full automated test suite run on that exact commit, and the result shall be recorded against the commit.

Why: CI usually tests only the newest commit of a push, so a broken commit pushed together with its fix goes unnoticed. Testing every commit keeps every point in master's history working, which git bisect and reverting a single commit rely on.

A development process requirement, derived from Continuous_Integration. It goes further than that one: Continuous_Integration checks each push, this checks each commit in it, and the full suite, UI and system tests included. A merge commit counts as its own commit, since the merged result can fail when neither parent does.

Not implemented yet. The likely shape is a CI job that walks every commit in the pushed range and runs the Run_CI_Locally command on each, recording a status per commit. How the result is recorded depends on the CI host, which is still to be chosen.

Verification method from the test plan, section 5: Inspection and Demonstration. Done when the gate has been seen to hold.
