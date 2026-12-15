"""The search bar above the record list (Search).

A ttk.Entry: each change to its text calls on_change(text), so the list
follows the typing. Ctrl+F to focus it and Escape to clear it come with
Standard_Shortcuts.
"""

import tkinter as tk
import tkinter.ttk as ttk


class SearchBar:
    def __init__(self, parent, on_change):
        self.frame = ttk.Frame(parent)
        label = ttk.Label(self.frame, text="Search:", underline=0)
        label.pack(side="left", padx=(0, 4))
        self.variable = tk.StringVar(self.frame)
        self.entry = ttk.Entry(self.frame, textvariable=self.variable)
        self.entry.pack(side="left", fill="x", expand=True)
        # Typing, pasting, deleting and set_text() all write the variable.
        self.variable.trace_add(
            "write", lambda *args: on_change(self.variable.get()))

    def text(self):
        return self.variable.get()

    def set_text(self, text):
        self.variable.set(text)

    def clear(self):
        self.set_text("")

    def focus(self):
        self.entry.focus_set()
        self.entry.selection_range(0, "end")
