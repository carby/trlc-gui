+++
id = "debug-option"
title = "Implement and test Debug_Option"
bucket = "next"
rank = 19
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Debug_Option` passes in CI"
depends_on = ["command-line-launch"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Debug_Option` (Could):

> The trlc-gui command shall accept a --debug option that prints detailed log messages to standard error, including the files and records each load found, how long it took, and the location and kind of each diagnostic.

Why: Helps diagnose problems that do not crash the application, such as missing records or a slow load.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: System.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Debug_Option` passes in CI.
