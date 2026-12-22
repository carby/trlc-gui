"""The text size of the window, and the column widths that follow it
(Zoom_Text).

Every widget, ttk style and menu that draws in one of Tk's named fonts
follows a change of that font by itself, so TextSize changes those. Only
what was derived from the fonts has to be redone: the Treeview's row height
here, and in the views their copies of the fonts and their column widths.
fit() and style_font() measure the columns for both lists.
"""

import tkinter.font
import tkinter.ttk as ttk

# Room around a column's text, in pixels. No theme reports a cell's
# padding and border as one number, so this is an allowance; a test
# measures every installed theme against it, as for app.SASH.
CELL_PADDING = 16

# Room around a row's line of text, in pixels: with it, rows keep Tk 8.6's
# own height of 20 at the usual default font.
ROW_PADDING = 3


class TextSize:
    """The one text size of the window: a factor of the default sizes."""

    # Uneven, as in browsers: one point at a time takes many presses.
    STEPS = (0.8, 0.9, 1, 1.1, 1.25, 1.5, 1.75, 2, 2.5, 3)

    def __init__(self, root):
        """Note the size of each of Tk's own fonts, those named Tk..., and
        set the row height, which ttk doesn't make follow the font."""
        self.root = root
        self.factor = 1
        self.defaults = {
            name: tkinter.font.nametofont(name, root=root).cget("size")
            for name in tkinter.font.names(root=root)
            if name.startswith("Tk")}
        self._set_row_height()

    def after(self, step):
        """The factor one step larger (1) or smaller (-1), the same one at
        either end, or 1 for step 0. Changes nothing."""
        if step == 0:
            return 1
        index = self.STEPS.index(self.factor) + step
        return self.STEPS[max(0, min(index, len(self.STEPS) - 1))]

    def set(self, factor):
        """Make every font factor times its default size, and the rows as
        high as they need. Always from the default, never from the size
        before, so rounding doesn't add up and 1 restores it exactly."""
        self.factor = factor
        for name, size in self.defaults.items():
            # A negative size is in pixels, and stays so.
            tkinter.font.nametofont(name, root=self.root).configure(
                size=round(size * factor))
        self._set_row_height()

    def _set_row_height(self):
        font = tkinter.font.nametofont("TkDefaultFont", root=self.root)
        ttk.Style(self.root).configure(
            "Treeview", rowheight=font.metrics("linespace") + ROW_PADDING)


def fit(tree, texts, heading, most):
    """The width of a column of tree holding texts under heading: the
    widest of them, plus CELL_PADDING, and no more than most. Each is
    measured in the font the theme gives it now."""
    rows = style_font(tree, "Treeview")
    heads = style_font(tree, "Treeview.Heading")
    # Each distinct text once: a long list repeats most of them.
    widest = max([heads.measure(heading)]
                 + [rows.measure(text) for text in set(texts)])
    return min(widest + CELL_PADDING, most)


def style_font(widget, style):
    """The font ttk's current theme draws style in, in widget's Tk: a
    named font as itself, so it follows changes to it, and any other as a
    Font built from it. TkDefaultFont when the theme sets none."""
    name = str(ttk.Style(widget).lookup(style, "font") or "TkDefaultFont")
    if name in tkinter.font.names(root=widget):
        return tkinter.font.nametofont(name, root=widget)
    return tkinter.font.Font(root=widget, font=name)
