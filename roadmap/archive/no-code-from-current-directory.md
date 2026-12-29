+++
id = "no-code-from-current-directory"
title = "Never run code from the current directory at startup"
filed = 2026-12-29
gate = "with HOME unset, empty and relative, planted .Tk.py, .trlc-gui.py, .Tk.tcl, .trlc-gui.tcl and .Xdefaults in the current directory don't run; with PATH leading there, a planted ps doesn't run on Tk 9; with TCL_LIBRARY, TK_LIBRARY or TCLLIBPATH leading there, planted Tcl scripts don't run; each has a test that fails without the fix; README.md says how to start trlc-gui safely on an untrusted repository"
closed = 2026-12-29
outcome = "shipped"
shipped_as = "branch no-code-from-current-directory"

[refs]
files = ["src/trlc_gui/cli.py", "README.md", "requirements/gui.trlc"]
+++

Starting the installed `trlc-gui` inside an untrusted repository can run that repository's code, if the environment is unusual. Close the two ways that trlc-gui can prevent, and document the launchers it can't make safe.

Found by a security review on 2026-12-29 (Python 3.13, trlc 4.0.1). Each was confirmed with a harmless planted file:
- **`HOME` unset or empty**: `tkinter.Tk()` in `cli.py` runs `.Tk.py`, `.trlc-gui.py`, `.Tk.tcl` and `.trlc-gui.tcl`, through tkinter's `readprofile`, which falls back to the current directory. Happens under `env -i`, and in some containers and services. Suggested fix: a `tkinter.Tk` subclass whose `readprofile` does nothing, since the application needs no profile files.
- **`.` or an empty entry in `PATH` before the system's directories, on Tk 9**: Tk's `scaling.tcl` runs `ps`, `grep`, `xrdb` and others by name at startup, so a planted `ps` runs. Seen on Tk 9.0.5, not on 8.6. Suggested fix: drop empty and relative entries from `PATH` before `Tk()`.

The architecture step, also on 2026-12-29, found more ways, each confirmed on Tk 9.0 and, except for `PATH`, on 8.6:
- **`HOME` empty or relative**: Tk also reads `.Xdefaults` from there, whose options can hold Tcl code. Skipping `readprofile` doesn't stop that.
- **`PATH`** empty, or with the current directory's absolute path or a symlink to it.
- **`TCL_LIBRARY`, `TK_LIBRARY` and `TCLLIBPATH`** leading to the current directory run Tcl scripts in it.

The design is in `docs/gui/activity-diagrams.md`, section 1.

For README.md, a short warning:
- Safe with a normal environment: the installed `trlc-gui`; `uvx trlc-gui` ran nothing from the repository in the cases tested.
- Not safe inside an untrusted repository: `uv run trlc-gui`, also with `--no-project`, and any `python -m` command. uv trusts the project it is run in, and Python imports from the current directory first. An empty entry in `PYTHONPATH` or `LD_LIBRARY_PATH`, or a relative `PYTHONPYCACHEPREFIX`, does the same to the installed command.

The review found no way for the opened project itself to run code when trlc-gui is started from a trusted directory, and trlc-gui never runs git.

Implement and verify `TRLC_GUI.No_Code_From_Current_Directory`, which the user agreed to on 2026-12-29.

Done when the gate is met.

**2026-12-29: shipped in branch no-code-from-current-directory.** The fix, its tests and the README's warning are in the same change. The architecture step found more ways than the review had, such as .Xdefaults and Tcl's own variables; they are closed too.
