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
something to say there, so a clean project keeps its width for the names.
It and the Type column are as wide as their longest text, up to a cap, so
the names keep room in a narrow list; the details and the diagnostics
show in full what a capped cell crops. The caps, and the least the names
get, grow and shrink with the text size (Zoom_Text).
"""

import tkinter.ttk as ttk

from trlc_gui.model.project import Record
from trlc_gui.ui.text_size import fit

# The least the record names get, in pixels, however narrow the list. This
# and the caps below are at the default text size.
NAME_MIN_WIDTH = 60

# The most the Type and Problems columns take, in pixels, whatever their
# text: with the scrollbar, they leave the names more than NAME_MIN_WIDTH
# at the window's first size, a test checks.
TYPE_MAX_WIDTH = 120
PROBLEMS_MAX_WIDTH = 150


class RecordTree:
    """Shows a Project's records as a tree: package, section, record."""

    def __init__(self, parent, on_select):
        """on_select(fqn) is called when the user selects a record's row,
        and on_select(None) when they select a package or section row, which
        clears the details (Clear_Details_On_Group)."""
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
        self.tree.column("type", width=TYPE_MAX_WIDTH, stretch=False)
        self.tree.column("problems", stretch=False)
        self.problems = {}  # fqn -> what its Problems cell says
        self.types = []  # each record's type, as show() last got them
        self.factor = 1  # the text size, as rescale() last got it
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
        self.types = [record.type_name
                      for record in project.records.values()]
        self._set_widths()
        for package in project.tree():
            self._insert("", package, "package", records)
        self._focus_first_row()

    def place(self):
        """The selected row if it is in view, else None. Asked before the
        text size changes, as it can't be told afterwards."""
        return next((row for row in self.tree.selection()
                     if self.tree.bbox(row)), None)

    def rescale(self, factor):
        """Fit the columns again, now that the fonts are factor times their
        default size. The rows stay as they are."""
        self.factor = factor
        self._set_widths()

    def restore(self, row):
        """Scroll row, from place(), back into view, if it is still the
        selected one: Tk keeps the first row in place, so larger rows push
        the others out. A row selected since is left where it is."""
        if row in self.tree.selection():
            self.tree.see(row)

    def _set_widths(self):
        """Fit the Type and Problems columns to the texts show() noted, at
        the present text size."""
        texts = [text for text in self.problems.values() if text]
        self.tree.column("#0",
                         minwidth=round(NAME_MIN_WIDTH * self.factor))
        # The shown columns before the widths: then Tk gives the names what
        # the other columns leave. After them, it would take any gap or
        # overflow as meant, and resizing the window would not reliably
        # undo it.
        self.tree.configure(displaycolumns=("type", "problems") if texts
                            else ("type",))
        # Measured now, in the fonts the theme gives the rows and the
        # headings: show() and rescale() pick up a change of font.
        self.tree.column("type", width=fit(
            self.tree, self.types, "Type",
            round(TYPE_MAX_WIDTH * self.factor)))
        if texts:
            self.tree.column("problems", width=fit(
                self.tree, texts, "Problems",
                round(PROBLEMS_MAX_WIDTH * self.factor)))

    def select(self, fqn):
        """Select fqn's row and scroll it into view; True if it is listed.
        If it isn't, no row is selected."""
        if not self.tree.exists(fqn):
            self.tree.selection_set(())
            return False
        self.tree.selection_set(fqn)
        # The arrow keys go on from here, not from a row chosen before.
        self.tree.focus(fqn)
        self.tree.see(fqn)
        return True

    def selected(self):
        """The full name of the selected record, or None."""
        for row in self.tree.selection():
            if "record" in self.tree.item(row, "tags"):
                return row
        return None

    def _selected(self, event):
        # The event comes later, so it can find no row selected, as when
        # show() replaced the rows in between. That reports nothing, not
        # None: only a group row clears the details
        # (Clear_Details_On_Group).
        for row in self.tree.selection():
            record = "record" in self.tree.item(row, "tags")
            self.on_select(row if record else None)

    def _focus_first_row(self):
        """Make the first row the focus row, the one the arrow keys move
        from. show() calls this once it has replaced every row, the focus
        row with them: ttk ignores the arrow keys while there is none, so
        a list the user tabs into would ignore them (Keyboard_Navigation)."""
        rows = self.tree.get_children()
        if rows:
            self.tree.focus(rows[0])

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
    these. A stopped record always has an error, the fatal diagnostic that
    stopped it: mark_checks_stopped() and attach() both keep it only for
    a record in the project, and every fatal kind counts as an error.
    """
    errors, warnings = project.counts(record.fqn)
    parts = []
    if errors:
        parts.append(_plural(errors, "error"))
    if warnings:
        parts.append(_plural(warnings, "warning"))
    if record.checks_stopped:
        parts.append("checks stopped")
    return ", ".join(parts)


def _plural(count, noun):
    """"1 error", "2 errors": count, and noun in the plural unless it is
    one."""
    return f"{count} {noun}" if count == 1 else f"{count} {noun}s"
