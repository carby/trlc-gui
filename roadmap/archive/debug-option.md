+++
id = "debug-option"
title = "Implement and test Debug_Option"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Debug_Option` passes in CI"
depends_on = ["command-line-launch"]
closed = 2026-12-18
outcome = "shipped"
shipped_as = "branch debug-option"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Debug_Option` (Could):

> The trlc-gui command shall accept a --debug option that prints detailed log messages to standard error, including the files and records each load found, how long it took, and the location and kind of each diagnostic.

Why: Helps diagnose problems that do not crash the application, such as missing records or a slow load.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: System.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Debug_Option` passes in CI.

**2026-12-18: shipped in branch debug-option.** --debug gives the trlc_gui logger a stderr handler at DEBUG level, each line prefixed with trlc-gui:, the time and the thread. ProjectLoader.load() logs the directory and each file as found, then each record, each diagnostic as FILE:LINE: kind: message, and the time with counts and checks status; BackgroundLoader logs each start and each dropped load. Without --debug, nothing is configured and stderr stays empty. Tested at model level with caplog and through the real command in a subprocess. Architecture review: no must-fix; both should-fixes applied: the background logs each load's end with the time including the end-of-load collection, or its failure, and the load shown; the background's log test moved into test_background.py instead of importing from it. Nits applied: further lines of a message indented, files logged before stamping, log_to_stderr() adds its handler once, the cli and loader function lists and the stderr arrows in the docs. Left: an empty stderr without --debug stays asserted exactly (fine under Xvfb); per-phase timing and watcher lines are out of scope. Seen to fail on 2026-12-18: always on, never on, the root logger, no file, record or drop lines, no line number, no thread name, the isEnabledFor guard removed.
