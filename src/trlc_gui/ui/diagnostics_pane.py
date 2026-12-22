"""The diagnostics: every error, warning and lint issue trlc reported, with
its file, line, message and lint category (Show_Diagnostics), and the
record it belongs to, or "no record" (Unattached_Diagnostics).

A ttk.Treeview with one row per diagnostic, in the order trlc reported
them. trlc's explanation, where there is one, is in rows of its own under
the message, one per line, since a Treeview row shows a single line. The
message is the last column, so the category stays in view when a message
is long. It is at least as wide as its longest message or explanation line,
with no cap, so a horizontal scrollbar reaches the end of each. The other
columns are as wide as their longest text, up to a cap, so the message keeps
what they don't need at any text size (Zoom_Text).
"""

import tkinter.font
import tkinter.ttk as ttk
from pathlib import Path

from trlc_gui.ui.text_size import CELL_PADDING, fit, style_font

COLUMNS = ("kind", "file", "line", "record", "category", "message")

# A record's full name always has a dot, so this can't be one.
NO_RECORD = "no record"

# The most each column but the message takes, in pixels, and the least any
# column does, at the default text size.
MAX_WIDTHS = {"kind": 90, "file": 160, "line": 50, "record": 160,
              "category": 150}
MIN_WIDTH = 40
MESSAGE_MIN_WIDTH = 200


