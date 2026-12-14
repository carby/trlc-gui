+++
id = "record-checks-stopped"
title = "Implement and test Record_Checks_Stopped"
bucket = "next"
rank = 11
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Record_Checks_Stopped` passes in CI"
depends_on = ["show-diagnostics"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Record_Checks_Stopped` (Should):

> When a fatal check fails for a record, or a check on it evaluates to null, the application shall indicate on that record that its remaining checks were not run.

Why: TRLC stops checking a record at that point, so the record may have further problems that are not reported.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Record_Checks_Stopped` passes in CI. The test project `check_results` has a failing fatal check and a check that evaluates to null (test plan, section 6), and its tests use it.
