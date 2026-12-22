"""DiagnosticsPane: every diagnostic trlc reports, with its file, line,
message and lint category (Show_Diagnostics; test plan, section 4.3).
Needs a display: see tk_root."""

import tkinter.font
from pathlib import Path

import pytest

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import Diagnostic, DiagnosticKind
from trlc_gui.ui.diagnostics_pane import (MAX_WIDTHS, MESSAGE_MIN_WIDTH,
                                          MIN_WIDTH, DiagnosticsPane)
from trlc_gui.ui.text_size import CELL_PADDING, TextSize, style_font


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


def zoom(pane, size, factor):
    """Change the text size as App does, and let Tk lay the pane out."""
    size.set(factor)
    pane.rescale(factor)
    pane.frame.update()


def widths(pane):
    return {column: pane.tree.column(column, "width")
            for column in MAX_WIDTHS}


def fitted(pane, factor):
    """The width each column but the message should have at factor."""
    rows = style_font(pane.tree, "Treeview")
    heads = style_font(pane.tree, "Treeview.Heading")
    cells = diagnostic_rows(pane)
    return {column: min(
        max([heads.measure(column.capitalize())]
            + [rows.measure(row[column]) for row in cells]) + CELL_PADDING,
        round(most * factor)) for column, most in MAX_WIDTHS.items()}


# Short texts, which fit under the caps, and long ones, which don't.
SHORT = Diagnostic("/p/a.trlc", 7, DiagnosticKind.ERROR, "one",
                   category="cat", record="P.A")
LONG = Diagnostic("/p/" + "file" * 30, 10 ** 12, DiagnosticKind.ERROR, "two",
                  category="category" * 20, record="P." + "Record" * 20)


@pytest.mark.parametrize("diagnostic", [SHORT, LONG])
def test_the_columns_hold_their_texts_up_to_the_scaled_caps(tk_root, pane,
                                                            diagnostic):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    size = TextSize(tk_root)
    pane.show((diagnostic,), Path("/p"))
    assert widths(pane) == fitted(pane, 1)
    for factor in TextSize.STEPS:
        zoom(pane, size, factor)
        assert widths(pane) == fitted(pane, factor), factor
        for column in MAX_WIDTHS:
            assert pane.tree.column(column, "minwidth") == \
                round(MIN_WIDTH * factor), factor
        assert pane.tree.column("message", "minwidth") == \
            round(MESSAGE_MIN_WIDTH * factor), factor
    if diagnostic is LONG:
        assert widths(pane)["file"] == 3 * MAX_WIDTHS["file"]


def test_diagnostics_shown_while_zoomed_get_the_scaled_caps(tk_root, pane):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    size = TextSize(tk_root)
    zoom(pane, size, 2)
    pane.show((LONG,), Path("/p"))
    assert widths(pane) == fitted(pane, 2)
    assert widths(pane)["record"] == 2 * MAX_WIDTHS["record"]


def test_back_at_the_default_size_the_columns_are_as_before(tk_root, pane,
                                                            project):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    size = TextSize(tk_root)
    tk_root.geometry("1000x400")
    tk_root.update()
    loaded = ProjectLoader().load(project("lint_issues"))
    pane.show(loaded.diagnostics, loaded.directory)
    tk_root.update()

    def every_width():
        return [pane.tree.column(column, "width")
                for column in pane.tree["columns"]]

    before = every_width()
    for factor in (1.5, 3, 0.8, 1):
        zoom(pane, size, factor)
    assert every_width() == before


def needed(pane, factor):
    """What the message column's longest text takes at factor."""
    rows = style_font(pane.tree, "Treeview")
    italic, = pane.fonts
    widest = max(
        [rows.measure(row["message"]) for row in diagnostic_rows(pane)]
        + [italic.measure(line) for lines in explanations(pane)
           for line in lines])
    return max(widest + CELL_PADDING, round(MESSAGE_MIN_WIDTH * factor))


def total_width(pane):
    return sum(pane.tree.column(column, "width")
               for column in pane.tree["columns"])


@pytest.mark.parametrize("longest", ["message", "explanation"])
def test_the_longest_text_can_be_scrolled_to(tk_root, pane, longest):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    # lobster-trace: TRLC_GUI.Zoom_Text
    # In a narrow list the message column holds its longest text whole, a
    # message or an explanation line, so scrolling right reaches its end.
    long, short = "a long text " * 30, "short"
    texts = {"message": short, "explanation": short, longest: long}
    size = TextSize(tk_root)
    tk_root.geometry("300x200")
    pane.show([Diagnostic("/p/a.trlc", 1, DiagnosticKind.ERROR,
                          texts["message"],
                          explanation=texts["explanation"])], Path("/p"))
    for factor in (1, 2.5, 1):
        zoom(pane, size, factor)
        pane.tree.xview_moveto(1)
        tk_root.update()
        width = pane.tree.column("message", "width")
        assert width == needed(pane, factor), factor
        assert pane.tree.column("message", "minwidth") == width, factor
        # Its right end is in view.
        assert pane.tree.xview()[1] == 1
        x, _, shown, _ = pane.tree.bbox(pane.tree.get_children()[0],
                                        "message")
        assert x + shown <= pane.tree.winfo_width(), factor


