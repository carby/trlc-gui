"""DetailsPane: the selected record's details (Record_Details; test plan,
section 4.3). Needs a display: see tk_root."""

import dataclasses
import itertools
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


CLICK_TIMES = itertools.count(1_000_000, 1000)


def click(pane, index):
    """Click the middle of the character at index, as the mouse would."""
    pane.text.see(index)
    pane.text.update()
    x, y, width, height = pane.text.bbox(index)
    x, y = x + width // 2, y + height // 2
    # Tk finds the tags under the mouse from where it last moved to. Each
    # click a second after the last, so Tk never sees a double click.
    time = next(CLICK_TIMES)
    pane.text.event_generate("<Motion>", x=x, y=y)
    pane.text.event_generate("<Button-1>", x=x, y=y, time=time)
    pane.text.event_generate("<ButtonRelease-1>", x=x, y=y, time=time + 5)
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


def test_a_click_on_a_link_follows_it(follower):
    # lobster-trace: TRLC_GUI.Follow_References
    pane, followed = follower
    tag, _ = pane.links[1]
    click(pane, f"{tag}.first")
    assert followed == ["Values.Other"]
    # Text that isn't a link follows nothing, and has no link.
    click(pane, "1.0")
    assert followed == ["Values.Other"]
    assert pane.link_at("1.0") is None
    assert pane.link_at(f"{tag}.first") == "Values.Other"


def test_markup_links_keep_the_text_and_its_indent(pane, project):
    # lobster-trace: TRLC_GUI.Follow_References
    loaded = ProjectLoader().load(project("markup_links"))
    pane.show(loaded.records["Marked.Links"], loaded.directory)
    assert shown(pane)[5:] == [
        "text: First [[A]] and [[ Marked . B ]],",
        "    then [[A, B, Links]] [[Marked.A]].",
    ]
    assert link_texts(pane) == [
        ("A", "Marked.A"), ("Marked . B", "Marked.B"), ("A", "Marked.A"),
        ("B", "Marked.B"), ("Links", "Marked.Links"),
        ("Marked.A", "Marked.A")]


def test_markup_with_no_spans_lists_its_unresolved_names_after_it():
    # lobster-trace: TRLC_GUI.Unresolved_References
    # Where the names are is unknown, so they are named after the text.
    value = MarkupValue("See [[Missing]], [[Known]] and [[P.Gone]].",
                        (ReferenceValue("Gaps.Missing"),
                         ReferenceValue("Gaps.Known", resolved=True),
                         ReferenceValue("P.Gone")))
    chunks = markup_chunks(value, "")
    assert "".join(chunk.text for chunk in chunks) == (
        "See [[Missing]], [[Known]] and [[P.Gone]]."
        " (unresolved: Gaps.Missing, P.Gone)")
    assert chunks[-1].tags == ("unresolved-mark",)
    assert not [chunk for chunk in chunks if chunk.target]


def test_markup_with_no_spans_has_no_links():
    # lobster-trace: TRLC_GUI.Follow_References
    # The loader gives none when it can't match names to references.
    value = MarkupValue("[[A]] and [[B]]",
                        (ReferenceValue("X.A", resolved=True),))
    chunks = markup_chunks(value, "")
    assert "".join(chunk.text for chunk in chunks) == "[[A]] and [[B]]"
    assert not [chunk for chunk in chunks if chunk.target]


@pytest.fixture
def follower(tk_root, project):
    """A pane showing Values.Every, and the names it followed."""
    followed = []
    pane = DetailsPane(tk_root, on_follow=followed.append)
    pane.frame.pack(fill="both", expand=True)
    tk_root.geometry("600x600")
    tk_root.update()
    loaded = ProjectLoader().load(project("all_value_kinds"))
    pane.show(loaded.records["Values.Every"], loaded.directory)
    return pane, followed


def point(pane, index):
    """The middle of the character at index, in the text's coordinates."""
    pane.text.see(index)
    pane.text.update()
    x, y, width, height = pane.text.bbox(index)
    return x + width // 2, y + height // 2


