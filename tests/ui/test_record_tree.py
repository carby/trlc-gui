"""RecordTree: the record list on screen, grouped by package and section
(Record_List; test plan, section 4.3). Needs a display: see tk_root."""

import tkinter.font
import tkinter.ttk as ttk
from pathlib import Path

import pytest

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import (ChecksStatus, Diagnostic, DiagnosticKind,
                                    Project, Record)
from trlc_gui.ui.record_tree import (NAME_MIN_WIDTH, PROBLEMS_MAX_WIDTH,
                                     TYPE_MAX_WIDTH, RecordTree)
from trlc_gui.ui.text_size import CELL_PADDING, TextSize, style_font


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


def test_selecting_a_record_reports_it_and_a_group_none(tk_root, project):
    # lobster-trace: TRLC_GUI.Record_Details
    # lobster-trace: TRLC_GUI.Clear_Details_On_Group
    selected = []
    view = RecordTree(tk_root, on_select=selected.append)
    view.frame.pack(fill="both", expand=True)
    loaded = ProjectLoader().load(project("sections"))
    view.show(loaded)
    section = view.tree.parent("Docs.Layers")
    package = view.tree.parent(section)
    for row in ("Docs.Layers", package, section, "Docs.Intro"):
        view.tree.selection_set(row)
        tk_root.update()
    assert selected == ["Docs.Layers", None, None, "Docs.Intro"]
    # show() deleting the selected row reports nothing.
    view.show(loaded)
    tk_root.update()
    assert selected == ["Docs.Layers", None, None, "Docs.Intro"]


def test_no_selected_row_reports_nothing(tk_root, project):
    # lobster-trace: TRLC_GUI.Clear_Details_On_Group
    selected = []
    view = RecordTree(tk_root, on_select=selected.append)
    view.frame.pack(fill="both", expand=True)
    loaded = ProjectLoader().load(project("sections"))
    view.show(loaded)
    # show() deletes the selected group row.
    view.tree.selection_set(view.tree.get_children("")[0])
    tk_root.update()
    before = list(selected)
    view.show(loaded)
    tk_root.update()
    assert selected == before
    # The event comes later, and finds the rows already replaced: it must
    # not count as a group row, which would clear the details.
    view.tree.selection_set(view.tree.get_children("")[0])
    view.show(loaded)
    tk_root.update()
    assert selected == before


def test_a_filter_lists_only_its_records_and_drops_empty_groups(tk_root,
                                                                project):
    # lobster-trace: TRLC_GUI.Search
    # Views is two sections deep; Notes and Testing are left with nothing.
    loaded = ProjectLoader().load(project("sections"))
    view = shown(tk_root, loaded)
    view.show(loaded, {"Docs.Views", "Docs.Intro"})
    assert rows(view.tree) == [
        ("Docs", "package", [
            ("Intro", "record", []),
            ("Design", "section", [
                ("UI", "section", [("Views", "record", [])]),
            ]),
        ]),
    ]
    view.show(loaded, set())
    assert view.tree.get_children() == ()


def test_select_scrolls_to_a_listed_record_and_says_if_it_is(tk_root,
                                                             project):
    # lobster-trace: TRLC_GUI.Search
    loaded = ProjectLoader().load(project("sections"))
    view = shown(tk_root, loaded)
    view.tree.configure(height=1)
    tk_root.update()
    assert view.select("Notes.Remember") is True
    tk_root.update()
    assert view.selected() == "Notes.Remember"
    assert view.tree.bbox("Notes.Remember")  # scrolled into view
    view.show(loaded, {"Docs.Intro"})
    view.select("Docs.Intro")
    assert view.select("Notes.Remember") is False
    assert view.selected() is None and view.tree.selection() == ()
    # A group row selected is no record.
    view.tree.selection_set(view.tree.get_children("")[0])
    assert view.selected() is None


def test_a_record_whose_checks_stopped_says_so(tk_root, project):
    # lobster-trace: TRLC_GUI.Record_Checks_Stopped
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    # lobster-trace: TRLC_GUI.Partial_Results
    # In words, in the Problems column, so it doesn't rely on colour;
    # nothing for a record whose checks all ran, failed or not.
    loaded = ProjectLoader().load(project("check_results"))
    view = shown(tk_root, loaded)
    problems = {fqn: view.tree.set(fqn, "problems")
                for fqn in loaded.records}
    # Each stopped record has an error, the one that stopped it.
    stopped = "1 error, checks stopped"
    assert problems == {
        "Checked.Fine": "", "Checked.Negative": "1 warning",
        "Checked.Large": "1 error",
        "Checked.Unlucky": stopped, "Checked.Unbounded": stopped,
        "Checked.Unflagged": stopped, "Checked.Within": ""}
    assert view.tree.heading("problems", "text") == "Problems"
    assert view.tree["displaycolumns"] == ("type", "problems")
    assert view.tree.set("Checked.Unlucky", "type") == "Item"


