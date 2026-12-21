+++
id = "clear-details-on-group"
title = "Implement and test Clear_Details_On_Group"
filed = 2026-12-21
gate = "a test tagged `# lobster-trace: TRLC_GUI.Clear_Details_On_Group` passes in CI"
closed = 2026-12-22
outcome = "shipped"
shipped_as = "branch clear-details-on-group"

[refs]
files = ["requirements/gui.trlc", "src/trlc_gui/ui/record_tree.py"]
+++

Implement and verify `TRLC_GUI.Clear_Details_On_Group` (Should):

> When the user selects a package or section row in the record list, the application shall clear the record details.

Why: details left over from the record selected before look as if they belonged to the highlighted section. Seen on 2026-12-21 with the section Keyboard use selected and TRLC_GUI.Smooth_Fonts still shown.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: UI.

Today `RecordTree._selected` calls `on_select` only for a record row, and selecting a package or section row calls nothing (its docstring says so), so the details keep the last record. Selecting a group row by mouse and by the arrow keys should both clear them. Check it against `Search`, which keeps showing a selected record that the filter hides, and against `Keep_State_On_Reload`, which keeps a selected record selected: neither concerns a group row, but a reload or search with a group row selected must not bring back an old record's details.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Clear_Details_On_Group` passes in CI.

**2026-12-22: shipped in branch clear-details-on-group.** RecordTree calls on_select(None) for a package or section row, and App.clear_record() empties the details and forgets the record, so neither a search nor a reload brings it back. Clicking the arrow that opens or closes a group clears the details too, since Tk selects its row; the user approved that.