def test_leaving_a_link_brings_back_the_text_cursor(follower):
    # lobster-trace: TRLC_GUI.Follow_References
    pane, _ = follower
    before = pane.text.cget("cursor")
    tag, _ = pane.links[0]
    x, y = point(pane, f"{tag}.first")
    pane.text.event_generate("<Motion>", x=x, y=y)
    assert pane.text.cget("cursor") == "hand2"
    x, y = point(pane, "1.0")
    pane.text.event_generate("<Motion>", x=x, y=y)
    assert pane.text.cget("cursor") == before


def test_a_double_click_follows_once(follower):
    # lobster-trace: TRLC_GUI.Follow_References
    # Here the text stays as it was, so the second press is on the same
    # link; in the window it would be on whatever the follow showed.
    pane, followed = follower
    tag, _ = pane.links[1]
    x, y = point(pane, f"{tag}.first")
    pane.text.event_generate("<Motion>", x=x, y=y)
    start = next(CLICK_TIMES)
    for time in (start, start + 10):
        pane.text.event_generate("<Button-1>", x=x, y=y, time=time)
        pane.text.event_generate("<ButtonRelease-1>", x=x, y=y,
                                 time=time + 5)
    pane.text.update()
    assert followed == ["Values.Other"]


@pytest.mark.parametrize("state", [0x1, 0x4])
def test_a_click_with_shift_or_control_follows_nothing(follower, state):
    # lobster-trace: TRLC_GUI.Follow_References
    # Those extend or adjust a selection.
    pane, followed = follower
    tag, _ = pane.links[1]
    x, y = point(pane, f"{tag}.first")
    pane.text.event_generate("<Motion>", x=x, y=y)
    time = next(CLICK_TIMES)
    pane.text.event_generate("<Button-1>", x=x, y=y, state=state,
                             time=time)
    pane.text.event_generate("<ButtonRelease-1>", x=x, y=y,
                             state=state | 0x100, time=time + 5)
    pane.text.update()
    assert followed == []


def test_a_link_can_be_selected_by_dragging(follower):
    # lobster-trace: TRLC_GUI.Follow_References
    # Pressed on a link, dragged across it and released: text selected,
    # to copy, and nothing followed.
    pane, followed = follower
    tag, _ = pane.links[1]
    x, y = point(pane, f"{tag}.first")
    x2, _ = point(pane, f"{tag}.last - 1c")
    pane.text.event_generate("<Motion>", x=x, y=y)
    time = next(CLICK_TIMES)
    pane.text.event_generate("<Button-1>", x=x, y=y, time=time)
    pane.text.event_generate("<B1-Motion>", x=x2, y=y, state=0x100,
                             time=time + 100)
    pane.text.event_generate("<ButtonRelease-1>", x=x2, y=y, state=0x100,
                             time=time + 200)
    pane.text.update()
    assert pane.text.tag_ranges("sel")
    assert followed == []


def test_a_press_released_off_the_link_follows_nothing(follower):
    # lobster-trace: TRLC_GUI.Follow_References
    pane, followed = follower
    tag, _ = pane.links[1]
    x, y = point(pane, f"{tag}.first")
    x2, y2 = point(pane, "1.0")
    pane.text.event_generate("<Motion>", x=x, y=y)
    time = next(CLICK_TIMES)
    pane.text.event_generate("<Button-1>", x=x, y=y, time=time)
    pane.text.tag_remove("sel", "1.0", "end")
    pane.text.event_generate("<ButtonRelease-1>", x=x2, y=y2, state=0x100,
                             time=time + 5)
    pane.text.update()
    assert followed == []


def test_old_link_tags_are_deleted(pane, loaded):
    # lobster-trace: TRLC_GUI.Follow_References
    pane.show(loaded.records["Values.Every"], loaded.directory)
    pane.show(loaded.records["Values.Derived"], loaded.directory)
    assert sorted(tag for tag in pane.text.tag_names()
                  if tag.startswith("link") and tag != "link") == [
        "link0", "link1"]


def test_an_unresolved_reference_is_not_a_link(pane, loaded):
    # lobster-trace: TRLC_GUI.Follow_References
    # lobster-trace: TRLC_GUI.Unresolved_References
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
    # The same text, each reference marked, and no links.
    assert [line.replace(" (unresolved)", "") for line in shown(pane)] == (
        before)
    assert "".join(shown(pane)).count("(unresolved)") == 6
    assert pane.links == []
    assert not pane.text.tag_ranges("link")


