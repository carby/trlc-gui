"""The UI layer: shows the project with Tkinter and its themed ttk widgets
(Tkinter_GUI), on the main thread only.

A widget that ttk has is always taken from ttk. Only widgets ttk lacks,
such as tk.Text, come from tkinter itself. tests/test_imports.py checks
both this and that no other module imports tkinter, except cli.
"""
