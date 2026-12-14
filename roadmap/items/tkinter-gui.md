+++
id = "tkinter-gui"
title = "Implement and test Tkinter_GUI"
bucket = "now"
rank = 16
filed = 2026-12-14
gate = "the static check from the test plan passes in CI"
milestone = ["minimal"]
depends_on = ["python-project"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Tkinter_GUI` (Must):

> The application shall build its user interface with Tkinter and its themed ttk widgets.

Why: Tkinter is part of the Python standard library, so it adds no dependency. Its tree view and text widget cover the record list and the details with clickable references. Qt was rejected for its install size, and a terminal UI for not being a windowed GUI.

Not implemented yet. Verification method from the test plan, section 5: Analysis. Level: Static (import rules).

Done when the implementation is merged and the static check from the test plan passes in CI.