def tagged(pane, tag):
    """The text of each range tagged tag, in order."""
    ranges = pane.text.tag_ranges(tag)
    return [pane.text.get(start, end)
            for start, end in zip(ranges[::2], ranges[1::2])]


def test_an_unresolved_reference_shows_its_name_marked(pane, project):
    # lobster-trace: TRLC_GUI.Unresolved_References
    # In markup, a field, a list and a tuple, next to resolved ones.
    loaded = ProjectLoader().load(project("unresolved"))
    pane.show(loaded.records["Gaps.Pointer"], loaded.directory)
    assert shown(pane)[5:] == [
        "text: See [[Missing (unresolved)]] and [[Known]].",
        "parent: Gaps.Missing (unresolved)",
        "links:",
        "    - Gaps.Known",
        "    - Gaps.Absent (unresolved)",
        "link: Link",
        "    target: Gaps.Gone (unresolved)",
        "    note: why",
    ]
    assert tagged(pane, "unresolved") == [
        "Missing", "Gaps.Missing", "Gaps.Absent", "Gaps.Gone"]
    assert tagged(pane, "unresolved-mark") == [" (unresolved)"] * 4
    # Only the resolved ones can be followed.
    assert link_texts(pane) == [("Known", "Gaps.Known"),
                                ("Gaps.Known", "Gaps.Known")]
    # Coloured, and marked in words, in italics, not by colour alone.
    assert pane.text.tag_cget("unresolved", "foreground") == (
        pane.text.tag_cget("unresolved-mark", "foreground")) != ""
    font = pane.text.tag_cget("unresolved-mark", "font")
    assert tkinter.font.nametofont(font, root=pane.text).cget(
        "slant") == "italic"


def test_a_reference_to_a_record_later_in_a_broken_file_is_a_link(
        pane, project):
    # lobster-trace: TRLC_GUI.Unresolved_References
    # trlc leaves it without a target after the parse error, but the
    # record is in the project, so it isn't unresolved.
    loaded = ProjectLoader().load(project("parse_errors"))
    pane.show(loaded.records["Broken.Good"], loaded.directory)
    assert "later: Broken.Last" in shown(pane)
    assert link_texts(pane) == [("Broken.Last", "Broken.Last")]
    assert not pane.text.tag_ranges("unresolved")


def key(widget, keysym, state=0):
    """Press keysym in widget, which has the focus, as the user would."""
    widget.event_generate("<KeyPress>", keysym=keysym, state=state)
    widget.update()


def current(pane):
    """The text of the current link, highlighted, or None."""
    ranges = pane.text.tag_ranges("current-link")
    return pane.text.get(*ranges) if ranges else None


@pytest.fixture
def keyed(tk_root, project):
    """Entries before and after a pane showing Values.Every, the pane
    focused, and the names it followed."""
    followed = []
    before = tkinter.Entry(tk_root)
    pane = DetailsPane(tk_root, on_follow=followed.append)
    after = tkinter.Entry(tk_root)
    for widget in (before, pane.frame, after):
        widget.pack()
    loaded = ProjectLoader().load(project("all_value_kinds"))
    pane.show(loaded.records["Values.Every"], loaded.directory)
    # The window first gets the focus, as from the window manager: Xvfb
    # runs none, and Tk sends key events only to a focused window.
    tk_root.focus_force()
    tk_root.update()
    pane.text.focus_force()
    tk_root.update()
    assert tk_root.focus_get() is pane.text
    return pane, followed, before, after, loaded


def test_tab_moves_from_link_to_link_and_on(keyed):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    pane, _, _, after, _ = keyed
    seen = []
    for _ in pane.links:
        key(pane.text, "Tab")
        seen.append((pane.current_link, current(pane)))
    assert seen == [(index, link) for index, (link, _) in
                    enumerate(link_texts(pane))]
    assert pane.text.focus_get() is pane.text
    key(pane.text, "Tab")  # past the last link
    assert pane.text.focus_get() is after
    # Leaving forgets the link, so nothing stays highlighted.
    assert pane.current_link is None and current(pane) is None


