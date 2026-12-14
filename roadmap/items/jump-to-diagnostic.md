+++
id = "jump-to-diagnostic"
title = "Implement and test Jump_To_Diagnostic"
bucket = "next"
rank = 15
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Jump_To_Diagnostic` passes in CI"
depends_on = ["show-diagnostics", "search"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Jump_To_Diagnostic` (Could):

> When the user selects a diagnostic that belongs to a record, the application shall select that record, and shall first clear the search if the search hides that record.

Why: Saves searching for the record a warning is about.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Jump_To_Diagnostic` passes in CI.
