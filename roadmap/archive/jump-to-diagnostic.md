+++
id = "jump-to-diagnostic"
title = "Implement and test Jump_To_Diagnostic"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Jump_To_Diagnostic` passes in CI"
depends_on = ["show-diagnostics", "search"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch jump-to-diagnostic"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Jump_To_Diagnostic` (Could):

> When the user selects a diagnostic that belongs to a record, the application shall select that record, and shall first clear the search if the search hides that record.

Why: Saves searching for the record a warning is about.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Jump_To_Diagnostic` passes in CI.

**2026-12-15: shipped in branch jump-to-diagnostic.** DiagnosticsPane(parent, on_select) keeps {row id: Diagnostic} and calls on_select(diagnostic) for a diagnostic's row or any of its explanation rows. App.on_diagnostic_selected() calls show_record(record, clear_search=True) for a diagnostic of a record, and does nothing for one of no record; the focus stays in the diagnostics. show_record(fqn, clear_search) now has its designed signature: a hidden record with clear_search clears the search, then selects the row. Search was done first on its own branch, by the user's choice, since this item depended on it. Architecture review: one must-fix, applied: a jump to the record already shown while the search hid it returned at the first check; that check now lets such a jump clear the search and select the row without showing the details again, and activity diagram 5 shows it. Seen to fail on 2026-12-15: no clear, always clear, no select after clearing, a diagnostic of no record jumping, the pane not wired, explanation rows ignored, rows not reset, no default on_select, the old first check, the details shown again. Not caught: re-selecting a row already selected on every jump, which changes nothing.
