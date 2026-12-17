+++
id = "diagnostic-counts-in-list"
title = "Implement and test Diagnostic_Counts_In_List"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List` passes in CI"
depends_on = ["record-list", "show-diagnostics"]
closed = 2026-12-17
outcome = "shipped"
shipped_as = "branch diagnostic-counts-in-list"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Diagnostic_Counts_In_List` (Should):

> The record list shall show, next to each record, the number of errors and the number of warnings that belong to that record, and shall show nothing for a record that has none.

Why: Lets the user see which records need attention while browsing, without switching to the diagnostics view.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List` passes in CI.

**2026-12-17: shipped in branch diagnostic-counts-in-list.** Project.counts(fqn) gives (errors, warnings), computed once in Project.__post_init__() from the diagnostics that belong to the record, into _counts, which isn't a field: ERROR, CHECK_ERROR, INTERNAL_ERROR are errors (ERROR_KINDS); WARNING, CHECK_WARNING, ISSUE are warnings (WARNING_KINDS); a test holds that every kind is exactly one. The record list's Problems column (shared with Record_Checks_Stopped) says "2 errors, 1 warning", leaving out a count of none, then "checks stopped"; nothing for a record with no diagnostics. Decided: a count of none is left out, since "1 error, 0 warnings" is twice as wide for a list 200 px at its smallest; the requirement text still reads "the number of errors and the number of warnings", so the user may want to amend it to say a zero count is left out. RecordTree.fit() sizes the Type and Problems columns to their longest text or heading, in the theme's row and heading fonts (style_font()), plus CELL_PADDING (an allowance, measured against every theme), capped at TYPE_MAX_WIDTH = 120 and PROBLEMS_MAX_WIDTH = 150, so the names keep more than NAME_MIN_WIDTH at DEFAULT_SIZE with the longest texts; widths follow the whole project, not the search. Tests: tests/model/test_counts.py, tests/ui/test_record_tree.py, and the first-size test in tests/ui/test_app.py. Seen to fail on 2026-12-17: warnings left uncounted, plurals always used, CELL_PADDING 0, no cap, widths from the filtered records. Architecture review: no must-fix; all should-fixes and nits applied, except amending the requirement text, left to the user.

**2026-12-17:** the requirement was amended on the user's say: it now reads "…that belong to that record, leaving out a count that is zero, and shall show nothing for a record that has none." The behaviour didn't change.
