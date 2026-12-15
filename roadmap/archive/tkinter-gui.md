+++
id = "tkinter-gui"
title = "Implement and test Tkinter_GUI"
filed = 2026-12-14
gate = "the static check from the test plan passes in CI"
milestone = ["minimal"]
depends_on = ["python-project"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch tkinter-gui"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Tkinter_GUI` (Must):

> The application shall build its user interface with Tkinter and its themed ttk widgets.

Why: Tkinter is part of the Python standard library, so it adds no dependency. Its tree view and text widget cover the record list and the details with clickable references. Qt was rejected for its install size, and a terminal UI for not being a windowed GUI.

Not implemented yet. Verification method from the test plan, section 5: Analysis. Level: Static (import rules).

Done when the implementation is merged and the static check from the test plan passes in CI.

**2026-12-15: shipped in branch tkinter-gui.** Verified by Analysis at the Static level, as the test plan says, through the import-rule test in tests/test_imports.py: only cli and ui may import tkinter; no module may import a standard library UI other than Tkinter (OTHER_UI: curses, turtle, turtledemo, idlelib, tkinter.tix, also when imported as 'from tkinter import tix'); and in every module a widget ttk also has (THEMED, computed from Python's tkinter.ttk.__all__: Button, Checkbutton, Entry, Frame, Label, LabelFrame, Menubutton, OptionMenu, PanedWindow, Radiobutton, Scale, Scrollbar, Spinbox) may not be taken from tkinter, by tk.Name, tkinter.Name or 'from tkinter import Name', and 'from tkinter import *' is refused outright. Widgets ttk lacks (Tk, Toplevel, Text, Menu, Canvas) stay allowed. Known blind spots, named in the test's docstring: getattr and runtime imports. src/trlc_gui/ui/__init__.py is the empty UI package; App, cli and the views stay with command-line-launch, record-list, show-diagnostics and the rest, and the check holds them as they land. Today the check runs over no UI code, so a test of a copied package shows it catches each kind of breach. Also the display handling test plan section 2 gave this item: the tk_root fixture in tests/conftest.py creates a real Tk root and destroys it after (tolerating one the test destroyed), skips without a display on a hand run, and fails when TRLC_GUI_CI=1, so the CI run never skips a UI test; tests/test_display.py checks it with pytester, marked lobster-exclude as tests of the test harness. Architecture review: no must-fix; the should-fixes (star import, lazy tkinter import in conftest, destroy tolerance) and nits applied. Seen to fail on 2026-12-15: the fixture without destroy, and the fixture always skipping.
