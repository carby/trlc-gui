+++
id = "unresolved-references"
title = "Implement and test Unresolved_References"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Unresolved_References` passes in CI"
depends_on = ["record-details"]
closed = 2026-12-18
outcome = "shipped"
shipped_as = "branch unresolved-references"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Unresolved_References` (Should):

> When a reference in the selected record could not be resolved, the application shall show the referenced name marked as unresolved, and shall not let the user follow it.

Why: References to records that failed to load are common while a project has errors, and the user still needs to see what the record points to.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Unresolved_References` passes in CI. The test project `unresolved` exists, and `parse_errors` has a reference to a record declared later in the file (test plan, section 6), and its tests use it.

**2026-12-18: shipped in branch unresolved-references.** The loader already marked references to records not in the project resolved=False; DetailsPane now shows such a name in dark red followed by ' (unresolved)' in italics, never as a link. Test project unresolved: references to missing records in markup, a field, a list and a tuple, next to resolved ones; parse_errors' reference to a record declared later is shown resolved, as a link. Architecture review: no must-fix; both should-fixes applied: markup whose names couldn't be placed (no spans) names its unresolved references after the text, and a reload test checks a reference that stops and starts resolving is redrawn. Of the nits: copying includes the mark, by decision; the colours assume a light background, as the link's blue does, now said in the code and docs. Seen to fail on 2026-12-18: no mark, no name tag, not italic, every reference linked, nothing resolved.
