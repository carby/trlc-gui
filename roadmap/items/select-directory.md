+++
id = "select-directory"
title = "Implement and test Select_Directory"
bucket = "now"
rank = 8
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Select_Directory` passes in CI; the manual checklist step is written"
milestone = ["minimal"]
depends_on = ["tkinter-gui", "discover-files", "one-window"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Select_Directory` (Must):

> The application shall let the user choose a project directory to load.

Not implemented yet. Verification method from the test plan, section 5: Test, Demonstration. Level: UI (dialog faked), manual.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Select_Directory` passes in CI; the manual checklist step is written.
