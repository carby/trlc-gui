+++
id = "unattached-diagnostics"
title = "Implement and test Unattached_Diagnostics"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Unattached_Diagnostics` passes in CI"
milestone = ["minimal"]
depends_on = ["show-diagnostics"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch unattached-diagnostics"
reason = "changed"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Unattached_Diagnostics` (Must):

> The application shall show diagnostics that do not belong to any record, such as syntax errors outside a record and errors in .rsl files, and shall mark them as not tied to a record.

Why: TRLC attaches a diagnostic only to a file location, so some diagnostics have no record; they must still be visible, and often explain why records are missing.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Unattached_Diagnostics` passes in CI. The test project `parse_errors` has an error in a section header between records (test plan, section 6), and its tests use it.

**2026-12-15: shipped in branch unattached-diagnostics, changed from the plan.** attach() in the loader module gives each diagnostic its record: a check diagnostic trlc tagged keeps its record if it is shown; any other belongs to the record whose lines hold it, in the same file, and on a shared line to the record starting there. Project.unattached() lists the rest, and the diagnostics pane's new record column reads "no record" for them. Changed from the design, by the user's decision: a record's range runs to its closing brace, not its last field value, because trlc drops a field value that fails to parse, which left 4 of the 5 in-record errors in parse_errors unattached. ClosingBraces re-lexes each .trlc file with trlc's TRLC_Lexer and finds the record's name by line and column; where braces don't match, in .trlc.md files, or in a file changed since parsing, the range ends at the last kept field value in the record's own file, list and tuple items included. A record whose lines can't be found is an INTERNAL_ERROR with no range. checks_stopped and the counts are left to record-checks-stopped and diagnostic-counts-in-list. Architecture review: no must-fix; all findings applied, including matching by position and caching a failing lexer. Seen to fail on 2026-12-15: the designed last-value rule, .rsl values counting, list or tuple items ignored, first or last line excluded, matching the name on any line or without its column, nested braces ignored, a tag to a missing record kept, another file matching, the earlier record winning a shared line, a failing lexer retried, no "no record" mark. Not caught: lexing .trlc.md files, which falls back to the same result.
