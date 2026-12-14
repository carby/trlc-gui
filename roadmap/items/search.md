+++
id = "search"
title = "Implement and test Search"
bucket = "next"
rank = 4
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Search` passes in CI"
depends_on = ["record-list"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Search` (Could):

> The application shall filter the record list to records whose name or field values contain text the user types, ignoring case, and shall keep showing the details of the selected record when the filter hides it.

Why: Useful once a project has more than a few dozen records. Refining a search should not make the user lose the record they are reading.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Unit (`project`), UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Search` passes in CI.
