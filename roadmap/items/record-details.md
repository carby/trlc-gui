+++
id = "record-details"
title = "Implement and test Record_Details"
bucket = "now"
rank = 2
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Record_Details` passes in CI"
milestone = ["minimal"]
depends_on = ["record-list", "one-window"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Record_Details` (Must):

> When the user selects a record, the application shall show its type, name, source file and line, and the value of every field.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Unit (`project`), UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Record_Details` passes in CI. The test project `all_value_kinds` exists with every kind of field value (test plan, section 6), and its tests use it.
