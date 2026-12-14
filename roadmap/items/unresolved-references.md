+++
id = "unresolved-references"
title = "Implement and test Unresolved_References"
bucket = "next"
rank = 14
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Unresolved_References` passes in CI"
depends_on = ["record-details"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Unresolved_References` (Should):

> When a reference in the selected record could not be resolved, the application shall show the referenced name marked as unresolved, and shall not let the user follow it.

Why: References to records that failed to load are common while a project has errors, and the user still needs to see what the record points to.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Unresolved_References` passes in CI. The test project `unresolved` exists, and `parse_errors` has a reference to a record declared later in the file (test plan, section 6), and its tests use it.
