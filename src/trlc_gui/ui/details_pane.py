"""The selected record's details: its type, name, source file and line, and
the value of every field (Record_Details).

A tk.Text, since ttk has no text widget. The user can select and copy the
text but not change it: the widget is disabled, which refuses every edit,
including pastes, and takefocus keeps it in the tab order, which Tk
otherwise skips for a disabled widget (Keyboard_Navigation).

Each field is a line with its name and value. A list puts each item, and a
tuple each of its fields, on a line of its own, indented under the field;
a line that wraps keeps its indent.
"""

import tkinter as tk
import tkinter.font
import tkinter.ttk as ttk
from pathlib import Path

from trlc_gui.model.project import (ListValue, MarkupValue, NullValue,
                                    ReferenceValue, TextValue, TupleValue)

INDENT = "    "


class DetailsPane:
    """Shows one record, or nothing."""

    def __init__(self, parent):
        self.frame = ttk.Frame(parent)
        self.text = tk.Text(self.frame, state="disabled", takefocus=1,
                            wrap="word", width=1, height=1,
                            padx=6, pady=6, font="TkDefaultFont")
        scrollbar = ttk.Scrollbar(self.frame, orient="vertical",
                                  command=self.text.yview)
        self.text.configure(yscrollcommand=scrollbar.set)
        # The scrollbar first: when the window shrinks, the packer takes
        # space from what was packed last.
        scrollbar.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)

        # The text's own Tk, not the default root's; and kept, since a
        # Font deletes its Tk font when it is garbage collected.
        self.font = tkinter.font.nametofont("TkDefaultFont", root=self.text)
        bold = self.font.copy()
        bold.configure(weight="bold")
        title = bold.copy()
        title.configure(size=round(bold.cget("size") * 1.3))
        italic = self.font.copy()
        italic.configure(slant="italic")
        self.fonts = (bold, title, italic)
        self.text.tag_configure("title", font=title, spacing3=4)
        self.text.tag_configure("label", font=bold)
        self.text.tag_configure("null", font=italic)
        self.margins = set()

    def show(self, record, directory):
        """Show record, its file relative to the project's directory."""
        self._replace(details(record, directory))

    def clear(self):
        self._replace([])

    def _replace(self, chunks):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        for text, tags in chunks:
            self.text.insert("end", text, tags)
        self._keep_indents()
        self.text.configure(state="disabled")
        self.text.yview_moveto(0)

    def _keep_indents(self):
        """Wrap each indented line under its own start, not at the left."""
        lines = self.text.get("1.0", "end-1c").split("\n")
        for number, line in enumerate(lines, start=1):
            spaces = len(line) - len(line.lstrip(" "))
            if spaces:
                tag = f"indent{spaces}"
                if spaces not in self.margins:
                    self.margins.add(spaces)
                    self.text.tag_configure(
                        tag, lmargin2=self.font.measure(" " * spaces))
                self.text.tag_add(tag, f"{number}.0", f"{number}.end")


def details(record, directory):
    """The text of record's details, as (text, tags) chunks."""
    try:
        file = Path(record.file).relative_to(directory)
    except ValueError:
        file = Path(record.file)
    chunks = [(record.fqn, ("title",)), ("\n", ()),
              ("Type: ", ("label",)), (record.type_name + "\n", ()),
              ("Name: ", ("label",)), (record.name + "\n", ()),
              ("File: ", ("label",)), (f"{file}, line {record.line}\n", ())]
    if record.checks_stopped:
        # Record_Checks_Stopped: trlc reports nothing after that point.
        chunks += [("Checks: ", ("label",)),
                   ("stopped at a fatal error; any later checks were "
                    "not run\n", ())]
    chunks.append(("\n", ()))
    for field in record.fields:
        chunks += field_chunks(field, "")
    return chunks


def field_chunks(field, indent):
    return ([(indent + field.name + ": ", ("label",))]
            + value_chunks(field.value, indent))


def value_chunks(value, indent):
    """value after its field's name, ending its last line."""
    if isinstance(value, ListValue):
        if not value.items:
            return [("[]\n", ())]
        chunks = [("\n", ())]
        for item in value.items:
            chunks.append((indent + INDENT + "- ", ()))
            chunks += value_chunks(item, indent + INDENT)
        return chunks
    if isinstance(value, TupleValue):
        chunks = [(value.type_name + "\n", ())]
        for field in value.fields:
            chunks += field_chunks(field, indent + INDENT)
        return chunks
    if isinstance(value, NullValue):
        return [("null\n", ("null",))]
    if isinstance(value, ReferenceValue):
        return [(value.target_fqn + "\n", ())]
    if isinstance(value, (TextValue, MarkupValue)):
        # Later lines of a multi-line string line up under the first.
        text = value.text.replace("\n", "\n" + indent + INDENT)
        return [(text + "\n", ())]
    raise TypeError(f"unexpected field value {type(value).__name__}")
