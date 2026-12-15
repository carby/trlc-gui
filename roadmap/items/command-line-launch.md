+++
id = "command-line-launch"
title = "Implement and test Command_Line_Launch"
bucket = "now"
rank = 6
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Command_Line_Launch` passes in CI"
milestone = ["minimal"]
depends_on = ["tkinter-gui", "one-window"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Command_Line_Launch` (Must):

> Installing the application shall provide a trlc-gui command that a user can run from a terminal in any directory, without activating a virtual environment or naming a Python interpreter.

Why: The application is distributed as a Python package rather than a compiled binary, but it should start like any other installed program.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: System (installability).

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Command_Line_Launch` passes in CI.
