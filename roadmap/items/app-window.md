+++
id = "app-window"
title = "Build App, the main window that shows a loaded project"
bucket = "now"
rank = 19
filed = 2026-12-15
gate = "a UI test tagged `# lobster-trace: TRLC_GUI.Record_List` that checks App shows a loaded project in its RecordTree passes in CI"
milestone = ["minimal"]
depends_on = ["record-list"]

[refs]
files = ["docs/gui/class-diagrams.md"]
+++

No item builds `App`, the main window from the class diagrams (section 4).
Found when record-list closed on 2026-12-15: `RecordTree` shows every record
grouped by package and section, but it is tested on its own, because nothing
yet lays it out in a window or calls `show()` after a load. So
`TRLC_GUI.Record_List` ("the application shall show") is met by the view
only. command-line-launch covers installing the `trlc-gui` command, not the
window, and show-diagnostics, select-directory and the other UI items need a
window to put their views in.

What it covers:
- `App(root, loader, watcher)`, taking the loader and watcher through its
  constructor so UI tests pass fakes (test plan, decision 6).
- The window's layout, with the `RecordTree`'s frame in it. Each later view
  adds its own frame when its item lands.
- `App.swap_in(project)` showing the project in the `RecordTree`, as far as
  the record list needs. Keeping the selection and search (keep-state-on-
  reload, fresh-state-on-open), polling the loader
  (responsive-while-loading) and watching files (prompt-reload-on-change)
  stay with their items.

Done when it is merged and a UI test tagged
`# lobster-trace: TRLC_GUI.Record_List`, using the `tk_root` fixture and
a fake loader, shows that `App` puts a loaded project's records in its
`RecordTree`.
