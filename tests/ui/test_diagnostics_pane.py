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
    return [dict(zip(("kind", "file", "line", "message", "category"),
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
    # with its file, line, message and category; parse_errors has one at
    # each boundary of a record's lines.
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
    ], Path("/p"))
    assert diagnostic_rows(pane) == [
        {"kind": "error", "file": "a.trlc", "line": "",
         "message": "cannot read", "category": ""},
        {"kind": "internal error", "file": "/elsewhere/b.rsl", "line": "7",
         "message": "first second", "category": ""},
    ]
    assert explanations(pane) == [[], ["one", "two"]]


def test_the_next_project_replaces_the_diagnostics(pane, project):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    loaded = ProjectLoader().load(project("lint_issues"))
    pane.show(loaded.diagnostics, loaded.directory)
    pane.show((), loaded.directory)
    assert pane.tree.get_children("") == ()