def test_a_filtered_list_still_says_so(tk_root, project):
    # lobster-trace: TRLC_GUI.Record_Checks_Stopped
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    loaded = ProjectLoader().load(project("check_results"))
    view = shown(tk_root, loaded)
    widths = width(view, "type"), width(view, "problems")
    view.show(loaded, {"Checked.Unlucky"})
    assert view.tree.set("Checked.Unlucky", "problems") == \
        "1 error, checks stopped"
    # The column stays while the search hides every stopped record.
    view.show(loaded, {"Checked.Fine"})
    assert view.tree["displaycolumns"] == ("type", "problems")
    # Nor do the widths change while typing: they follow the project.
    assert (width(view, "type"), width(view, "problems")) == widths


def test_a_project_with_no_problems_shows_no_problems_column(tk_root,
                                                            project):
    # lobster-trace: TRLC_GUI.Record_Checks_Stopped
    # Its width goes to the names; and it goes again for the next project.
    view = shown(tk_root, ProjectLoader().load(project("check_results")))
    view.show(ProjectLoader().load(project("sections")))
    assert view.tree["displaycolumns"] == ("type",)


def test_the_names_keep_some_width_in_a_narrow_list(tk_root, project):
    # lobster-trace: TRLC_GUI.Record_Checks_Stopped
    # lobster-trace: TRLC_GUI.One_Window
    view = shown(tk_root, ProjectLoader().load(project("check_results")))
    assert view.tree.column("#0", "minwidth") == NAME_MIN_WIDTH > 0


def made_up(*diagnostics):
    """A project of one record, P.A, with diagnostics on it."""
    record = Record("P.A", "A", "T", "P", (), "/p/a.trlc", 1)
    return Project(Path("/p"), {"P.A": record},
                   [Diagnostic("/p/a.trlc", 1, kind, "m", record="P.A")
                    for kind in diagnostics],
                   {}, ChecksStatus.COMPLETE, None)


@pytest.mark.parametrize("kinds, text", [
    ((), ""),
    ((DiagnosticKind.ERROR,), "1 error"),
    ((DiagnosticKind.CHECK_WARNING,), "1 warning"),
    ((DiagnosticKind.ERROR, DiagnosticKind.CHECK_ERROR,
      DiagnosticKind.ISSUE), "2 errors, 1 warning"),
    ((DiagnosticKind.WARNING, DiagnosticKind.ISSUE), "2 warnings"),
])
def test_a_record_shows_its_errors_and_warnings(tk_root, kinds, text):
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    # In words, a count left out when it is none, and nothing at all for
    # a record with no diagnostics.
    view = shown(tk_root, made_up(*kinds))
    assert view.tree.set("P.A", "problems") == text
    assert view.tree["displaycolumns"] == (
        ("type", "problems") if text else ("type",))


def width(view, column):
    return view.tree.column(column, "width")


def test_the_problems_column_fits_its_longest_text(tk_root):
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    # Rows in a font set in pixels, small enough that the text fits under
    # PROBLEMS_MAX_WIDTH whatever fonts the machine has: X core fonts vary
    # with the packages installed, and a wide one passes the cap.
    font = tkinter.font.Font(root=tk_root, size=-10)
    ttk.Style(tk_root).configure("Treeview", font=font)
    view = shown(tk_root, made_up(*[DiagnosticKind.ERROR] * 12,
                                  *[DiagnosticKind.WARNING] * 3))
    text = view.tree.set("P.A", "problems")
    assert text == "12 errors, 3 warnings"
    rows = style_font(view.tree, "Treeview")
    assert rows.measure(text) + CELL_PADDING < PROBLEMS_MAX_WIDTH
    assert width(view, "problems") >= rows.measure(text) + CELL_PADDING
    # A short text: the heading sets the width, in the headings' font.
    view.show(made_up(DiagnosticKind.ERROR))
    heads = style_font(view.tree, "Treeview.Heading")
    assert width(view, "problems") >= heads.measure("Problems") + CELL_PADDING
    assert width(view, "problems") < rows.measure(text)


