+++
id = "partial-results"
title = "Implement and test Partial_Results"
bucket = "now"
rank = 13
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Partial_Results` passes in CI"
milestone = ["minimal"]
depends_on = ["use-trlc-api"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Partial_Results` (Must):

> If TRLC reports errors, the application shall still show the diagnostics and shall not crash.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Partial_Results` passes in CI.
