+++
id = "checks-not-run"
title = "Implement and test Checks_Not_Run"
bucket = "now"
rank = 22
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Checks_Not_Run` passes in CI"
milestone = ["minimal"]
depends_on = ["show-diagnostics"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Checks_Not_Run` (Must):

> When TRLC skips the user-defined checks because of an error in the model, in a requirement file or in a reference, the application shall clearly state that the checks were not run and name the error that caused it.

Why: TRLC runs no checks at all if any such error exists, so an absence of check messages would otherwise look like every record passed.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Checks_Not_Run` passes in CI. The test project `model_error` exists, with an error in the `.rsl` (test plan, section 6), and its tests use it.
