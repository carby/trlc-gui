+++
id = "one-window"
title = "Implement and test One_Window"
filed = 2026-12-15
gate = "a UI test tagged `# lobster-trace: TRLC_GUI.One_Window` passes in CI, and a UI test tagged `# lobster-trace: TRLC_GUI.Record_List` shows App putting a loaded project in its RecordTree"
milestone = ["minimal"]
depends_on = ["record-list"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch one-window-app"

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

**2026-12-15: shipped in branch one-window-app.** src/trlc_gui/ui/app.py: App(root, loader, watcher) lays out the one window: frames for the banners above and the status bar below; a vertical ttk.PanedWindow (panes) holding a horizontal one (columns) with list_area (search_area above the RecordTree) beside details_area, and diagnostics_area below both. Areas whose views aren't built are empty frames their items fill. Minimums: 200 px wide for the list and the details, 150 high for their row plus the search bar, 100 high for the diagnostics. ttk.PanedWindow has no per-pane minimum, so clamp_panes() moves a divider back on <B1-Motion> and <ButtonRelease-1>, and once Tk is idle after <Configure> (probing showed a sashpos set during <Configure> leaves the panes overlapping). update_minsize() sets root.minsize from the minimums, a 16 px allowance per divider (measured: 5 or 6, and 12 in the classic theme), every banner shown or not, and the search and status bars, and reruns when those two change size. App.swap_in() shows a loaded project in the RecordTree. tests/ui/test_app.py, tagged One_Window: the three areas mapped in root, each at least its minimum, side by side and below without overlap, inside the window, no Toplevel; at the minimum size, with two stand-in banners, after the bars grow, after a divider is dragged to either end or held during a drag, after shrinking from a drag, and with geometry 1x1 held at minsize; every theme's divider within the allowance. Tagged Record_List: App lists a loaded project's records in the window, and the next project replaces them. Left to later items, as the test plan's 'states of state diagrams 1 to 3' condition: the load states (responsive-while-loading), the stale state (prompt-reload-on-change) and selection and search (record-details, search) each add the One_Window check for their states when they land. This machine has no xvfb-run, so the UI tests ran on the real WSLg display. Architecture review: no must-fix; every should-fix and nit applied, the sash thickness lookup replaced by measuring, since no ttk theme reports it. Seen to fail on 2026-12-15: no release clamp, no resize clamp, clamping during <Configure>, no minsize, minsize missing the status bar or the banners, swap_in not showing, no drag clamp, the minimum not following the bars, hidden banners not counted, a 10 px allowance.
