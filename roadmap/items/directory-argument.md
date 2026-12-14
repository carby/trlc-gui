+++
id = "directory-argument"
title = "Implement and test Directory_Argument"
bucket = "next"
rank = 3
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Directory_Argument` passes in CI"
depends_on = ["command-line-launch"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Directory_Argument` (Should):

> The application shall accept a project directory as a command-line argument and load it on startup.

Why: Lets the tool be launched directly from a terminal or a script.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: System, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Directory_Argument` passes in CI.
