+++
id = "errors-to-stderr"
title = "Implement and test Errors_To_Stderr"
bucket = "now"
rank = 9
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Errors_To_Stderr` passes in CI"
milestone = ["minimal"]
depends_on = ["tkinter-gui", "one-window"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Errors_To_Stderr` (Must):

> The application shall print the stack trace of every unexpected error in its own code to standard error, and shall keep running if the error happened while handling an event.

Why: The application is started from a terminal, so standard error is where the user looks, and desktop sessions that start it under systemd send it to the journal. Continuing is the GUI toolkit's default and is safe because the application never modifies files.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Fault injection.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Errors_To_Stderr` passes in CI.
