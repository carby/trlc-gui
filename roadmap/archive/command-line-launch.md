+++
id = "command-line-launch"
title = "Implement and test Command_Line_Launch"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Command_Line_Launch` passes in CI"
milestone = ["minimal"]
depends_on = ["tkinter-gui", "one-window"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch command-line-launch"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Command_Line_Launch` (Must):

> Installing the application shall provide a trlc-gui command that a user can run from a terminal in any directory, without activating a virtual environment or naming a Python interpreter.

Why: The application is distributed as a Python package rather than a compiled binary, but it should start like any other installed program.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: System (installability).

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Command_Line_Launch` passes in CI.

**2026-12-15: shipped in branch command-line-launch.** pyproject.toml [project.scripts] trlc-gui = "trlc_gui.cli:main". src/trlc_gui/cli.py: main(argv=None) parses the arguments (argparse, prog trlc-gui; --help and bad arguments return 0 and 2), then imports tkinter, creates Tk() (TclError such as no display: one line on stderr, no stack trace, return 1), imports App late, opens the one window with loader and watcher None until their items, runs the main loop, returns 0. The window opens empty: loading comes with default-to-current-directory and directory-argument; --version, faulthandler and --debug with their items. tests/system/test_install.py builds the wheel, installs it with uv tool install into a temporary tool directory, held to uv.lock's versions (uv export as constraints), with the interpreter running the tests, and runs trlc-gui by name from another directory with a bare PATH: --help, no display, and the tool's Python importing the application. Test plan 4.5 uses --help where it said --version, which joins with command-line-options. Found: on this machine uv's default Python for tool installs is free-threaded CPython 3.14 (cp314t); cvc5, which trlc needs through pyvcg[api], has wheels for cp314 but not cp314t, so a plain uv tool install fails here; a requires-python bound can't exclude free-threaded builds alone. An offline tool install also failed with a cache only uv sync had filled, since tool installs resolve from the index. Architecture review: no must-fix; all findings applied. Seen to fail on 2026-12-15: no console script, no TclError handling, no App, a wrong exit status.
