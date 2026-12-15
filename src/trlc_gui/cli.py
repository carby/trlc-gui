"""The trlc-gui command (Command_Line_Launch).

pyproject.toml's [project.scripts] makes installing the package put a
trlc-gui command on the PATH, which calls main(). Activity diagram 1 is
the whole flow; the steps not here yet come with their roadmap items.

Tkinter and the UI are imported only after the arguments are parsed, so
--help works without a display.
"""

import argparse
import sys
from pathlib import Path


def main(argv=None):
    """Run trlc-gui with argv, or the command line's arguments; return the
    exit status."""
    try:
        parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as stop:
        # argparse's --help (0) and bad arguments (2): returned, as
        # activity diagram 1 has it, so main() always returns the status.
        return stop.code

    import tkinter
    try:
        root = tkinter.Tk()
    except tkinter.TclError as error:
        # Such as no display, over SSH without X forwarding: not a bug, so
        # no stack trace.
        print(f"trlc-gui: cannot open a window: {error}", file=sys.stderr)
        return 1

    from trlc_gui.model.loader import ProjectLoader
    from trlc_gui.ui.app import App

    # Until responsive-while-loading: App loads with a ProjectLoader, in
    # the UI thread, and there is no watcher yet.
    app = App(root, loader=ProjectLoader(), watcher=None)
    # Default_To_Current_Directory: no dialog. Directory_Argument adds DIR.
    app.run(Path.cwd())
    return 0


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="trlc-gui",
        description="Browse the TRLC requirements in a directory.")
    return parser.parse_args(argv)
