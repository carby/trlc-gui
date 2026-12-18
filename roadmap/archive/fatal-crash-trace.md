+++
id = "fatal-crash-trace"
title = "Implement and test Fatal_Crash_Trace"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Fatal_Crash_Trace` passes in CI"
depends_on = ["errors-to-stderr"]
closed = 2026-12-18
outcome = "shipped"
shipped_as = "branch fatal-crash-trace"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Fatal_Crash_Trace` (Should):

> If the process is stopped by a fatal signal such as a segmentation fault, the application shall print the Python stack trace of every thread to standard error.

Why: Crashes inside the native GUI toolkit bypass Python's exception handling and would otherwise print nothing.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Fault injection.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Fatal_Crash_Trace` passes in CI.

**2026-12-18: shipped in branch fatal-crash-trace.** cli.main() turns on faulthandler (all threads) once the arguments are parsed, through enable_crash_trace(), which lets the GUI start anyway when stderr has no file descriptor. A trlc-gui subprocess that sends itself SIGSEGV while a load and the watcher run ends by the signal and prints the stack of all three threads; faulthandler is off for --version. The manual checklist's step 4 now looks for the trace. Architecture review: no must-fix; both should-fixes applied: in-process cli.main() tests no longer turn faulthandler on, so pytest's own crash trace isn't moved to a capture file, and the SIGSEGV test writes no core dump (RLIMIT_CORE 0 and not dumpable, as a piped core_pattern ignores the limit). Nits applied: PYTHONDEVMODE stripped too, the comment on the caught errors, the frames matched by function, the signal sent to the main thread with pthread_kill, the subprocess test's status and stderr, the test-plan row. Seen to fail on 2026-12-18: never enabled, one thread only, the no-stderr errors not caught, enabled for --version.
