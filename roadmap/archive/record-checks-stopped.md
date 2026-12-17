+++
id = "record-checks-stopped"
title = "Implement and test Record_Checks_Stopped"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Record_Checks_Stopped` passes in CI"
depends_on = ["show-diagnostics"]
closed = 2026-12-17
outcome = "shipped"
shipped_as = "branch record-checks-stopped"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Record_Checks_Stopped` (Should):

> When a fatal check fails for a record, or a check on it evaluates to null, the application shall indicate on that record that its remaining checks were not run.

Why: TRLC stops checking a record at that point, so the record may have further problems that are not reported.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Record_Checks_Stopped` passes in CI. The test project `check_results` has a failing fatal check and a check that evaluates to null (test plan, section 6), and its tests use it.

**2026-12-17: shipped in branch record-checks-stopped.** mark_checks_stopped() (src/trlc_gui/model/loader.py) sets Record.checks_stopped for each record with a fatal diagnostic that trlc's checks loop tagged it with, run on mh.diagnostics before attach(), which gives parse diagnostics records by line, so a fatal parse error marks none. Every fatal error in a record's checks ends them (trlc's emit() raises, the copied loop catches it per record): a failed fatal check, a check that evaluates to null, a null operand, division by zero, a bad index, a fatal tuple check. trlc's ice_loc() is tagged but not fatal and ends the whole loop (Project.checks = STOPPED); other exceptions are untagged. The record list has a Problems column saying "checks stopped", shown through displaycolumns only while some record of the project has something there (judged by the whole project, not the search); the name column keeps NAME_MIN_WIDTH = 60; the details add "Checks: stopped at a fatal error; any later checks were not run" under the file. check_results gained Unlucky (failed fatal check), Unflagged (check evaluates to null), Unbounded (null operand), each followed by a check that would fail if it ran, and Within, whose checks pass; the tests that pin that project list them. Tests: tests/model/test_checks_stopped.py (the project, parse_errors, a decision table, the marked record otherwise unchanged), RecordTree (the column, filtered, shown only when needed, the names' minimum width), DetailsPane. Seen to fail on 2026-12-17: non-fatal tagged diagnostics marking records, no marking at all, the column always shown. For diagnostic-counts-in-list: put the counts in the same Problems column, e.g. "1 error, checks stopped", and make problems_text() and the displaycolumns test cover counts too; a stopped record always has at least one error. Architecture review: one must-fix (the fixture had no check that itself evaluates to null), all should-fixes and nits applied; it replaced a separate Checks column with the shared Problems column.
