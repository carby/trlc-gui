+++
id = "record-list"
title = "Implement and test Record_List"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Record_List` passes in CI"
milestone = ["minimal"]
depends_on = ["use-trlc-api", "tkinter-gui"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch record-list"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Record_List` (Must):

> The application shall show every loaded record, grouped by package and section.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Unit (`project`), UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Record_List` passes in CI. The test project `empty` exists, with no requirement files at all (test plan, section 6), and its tests use it.

**2026-12-15: shipped in branch record-list.** Project.tree() in src/trlc_gui/model/project.py groups every record by package, then by its nested sections (outermost first, as trlc gives them), as frozen PackageNode and SectionNode objects: packages sorted by name, records and sections inside in order of first appearance by file path parts and line, a section that several files add to merged into one node. src/trlc_gui/ui/record_tree.py: RecordTree shows that tree in a ttk.Treeview with a Type column and a scrollbar, every group open, record rows with the fqn as item id (group rows get Tk's own ids, which have no dot). Tests, tagged # lobster-trace: TRLC_GUI.Record_List: tests/model/test_tree.py (grouping, nesting, order, merging, same name under another parent, immutability, and against real trlc that every loaded record is in the tree once, on the new sections project and others; the new empty project gives no records, no diagnostics and no tree) and tests/ui/test_record_tree.py (with a real Tk root: rows by package and section, all open, fqn ids and types, a second show() replacing the rows, the empty project showing no rows). The view is verified on its own: no item yet builds App, the window that lays it out and calls show() after a load; that gap was raised with the user rather than filed. Left to their items: select()/selected() (record-details), the records filter (search), counts (diagnostic-counts-in-list). Architecture review: no must-fix; should-fixes (scrollbar packing, the diagram's frame and show signature, the Tkinter_GUI trace moved into a Record_List test) and nits (path-part order, row-id test, type column width) applied. Seen to fail on 2026-12-15: groups closed, no fqn ids, show() not clearing, no file order, sections ignored, packages unsorted.
