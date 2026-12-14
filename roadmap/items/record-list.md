+++
id = "record-list"
title = "Implement and test Record_List"
bucket = "now"
rank = 18
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Record_List` passes in CI"
milestone = ["minimal"]
depends_on = ["use-trlc-api", "tkinter-gui"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Record_List` (Must):

> The application shall show every loaded record, grouped by package and section.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Unit (`project`), UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Record_List` passes in CI. The test project `empty` exists, with no requirement files at all (test plan, section 6), and its tests use it.
