+++
id = "process-package"
title = "Give process.trlc its own package"
bucket = "now"
rank = 5
filed = 2026-12-21
gate = "requirements/process.trlc declares its own package, trlc reports no issues, every trace tag and lobster/trlc.yaml use the new names, and scripts/check passes"

[refs]
files = ["requirements/process.trlc", "lobster/trlc.yaml", "tests/system/test_local_install.py"]
+++

A restructuring the user decided on 2026-12-21: one package per requirements file, so the record list shows the GUI's requirements and the development process's as two top-level nodes.

Today gui.trlc and process.trlc both declare `package TRLC_GUI`. The record list groups by package and then section (Record_List), so process.trlc's three sections (Development process, Getting started, Packaging and installation) appear under TRLC_GUI among the GUI's, and nothing in the tree says they come from another file. That made process.trlc look as if it wasn't loaded. trlc and trlc-gui both load it.

TRLC packages don't nest (checked against trlc 4.0.0 on 2026-12-21): a dotted name such as `TRLC_GUI.Process` is accepted, but it is just a name, and that package sees nothing of TRLC_GUI without `import`. So the new package is a sibling, for example `TRLC_GUI_Process`; the name is still to choose.

What changes:
- process.trlc: the new package line, `import TRLC_GUI`, and `TRLC_GUI.Requirement` for its records' type, unless model.rsl moves to a package of its own that both files import.
- Its references to GUI requirements take the full name: `TRLC_GUI.Command_Line_Launch`, `TRLC_GUI.Use_TRLC_API`, `TRLC_GUI.Tkinter_GUI` and `TRLC_GUI.Python_With_Tk`. References within process.trlc stay as they are. gui.trlc refers to no process requirement.
- lobster/trlc.yaml names the packages whose records are requirements; it lists only TRLC_GUI.
- The trace tags of the 10 process requirements: 9 in tests/system/test_local_install.py, and any in scripts, the git hooks or the docs, such as docs/test-plan.md and scripts/traceability.py.
- The roadmap archive is append-only, so its old `TRLC_GUI.` names stay.

Done when scripts/check passes with the new package, its traceability step included.
