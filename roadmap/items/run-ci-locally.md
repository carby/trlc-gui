+++
id = "run-ci-locally"
title = "Implement and verify Run_CI_Locally"
bucket = "now"
rank = 2
filed = 2026-12-14
gate = "one command runs every automated test and CI check locally, the CI job calls that same command, and a local run was seen to give the same result as CI"
milestone = ["minimal"]
depends_on = ["continuous-integration"]

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

Implement and verify `TRLC_GUI.Run_CI_Locally` (Must), from `requirements/process.trlc`:

> A developer shall be able to run every automated test, and every other check that the CI job runs, on their own machine with a single command that needs nothing from the CI service, and the CI job shall run its checks through that same command.

Why: A failure should be found and fixed before pushing, not by waiting for CI, so no test may depend on the CI environment. Running the same command in both places keeps the local checks and the CI checks from drifting apart.

A development process requirement, derived from Continuous_Integration. It is easiest to build together with continuous-integration: write the command first, then make the CI job a thin wrapper that calls it. Which form the command takes (a script, a uv entry point or a task runner) is still to be chosen; whatever it is, it must not add a runtime dependency (Minimal_Dependencies).

Not implemented yet. Verification method from the test plan, section 5: Inspection and Demonstration. Done when the CI configuration only calls the command, and a local run and a CI run of the same commit were seen to agree, both passing and both failing.
