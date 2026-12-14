+++
id = "fatal-crash-trace"
title = "Implement and test Fatal_Crash_Trace"
bucket = "next"
rank = 18
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Fatal_Crash_Trace` passes in CI"
depends_on = ["errors-to-stderr"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Fatal_Crash_Trace` (Should):

> If the process is stopped by a fatal signal such as a segmentation fault, the application shall print the Python stack trace of every thread to standard error.

Why: Crashes inside the native GUI toolkit bypass Python's exception handling and would otherwise print nothing.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Fault injection.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Fatal_Crash_Trace` passes in CI.
