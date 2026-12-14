+++
id = "standard-shortcuts"
title = "Implement and test Standard_Shortcuts"
bucket = "next"
rank = 17
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Standard_Shortcuts` passes in CI"
depends_on = ["reload", "select-directory", "search", "follow-references"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Standard_Shortcuts` (Should):

> The application shall provide these shortcuts: F5 to reload, Ctrl+O to choose a directory, Ctrl+F to focus the search field, Escape to clear the search, Enter to follow the selected reference, and Ctrl+Q to quit.

Why: These are the keys users already expect from other desktop applications.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Standard_Shortcuts` passes in CI.
