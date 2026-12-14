+++
id = "fresh-state-on-open"
title = "Implement and test Fresh_State_On_Open"
bucket = "next"
rank = 10
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Fresh_State_On_Open` passes in CI"
depends_on = ["select-directory", "search"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Fresh_State_On_Open` (Should):

> When the user loads a different directory than the one shown, the application shall clear the search text and the selection once the new project is shown.

Why: A search or selection from another project rarely means anything in the new one. Keep_State_On_Reload covers loading the same directory again.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Fresh_State_On_Open` passes in CI.
