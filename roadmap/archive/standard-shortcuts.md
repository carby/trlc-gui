+++
id = "standard-shortcuts"
title = "Implement and test Standard_Shortcuts"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Standard_Shortcuts` passes in CI"
depends_on = ["reload", "select-directory", "search", "follow-references"]
closed = 2026-12-18
outcome = "shipped"
shipped_as = "branch standard-shortcuts"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Standard_Shortcuts` (Should):

> The application shall provide these shortcuts: F5 to reload, Ctrl+O to choose a directory, Ctrl+F to focus the search field, Escape to clear the search, Enter to follow the selected reference, and Ctrl+Q to quit.

Why: These are the keys users already expect from other desktop applications.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Standard_Shortcuts` passes in CI.

**2026-12-18: shipped in branch standard-shortcuts.** App binds Ctrl+F (focus the search, its text selected), Escape (clear the search; nothing with no text, and not when it closes a menu) and Ctrl+Q (App.quit(), destroying root) on the window, beside the existing Ctrl+O and F5, each letter in both cases for Caps Lock. Enter came with keyboard-navigation and its tests now carry this trace too. Tested from every area, with and without Caps Lock, and Ctrl+Q while a load runs.
