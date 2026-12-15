+++
id = "partial-results"
title = "Implement and test Partial_Results"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Partial_Results` passes in CI"
milestone = ["minimal"]
depends_on = ["use-trlc-api"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch partial-results"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Partial_Results` (Must):

> If TRLC reports errors, the application shall still show the diagnostics and shall not crash.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Partial_Results` passes in CI.

**2026-12-15: shipped in branch partial-results.** ProjectLoader.snapshot() in src/trlc_gui/model/loader.py copies each record through snapshot_record() inside its own except Exception guard. A record that fails becomes an INTERNAL_ERROR diagnostic at its location (read defensively, so a broken name or location can't fail the guard), record=None, with the stack trace in traceback and on stderr; only that record is left out, and the internal errors follow trlc's diagnostics. SystemExit and the guards around register_file() and process() stay with contain-trlc-failures; references to a left-out record being unresolved stay with unresolved-references. tests/model/test_partial_results.py, tagged # lobster-trace: TRLC_GUI.Partial_Results: against real trlc, the model_error (new), parse_errors and check_results projects each give every diagnostic trlc --brief reports and every record trlc parsed, including records with errors in them; fault injection patches snapshot_record() to fail for one record, for every record, and with the record's name and location deleted. The trlc --brief helpers moved to fixtures in tests/conftest.py. An architecture review found no must-fix; its should-fixes (defensive handler, loader->stderr in the component diagram, the helper imports, the model_error name) were applied. Seen to fail on 2026-12-15: narrowing the guard so it doesn't catch the failure fails both fault-injection tests.
