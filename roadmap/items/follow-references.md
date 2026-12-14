+++
id = "follow-references"
title = "Implement and test Follow_References"
bucket = "next"
rank = 13
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Follow_References` passes in CI"
depends_on = ["record-details", "search"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Follow_References` (Should):

> The application shall let the user open a record that the selected record references by clicking the reference, and shall first clear the search if the search hides that record.

Why: Tracing links such as derived_from is the main reason to browse requirements.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Follow_References` passes in CI.
