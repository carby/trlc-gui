"""The diagnostics: every error, warning and lint issue trlc reported, with
its file, line, message and lint category (Show_Diagnostics).

A ttk.Treeview with one row per diagnostic, in the order trlc reported
them. trlc's explanation, where there is one, is in rows of its own under
the message, one per line, since a Treeview row shows a single line.
"""

import tkinter.font
import tkinter.ttk as ttk
from pathlib import Path

COLUMNS = ("kind", "file", "line", "message", "category")


class DiagnosticsPane:
    """Shows a Project's diagnostics."""

    def __init__(self, parent):
        self.frame = ttk.Frame(parent)
        # Headings only: the explanation rows sit under the message, not
        # indented under a tree column.
        self.tree = ttk.Treeview(self.frame, columns=COLUMNS,
                                 show="headings", selectmode="browse")
        widths = {"kind": 90, "file": 160, "line": 50, "category": 150}
        for column in COLUMNS:
            self.tree.heading(column, text=column.capitalize(), anchor="w")
            # The message column takes the extra width.
            self.tree.column(column, width=widths.get(column, 300),
                             stretch=column == "message",
                             anchor="e" if column == "line" else "w")
        scrollbar = ttk.Scrollbar(self.frame, orient="vertical",
                                  command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        # The scrollbar first: when the window shrinks, the packer takes
        # space from what was packed last.
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)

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
        for diagnostic in diagnostics:
            row = self.tree.insert("", "end", open=True,
                                   values=values(diagnostic, directory),
                                   tags=("diagnostic",))
            for line in (diagnostic.explanation or "").splitlines():
                self.tree.insert(row, "end", values=("", "", "", line, ""),
                                 tags=("explanation",))


def values(diagnostic, directory):
    """A diagnostic's row: kind, file, line, message, category."""
    try:
        file = str(Path(diagnostic.file).relative_to(directory))
    except ValueError:
        file = diagnostic.file
    return (diagnostic.kind.value, file,
            "" if diagnostic.line is None else diagnostic.line,
            # One line, as a row shows only one.
            " ".join(diagnostic.message.splitlines()),
            diagnostic.category or "")
