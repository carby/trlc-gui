"""The diagnostics: every error, warning and lint issue trlc reported, with
its file, line, message and lint category (Show_Diagnostics), and the
record it belongs to, or "no record" (Unattached_Diagnostics).

A ttk.Treeview with one row per diagnostic, in the order trlc reported
them. trlc's explanation, where there is one, is in rows of its own under
the message, one per line, since a Treeview row shows a single line. The
message is the last column, so the category stays in view when a message
is long, and a horizontal scrollbar reaches the rest.
"""

import tkinter.font
import tkinter.ttk as ttk
from pathlib import Path

COLUMNS = ("kind", "file", "line", "record", "category", "message")

# A record's full name always has a dot, so this can't be one.
NO_RECORD = "no record"


class DiagnosticsPane:
    """Shows a Project's diagnostics."""

    def __init__(self, parent, on_select=None):
        """on_select(diagnostic) is called when the user selects a
        diagnostic's row, or one of its explanation rows
        (Jump_To_Diagnostic)."""
        self.on_select = on_select or (lambda diagnostic: None)
        self.rows = {}  # row id -> the Diagnostic it shows
        self.frame = ttk.Frame(parent)
        # Headings only: the explanation rows sit under the message, not
        # indented under a tree column.
        self.tree = ttk.Treeview(self.frame, columns=COLUMNS,
                                 show="headings", selectmode="browse")
        widths = {"kind": 90, "file": 160, "line": 50, "record": 160,
                  "category": 150}
        for column in COLUMNS:
            anchor = "e" if column == "line" else "w"
            self.tree.heading(column, text=column.capitalize(), anchor=anchor)
            # The message column takes the extra width.
            self.tree.column(column, width=widths.get(column, 300),
                             minwidth=200 if column == "message" else 40,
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
        project's directory."""
        self.tree.delete(*self.tree.get_children())
        self.rows = {}
        for diagnostic in diagnostics:
            row = self.tree.insert("", "end", open=True,
                                   values=values(diagnostic, directory),
                                   tags=("diagnostic",))
            self.rows[row] = diagnostic
            for line in (diagnostic.explanation or "").splitlines():
                self.tree.insert(row, "end",
                                 values=("", "", "", "", "", line),
                                 tags=("explanation",))
        self._focus_first_row()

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
