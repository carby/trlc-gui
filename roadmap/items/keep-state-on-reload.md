+++
id = "keep-state-on-reload"
title = "Implement and test Keep_State_On_Reload"
bucket = "next"
rank = 9
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Keep_State_On_Reload` passes in CI"
depends_on = ["reload", "search"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Keep_State_On_Reload` (Should):

> When the project is reloaded, the application shall keep the search text, and shall keep the selected record selected if a record with the same fully qualified name still exists. If the search now hides that record, the application shall keep showing its details.

Why: Reloads happen often while editing, and losing the user's place each time would make them disruptive. Editing the selected record can make it stop matching the search, and it should not vanish from view because of that.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Keep_State_On_Reload` passes in CI.
