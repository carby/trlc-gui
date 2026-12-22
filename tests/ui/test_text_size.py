"""TextSize: the one text size of the window (Zoom_Text; test plan, section
4.3). Needs a display: see tk_root."""

import tkinter.font
import tkinter.ttk as ttk

from trlc_gui.ui.text_size import TextSize


def named(root, name):
    return tkinter.font.nametofont(name, root=root)


def sizes(root):
    return {name: named(root, name).cget("size")
            for name in tkinter.font.names(root=root)}


def line_height(root):
    return named(root, "TkDefaultFont").metrics("linespace")


def test_steps_up_and_down_and_holds_at_the_ends(tk_root):
    # lobster-trace: TRLC_GUI.Zoom_Text
    size = TextSize(tk_root)
    assert size.factor == 1
    up = []
    while size.after(1) != size.factor:
        size.set(size.after(1))
        up.append(size.factor)
    assert up == [1.1, 1.25, 1.5, 1.75, 2, 2.5, 3]
    assert size.after(1) == 3
    down = []
    while size.after(-1) != size.factor:
        size.set(size.after(-1))
        down.append(size.factor)
    assert down == [2.5, 2, 1.75, 1.5, 1.25, 1.1, 1, 0.9, 0.8]
    assert size.after(-1) == 0.8


def test_step_0_is_the_default_from_anywhere_and_after_changes_nothing(
        tk_root):
    # lobster-trace: TRLC_GUI.Zoom_Text
    size = TextSize(tk_root)
    for factor in TextSize.STEPS:
        size.set(factor)
        before = sizes(tk_root)
        assert size.after(0) == 1
        size.after(1)
        size.after(-1)
        assert size.factor == factor and sizes(tk_root) == before


def test_each_size_is_taken_from_the_default(tk_root):
    # lobster-trace: TRLC_GUI.Zoom_Text
    named(tk_root, "TkDefaultFont").configure(size=10)
    # A size in pixels stays in pixels.
    named(tk_root, "TkTextFont").configure(size=-10)
    size = TextSize(tk_root)
    seen, pixels = [], []
    for factor in TextSize.STEPS:
        size.set(factor)
        seen.append(named(tk_root, "TkDefaultFont").cget("size"))
        pixels.append(named(tk_root, "TkTextFont").cget("size"))
    assert seen == [8, 9, 10, 11, 12, 15, 18, 20, 25, 30]
    assert pixels == [-number for number in seen]


def test_every_font_of_tks_is_set_and_1_restores_it_exactly(tk_root):
    # lobster-trace: TRLC_GUI.Zoom_Text
    own = tkinter.font.Font(root=tk_root, name="OwnFont", size=10)
    before = sizes(tk_root)
    size = TextSize(tk_root)
    size.set(3)
    changed = sizes(tk_root)
    for name, default in before.items():
        if name.startswith("Tk"):
            assert changed[name] == 3 * default, name
        else:
            assert changed[name] == default, name
    assert own.cget("size") == 10
    for factor in (0.8, 1.1, 2.5, 1):
        size.set(factor)
    assert sizes(tk_root) == before


def test_rows_are_at_least_as_high_as_a_line_at_every_step(tk_root):
    # lobster-trace: TRLC_GUI.Zoom_Text
    tree = ttk.Treeview(tk_root)
    tree.pack(fill="both", expand=True)
    row = tree.insert("", "end", text="Ag")
    size = TextSize(tk_root)
    # From the start, and then at every step.
    for factor in (None,) + TextSize.STEPS:
        if factor is not None:
            size.set(factor)
        tk_root.update()
        assert tree.bbox(row)[3] == line_height(tk_root) + 3, factor
