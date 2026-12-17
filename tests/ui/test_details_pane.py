"""DetailsPane: the selected record's details (Record_Details; test plan,
section 4.3). Needs a display: see tk_root."""

import dataclasses
import tkinter
import tkinter.font
from pathlib import Path

import pytest

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import FieldValue
from trlc_gui.ui.details_pane import DetailsPane, details


@pytest.fixture
def loaded(project):
    return ProjectLoader().load(project("all_value_kinds"))


@pytest.fixture
def pane(tk_root):
    pane = DetailsPane(tk_root)
    pane.frame.pack(fill="both", expand=True)
    tk_root.update()
    return pane


def shown(pane):
    return [line.rstrip() for line in
            pane.text.get("1.0", "end-1c").splitlines()]


def test_shows_type_name_file_line_and_every_field(pane, loaded):
    # lobster-trace: TRLC_GUI.Record_Details
    pane.show(loaded.records["Values.Every"], loaded.directory)
    assert shown(pane) == [
        "Values.Every",
        "Type: Item",
        "Name: Every",
        "File: items.trlc, line 12",
        "",
        "text: Builds on [[Base]] and [[Values.Other]].",
        "count: -3",
        "ratio: -1.25",
        "flag: false",
        "level: Level.High",
        "plain: plain text",
        "links:",
        "    - Values.Base",
        "    - Values.Other",
        "names:",
        "    - a",
        "    - b",
        "link: Link",
        "    target: Values.Base",
        "    note: why",
        "version: Version",
        "    major: 1",
        "    minor: 2",
        "parent: Values.Base",
        "gone: null",
    ]


def test_shows_empty_lists_and_strings_on_several_lines(pane, loaded):
    # lobster-trace: TRLC_GUI.Record_Details
    pane.show(loaded.records["Values.Base"], loaded.directory)
    assert "names: []" in shown(pane)
    pane.show(loaded.records["Values.Other"], loaded.directory)
    assert shown(pane)[5:7] == ["text: Declared after Every.",
                                "    On two lines."]


def test_the_next_record_replaces_the_last(pane, loaded):
    # lobster-trace: TRLC_GUI.Record_Details
    pane.show(loaded.records["Values.Every"], loaded.directory)
    pane.show(loaded.records["Values.Base"], loaded.directory)
    assert shown(pane)[0] == "Values.Base"
    assert "links: null" in shown(pane)
    pane.clear()
    assert shown(pane) == []


def test_a_file_outside_the_directory_is_shown_in_full(loaded):
    # lobster-trace: TRLC_GUI.Record_Details
    # Never from the loader, which only reads inside the directory.
    record = loaded.records["Values.Base"]
    text = "".join(text for text, _ in details(record, Path("/elsewhere")))
    assert f"File: {record.file}, line {record.line}" in text


def test_the_details_can_be_read_but_not_changed(tk_root, pane, loaded):
    # lobster-trace: TRLC_GUI.Record_Details
    pane.show(loaded.records["Values.Base"], loaded.directory)
    before = shown(pane)
    pane.text.focus_force()
    tk_root.update()
    for key in ("x", "Return", "BackSpace", "Delete"):
        pane.text.event_generate("<KeyPress>", keysym=key)
    tk_root.clipboard_clear()
    tk_root.clipboard_append("pasted")
    pane.text.event_generate("<<Paste>>")
    tk_root.update()
    assert shown(pane) == before
    # Still selectable, to copy from.
    pane.text.tag_add("sel", "1.0", "1.end")
    assert pane.text.get("sel.first", "sel.last") == "Values.Base"


def test_a_click_focuses_the_details_and_selected_text_copies(tk_root,
                                                              pane, loaded):
    # lobster-trace: TRLC_GUI.Record_Details
    pane.show(loaded.records["Values.Base"], loaded.directory)
    # The window first gets the focus, as a click on it would give it from
    # the window manager. Xvfb runs none, and without the window's focus a
    # click only marks the widget that would get it, and focus_get() is None.
    tk_root.focus_force()
    tk_root.update()
    assert tk_root.focus_get() is not pane.text
    pane.text.event_generate("<Button-1>", x=10, y=10)
    pane.text.event_generate("<ButtonRelease-1>", x=10, y=10)
    tk_root.update()
    assert tk_root.focus_get() is pane.text
    pane.text.tag_add("sel", "2.0", "2.end")
    tk_root.clipboard_clear()
    pane.text.event_generate("<<Copy>>")
    assert tk_root.clipboard_get() == "Type: Item"


def test_wrapped_lines_keep_their_indent_and_null_is_italic(pane, loaded):
    # lobster-trace: TRLC_GUI.Record_Details
    pane.show(loaded.records["Values.Every"], loaded.directory)
    lines = shown(pane)
    item = lines.index("    - Values.Base") + 1
    margins = [int(str(pane.text.tag_cget(tag, "lmargin2")))
               for tag in pane.text.tag_names(f"{item}.0")]
    assert margins == [pane.font.measure("    ")]
    top = lines.index("count: -3") + 1
    assert not [tag for tag in pane.text.tag_names(f"{top}.0")
                if tag.startswith("indent")]
    gone = lines.index("gone: null") + 1
    font = pane.text.tag_cget("null", "font")
    assert "null" in pane.text.tag_names(f"{gone}.6")
    # Asked for, not actual: a display may have no italic of the font.
    assert tkinter.font.nametofont(font, root=pane.text).cget(
        "slant") == "italic"


def test_the_details_are_in_the_tab_order(tk_root):
    # lobster-trace: TRLC_GUI.Record_Details
    # Tk leaves a disabled widget out of the tab order unless takefocus.
    # The order is the order the widgets were made in.
    before = tkinter.Entry(tk_root)
    pane = DetailsPane(tk_root)
    after = tkinter.Entry(tk_root)
    for widget in (before, pane.frame, after):
        widget.pack()
    tk_root.update()
    assert before.tk_focusNext() is pane.text
    assert pane.text.tk_focusNext() is after
    assert pane.text.tk_focusPrev() is before


def test_a_value_of_an_unknown_kind_is_a_bug(loaded):
    # lobster-trace: TRLC_GUI.Record_Details
    record = loaded.records["Values.Base"]
    strange = dataclasses.replace(record, fields=(
        dataclasses.replace(record.fields[0], value=FieldValue()),))
    with pytest.raises(TypeError, match="unexpected field value FieldValue"):
        details(record=strange, directory=loaded.directory)


def test_a_record_whose_checks_stopped_says_so(pane, project):
    # lobster-trace: TRLC_GUI.Record_Checks_Stopped
    loaded = ProjectLoader().load(project("check_results"))
    pane.show(loaded.records["Checked.Unbounded"], loaded.directory)
    assert shown(pane)[:6] == [
        "Checked.Unbounded",
        "Type: Bounded",
        "Name: Unbounded",
        "File: items.trlc, line 19",
        "Checks: stopped at a fatal error; any later checks were not run",
        "",
    ]
    pane.show(loaded.records["Checked.Large"], loaded.directory)
    assert not any(line.startswith("Checks:") for line in shown(pane))