def test_a_long_text_is_capped(tk_root):
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    # The names keep room; the details and the diagnostics say the rest.
    view = shown(tk_root, made_up(*[DiagnosticKind.ERROR] * 120,
                                  *[DiagnosticKind.WARNING] * 300))
    assert width(view, "problems") == PROBLEMS_MAX_WIDTH


def test_the_type_column_fits_its_longest_type(tk_root, project):
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    # Narrower than its cap for short type names, which leaves the
    # Problems column room.
    view = shown(tk_root, ProjectLoader().load(project("check_results")))
    rows = style_font(view.tree, "Treeview")
    assert rows.measure("Flagged") + CELL_PADDING <= width(view, "type") \
        < TYPE_MAX_WIDTH


def test_every_theme_fits_the_columns_within_the_allowance(tk_root, project):
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    # Each theme's own cell padding fits in CELL_PADDING, measured in its
    # own fonts.
    style = ttk.Style(tk_root)
    view = shown(tk_root, made_up(*[DiagnosticKind.ERROR] * 2,
                                  DiagnosticKind.WARNING))
    for theme in style.theme_names():
        style.theme_use(theme)
        view.show(made_up(*[DiagnosticKind.ERROR] * 2,
                          DiagnosticKind.WARNING))
        tk_root.update()
        padding = style.lookup("Treeview", "padding") or 0
        rows = style_font(view.tree, "Treeview")
        needed = rows.measure("2 errors, 1 warning") + 2 * 4 + \
            2 * tk_root.winfo_fpixels(padding)
        assert needed <= width(view, "problems"), theme


def mapped(tk_root, size="475x400"):
    """A RecordTree on screen and still empty, as the App's is when a load
    ends. A list loaded before it is mapped lays out its columns another
    way, so shown() would not do here."""
    view = RecordTree(tk_root, on_select=lambda fqn: None)
    view.frame.pack(fill="both", expand=True)
    tk_root.geometry(size)
    tk_root.update()
    return view


def gap(view):
    """The width of the list that no column takes, negative when the
    columns are wider than the list."""
    columns = ("#0",) + tuple(view.tree["displaycolumns"])
    return view.tree.winfo_width() - sum(width(view, name)
                                         for name in columns)


def border(view):
    """The gap of an empty list: its border, which differs by theme."""
    edges = gap(view)
    assert 0 <= edges < 10
    return edges


def test_the_columns_fill_the_list_however_wide_it_is(tk_root, project):
    # lobster-trace: TRLC_GUI.Record_List
    view = mapped(tk_root)
    expected = border(view)
    view.show(ProjectLoader().load(project("sections")))
    tk_root.update()
    assert gap(view) == expected
    for size in ("800x400", "400x400"):
        tk_root.geometry(size)
        tk_root.update()
        assert gap(view) == expected, size


def test_the_columns_fit_the_list_for_the_next_project(tk_root, project):
    # lobster-trace: TRLC_GUI.Record_List
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    # The Problems column comes and goes, and the names make room for it.
    view = mapped(tk_root)
    expected = border(view)
    clean = ProjectLoader().load(project("sections"))
    problems = ProjectLoader().load(project("check_results"))
    for loaded in (clean, problems, clean):
        view.show(loaded)
        tk_root.update()
        assert gap(view) == expected
        assert view.tree.xview() == (0.0, 1.0)
        assert width(view, "#0") > NAME_MIN_WIDTH


def test_a_list_too_narrow_for_its_columns_crops_the_last(tk_root, project):
    # lobster-trace: TRLC_GUI.Record_List
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    # The names keep their least width, and the columns fill the list again
    # once it has room.
    view = mapped(tk_root)
    expected = border(view)
    view.show(ProjectLoader().load(project("check_results")))
    tk_root.update()
    tk_root.geometry("150x400")
    tk_root.update()
    assert width(view, "#0") == NAME_MIN_WIDTH
    assert gap(view) < 0
    tk_root.geometry("475x400")
    tk_root.update()
    assert gap(view) == expected


def zoom(view, size, factor):
    """Change the text size as App does, and let Tk lay the list out."""
    size.set(factor)
    view.rescale(factor)
    view.frame.update()


def listed(*names, type_name="T", kinds=(), stopped=False):
    """A project of the records names in package P, each with a diagnostic
    of every one of kinds."""
    records = {f"P.{name}": Record(f"P.{name}", name, type_name, "P", (),
                                   "/p/a.trlc", 1, checks_stopped=stopped)
               for name in names}
    return Project(Path("/p"), records,
                   [Diagnostic("/p/a.trlc", 1, kind, "m", record=fqn)
                    for fqn in records for kind in kinds],
                   {}, ChecksStatus.COMPLETE, None)