class DiagnosticsPane:
    """Shows a Project's diagnostics."""

    def __init__(self, parent, on_select=None):
        """on_select(diagnostic) is called when the user selects a
        diagnostic's row, or one of its explanation rows
        (Jump_To_Diagnostic)."""
        self.on_select = on_select or (lambda diagnostic: None)
        self.rows = {}  # row id -> the Diagnostic it shows
        self.directory = None  # the project's, as show() last got it
        self.frame = ttk.Frame(parent)
        # Headings only: the explanation rows sit under the message, not
        # indented under a tree column.
        self.tree = ttk.Treeview(self.frame, columns=COLUMNS,
                                 show="headings", selectmode="browse")
        # Each column's cells, and the explanation lines, as show() last
        # got them.
        self.texts = {column: [] for column in COLUMNS}
        self.explanations = []
        self.factor = 1  # the text size, as rescale() last got it
        for column in COLUMNS:
            anchor = "e" if column == "line" else "w"
            self.tree.heading(column, text=column.capitalize(), anchor=anchor)
            # The message column takes the extra width.
            self.tree.column(column, width=MAX_WIDTHS.get(column, 300),
                             minwidth=(MESSAGE_MIN_WIDTH
                                       if column == "message" else MIN_WIDTH),
                             stretch=column == "message", anchor=anchor)
        down = ttk.Scrollbar(self.frame, orient="vertical",
                             command=self.tree.yview)
        across = ttk.Scrollbar(self.frame, orient="horizontal",
                               command=self.tree.xview)
        self.tree.configure(yscrollcommand=down.set,
                            xscrollcommand=across.set)
        # The scrollbars first: when the window shrinks, the packer takes
        # space from what was packed last.
        across.pack(side="bottom", fill="x")
        down.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        # Without a tree column there is nothing to show a closed row by,
        # so Left or a double-click mustn't hide an explanation.
        self.tree.bind("<<TreeviewClose>>", self._keep_open)
        self.tree.bind("<<TreeviewSelect>>", self._selected)
        for key in ("<KeyPress-Down>", "<KeyPress-Up>"):
            self.tree.bind(key, self._select_focus_row)

        # The tree's own Tk, and kept: see DetailsPane.
        italic = tkinter.font.nametofont("TkDefaultFont",
                                         root=self.tree).copy()
        italic.configure(slant="italic")
        self.fonts = (italic,)
        self.tree.tag_configure("explanation", font=italic)

    def show(self, diagnostics, directory):
        """Replace the rows with diagnostics, files relative to the
        project's directory. Another directory's start at the first
        column; a reload stays scrolled as it was, so a long message can
        be read on."""
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        self.texts = {column: [] for column in COLUMNS}
        self.explanations = []
        for diagnostic in diagnostics:
            cells = values(diagnostic, directory)
            for column, cell in zip(COLUMNS, cells):
                self.texts[column].append(str(cell))
            row = self.tree.insert("", "end", open=True, values=cells,
                                   tags=("diagnostic",))
            self.rows[row] = diagnostic
            for line in (diagnostic.explanation or "").splitlines():
                self.explanations.append(line)
                self.tree.insert(row, "end",
                                 values=("", "", "", "", "", line),
                                 tags=("explanation",))
        self._set_widths()
        if directory != self.directory:
            # Tk keeps the old rows' position where the new ones are as wide.
            self.tree.xview_moveto(0)
        self.directory = directory
        self._focus_first_row()

    def place(self):
        """The selected row if it is in view, else None. Asked before the
        text size changes, as it can't be told afterwards."""
        return next((row for row in self.tree.selection()
                     if self.tree.bbox(row)), None)

    def rescale(self, factor):
        """Give the explanations' font its new size, and fit the columns
        again, now that the fonts are factor times their default size."""
        self.factor = factor
        size = tkinter.font.nametofont("TkDefaultFont",
                                       root=self.tree).cget("size")
        for font in self.fonts:
            font.configure(size=size)
        self._set_widths()

    def restore(self, row):
        """Scroll row, from place(), back into view, if it is still the
        selected one: Tk keeps the first row in place, so larger rows push
        the others out. A row selected since is left where it is."""
        if row in self.tree.selection():
            self.tree.see(row)

    def _set_widths(self):
        """Fit the columns to the texts show() noted, at the present text
        size."""
        for column in MAX_WIDTHS:
            self.tree.column(
                column, minwidth=round(MIN_WIDTH * self.factor),
                width=fit(self.tree, self.texts[column], column.capitalize(),
                          round(MAX_WIDTHS[column] * self.factor)))
        # After the others: Tk then widens or narrows it to its minwidth,
        # or to what they leave of the list, whichever is more.
        self.tree.column("message", minwidth=self._message_width())

    def _message_width(self):
        """What the longest message or explanation line needs, however long,
        and no less than MESSAGE_MIN_WIDTH times the text size."""
        rows = style_font(self.tree, "Treeview")
        italic, = self.fonts
        # Each distinct text once, as fit() does.
        widest = max(
            [rows.measure(text) for text in set(self.texts["message"])]
            + [italic.measure(line) for line in set(self.explanations)],
            default=0)
        return max(widest + CELL_PADDING,
                   round(MESSAGE_MIN_WIDTH * self.factor))

    def select(self, diagnostic):
        """Select diagnostic's row, scroll it into view and give the list
        the focus, as the ChecksBanner does for the error it names. Its
        record, if any, is shown too, through on_select. diagnostic must
        be one of those shown."""
        row = next(row for row, shown in self.rows.items()
                   if shown is diagnostic)
        self.tree.selection_set(row)
        self.tree.focus(row)
        self.tree.see(row)
        self.tree.focus_set()

    def _selected(self, event):
        # Also fired when show() deletes the selected row, with no row
        # selected after it.
        for row in self.tree.selection():
            # Every row is a diagnostic's, or an explanation row, which
            # stands for the diagnostic above it.
            self.on_select(self.rows.get(row)
                           or self.rows[self.tree.parent(row)])

    def _focus_first_row(self):
        """Make the first row the focus row, the one the arrow keys move
        from. show() calls this once it has replaced every row, the focus
        row with them: ttk ignores the arrow keys while there is none, so
        a list the user tabs into would ignore them (Keyboard_Navigation)."""
        rows = self.tree.get_children()
        if rows:
            self.tree.focus(rows[0])

    def _select_focus_row(self, event):
        """The first arrow key in a list with nothing selected selects the
        focus row, the first diagnostic, instead of moving past it: it is
        often the one that matters (Keyboard_Navigation). Otherwise ttk's
        own binding moves on."""
        focus = self.tree.focus()
        if self.tree.selection() or not focus:
            return None
        self.tree.selection_set(focus)
        self.tree.see(focus)
        return "break"

    def _keep_open(self, event):
        # Fired after the focused row was closed.
        self.tree.item(self.tree.focus(), open=True)


def values(diagnostic, directory):
    """A diagnostic's row: kind, file, line, record, category, message."""
    return (diagnostic.kind.value, diagnostic.shown_file(directory),
            "" if diagnostic.line is None else diagnostic.line,
            diagnostic.record or NO_RECORD,
            diagnostic.category or "",
            # One line, as a row shows only one.
            " ".join(diagnostic.message.splitlines()))
