+++
id = "checks-not-run"
title = "Implement and test Checks_Not_Run"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Checks_Not_Run` passes in CI"
milestone = ["minimal"]
depends_on = ["show-diagnostics"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch checks-not-run"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Checks_Not_Run` (Must):

> When TRLC skips the user-defined checks because of an error in the model, in a requirement file or in a reference, the application shall clearly state that the checks were not run and name the error that caused it.

Why: TRLC runs no checks at all if any such error exists, so an absence of check messages would otherwise look like every record passed.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Checks_Not_Run` passes in CI. The test project `model_error` exists, with an error in the `.rsl` (test plan, section 6), and its tests use it.

**2026-12-15: shipped in branch checks-not-run.** TrackingSourceManager copies trlc 4.0.0's perform_checks() loop (pinned by a test comparing trlc's source) to set checks_started and checks_finished and tag each check diagnostic with mh.current_record, reset in finally. checks_status() gives COMPLETE, NOT_RUN (cause: the first ERROR or INTERNAL_ERROR that process() reported) or STOPPED (the first INTERNAL_ERROR in process()); the loader's own errors, such as an unreadable file, and the snapshot's are outside process_from..process_to, so never named. A missing directory is NOT_RUN by its error. Project.checks and checks_skipped_by are required fields. ChecksBanner (ui/banners.py) shows above the panes while the checks didn't complete: "Checks were not run, because of this error: model.rsl:4: unknown symbol Integr", fixed colours, one line that doesn't widen the window; a click selects the cause in the DiagnosticsPane. model_error is used by the tests. The trlc failure tests now fail inside a record's checks. Architecture review: no must-fix; all should-fixes applied; style on theme change and a source-AST pin left as nits; a rare miss (a linter error trlc reports without failing its phase is named before a later blocking error) noted in the code. Seen to fail on 2026-12-15: untracked checks, no record tag, the tag kept after the loop, never finished, the loader's errors or a check error as cause, errors or internal errors not causes, process_to ignored, a missing directory COMPLETE, an unattached cause, the banner shown when complete or never packed, no line, the outside file lost, the directory as a location, a long text widening, the frame not clickable, the banner not shown, select missing focus, selection, scroll or the right row. Not caught, equivalent: counting the checks from their start rather than process()'s, since an earlier internal error ends process().
