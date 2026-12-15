"""RecordTree: the record list on screen, grouped by package and section
(Record_List; test plan, section 4.3). Needs a display: see tk_root."""

import tkinter.ttk as ttk

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.ui.record_tree import RecordTree


def rows(tree, parent=""):
    """The Treeview's rows as nested (text, kind, children) tuples."""
    return [(tree.item(row, "text"), tree.item(row, "tags")[0],
             rows(tree, row)) for row in tree.get_children(parent)]


def every_row(tree, parent=""):
    for row in tree.get_children(parent):
        yield row
        yield from every_row(tree, row)


def shown(tk_root, project):
    view = RecordTree(tk_root, on_select=lambda fqn: None)
    view.frame.pack(fill="both", expand=True)
    view.show(project)
    tk_root.update()
    return view


def test_shows_every_record_by_package_and_section(tk_root, project):
    # lobster-trace: TRLC_GUI.Record_List
    view = shown(tk_root, ProjectLoader().load(project("sections")))
    assert rows(view.tree) == [
        ("Docs", "package", [
            ("Intro", "record", []),
            ("Design", "section", [
                ("Layers", "record", []),
                ("UI", "section", [("Views", "record", [])]),
                ("Threads", "record", []),
                ("Later", "record", []),
            ]),
            ("Testing", "section", [("Plan", "record", [])]),
        ]),
        ("Notes", "package", [("Remember", "record", [])]),
    ]


def test_every_group_is_open_so_every_record_is_seen(tk_root, project):
    # lobster-trace: TRLC_GUI.Record_List
    view = shown(tk_root, ProjectLoader().load(project("sections")))
    groups = [row for row in every_row(view.tree)
              if view.tree.get_children(row)]
    assert groups and all(view.tree.item(row, "open") for row in groups)


def test_a_record_row_is_named_by_its_fqn_and_shows_its_type(tk_root,
                                                             project):
    # lobster-trace: TRLC_GUI.Record_List
    loaded = ProjectLoader().load(project("sections"))
    view = shown(tk_root, loaded)
    records = [row for row in every_row(view.tree)
               if "record" in view.tree.item(row, "tags")]
    assert sorted(records) == sorted(loaded.records)
    assert view.tree.set("Docs.Views", "type") == "Item"
    assert view.tree.set("Notes.Remember", "type") == "Note"


def test_showing_another_project_replaces_the_rows(tk_root, project):
    # lobster-trace: TRLC_GUI.Record_List
    view = shown(tk_root, ProjectLoader().load(project("sections")))
    view.show(ProjectLoader().load(project("minimal")))
    assert rows(view.tree) == [("Minimal", "package", [
        ("Parent", "record", []), ("Child", "record", [])])]


def test_a_project_with_no_requirement_files_shows_no_rows(tk_root,
                                                           project):
    # lobster-trace: TRLC_GUI.Record_List
    view = shown(tk_root, ProjectLoader().load(project("sections")))
    view.show(ProjectLoader().load(project("empty")))
    assert view.tree.get_children() == ()


def test_group_rows_can_never_take_a_records_name(tk_root, project):
    # lobster-trace: TRLC_GUI.Record_List
    # Tk's own ids, like I001, have no dot, and every fqn has one.
    view = shown(tk_root, ProjectLoader().load(project("sections")))
    assert isinstance(view.tree, ttk.Treeview)
    groups = [row for row in every_row(view.tree)
              if "record" not in view.tree.item(row, "tags")]
    assert groups and not any("." in row for row in groups)


def test_selecting_a_record_reports_it_and_a_group_nothing(tk_root,
                                                           project):
    # lobster-trace: TRLC_GUI.Record_Details
    selected = []
    view = RecordTree(tk_root, on_select=selected.append)
    view.frame.pack(fill="both", expand=True)
    loaded = ProjectLoader().load(project("sections"))
    view.show(loaded)
    package, *_ = view.tree.get_children("")
    for row in ("Docs.Layers", package, "Docs.Intro"):
        view.tree.selection_set(row)
        tk_root.update()
    assert selected == ["Docs.Layers", "Docs.Intro"]
    # Nor does show() deleting the selected row.
    view.show(loaded)
    tk_root.update()
    assert selected == ["Docs.Layers", "Docs.Intro"]
