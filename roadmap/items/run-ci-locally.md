+++
id = "run-ci-locally"
title = "Implement and verify Run_CI_Locally"
bucket = "now"
rank = 2
filed = 2026-12-14
gate = "one command runs every automated test and every other check, the git hooks only call that command, and a run by hand was seen to give the same result as the CI run of the same commit"
milestone = ["minimal"]
depends_on = ["continuous-integration"]

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

Implement and verify `TRLC_GUI.Run_CI_Locally` (Must), from `requirements/process.trlc`:

> A developer shall be able to start every automated test, and every other check that the CI run performs, by hand with a single command that needs nothing from a CI service, and the CI run shall perform its checks through that same command.

Why: A failure should be found and fixed before committing, not after, so no test may depend on the CI environment. One command for both keeps the checks run by hand and the CI run from drifting apart, also once the CI run moves to a hosted service.

A development process requirement, derived from Continuous_Integration. It is easiest to build together with continuous-integration: write the command first, then make the git hooks thin wrappers that call it. While everything is local, this keeps the hooks honest; once a hosted merge gate arrives, it is what stops the hosted checks drifting from the local ones. Which form the command takes (a script, a uv entry point or a task runner) is still to be chosen; whatever it is, it must not add a runtime dependency (Minimal_Dependencies).

Not implemented yet. Verification method from the test plan, section 5: Inspection and Demonstration. Done when the gate has been seen to hold, both for a passing and for a failing commit.
