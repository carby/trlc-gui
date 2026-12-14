+++
id = "diagnostic-counts-in-list"
title = "Implement and test Diagnostic_Counts_In_List"
bucket = "next"
rank = 12
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List` passes in CI"
depends_on = ["record-list", "show-diagnostics"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Diagnostic_Counts_In_List` (Should):

> The record list shall show, next to each record, the number of errors and the number of warnings that belong to that record, and shall show nothing for a record that has none.

Why: Lets the user see which records need attention while browsing, without switching to the diagnostics view.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List` passes in CI.
