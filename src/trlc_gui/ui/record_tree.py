"""The record list: every record, grouped by package and section
(Record_List).

A ttk.Treeview. A record's row has the record's fully qualified name as its
item id, so the rest of the UI can find it by name; package and section
rows get Tk's own ids, which never contain a dot, so they can't clash with
one.

The Problems column says, in words so it doesn't rely on colour, how many
errors and warnings belong to a record (Diagnostic_Counts_In_List), and
that its checks stopped early (Record_Checks_Stopped): "2 errors,
1 warning", "1 error, checks stopped". A record with neither shows
nothing. The column shows only while some record of the project has
something to say there, so a clean project keeps its width for the names,
and it is as wide as its longest text.
"""

import tkinter.font
import tkinter.ttk as ttk

from trlc_gui.model.project import Record

# The least the record names get, in pixels, however narrow the list.
NAME_MIN_WIDTH = 60

# Room around a column's text, in pixels: the cell's padding on both sides.
CELL_PADDING = 16


class RecordTree:
    """Shows a Project's records as a tree: package, section, record."""

    def __init__(self, parent, on_select):
        """on_select(fqn) is called when the user selects a record's row;
        selecting a package or section row calls nothing."""
        self.on_select = on_select
        self.frame = ttk.Frame(parent)
        self.tree = ttk.Treeview(self.frame, columns=("type", "problems"),
                                 displaycolumns=("type",),
                                 selectmode="browse")
        self.tree.heading("#0", text="Record")
        self.tree.heading("type", text="Type")
        self.tree.heading("problems", text="Problems")
        # The name column takes the extra width, and keeps some when the
        # list is narrow; the details show what a cropped column says.
        self.tree.column("#0", minwidth=NAME_MIN_WIDTH)
        self.tree.column("type", width=120, stretch=False)
        self.tree.column("problems", stretch=False)
        self.problems = {}  # fqn -> what its Problems cell says
        # The font ttk draws the rows in, to fit the Problems column to
        # its text; the tree's own Tk, as for the DetailsPane.
        self.font = tkinter.font.nametofont("TkDefaultFont", root=self.tree)
        scrollbar = ttk.Scrollbar(self.frame, orient="vertical",
                                  command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        # The scrollbar first: when the window shrinks, the packer takes
        # space from what was packed last.
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._selected)

    def show(self, project, records=None):
        """Replace the rows with project's records, every group open.

        records, the full names to list, filters the tree (Search): a
        package or section with none of them is left out. None lists every
        record.
        """
        self.tree.delete(*self.tree.get_children())
        # By the whole project, not what the search lists, so the column
        # doesn't come and go, nor change width, while typing.
        self.problems = {fqn: problems_text(project, record)
                         for fqn, record in project.records.items()}
        texts = [text for text in self.problems.values() if text]
        if texts:
            width = max(map(self.font.measure, texts + ["Problems"]))
            self.tree.column("problems", width=width + CELL_PADDING)
            self.tree.configure(displaycolumns=("type", "problems"))
        else:
            self.tree.configure(displaycolumns=("type",))
        for package in project.tree():
            self._insert("", package, "package", records)

    def select(self, fqn):
        """Select fqn's row and scroll it into view; True if it is listed.
        If it isn't, no row is selected."""
        if not self.tree.exists(fqn):
            self.tree.selection_set(())
            return False
        self.tree.selection_set(fqn)
        self.tree.see(fqn)
        return True

    def selected(self):
        """The full name of the selected record, or None."""
        for row in self.tree.selection():
            if "record" in self.tree.item(row, "tags"):
                return row
        return None

    def _selected(self, event):
        # Also fired when show() deletes the selected row, with no row
        # selected after it.
        for row in self.tree.selection():
            if "record" in self.tree.item(row, "tags"):
                self.on_select(row)

    def _insert(self, parent, node, kind, records):
        """Insert node's row and its children; drop the row again if the
        filter leaves it no record. True if any record was inserted."""
        row = self.tree.insert(parent, "end", text=node.name, open=True,
                               tags=(kind,))
        listed = False
        for child in node.children:
            if isinstance(child, Record):
                if records is None or child.fqn in records:
                    self.tree.insert(row, "end", iid=child.fqn,
                                     text=child.name,
                                     values=(child.type_name,
                                             self.problems[child.fqn]),
                                     tags=("record",))
                    listed = True
            elif self._insert(row, child, "section", records):
                listed = True
        if not listed:
            self.tree.delete(row)
        return listed


def problems_text(project, record):
    """What the Problems column says for record of project: its errors and
    warnings, each left out when there are none (Diagnostic_Counts_In_List),
    then "checks stopped" if a fatal error ended its checks, so later ones
    were not run (Record_Checks_Stopped). Nothing for a record with none of
    these. A stopped record always has an error: the one that stopped it.
    """
    errors, warnings = project.counts(record.fqn)
    parts = []
    if errors:
        parts.append(plural(errors, "error"))
    if warnings:
        parts.append(plural(warnings, "warning"))
    if record.checks_stopped:
        parts.append("checks stopped")
    return ", ".join(parts)


def plural(count, noun):
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"
