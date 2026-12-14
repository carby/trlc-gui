+++
id = "unattached-diagnostics"
title = "Implement and test Unattached_Diagnostics"
bucket = "now"
rank = 21
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Unattached_Diagnostics` passes in CI"
milestone = ["minimal"]
depends_on = ["show-diagnostics"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Unattached_Diagnostics` (Must):

> The application shall show diagnostics that do not belong to any record, such as syntax errors outside a record and errors in .rsl files, and shall mark them as not tied to a record.

Why: TRLC attaches a diagnostic only to a file location, so some diagnostics have no record; they must still be visible, and often explain why records are missing.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Unattached_Diagnostics` passes in CI. The test project `parse_errors` has an error in a section header between records (test plan, section 6), and its tests use it.
