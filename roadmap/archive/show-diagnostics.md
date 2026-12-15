+++
id = "show-diagnostics"
title = "Implement and test Show_Diagnostics"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Show_Diagnostics` passes in CI"
milestone = ["minimal"]
depends_on = ["use-trlc-api", "tkinter-gui", "one-window"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch show-diagnostics"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Show_Diagnostics` (Must):

> The application shall show every error, warning and lint issue that TRLC reports, with its file, line and message, and with its lint category where it has one.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Show_Diagnostics` passes in CI. The test project `parse_errors` has errors at each record range boundary (test plan, section 6), and its tests use it.

**2026-12-15: shipped in branch show-diagnostics.** src/trlc_gui/ui/diagnostics_pane.py: DiagnosticsPane, a headings-only ttk.Treeview in App's diagnostics area, one row per diagnostic in trlc's order with kind, file relative to the project, line (empty when none), lint category and message (lines joined); trlc's explanation in italic child rows under the message, kept open since nothing would show a closed row; vertical and horizontal scrollbars; show(diagnostics, directory). App.swap_in() shows a loaded project's diagnostics. details_area and diagnostics_area ask for their minimum size (pack_propagate off), so the panes share the window by weight: the Treeview's ten-row request took 50 px from the row above. Tests compare the pane to trlc --brief for parse_errors, lint_issues, check_results and model_error. parse_errors now has errors on a record's first line (a record with no fields), its last value's line, one line past it, a closing brace directly above the next record, and a section header between records, plus a reference to a record declared later; the attach() tests on those ranges, with a made-up diagnostic on a blank line, belong to unattached-diagnostics. Left to their items: which record a diagnostic belongs to and 'no record' (unattached-diagnostics), counts (diagnostic-counts-in-list), selecting a diagnostic, which must map an explanation row to its parent (jump-to-diagnostic). Inserting thousands of rows takes about 0.1-0.3 s on the UI thread, for responsive-while-loading to weigh. Architecture review: one must-fix (the boundary errors were incomplete) and all should-fixes applied; Windows path cases left as a nit. Also added __pycache__/ to .gitignore. Seen to fail on 2026-12-15: no explanations, explanations closed or untagged or hideable, messages on several lines, no category, None as a line, absolute files, rows not replaced, swap_in skipping the diagnostics, an area sized by its view, no horizontal scrollbar.
