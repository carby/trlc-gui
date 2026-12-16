+++
id = "directory-argument"
title = "Implement and test Directory_Argument"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Directory_Argument` passes in CI"
depends_on = ["command-line-launch"]
closed = 2026-12-16
outcome = "shipped"
shipped_as = "branch directory-argument"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Directory_Argument` (Should):

> The application shall accept a project directory as a command-line argument and load it on startup.

Why: Lets the tool be launched directly from a terminal or a script.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: System, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Directory_Argument` passes in CI.

**2026-12-16: shipped in branch directory-argument.** trlc-gui DIR loads DIR on startup, with no dialog; without DIR it loads the current directory as before. cli.parse_args adds an optional positional DIR (default "."); an empty DIR is an invalid argument (status 2), so trlc-gui "$UNSET" in a script doesn't silently load the current directory. cli.main() makes a relative DIR absolute against Path.cwd() before Tk(), so a deleted current directory still exits 1 before any window opens; an absolute DIR needs no current directory. A missing DIR, or one that is a file, opens the window with no records and the load's error diagnostic (activity diagram 2). Tests in tests/test_cli.py: DIR from another project lists exactly DIR's records and opens no dialog; a relative DIR reaches App.run absolute; a missing DIR shows one error naming it; an absolute DIR loads from a deleted current directory; a relative one exits 1 there; two or an empty DIR exit 2; --help names [DIR]. App.run's test in tests/ui/test_app.py also traces Directory_Argument (UI level). Docs: activity diagram 1's node and note, the cli bullet in the class diagrams, sequence diagram 1, test plan 4.5, and the component diagram's import rules, which now match the package diagram. Found: Tcl 9.0.3 segfaults the next Tk() in a process where a second interpreter was created beside another live one (pytest's tk_root) while the current directory was deleted; reproduced in a plain script; the real app makes one Tk per process, so it can't hit this. The deleted-current-directory test therefore runs cli.main() in a fresh process. Architecture review: no must-fix; all should-fixes and nits applied. Seen to fail on 2026-12-16: DIR ignored, the current directory always read, a relative DIR left for the loader to resolve, an empty DIR accepted.
