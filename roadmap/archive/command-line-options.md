+++
id = "command-line-options"
title = "Implement and test Command_Line_Options"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Command_Line_Options` passes in CI"
depends_on = ["command-line-launch"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch command-line-options"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Command_Line_Options` (Should):

> The trlc-gui command shall print usage with --help and the versions of trlc-gui and trlc with --version, and shall exit without opening a window in both cases.

Why: Lets users check what is installed, and gives the versions to include in bug reports.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: System.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Command_Line_Options` passes in CI.

**2026-12-15: shipped in branch command-line-options.** cli.py adds --version, which prints the versions of trlc-gui and trlc, one per line, read from package metadata so that neither Tkinter nor trlc is imported. Tests in tests/test_cli.py check the output against pyproject.toml and trlc's own TRLC_VERSION, and that a fresh interpreter without a display exits 0 from --help and --version with no tkinter or trlc module loaded. tests/system/test_install.py runs both options on the installed command, without a display. Seven mutants all failed the tests, among them a dropped option, one version missing, the lines joined, and trlc or tkinter imported at module level. The architecture review found no must-fix.
