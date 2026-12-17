+++
id = "keep-state-on-reload"
title = "Implement and test Keep_State_On_Reload"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Keep_State_On_Reload` passes in CI"
depends_on = ["reload", "search"]
closed = 2026-12-17
outcome = "shipped"
shipped_as = "branch keep-state-on-reload"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Keep_State_On_Reload` (Should):

> When the project is reloaded, the application shall keep the search text, and shall keep the selected record selected if a record with the same fully qualified name still exists. If the search now hides that record, the application shall keep showing its details.

Why: Reloads happen often while editing, and losing the user's place each time would make them disruptive. Editing the selected record can make it stop matching the search, and it should not vanish from view because of that.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Keep_State_On_Reload` passes in CI.

**2026-12-17: shipped in branch keep-state-on-reload.** swap_in() reads current when a project of the shown directory arrives, not when the load started, so browsing during the load is kept; another directory, or the first project, starts with nothing selected. Before any view it sets current = None and clears the details, so a view that raises leaves no stale record shown; it then reapplies the search text, shows the diagnostics and the ChecksBanner, and last calls show_record(fqn), which shows the record from the new project: its row selected if the search lists it, its details with no row selected if the search now hides it. show_record() clears the details and current for a name the project no longer has. The search text is still kept for another directory: fresh-state-on-open clears it, and must keep this same-directory branch, its watcher/StaleBanner logic, and the reset of current before the views. Tests in tests/ui/test_app.py: search and selection kept with the new record's text, a deleted record (shown or hidden), a record the search now hides and later shows, a hidden record the reload lists again, state read when the result arrives, nothing selected stays so, the record shown once, a view raising mid-swap, and another directory with the same record names; the edited-copy tests check Read_Only after their edit. Seen to fail before the change or under mutation on 2026-12-17: the selection not kept, the old record's details kept, the state read at load start, the record kept for another directory, the details left showing the old record when a view raises. The details' scroll position is not kept across a reload; the requirement doesn't ask for it. Architecture review: one must-fix (the other-directory test could not fail) and all should-fixes and nits applied.