# A Problems text well past its cap: "120 errors, 300 warnings, ...".
MANY = (DiagnosticKind.ERROR,) * 120 + (DiagnosticKind.WARNING,) * 300


def fitted(view, column, text, heading, most):
    """The width column should have, holding text under heading."""
    rows = style_font(view.tree, "Treeview")
    heads = style_font(view.tree, "Treeview.Heading")
    widest = max(rows.measure(text), heads.measure(heading))
    return min(widest + CELL_PADDING, most)


@pytest.mark.parametrize("type_name, kinds, stopped", [
    ("Flagged", (DiagnosticKind.ERROR,), False),
    ("Long" * 30, MANY, True)])
def test_the_columns_hold_their_texts_up_to_the_scaled_caps(tk_root,
                                                            type_name, kinds,
                                                            stopped):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    size = TextSize(tk_root)
    view = shown(tk_root, listed("A", type_name=type_name, kinds=kinds,
                                 stopped=stopped))
    text = view.tree.set("P.A", "problems")
    for factor in TextSize.STEPS:
        zoom(view, size, factor)
        assert width(view, "type") == fitted(
            view, "type", type_name, "Type",
            round(TYPE_MAX_WIDTH * factor)), factor
        assert width(view, "problems") == fitted(
            view, "problems", text, "Problems",
            round(PROBLEMS_MAX_WIDTH * factor)), factor
        assert view.tree.column("#0", "minwidth") == \
            round(NAME_MIN_WIDTH * factor), factor


def test_a_project_shown_while_zoomed_gets_the_scaled_caps(tk_root):
    # lobster-trace: TRLC_GUI.Zoom_Text
    size = TextSize(tk_root)
    view = shown(tk_root, listed("A"))
    zoom(view, size, 2)
    view.show(listed("B", type_name="Long" * 30, kinds=MANY, stopped=True))
    assert width(view, "type") == 2 * TYPE_MAX_WIDTH
    assert width(view, "problems") == 2 * PROBLEMS_MAX_WIDTH
    assert view.tree.column("#0", "minwidth") == 2 * NAME_MIN_WIDTH


def test_back_at_the_default_size_the_columns_are_as_before(tk_root,
                                                            project):
    # lobster-trace: TRLC_GUI.Zoom_Text
    size = TextSize(tk_root)
    view = mapped(tk_root, "1000x400")
    expected = border(view)
    view.show(ProjectLoader().load(project("check_results")))
    tk_root.update()
    before = [width(view, name) for name in ("#0", "type", "problems")]
    for factor in (1.5, 3, 0.8, 1):
        zoom(view, size, factor)
    assert [width(view, name)
            for name in ("#0", "type", "problems")] == before
    assert gap(view) == expected


def many(tk_root):
    """A TextSize and a list of 40 records in a window too short for
    them."""
    size = TextSize(tk_root)
    tk_root.geometry("400x250")
    view = shown(tk_root, listed(*[f"R{number:02}" for number in range(40)]))
    return size, view


def test_a_selected_row_in_view_stays_in_view(tk_root):
    # lobster-trace: TRLC_GUI.Zoom_Text
    size, view = many(tk_root)
    assert view.place() is None  # nothing selected
    row = [fqn for fqn in view.tree.get_children(
        view.tree.get_children()[0]) if view.tree.bbox(fqn)][-1]
    view.tree.selection_set(row)
    place = view.place()
    zoom(view, size, 3)
    assert not view.tree.bbox(row)  # larger rows pushed it out
    view.restore(place)
    tk_root.update()
    assert view.tree.bbox(row)


def test_a_selected_row_out_of_view_is_not_pulled_back(tk_root):
    # lobster-trace: TRLC_GUI.Zoom_Text
    size, view = many(tk_root)
    view.tree.selection_set("P.R00")
    view.tree.yview_moveto(1)
    tk_root.update()
    place = view.place()
    zoom(view, size, 3)
    view.restore(place)
    tk_root.update()
    assert not view.tree.bbox("P.R00")


def test_restoring_a_row_no_longer_listed_does_nothing(tk_root):
    # lobster-trace: TRLC_GUI.Zoom_Text
    size, view = many(tk_root)
    view.tree.selection_set("P.R00")
    place = view.place()
    assert place == "P.R00"
    view.show(listed("Other"))
    zoom(view, size, 2)
    view.restore(place)
