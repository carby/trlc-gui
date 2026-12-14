+++
id = "use-trlc-api"
title = "Implement and test Use_TRLC_API"
filed = 2026-12-14
gate = "the static check from the test plan passes in CI"
milestone = ["minimal"]
depends_on = ["python-project"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch use-trlc-api"
reason = "as-planned"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Use_TRLC_API` (Must):

> The application shall load and check files using the trlc Python package rather than its own parser.

Why: Guarantees the GUI agrees with the trlc command-line tool.

Not implemented yet. Verification method from the test plan, section 5: Analysis. Level: Static (import rules).

Done when the implementation is merged and the static check from the test plan passes in CI.

**2026-12-14: shipped in branch use-trlc-api, as planned.** Scope agreed with the user: the import-rule test and the loader core, built after discover-files. src/trlc_gui/model/loader.py: ProjectLoader.load() runs discover_files() and stamp_files(), then trlc's Source_Manager with register_file() per path and process(), and snapshots sm.stab into Records even when process() returned None. CollectingMessageHandler.emit() stores each message as a Diagnostic with trlc's Kind mapped as the class diagrams say, prints nothing, and still raises TRLC_Error on fatal messages. src/trlc_gui/model/project.py holds the part of the snapshot this needs: Project (directory, records, diagnostics, stamps), Record without field values, Diagnostic and DiagnosticKind. Left to their items: field values (record-details), unreadable files and missing directories (unreadable-files), ice_loc and the BaseException guard (contain-trlc-failures), TrackingSourceManager and ChecksStatus (checks-not-run), attaching diagnostics (show-diagnostics, unattached-diagnostics). Static check: tests/test_imports.py encodes component diagrams section 3 and package diagram 2 for every module, fails on an unlisted module, and on cli importing ui at module level; only trlc_gui.model.loader may import trlc. Integration: tests/model/test_loader.py compares every diagnostic with trlc --brief on the minimal, check_results and parse_errors projects (the latter two new, small starts on the test plan's projects), and checks that the snapshot holds no trlc object. Seen to fail on 2026-12-14: project.py importing trlc, the handler also printing, a trlc Location leaking into a Record, check errors mapped to ERROR, and process() not called.
