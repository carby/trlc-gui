"""The record list: every record, grouped by package and section
(Record_List).

A ttk.Treeview. A record's row has the record's fully qualified name as its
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
        self.tree = ttk.Treeview(self.frame, columns=("type",),
                                 selectmode="browse")
        self.tree.heading("#0", text="Record")
        self.tree.heading("type", text="Type")
        # The name column takes the extra width.
        self.tree.column("type", width=120, stretch=False)
        scrollbar = ttk.Scrollbar(self.frame, orient="vertical",
                                  command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        # The scrollbar first: when the window shrinks, the packer takes
        # space from what was packed last.
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._selected)

    def show(self, project):
        """Replace the rows with project's records, every group open."""
        self.tree.delete(*self.tree.get_children())
        for package in project.tree():
            self._insert("", package, "package")

    def _selected(self, event):
        # Also fired when show() deletes the selected row, with no row
        # selected after it.
        for row in self.tree.selection():
            if "record" in self.tree.item(row, "tags"):
                self.on_select(row)

    def _insert(self, parent, node, kind):
        row = self.tree.insert(parent, "end", text=node.name, open=True,
                               tags=(kind,))
        for child in node.children:
            if isinstance(child, Record):
                self.tree.insert(row, "end", iid=child.fqn, text=child.name,
                                 values=(child.type_name,), tags=("record",))
            else:
                self._insert(row, child, "section")
