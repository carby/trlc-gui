"""Nothing planted in the current directory runs when trlc-gui starts
(No_Code_From_Current_Directory; activity diagram 1).

main() runs in a fresh process, from a script named trlc-gui in another
directory, as the console script does: python -c would put the current
directory on sys.path. Each planted file only adds its name to a log
outside the planted directory.

The controls run the same without the two steps that keep the planted
files out, so that a run with them that logs nothing means something.
"""

import os
import shlex
import subprocess
import sys
import tkinter
from pathlib import Path

import pytest

# The window is closed once the first load is shown. Asking for a package
# that doesn't exist makes Tcl read every package index it can find.
SCRIPT = """\
import sys, time, tkinter
from trlc_gui import cli
from trlc_gui.ui.app import App
shown = []
def swap_in(app, project, swap_in=App.swap_in):
    shown.append(project)
    swap_in(app, project)
def mainloop(root, *args):
    deadline = time.monotonic() + 30
    while not shown:
        assert time.monotonic() < deadline, "the load didn't finish"
        root.update()
        time.sleep(0.005)
    root.update()
    root.tk.eval("catch {package require no_such_package}")
    root.destroy()
App.swap_in = swap_in
tkinter.Tk.mainloop = mainloop
if sys.argv[1:] == ["control"]:
    cli.clean_environment = lambda: None
    cli.create_root = lambda: tkinter.Tk()
sys.exit(cli.main([]))
"""


def plant(directory, log):
    """Fill directory with files that each add their name to log if run."""
    def python(name):
        return f"open({str(log)!r}, 'a').write({name + chr(10)!r})\n"

    def tcl(name):
        return f"set f [open {{{log}}} a]; puts $f {name}; close $f"

    def program(name):
        return f"#!/bin/sh\necho {name} >> {shlex.quote(str(log))}\nexit 1\n"

    files = {name: python(name) for name in (
        ".Tk.py", ".trlc-gui.py", "tkinter.py", "trlc.py",
        "trlc_gui/__init__.py")}
    files.update((name, tcl(name) + "\n") for name in (
        ".Tk.tcl", ".trlc-gui.tcl", "init.tcl", "tk.tcl", "pkgIndex.tcl",
        "tcl8.6/init.tcl", "tcl9.0/init.tcl"))
    # An X resource, whose value Tk runs as the widgets are drawn.
    files[".Xdefaults"] = f"*xScrollCommand: {tcl('.Xdefaults')} ;#\n"
    programs = ("ps", "grep", "xrdb")
    files.update((name, program(name)) for name in programs)
    for name, text in files.items():
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    for name in programs:
        (directory / name).chmod(0o755)


def start(tmp_path, variables, *args):
    """Run the script in a planted directory, with the environment changed
    by variables: None unsets one, and {planted} and {link} stand for the
    planted directory and a symlink to it. Returns the finished process
    and the names of the planted files that ran."""
    planted, link = tmp_path / "planted", tmp_path / "link"
    log, script = tmp_path / "log", tmp_path / "bin" / "trlc-gui"
    plant(planted, log)
    link.symlink_to(planted)
    script.parent.mkdir()
    script.write_text(SCRIPT)
    home = tmp_path / "home"
    home.mkdir()
    env = {name: value for name, value in os.environ.items()
           if name != "PYTHONPATH" and not name.startswith(("TCL", "TK"))}
    env.update(
        HOME=str(home), PATH="/usr/bin:/bin",
        # Where the X server's key is, which HOME no longer leads to.
        XAUTHORITY=os.environ.get("XAUTHORITY")
        or str(Path.home() / ".Xauthority"))
    for name, value in variables.items():
        if value is None:
            env.pop(name, None)
        else:
            env[name] = value.format(planted=planted, link=link)
    result = subprocess.run(
        [sys.executable, script, *args], cwd=planted, env=env,
        capture_output=True, text=True, timeout=60)
    ran = sorted(set(log.read_text().split())) if log.exists() else []
    return result, ran


@pytest.mark.parametrize("variables", [
    {},
    {"HOME": None, "PATH": ".:/usr/bin:/bin", "TCL_LIBRARY": ".",
     "TK_LIBRARY": ".", "TCLLIBPATH": "."},
    {"HOME": "", "PATH": ":/usr/bin:/bin", "TCL_LIBRARY": "{link}",
     "TK_LIBRARY": "{planted}", "TCLLIBPATH": "{planted}"},
    # Tcl also looks for its scripts beside the directory named.
    {"HOME": ".", "PATH": "", "TCL_LIBRARY": "{planted}/tcl8.5",
     "TK_LIBRARY": "{link}", "TCLLIBPATH": "{link}"},
], ids=["normal", "HOME unset", "HOME empty", "HOME relative"])
def test_nothing_planted_runs(tmp_path, tk_root, variables):
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    # tk_root only makes the test need a display.
    result, ran = start(tmp_path, variables)
    assert (result.returncode, ran) == (0, []), (
        f"planted files run: {ran}\n{result.stderr}")


# What readprofile() runs from HOME, and Tk from HOME/.Xdefaults.
PROFILES = {".Tk.py", ".Tk.tcl", ".trlc-gui.py", ".trlc-gui.tcl"}
# A desktop's own X resources replace .Xdefaults, the CI run has none.
XDEFAULTS = ({".Xdefaults"} if os.environ.get("TRLC_GUI_CI") == "1"
             else set())


@pytest.mark.parametrize("variables, expected", [
    ({"HOME": None}, PROFILES),
    ({"HOME": ""}, PROFILES | XDEFAULTS),
    ({"HOME": "."}, PROFILES | XDEFAULTS),
    pytest.param(
        {"PATH": ".:/usr/bin:/bin"}, {"ps", "grep", "xrdb"},
        marks=pytest.mark.skipif(
            tkinter.TkVersion < 9, reason="Tk 8.6 runs no programs")),
    ({"TCL_LIBRARY": "."}, {"init.tcl"}),
    ({"TCL_LIBRARY": "{planted}/tcl8.5"},
     {f"tcl{tkinter.TclVersion}/init.tcl"}),
    ({"TK_LIBRARY": "."}, {"tk.tcl"}),
    ({"TCLLIBPATH": "."}, {"pkgIndex.tcl"}),
], ids=["HOME unset", "HOME empty", "HOME relative", "PATH", "TCL_LIBRARY",
        "beside TCL_LIBRARY", "TK_LIBRARY", "TCLLIBPATH"])
def test_without_the_steps_the_planted_files_run(tmp_path, tk_root,
                                                 variables, expected):
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    # Whatever the status: a planted script may well break Tk.
    result, ran = start(tmp_path, variables, "control")
    assert expected <= set(ran), (
        f"planted files run: {ran}\n{result.stderr}")