def test_shift_tab_moves_back_from_the_last_link_and_on(keyed):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    pane, _, before, _, _ = keyed
    last = len(pane.links) - 1
    key(pane.text, "Tab", state=0x1)
    assert pane.current_link == last
    # Shift+Tab as X11 often sends it.
    key(pane.text, "ISO_Left_Tab", state=0x1)
    assert pane.current_link == last - 1
    for _ in range(last - 1):
        key(pane.text, "Tab", state=0x1)
    assert pane.current_link == 0
    key(pane.text, "Tab", state=0x1)
    assert pane.text.focus_get() is before


def test_the_current_link_is_boxed_and_scrolled_into_view(keyed):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # Boxed, not only coloured, and on top of the link's own colours.
    pane, _, _, _, _ = keyed
    pane.text.configure(height=3)
    pane.text.update()
    key(pane.text, "Tab", state=0x1)  # the last link, far down
    tag, _ = pane.links[-1]
    assert pane.text.bbox(f"{tag}.first") is not None
    assert pane.text.tag_cget("current-link", "relief") == "solid"
    assert pane.text.tag_names(f"{tag}.first")[-1] == "current-link"


def test_enter_follows_the_current_link(keyed):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # lobster-trace: TRLC_GUI.Follow_References
    pane, followed, _, _, _ = keyed
    key(pane.text, "Return")  # no current link: nothing
    assert followed == []
    key(pane.text, "Tab")
    key(pane.text, "Tab")
    key(pane.text, "Return")
    key(pane.text, "KP_Enter")
    assert followed == ["Values.Other", "Values.Other"]
    # Enter never edits the text.
    assert shown(pane)[0] == "Values.Every"


def test_showing_a_record_starts_again_at_its_first_link(keyed):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    pane, _, _, _, loaded = keyed
    key(pane.text, "Tab")
    key(pane.text, "Tab")
    pane.show(loaded.records["Values.Derived"], loaded.directory)
    assert pane.current_link is None and current(pane) is None
    key(pane.text, "Tab")
    assert current(pane) == "Values.Base"


def test_with_no_links_tab_moves_straight_on(keyed):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    pane, _, before, after, loaded = keyed
    pane.show(loaded.records["Values.Other"], loaded.directory)
    assert pane.links == []
    key(pane.text, "Tab")
    assert pane.text.focus_get() is after
    pane.text.focus_set()
    pane.text.update()
    key(pane.text, "Tab", state=0x1)
    assert pane.text.focus_get() is before


def test_control_tab_leaves_the_details_past_every_link(keyed):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    pane, _, before, after, _ = keyed
    key(pane.text, "Tab")
    key(pane.text, "Tab", state=0x4)
    assert pane.text.focus_get() is after
    assert pane.current_link is None
    pane.text.focus_set()
    pane.text.update()
    key(pane.text, "Tab", state=0x5)  # Control+Shift+Tab
    assert pane.text.focus_get() is before


def test_another_widget_taking_the_focus_forgets_the_link(keyed):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    pane, _, before, _, _ = keyed
    key(pane.text, "Tab")
    before.focus_force()
    before.update()
    assert pane.current_link is None and current(pane) is None


def test_the_keys_scroll_on_from_the_current_link(keyed):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # Down, Page Down and Shift+arrows go on from the link Tab moved to,
    # not from the top.
    pane, _, _, _, _ = keyed
    pane.text.configure(height=3)
    pane.text.update()
    top = pane.text.yview()
    key(pane.text, "Next")
    assert pane.text.yview() != top
    key(pane.text, "Tab", state=0x1)  # the last link, far down
    tag, _ = pane.links[-1]
    assert pane.text.compare("insert", "==", f"{tag}.first")
    key(pane.text, "Down")
    assert pane.text.bbox(f"{tag}.first") is not None


