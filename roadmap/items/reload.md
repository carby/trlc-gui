+++
id = "reload"
title = "Implement and test Reload"
bucket = "next"
rank = 5
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Reload` passes in CI"
depends_on = ["select-directory"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Reload` (Should):

> The application shall let the user reload the current directory to pick up changes made to the files.

Why: Requirements are edited in a text editor while the GUI is open.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Reload` passes in CI.
