+++
id = "one-window"
title = "Implement and test One_Window"
bucket = "now"
rank = 1
filed = 2026-12-15
gate = "a UI test tagged `# lobster-trace: TRLC_GUI.One_Window` passes in CI, and a UI test tagged `# lobster-trace: TRLC_GUI.Record_List` shows App putting a loaded project in its RecordTree"
milestone = ["minimal"]
depends_on = ["record-list"]

[refs]
files = ["requirements/gui.trlc", "docs/gui/class-diagrams.md"]
+++

Implement and verify `TRLC_GUI.One_Window` (Should):

> The application shall show the record list, the selected record's details and the diagnostics in one main window, so that all three are visible at the same time at every window size the application allows.

Why: reviewing a project means reading a record while checking what TRLC reports about it. Separate windows, or tabs that show one view at a time, would make the user switch back and forth.

This item also builds `App`, the main window, which app-window was filed for on 2026-12-15 and which it supersedes: until now no item built it, so `RecordTree` was only tested on its own, and the other UI items had no window to put their views in. The requirement and the window are one piece of work, since the layout is what the requirement constrains.

It is a Should requirement in the minimal milestone, which is for Musts, because the Must items record-details, show-diagnostics, select-directory, command-line-launch and errors-to-stderr all need `App`, and depend on this item.

What it covers (class diagrams, section 4, "One window" under "Structure"):
- `App(root, loader, watcher)`, taking the loader and watcher through its constructor, so UI tests pass fakes (test plan, decision 6).
- The layout: the record list with the search bar above it on the left, the details on the right, the diagnostics below both, in ttk paned windows; the banners above and the status bar below. Each pane keeps a minimum size, which `App.clamp_panes()` enforces on the dividers, since `ttk.PanedWindow` has no per-pane minimum, and `root.minsize` leaves room for every pane with both banners shown.
- An area whose view isn't built yet holds an empty frame, which that view's item replaces: details (record-details), diagnostics (show-diagnostics), search bar (search), `StaleBanner` (prompt-reload-on-change), `ChecksBanner` (checks-not-run), `StatusBar` (responsive-while-loading). So the layout can be tested now.
- `App.swap_in(project)` showing the project in the `RecordTree`, as far as the record list needs. Keeping the selection and search, polling the loader and watching files stay with their items.

Verification method from the test plan, section 5: Test and demonstration. Level: UI, and step 5 of the manual checklist (section 4.7), already written. Done when the implementation is merged, a UI test tagged `# lobster-trace: TRLC_GUI.One_Window` shows the three areas mapped, at least their minimum size, in the one window, at its minimum size with both banners shown and after a divider is dragged to 0, and a UI test tagged `# lobster-trace: TRLC_GUI.Record_List` shows `App` putting a loaded project's records in its `RecordTree`.
