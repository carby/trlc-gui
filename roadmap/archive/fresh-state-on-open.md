+++
id = "fresh-state-on-open"
title = "Implement and test Fresh_State_On_Open"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Fresh_State_On_Open` passes in CI"
depends_on = ["select-directory", "search"]
closed = 2026-12-17
outcome = "shipped"
shipped_as = "branch fresh-state-on-open"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Fresh_State_On_Open` (Should):

> When the user loads a different directory than the one shown, the application shall clear the search text and the selection once the new project is shown.

Why: A search or selection from another project rarely means anything in the new one. Keep_State_On_Reload covers loading the same directory again.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Fresh_State_On_Open` passes in CI.

**2026-12-17: shipped in branch fresh-state-on-open.** App.swap_in() (src/trlc_gui/ui/app.py) decides when the project arrives whether it is another directory than the one shown, the first project included: then, besides hiding the StaleBanner, it clears current and the search field. The field is cleared only once project is the new one and current is None, so the list is rebuilt once, for the new project, with nothing selected; text typed during the load is cleared too. The same directory under another name (./, a symlink) is a reload, since ProjectLoader resolves it, and keeps the text; a failed load changes nothing. on_search() now notes what it listed only after RecordTree.show() returns, so a list failing inside the search field's trace, where Tk only prints the error, still raises from swap_in() and the status bar says the load failed. Tests (tests/ui/test_app.py): Ctrl+O to another directory, state kept while loading and cleared on arrival, the same directory under other names, the first project, a failed load, a same-named record in another copy, a failing list still raising, and only one rebuild. For keep-state-on-reload: keep the `another` flag, read fqn before current is cleared, keep search.clear() after project is set, and call show_record() after on_search(). Architecture review: no must-fix; the should-fix (a swallowed error in the trace), the test gap and the doc fixes applied.
