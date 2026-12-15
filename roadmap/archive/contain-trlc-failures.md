+++
id = "contain-trlc-failures"
title = "Implement and test Contain_TRLC_Failures"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Contain_TRLC_Failures` passes in CI"
milestone = ["minimal"]
depends_on = ["use-trlc-api"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch contain-trlc-failures"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Contain_TRLC_Failures` (Must):

> If the trlc package fails unexpectedly while loading or checking files, including by raising an exception or by trying to exit the process, the application shall keep running, show what was loaded before the failure, report the failure as an internal TRLC error in the diagnostics, and print its stack trace to standard error.

Why: trlc reports its own internal errors by calling sys.exit, after sending the message to the GUI's message handler rather than to standard error, and it uses assert statements. A trlc bug would otherwise close the GUI with no message anywhere.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Fault injection.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Contain_TRLC_Failures` passes in CI.

**2026-12-15: shipped in branch contain-trlc-failures.** CollectingMessageHandler.ice_loc() in src/trlc_gui/model/loader.py stores one INTERNAL_ERROR at trlc's location, with trlc's 'please report this' text as explanation and the current record as tag, and raises TrlcInternalError (an Exception, not a TRLC_Error, carrying the diagnostic's index) instead of calling sys.exit(1). ProjectLoader.register() guards each register_file() and run_trlc() guards process() with except (Exception, SystemExit): an OSError, or a failed assert on a file that is gone, is still 'cannot read'; anything else goes to CollectingMessageHandler.internal_error(), which adds the stack trace to ice_loc's diagnostic, or appends 'internal trlc error: Type: message' on the file being registered or the project directory, and prints the stack trace to stderr. The snapshot's per-record guard from partial-results now reports through internal_error() too, so an ice_loc() while reading a value appears once. Narrowed from the design's BaseException in review: KeyboardInterrupt and GeneratorExit aren't failures, and the loader also runs on the main thread in tests. Left to checks-not-run: TrackingSourceManager and checks = STOPPED for a failure inside one record's checks (test plan 4.4, row 3). tests/model/test_trlc_failures.py, tagged # lobster-trace: TRLC_GUI.Contain_TRLC_Failures: ice_loc, sys.exit, a failed assert and a KeyError, each injected while checking (every record kept), partway through parsing inside trlc's own TRLC_Error recovery (the records before it kept), and while registering one file (only that file lost); every case gives exactly one INTERNAL_ERROR whose traceback is also exactly what reached stderr, and nothing on stdout; plus ice_loc during the snapshot, every file failing, and Ctrl+C still propagating. tests/model/test_unreadable.py: trlc's own failed assert is now an internal error, not raised. Architecture review: no must-fix; all should-fixes and nits applied. Seen to fail on 2026-12-15: removing the ice_loc override, narrowing either guard to Exception, recording ice_loc's error twice, and not printing to stderr.
