+++
id = "record-details"
title = "Implement and test Record_Details"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Record_Details` passes in CI"
milestone = ["minimal"]
depends_on = ["record-list", "one-window"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch record-details"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Record_Details` (Must):

> When the user selects a record, the application shall show its type, name, source file and line, and the value of every field.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Unit (`project`), UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Record_Details` passes in CI. The test project `all_value_kinds` exists with every kind of field value (test plan, section 6), and its tests use it.

**2026-12-15: shipped in branch record-details.** model/project.py: FieldValue with TextValue, NullValue, ReferenceValue (target_fqn, resolved), MarkupValue, ListValue, TupleValue, and Field; Record.fields in declaration order, inherited first. model/loader.py: ProjectLoader.snapshot_value() per the class diagrams' table, literal_text() in TRLC's spelling (decimals exactly via decimal_text(), true/false, enumerations via to_string(); not trlc's to_string(), which writes 0.5 as 1/2 and false as False), tuples in Tuple_Type.iter_components() order, an unknown kind a TypeError that the record's guard reports as an internal error. A second pass in snapshot() sets resolved exactly when the project holds the target, so it is ready for unresolved-references. ui/details_pane.py: DetailsPane, a disabled tk.Text with takefocus (in place of 'break' key bindings), showing the full name, type, name, file relative to the project and line, then one line per field, lists and tuples indented, wrapped lines keeping their indent, null in italics; show(record, directory). RecordTree(parent, on_select) reports record rows only. App puts the pane in details_area (pack_propagate off), and App.show_record(fqn) shows a selected record, returning at once for the one already shown; swap_in clears the details until keep-state-on-reload. Left to their items: links and following them (follow-references), marking unresolved references (unresolved-references), clear_search (search), restoring the selection and the record-gone branch (keep-state-on-reload). tests/projects/all_value_kinds has every kind of value, including an inherited and frozen field, a union of a record and a tuple, and a short separator tuple. Architecture review: no must-fix; all findings applied but a KeyError guard in show_record, which keep-state-on-reload brings with the record-gone branch. Seen to fail on 2026-12-15: no resolve pass, markup or tuple references not resolved, tuple fields in name order, decimals without .0 or rounded, Python Booleans, markup without references as text, group rows reported, no same-record check, swap_in keeping the details, no takefocus, an editable pane, no continuation indent, empty lists blank, no wrap indent, null not italic, null as text.
