+++
id = "command-line-options"
title = "Implement and test Command_Line_Options"
bucket = "next"
rank = 2
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Command_Line_Options` passes in CI"
depends_on = ["command-line-launch"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Command_Line_Options` (Should):

> The trlc-gui command shall print usage with --help and the versions of trlc-gui and trlc with --version, and shall exit without opening a window in both cases.

Why: Lets users check what is installed, and gives the versions to include in bug reports.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: System.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Command_Line_Options` passes in CI.
