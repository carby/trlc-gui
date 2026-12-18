"""DetailsPane: the selected record's details (Record_Details; test plan,
section 4.3). Needs a display: see tk_root."""

import dataclasses
import tkinter
import tkinter.font
from pathlib import Path

import pytest

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import (FieldValue, ListValue, MarkupValue,
                                    ReferenceValue, TupleValue)
from trlc_gui.ui.details_pane import DetailsPane, details, markup_chunks


@pytest.fixture
def loaded(project):
    return ProjectLoader().load(project("all_value_kinds"))


@pytest.fixture
def pane(tk_root):
    pane = DetailsPane(tk_root, on_follow=lambda fqn: None)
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
    text = "".join(chunk.text
                   for chunk in details(record, Path("/elsewhere")))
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
    pane = DetailsPane(tk_root, on_follow=lambda fqn: None)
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


def link_texts(pane):
    """(text, full name) of each link, in the order shown."""
    return [(pane.text.get(*pane.text.tag_ranges(tag)), target)
            for tag, target in pane.links]


def click(pane, index):
    """Click the middle of the character at index, as the mouse would."""
    pane.text.see(index)
    pane.text.update()
    x, y, width, height = pane.text.bbox(index)
    x, y = x + width // 2, y + height // 2
    # Tk finds the tags under the mouse from where it last moved to.
    pane.text.event_generate("<Motion>", x=x, y=y)
    pane.text.event_generate("<Button-1>", x=x, y=y)
    pane.text.event_generate("<ButtonRelease-1>", x=x, y=y)
    pane.text.update()


def test_every_resolved_reference_is_a_link(pane, loaded):
    # lobster-trace: TRLC_GUI.Follow_References
    # In markup, a list, a tuple and a reference field, in order.
    pane.show(loaded.records["Values.Every"], loaded.directory)
    assert link_texts(pane) == [
        ("Base", "Values.Base"),
        ("Values.Other", "Values.Other"),
        ("Values.Base", "Values.Base"),
        ("Values.Other", "Values.Other"),
        ("Values.Base", "Values.Base"),
        ("Values.Base", "Values.Base"),
    ]
    # Inside a list of mixed references and tuples too.
    pane.show(loaded.records["Values.Derived"], loaded.directory)
    assert link_texts(pane) == [("Values.Base", "Values.Base"),
                                ("Values.Other", "Values.Other")]
    # Underlined, so a link doesn't rely on colour.
    assert int(pane.text.tag_cget("link", "underline")) == 1


def test_a_click_on_a_link_follows_it(tk_root, project):
    # lobster-trace: TRLC_GUI.Follow_References
    followed = []
    pane = DetailsPane(tk_root, on_follow=followed.append)
    pane.frame.pack(fill="both", expand=True)
    tk_root.geometry("600x600")
    tk_root.update()
    loaded = ProjectLoader().load(project("all_value_kinds"))
    pane.show(loaded.records["Values.Every"], loaded.directory)
    tag, _ = pane.links[1]
    click(pane, f"{tag}.first")
    assert followed == ["Values.Other"]
    # Text that isn't a link follows nothing, and has no link.
    click(pane, "1.0")
    assert followed == ["Values.Other"]
    assert pane.link_at("1.0") is None
    assert pane.link_at(f"{tag}.first") == "Values.Other"


def test_markup_links_keep_the_text_and_its_indent(pane, loaded):
    # lobster-trace: TRLC_GUI.Follow_References
    pane.show(loaded.records["Values.Every"], loaded.directory)
    assert "text: Builds on [[Base]] and [[Values.Other]]." in shown(pane)


@pytest.mark.parametrize("text, names", [
    ("[[A]]", ["A"]),
    ("See [[A, P.B]] and [[ C ]].", ["A", "P.B", "C"]),
    ("[[P . B]]", ["P . B"]),
    ("[[A,\n    B]]", ["A", "B"]),
    ("no lists [here] ]] [", []),
])
def test_markup_names_are_found_as_trlc_reads_them(text, names):
    # lobster-trace: TRLC_GUI.Follow_References
    references = tuple(ReferenceValue(f"X.{n}", resolved=True)
                       for n in range(len(names)))
    chunks = markup_chunks(MarkupValue(text.replace("\n    ", "\n"),
                                       references), "")
    assert "".join(chunk.text for chunk in chunks) == text
    assert [chunk.text for chunk in chunks if chunk.target] == names
    assert [chunk.target for chunk in chunks if chunk.target] == [
        reference.target_fqn for reference in references]


def test_markup_whose_names_do_not_match_its_references_has_no_links():
    # lobster-trace: TRLC_GUI.Follow_References
    # Better no link than one to the wrong record.
    value = MarkupValue("[[A]] and [[B]]",
                        (ReferenceValue("X.A", resolved=True),))
    chunks = markup_chunks(value, "")
    assert "".join(chunk.text for chunk in chunks) == value.text
    assert not [chunk for chunk in chunks if chunk.target]


def test_a_markup_string_on_several_lines_keeps_its_indent():
    # lobster-trace: TRLC_GUI.Follow_References
    value = MarkupValue("one [[A]]\ntwo [[B]]",
                        (ReferenceValue("X.A", resolved=True),
                         ReferenceValue("X.B", resolved=True)))
    assert "".join(chunk.text for chunk in markup_chunks(value, "  ")) == (
        "one [[A]]\n      two [[B]]")


def test_an_unresolved_reference_is_not_a_link(pane, loaded):
    # lobster-trace: TRLC_GUI.Follow_References
    # Every kind of reference, each marked unresolved, as the loader marks
    # one to a record that isn't in the project.
    def unresolve(value):
        if isinstance(value, ReferenceValue):
            return dataclasses.replace(value, resolved=False)
        if isinstance(value, MarkupValue):
            return dataclasses.replace(value, references=tuple(
                map(unresolve, value.references)))
        if isinstance(value, ListValue):
            return dataclasses.replace(value, items=tuple(
                map(unresolve, value.items)))
        if isinstance(value, TupleValue):
            return dataclasses.replace(value, fields=tuple(
                dataclasses.replace(field, value=unresolve(field.value))
                for field in value.fields))
        return value
    record = loaded.records["Values.Every"]
    pane.show(record, loaded.directory)
    before = shown(pane)
    unresolved = dataclasses.replace(record, fields=tuple(
        dataclasses.replace(field, value=unresolve(field.value))
        for field in record.fields))
    pane.show(unresolved, loaded.directory)
    assert shown(pane) == before
    assert pane.links == []
    assert not pane.text.tag_ranges("link")