def test_past_the_last_link_alone_in_the_window_starts_again(tk_root,
                                                             project):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # The tab order is a cycle: with nothing else to take the focus, Tab
    # past the last link comes back to the details, which must not stay
    # on that link for good.
    pane = DetailsPane(tk_root, on_follow=lambda fqn: None)
    pane.frame.pack()
    loaded = ProjectLoader().load(project("all_value_kinds"))
    pane.show(loaded.records["Values.Derived"], loaded.directory)
    tk_root.focus_force()
    tk_root.update()
    pane.text.focus_force()
    tk_root.update()
    for _ in pane.links:
        key(pane.text, "Tab")
    assert pane.current_link == len(pane.links) - 1
    key(pane.text, "Tab")
    assert tk_root.focus_get() is pane.text
    assert pane.current_link is None
    key(pane.text, "Tab")
    assert pane.current_link == 0


# The zoom steps (docs/gui/class-diagrams.md, "Text size"), which these tests
# give TkDefaultFont themselves.
STEPS = (0.8, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2, 2.5, 3)


@pytest.fixture
def zoomable(tk_root, loaded):
    """A pane showing Values.Every in a window too small for it, so that
    it scrolls and wraps, and zoom(factor), which sizes the text as the
    App will, up to restore()."""
    pane = DetailsPane(tk_root, on_follow=lambda fqn: None)
    pane.frame.pack(fill="both", expand=True)
    tk_root.geometry("300x120")
    pane.show(loaded.records["Values.Every"], loaded.directory)
    font = tkinter.font.nametofont("TkDefaultFont", root=tk_root)
    default = font.cget("size")

    def zoom(factor):
        font.configure(size=round(default * factor))
        pane.rescale(factor)
        tk_root.update()

    tk_root.update()
    return pane, zoom


def sizes(pane):
    """The sizes of the bold, title and italic fonts, as the tags use."""
    return [tkinter.font.nametofont(pane.text.tag_cget(tag, "font"),
                                    root=pane.text).cget("size")
            for tag in ("label", "title", "null")]


def margins(pane):
    """lmargin2 of each indent tag, by the number of spaces."""
    return {int(tag.removeprefix("indent")):
            int(str(pane.text.tag_cget(tag, "lmargin2")))
            for tag in pane.text.tag_names() if tag.startswith("indent")}


def check_sized(pane):
    size = pane.font.cget("size")
    assert sizes(pane) == [size, round(size * 1.3), size]
    assert (int(str(pane.text.tag_cget("title", "spacing3")))
            == pane.font.metrics("linespace"))
    assert margins(pane) == {spaces: pane.font.measure(" " * spaces)
                             for spaces in margins(pane)}
    assert margins(pane)


def test_fonts_and_indents_follow_the_text_size(zoomable):
    # lobster-trace: TRLC_GUI.Zoom_Text
    pane, zoom = zoomable
    check_sized(pane)
    before = sizes(pane), margins(pane), shown(pane)
    pane.next_link(1)
    pane.text.tag_add("sel", "2.0", "2.end")
    link = current(pane)
    for factor in (2, 1):
        zoom(factor)
        check_sized(pane)
        assert shown(pane) == before[2]
        assert pane.text.get("sel.first", "sel.last") == "Type: Item"
        assert pane.current_link == 0 and current(pane) == link
        assert (margins(pane) == before[1]) == (factor == 1)
    assert sizes(pane) == before[0]


def test_a_record_shown_while_zoomed_is_sized_too(zoomable, loaded):
    # lobster-trace: TRLC_GUI.Zoom_Text
    pane, zoom = zoomable
    zoom(2)
    for name in ("Values.Other", "Values.Every"):
        pane.show(loaded.records[name], loaded.directory)
        check_sized(pane)


def lines_from_top(pane, index):
    """How many display lines index is below the top one."""
    # None, not (0,), for none before Python 3.13.
    count = pane.text.count("@0,0", index, "displaylines")
    return count[0] if count else 0


@pytest.mark.parametrize("old, new", [
    *zip(STEPS, STEPS[1:]), *zip(STEPS[1:], STEPS), (1, 3), (3, 1)])
