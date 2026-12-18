+++
id = "follow-references"
title = "Implement and test Follow_References"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Follow_References` passes in CI"
depends_on = ["record-details", "search"]
closed = 2026-12-18
outcome = "shipped"
shipped_as = "branch follow-references"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Follow_References` (Should):

> The application shall let the user open a record that the selected record references by clicking the reference, and shall first clear the search if the search hides that record.

Why: Tracing links such as derived_from is the main reason to browse requirements.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Follow_References` passes in CI.

**2026-12-18: shipped in branch follow-references.** Click to follow is in DetailsPane and App.on_follow(); Tab, Shift+Tab and Enter on links come with Keyboard_Navigation and Standard_Shortcuts, and the 'unresolved' marker with Unresolved_References. Architecture review: no must-fix; all should-fixes applied: the markup names' spans moved from the view to the loader (MarkupValue.spans), a link follows on a release over the link it was pressed on, not with Shift or Control or after a drag that selected text, a double click follows once, leaving a link restores the I-beam, and a markup_links test project checks the spans against what trlc gives. Seen to fail on 2026-12-18: no clear_search, unresolved references linked, mismatched spans kept, no follow, no spaces round the dot, markup unlinked, links kept between records, no underline.
