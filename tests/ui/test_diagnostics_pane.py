"""DiagnosticsPane: every diagnostic trlc reports, with its file, line,
message and lint category (Show_Diagnostics; test plan, section 4.3).
Needs a display: see tk_root."""

from pathlib import Path

import pytest

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import Diagnostic, DiagnosticKind
from trlc_gui.ui.diagnostics_pane import DiagnosticsPane


@pytest.fixture
def pane(tk_root):
    pane = DiagnosticsPane(tk_root)
    pane.frame.pack(fill="both", expand=True)
    tk_root.update()
    return pane


def diagnostic_rows(pane):
    tree = pane.tree
    return [dict(zip(("kind", "file", "line", "record", "category", "message"),
                     tree.item(row, "values")))
            for row in tree.get_children("")]


def explanations(pane):
    tree = pane.tree
    return [[tree.set(child, "message") for child in tree.get_children(row)]
            for row in tree.get_children("")]


@pytest.mark.parametrize("name", ["parse_errors", "lint_issues",
                                  "check_results", "model_error"])
def test_shows_what_the_trlc_command_line_tool_reports(
        pane, project, trlc_command_line, name):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    # Every error, warning, check result and lint issue, in trlc's order,
    # with its file, line, message and category. parse_errors has them on
    # a record's first line, its last value's line, its closing brace,
    # the line before a record, one line past a value, and in a section
    # header between records.
    directory = project(name)
    loaded = ProjectLoader().load(directory)
    pane.show(loaded.diagnostics, loaded.directory)
    shown = [(str(directory / row["file"]), int(row["line"]), row["kind"],
              row["message"] + (f" [{row['category']}]"
                                if row["category"] else ""))
             for row in diagnostic_rows(pane)]
    assert shown and shown == trlc_command_line(directory)


def test_files_are_relative_to_the_directory(pane, project):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    loaded = ProjectLoader().load(project("lint_issues"))
    pane.show(loaded.diagnostics, loaded.directory)
    assert [row["file"] for row in diagnostic_rows(pane)] == [
        "items.trlc", "model.rsl", "items.trlc", "model.rsl"]


def test_explanations_are_under_their_message(pane, project):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    loaded = ProjectLoader().load(project("lint_issues"))
    pane.show(loaded.diagnostics, loaded.directory)
    unused = "Consider deleting this import statement if not needed."
    assert explanations(pane) == [
        ["remove this redundant import statement, the package is already"
         " imported"], [], [unused], [unused]]
    first, *_ = pane.tree.get_children("")
    assert pane.tree.item(first, "open")
    child, = pane.tree.get_children(first)
    assert "explanation" in pane.tree.item(child, "tags")


def test_several_lines_and_no_line_number(pane):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    # An unreadable file has no line; an internal error's message and
    # explanation can run over several lines. A file outside the directory
    # can't come from the loader, but would be shown in full.
    pane.show([
        Diagnostic("/p/a.trlc", None, DiagnosticKind.ERROR, "cannot read"),
        Diagnostic("/elsewhere/b.rsl", 7, DiagnosticKind.INTERNAL_ERROR,
                   "first\nsecond", explanation="one\ntwo"),
        # A category on a kind other than a lint issue is shown too.
        Diagnostic("/p/c.trlc", 2, DiagnosticKind.WARNING, "odd",
                   category="some_check", record="P.C"),
    ], Path("/p"))
    assert diagnostic_rows(pane) == [
        {"kind": "error", "file": "a.trlc", "line": "",
         "record": "no record", "message": "cannot read", "category": ""},
        {"kind": "internal error", "file": "/elsewhere/b.rsl", "line": "7",
         "record": "no record", "message": "first second", "category": ""},
        {"kind": "warning", "file": "c.trlc", "line": "2",
         "record": "P.C", "message": "odd", "category": "some_check"},
    ]
    assert explanations(pane) == [[], ["one", "two"], []]


def test_an_explanation_cannot_be_hidden(tk_root, pane, project):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    # Treeview closes the focused row on Left, with no sign of it here.
    loaded = ProjectLoader().load(project("lint_issues"))
    pane.show(loaded.diagnostics, loaded.directory)
    first, *_ = pane.tree.get_children("")
    pane.tree.focus(first)
    pane.tree.focus_force()
    tk_root.update()
    pane.tree.event_generate("<Left>")
    tk_root.update()
    assert pane.tree.item(first, "open")


def test_every_column_can_be_scrolled_to_at_the_smallest_width(tk_root,
                                                               pane):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    tk_root.geometry("200x150")
    pane.show([Diagnostic("/p/a.trlc", 1, DiagnosticKind.ISSUE,
                          "a long message " * 20, category="cat")],
              Path("/p"))
    tk_root.update()
    across, = [child for child in pane.frame.winfo_children()
               if child.winfo_class() == "TScrollbar"
               and str(child.cget("orient")) == "horizontal"]
    assert across.winfo_ismapped()
    # The scrollbar follows the tree: part of it shown, then the end.
    assert float(across.get()[1]) < 1
    pane.tree.xview_moveto(1)
    tk_root.update()
    assert float(across.get()[1]) == 1


def test_the_next_project_replaces_the_diagnostics(pane, project):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    loaded = ProjectLoader().load(project("lint_issues"))
    pane.show(loaded.diagnostics, loaded.directory)
    pane.show((), loaded.directory)
    assert pane.tree.get_children("") == ()


def test_each_diagnostic_shows_its_record_or_no_record(pane, project):
    # lobster-trace: TRLC_GUI.Unattached_Diagnostics
    # parse_errors: a section header between records belongs to none.
    loaded = ProjectLoader().load(project("parse_errors"))
    pane.show(loaded.diagnostics, loaded.directory)
    assert [(row["line"], row["record"]) for row in diagnostic_rows(pane)] \
        == [("9", "Broken.Bad"), ("12", "Broken.Missing"),
            ("15", "no record"), ("20", "Broken.Wide"),
            ("25", "Broken.After"), ("30", "Broken.Brace")]


def test_selecting_a_row_or_its_explanation_reports_the_diagnostic(
        tk_root):
    # lobster-trace: TRLC_GUI.Jump_To_Diagnostic
    selected = []
    pane = DiagnosticsPane(tk_root, on_select=selected.append)
    pane.frame.pack(fill="both", expand=True)
    first = Diagnostic("/p/a.trlc", 1, DiagnosticKind.ERROR, "one",
                       record="P.A")
    second = Diagnostic("/p/a.trlc", 2, DiagnosticKind.WARNING, "two",
                        explanation="why\nand how")
    pane.show((first, second), Path("/p"))
    one, two = pane.tree.get_children("")
    for row in (one, pane.tree.get_children(two)[1], two):
        pane.tree.selection_set(row)
        tk_root.update()
    assert selected == [first, second, second]
    # Nor does show() deleting the selected row report anything.
    pane.show((first,), Path("/p"))
    tk_root.update()
    assert selected == [first, second, second]
    assert list(pane.rows.values()) == [first]


def test_without_on_select_selecting_does_nothing(pane):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    # Called directly: Tk only prints an error raised in an event handler.
    pane.show((Diagnostic("/p/a.trlc", 1, DiagnosticKind.ERROR, "one"),),
              Path("/p"))
    pane.tree.selection_set(pane.tree.get_children("")[0])
    pane._selected(None)


def test_an_error_about_the_whole_project_shows_its_directory(pane):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    pane.show((Diagnostic("/p", None, DiagnosticKind.ERROR, "gone"),),
              Path("/p"))
    assert diagnostic_rows(pane)[0]["file"] == "/p"
