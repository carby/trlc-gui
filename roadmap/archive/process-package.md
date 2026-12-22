+++
id = "process-package"
title = "Give process.trlc its own package"
filed = 2026-12-21
gate = "requirements/process.trlc declares its own package, trlc reports no issues, the process requirements' trace tags use the new name, scripts/traceability.py finds pending requirements in both packages, and scripts/check passes"
closed = 2026-12-22
outcome = "shipped"
shipped_as = "branch process-package"

[refs]
files = ["requirements/process.trlc", "scripts/traceability.py", "tests/system/test_local_install.py", "tests/test_ci_upstream.py", "tests/test_check_script.py"]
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

**Corrected on 2026-12-22**, when the design was tried on a copy:
- lobster/trlc.yaml stays as it is. Its rule names the package of the record type, not of the records, so it takes in both packages while the type is in TRLC_GUI; a rule for the new package makes lobster-trlc fail. The gate said otherwise.
- `Kind` and `Priority` need the package too: `TRLC_GUI.Kind.Constraint`, `TRLC_GUI.Priority.Must`.
- There are 11 process requirements, and 23 tags in three files: test_local_install.py (9), test_ci_upstream.py (11) and test_check_script.py (3). They change in the same commit as process.trlc, or the traceability step fails.
- scripts/traceability.py finds pending requirements by the text `TRLC_GUI.<Name>`, so it must learn the new package. CLAUDE.md describes both that text and the tags.

Done when scripts/check passes with the new package, its traceability step included.

**2026-12-22: shipped in branch process-package.** requirements/process.trlc declares package TRLC_GUI_Process and imports TRLC_GUI, where the Requirement type, Kind and Priority stay. The record list shows two top-level nodes. The 23 existing trace tags of process requirements name the new package; lobster/trlc.yaml keeps its one rule, which goes by the type's package. scripts/traceability.py finds pending requirements in both packages, tested by tests/test_traceability.py, seen to fail with the old pattern. Seen to fail in the traceability step: a tag left on the old package.
