"""The record list: every record, grouped by package and section
(Record_List).

A ttk.Treeview. A record whose checks stopped early says "stopped" in the
Checks column, in words, so it doesn't rely on colour
(Record_Checks_Stopped). A record's row has the record's fully qualified
name as its
item id, so the rest of the UI can find it by name; package and section
rows get Tk's own ids, which never contain a dot, so they can't clash with
one.
"""

import tkinter.ttk as ttk

from trlc_gui.model.project import Record


class RecordTree:
    """Shows a Project's records as a tree: package, section, record."""

    def __init__(self, parent, on_select):
        """on_select(fqn) is called when the user selects a record's row;
        selecting a package or section row calls nothing."""
        self.on_select = on_select
        self.frame = ttk.Frame(parent)
        self.tree = ttk.Treeview(self.frame, columns=("type", "checks"),
                                 selectmode="browse")
        self.tree.heading("#0", text="Record")
        self.tree.heading("type", text="Type")
        self.tree.heading("checks", text="Checks")
        # The name column takes the extra width.
        self.tree.column("type", width=120, stretch=False)
        self.tree.column("checks", width=70, stretch=False)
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
                                             checks_text(child)),
                                     tags=("record",))
                    listed = True
            elif self._insert(row, child, "section", records):
                listed = True
        if not listed:
            self.tree.delete(row)
        return listed


def checks_text(record):
    """What the Checks column says for record: "stopped" when a fatal
    check, or a check that evaluated to null, ended its checks, so later
    ones were not run (Record_Checks_Stopped); otherwise nothing."""
    return "stopped" if record.checks_stopped else ""
