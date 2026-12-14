+++
id = "contain-trlc-failures"
title = "Implement and test Contain_TRLC_Failures"
bucket = "now"
rank = 13
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Contain_TRLC_Failures` passes in CI"
milestone = ["minimal"]
depends_on = ["use-trlc-api"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Contain_TRLC_Failures` (Must):

> If the trlc package fails unexpectedly while loading or checking files, including by raising an exception or by trying to exit the process, the application shall keep running, show what was loaded before the failure, report the failure as an internal TRLC error in the diagnostics, and print its stack trace to standard error.

Why: trlc reports its own internal errors by calling sys.exit, after sending the message to the GUI's message handler rather than to standard error, and it uses assert statements. A trlc bug would otherwise close the GUI with no message anywhere.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Fault injection.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Contain_TRLC_Failures` passes in CI.