def test_the_top_line_stays_at_the_top(zoomable, old, new):
    # lobster-trace: TRLC_GUI.Zoom_Text
    pane, zoom = zoomable
    # A line of its own, and one that the long first field wraps to.
    for start in ("13.0", "6.0 + 1 display lines"):
        zoom(old)
        pane.text.yview(start)
        pane.text.update()
        top = pane.text.index("@0,0")
        assert top != "1.0"
        place = pane.place()
        zoom(new)
        # Away from there: with some fonts Tk alone stays close enough.
        pane.text.yview("1.0")
        pane.text.update()
        pane.restore(place)
        pane.text.update()
        assert abs(lines_from_top(pane, top)) <= 1


def test_the_top_line_comes_back_after_many_steps(zoomable):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # One place kept through every step up and back down, as while a key is
    # held.
    pane, zoom = zoomable
    pane.text.yview("6.0 + 1 display lines")
    pane.text.update()
    top = pane.text.index("@0,0")
    place = pane.place()
    for factor in (*STEPS[3:], *STEPS[-2:1:-1]):
        zoom(factor)
    # Away from there: with some fonts Tk alone ends up there.
    pane.text.yview("1.0")
    pane.text.update()
    pane.restore(place)
    pane.text.update()
    assert pane.text.index("@0,0") == top


def current_in_view(pane):
    tag, _ = pane.links[pane.current_link]
    return pane.text.bbox(f"{tag}.first") is not None


def test_a_current_link_in_view_stays_in_view(zoomable):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    pane, zoom = zoomable
    pane.next_link(-1)  # the last link, far down
    pane.text.update()
    assert current_in_view(pane)
    place = pane.place()
    zoom(3)
    # Keeping the top line alone would lose it.
    pane.text.yview(place[0])
    pane.text.update()
    assert not current_in_view(pane)
    pane.restore(place)
    pane.text.update()
    assert current_in_view(pane)


def test_a_current_link_out_of_view_is_not_pulled_back(zoomable):
    # lobster-trace: TRLC_GUI.Zoom_Text
    pane, zoom = zoomable
    pane.next_link(-1)
    pane.text.yview("1.0")
    pane.text.update()
    assert not current_in_view(pane)
    place = pane.place()
    zoom(2)
    pane.restore(place)
    pane.text.update()
    assert not current_in_view(pane)
    assert pane.text.index("@0,0") == "1.0"


def test_restore_after_another_record_was_shown(zoomable, loaded):
    # lobster-trace: TRLC_GUI.Zoom_Text
    pane, zoom = zoomable
    pane.next_link(-1)
    pane.text.update()
    place = pane.place()
    zoom(2)
    # A record with no links, and shorter than the place is far down.
    pane.show(loaded.records["Values.Other"], loaded.directory)
    pane.restore(place)
    pane.clear()
    pane.restore(place)
    assert shown(pane) == []


def heights(pane, line):
    """The height of each display line of line, all in view."""
    result = []
    index = f"{line}.0"
    while pane.text.compare(index, "<=", f"{line}.end"):
        result.append(pane.text.dlineinfo(index)[3])
        index = pane.text.index(f"{index} + 1 display lines")
    return result


def test_the_title_has_a_blank_lines_space_below(tk_root, pane, loaded):
    # lobster-trace: TRLC_GUI.Record_Details
    title_font = tkinter.font.nametofont(
        pane.text.tag_cget("title", "font"), root=pane.text)
    line = title_font.metrics("linespace")
    record = loaded.records["Values.Every"]
    # By the title's font, so that every line measured is in view with any
    # font: dlineinfo() gives None for one that isn't.
    tk_root.geometry(f"{title_font.measure(record.fqn) + 100}x{12 * line}")
    pane.show(record, loaded.directory)
    tk_root.update()
    blank, = heights(pane, 5)  # the blank line before the fields
    assert heights(pane, 1) == [line + blank]

    # A title that wraps has the space below its last display line only.
    pane.show(dataclasses.replace(record, fqn=record.fqn * 3),
              loaded.directory)
    tk_root.update()
    *others, last = heights(pane, 1)
    assert others and set(others) == {line}
    assert last == line + blank

    # Spacing, not a blank line: copied text has none.
    pane.text.tag_add("sel", "1.0", "2.end")
    tk_root.clipboard_clear()
    pane.text.event_generate("<<Copy>>")
    assert tk_root.clipboard_get() == (
        record.fqn * 3 + "\nType: Item")