@pytest.mark.parametrize("directory, stays", [("/other", False),
                                              ("/p", True)])
def test_only_a_reload_stays_scrolled_sideways(tk_root, pane, directory,
                                               stays):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    # Another project's list starts at its first column, though its
    # messages are as long; a reload keeps the user's place in one.
    def show(directory):
        pane.show([Diagnostic(f"{directory}/a.trlc", 1, DiagnosticKind.ERROR,
                              "a long message " * 30)], Path(directory))
        tk_root.update()

    tk_root.geometry("300x200")
    show("/p")
    pane.tree.xview_moveto(0.5)
    tk_root.update()
    left = pane.tree.xview()[0]
    assert left > 0
    show(directory)
    assert pane.tree.xview()[0] == (left if stays else 0)


def test_the_message_column_fills_the_list_when_everything_fits(tk_root,
                                                                pane):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    # lobster-trace: TRLC_GUI.Zoom_Text
    # No gap, and nothing to scroll to: at another size, after a project
    # with a long message, and in a wider window.
    size = TextSize(tk_root)
    tk_root.geometry("1000x300")
    tk_root.update()

    def filled():
        tk_root.update()
        # But for the border.
        assert 0 <= pane.tree.winfo_width() - total_width(pane) <= 4
        assert pane.tree.xview() == (0, 1)

    pane.show((SHORT,), Path("/p"))
    filled()
    pane.show([Diagnostic("/p/a.trlc", 1, DiagnosticKind.ERROR,
                          "a long message " * 30)], Path("/p"))
    tk_root.update()
    assert pane.tree.xview()[1] < 1
    pane.show((SHORT,), Path("/p"))
    filled()
    for factor in (2, 0.8, 1):
        zoom(pane, size, factor)
        filled()
    tk_root.geometry("1200x300")
    filled()


def test_the_explanations_font_follows_the_text_size(tk_root, pane):
    # lobster-trace: TRLC_GUI.Zoom_Text
    size = TextSize(tk_root)
    default = tkinter.font.nametofont("TkDefaultFont", root=tk_root)
    italic, = pane.fonts
    before = italic.cget("size")
    zoom(pane, size, 2)
    assert italic.cget("size") == default.cget("size") == 2 * before
    assert italic.cget("slant") == "italic"
    zoom(pane, size, 1)
    assert italic.cget("size") == before


def many(tk_root, pane):
    """A TextSize, and 40 diagnostics in a window too short for them."""
    size = TextSize(tk_root)
    tk_root.geometry("600x250")
    pane.show([Diagnostic("/p/a.trlc", line, DiagnosticKind.ERROR, "m")
               for line in range(40)], Path("/p"))
    tk_root.update()
    return size, pane.tree.get_children("")


def test_a_selected_row_in_view_stays_in_view(tk_root, pane):
    # lobster-trace: TRLC_GUI.Zoom_Text
    size, rows = many(tk_root, pane)
    assert pane.place() is None  # nothing selected
    row = [row for row in rows if pane.tree.bbox(row)][-1]
    pane.tree.selection_set(row)
    place = pane.place()
    zoom(pane, size, 3)
    assert not pane.tree.bbox(row)  # larger rows pushed it out
    pane.restore(place)
    tk_root.update()
    assert pane.tree.bbox(row)


def test_a_selected_row_out_of_view_is_not_pulled_back(tk_root, pane):
    # lobster-trace: TRLC_GUI.Zoom_Text
    size, rows = many(tk_root, pane)
    pane.tree.selection_set(rows[0])
    pane.tree.yview_moveto(1)
    tk_root.update()
    place = pane.place()
    zoom(pane, size, 3)
    pane.restore(place)
    tk_root.update()
    assert not pane.tree.bbox(rows[0])


def test_a_row_selected_since_place_is_left_where_it_is(tk_root, pane):
    # lobster-trace: TRLC_GUI.Zoom_Text
    size, rows = many(tk_root, pane)
    pane.tree.selection_set(rows[0])
    place = pane.place()
    zoom(pane, size, 2)
    pane.tree.selection_set(rows[-1])
    pane.tree.see(rows[-1])
    pane.restore(place)
    tk_root.update()
    assert pane.tree.bbox(rows[-1])


def test_restoring_a_row_no_longer_shown_does_nothing(tk_root, pane):
    # lobster-trace: TRLC_GUI.Zoom_Text
    size, rows = many(tk_root, pane)
    pane.tree.selection_set(rows[0])
    place = pane.place()
    assert place == rows[0]
    pane.show((SHORT,), Path("/p"))
    zoom(pane, size, 2)
    pane.restore(place)
