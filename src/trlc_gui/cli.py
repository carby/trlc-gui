"""The trlc-gui command (Command_Line_Launch).

pyproject.toml's [project.scripts] makes installing the package put a
trlc-gui command on the PATH, which calls main(). Activity diagram 1 is
the whole flow; the steps not here yet come with their roadmap items.

Tkinter, trlc and the UI are imported only after the arguments are
parsed, so --help and --version work without a display, and quickly
(Command_Line_Options). faulthandler is turned on once they are parsed
(Fatal_Crash_Trace), and the debug log for --debug (Debug_Option).

No code from the current directory, which may be a repository the user
doesn't trust: the environment is cleaned before Tkinter is imported, and
the window reads no profile file (No_Code_From_Current_Directory).
"""

import argparse
import faulthandler
import logging
import os
import platform
import re
import sys
from importlib.metadata import version
from pathlib import Path

# The sections of README.md that the messages about the installation point
# to.
INSTALL_SECTION = "Install, update and uninstall"
PROBLEMS_SECTION = "Known problems"


def main(argv=None):
    """Run trlc-gui with argv, or the command line's arguments; return the
    exit status."""
    try:
        args = parse_args(sys.argv[1:] if argv is None else argv)
    except SystemExit as stop:
        # argparse's --help and --version (0) and bad arguments (2):
        # returned, as activity diagram 1 has it, so main() always returns
        # the status.
        return stop.code

    # Fatal_Crash_Trace: from here on, a fatal signal prints every thread's
    # Python stack to stderr before the process ends.
    enable_crash_trace()
    if args.debug:
        log_to_stderr()

    # Directory_Argument: DIR, or Default_To_Current_Directory: the current
    # directory. No dialog either way. DIR is only made absolute here: a
    # missing or unreadable DIR still opens the window, and the load shows
    # it as an error diagnostic (activity diagram 2).
    directory = Path(args.directory)
    if not directory.is_absolute():
        # Read the current directory here, so that a deleted one is
        # reported before any window opens; an absolute DIR needs none.
        try:
            directory = Path.cwd() / directory
        except FileNotFoundError:
            # Started from a directory that was deleted since: nothing to
            # load or to show, and not a bug.
            complain("trlc-gui: the current directory no longer exists")
            return 1

    # No_Code_From_Current_Directory: before Tkinter, which starts Tcl and
    # Tk. DIR is absolute by now, so nothing here changes what is loaded.
    clean_environment()
    try:
        import tkinter
    except ImportError as error:
        # Missing_Tkinter_Hint: the Python installation's fault, not a bug.
        complain(missing_tkinter(error))
        return 1
    try:
        root = create_root()
        # A Tk built with Xft, on a machine without fonts, fails here: Tk 9
        # in Tk() itself, Tk 8.6 only once a font is used.
        root.tk.call("font", "metrics", "TkDefaultFont", "-linespace")
    except tkinter.TclError as error:
        # Neither is a bug, so no stack trace.
        if no_fonts(error):
            # Missing_Fonts_Hint.
            complain(missing_fonts())
        else:
            # Such as no display, over SSH without X forwarding.
            complain(f"trlc-gui: cannot open a window: {error}")
        return 1

    from trlc_gui.model.background import BackgroundLoader
    from trlc_gui.model.watcher import FileWatcher
    from trlc_gui.ui.app import App

    # Loads run on the BackgroundLoader's threads, and the FileWatcher
    # scans on its own; App.run() starts it.
    app = App(root, loader=BackgroundLoader(), watcher=FileWatcher())
    app.run(directory)
    return 0


def unsafe(path):
    """True if path, from the environment, may lead into the current
    directory (No_Code_From_Current_Directory): it is relative or empty,
    or it is that directory, also through a symlink."""
    if not os.path.isabs(path):
        return True
    try:
        return os.path.samefile(path, ".")
    except OSError:
        # Such as a missing directory: there is nothing there to run.
        return False


def clean_environment():
    """Change this process's environment so that neither Tcl nor Tk, nor a
    program they start, is looked for in the current directory
    (No_Code_From_Current_Directory)."""
    env = os.environ
    # Tk 9 runs programs such as xrdb by name. An unset PATH stays unset,
    # and one with nothing left can't be empty, which means the current
    # directory.
    if "PATH" in env:
        safe = [entry for entry in env["PATH"].split(os.pathsep)
                if not unsafe(entry)]
        env["PATH"] = os.pathsep.join(safe) or os.defpath
    # Tk reads $HOME/.Xdefaults, where some options hold Tcl code.
    # An absolute HOME stays, even if it is the current directory: users do
    # start trlc-gui in their own.
    if "HOME" in env and not os.path.isabs(env["HOME"]):
        del env["HOME"]
    # Tcl and Tk run their startup scripts from these. Safe values stay: an
    # installation may need them.
    for name in ("TCL_LIBRARY", "TK_LIBRARY"):
        if name in env and unsafe(env[name]):
            del env[name]
    # Tcl tries the directories beside TCL_LIBRARY too.
    if "TCL_LIBRARY" in env and unsafe(
            os.path.dirname(os.path.normpath(env["TCL_LIBRARY"]))):
        del env["TCL_LIBRARY"]
    # Places for Tcl packages, of which trlc-gui uses none but Tk.
    for name in list(env):
        if name == "TCLLIBPATH" or re.fullmatch(r"TCL.*_TM_PATH", name):
            del env[name]


def create_root():
    """A Tk window that reads no profile file
    (No_Code_From_Current_Directory)."""
    # Here, as Tkinter is imported only once it is needed.
    import tkinter

    class Root(tkinter.Tk):
        def readprofile(self, baseName, className):
            """Nothing: Tkinter's runs .Tk.py, .trlc-gui.py and their .tcl
            counterparts from HOME, or from the current directory if HOME
            is unset."""

    return Root()


def complain(message):
    """Print message to stderr, or nowhere: with no stderr, print would
    write to stdout, and one that can't be written to, as on a full disk,
    mustn't replace the exit status with a stack trace."""
    if sys.stderr is None:
        return
    try:
        print(message, file=sys.stderr, flush=True)
    except (OSError, ValueError):
        pass


def this_python():
    """The running Python's version, and the installation it is, which is
    the one behind trlc-gui's own virtual environment."""
    return f"Python {platform.python_version()} in {sys.base_prefix}"


def missing_tkinter(error):
    """The message for an ImportError from "import tkinter"
    (Missing_Tkinter_Hint)."""
    return (
        f"trlc-gui: cannot load Tkinter: {error}\n"
        f"trlc-gui runs on {this_python()}.\n"
        "- If that is your Linux distribution's own Python, in /usr,"
        " install the\n"
        "  distribution's Tkinter package: python3-tk on Debian.\n"
        "- If it is any other Python, install trlc-gui again on a Python"
        " that\n"
        f'  has Tkinter, such as uv\'s, as "{INSTALL_SECTION}" in\n'
        "  trlc-gui's README.md says.")


def no_fonts(error):
    """True if error, a TclError, is Tk finding no font to use."""
    # Tk 9 gives this inside a longer text, about its own startup script.
    return "failed to allocate font" in str(error)


def missing_fonts():
    """The message for a machine without any usable font
    (Missing_Fonts_Hint)."""
    return (
        "trlc-gui: cannot open a window: no font was found.\n"
        "Install fontconfig and a font (on Debian, the package fontconfig"
        " brings both),\n"
        f'then start trlc-gui again. See "{PROBLEMS_SECTION}" in trlc-gui\'s'
        " README.md.")


def enable_crash_trace():
    """Turn on faulthandler, so a fatal signal, such as a segmentation
    fault in Tk or another native library, prints the Python stack trace
    of every thread to stderr (Fatal_Crash_Trace): Python never sees those
    crashes, and would print nothing. True if it is on.

    faulthandler writes to stderr's file descriptor. With none, as when
    stderr is closed or replaced by something that isn't a file, there is
    nowhere to print to: the GUI starts anyway, rather than fail for a
    trace it couldn't print."""
    try:
        faulthandler.enable(all_threads=True)
    except (RuntimeError, ValueError, OSError):
        # RuntimeError: sys.stderr is None, or installing the handlers
        # failed. ValueError and OSError, among them
        # io.UnsupportedOperation: it has no usable fileno(), or flushing
        # it failed.
        return False
    return True


def log_to_stderr():
    """Debug_Option: print trlc-gui's DEBUG log messages to stderr, with
    the time and thread of each. Only trlc-gui's own loggers: other
    libraries' messages would bury them. Once: a second call, as from a
    second main() in one process, adds no second handler."""
    logger = logging.getLogger("trlc_gui")
    if any(getattr(handler, "debug_log", False)
           for handler in logger.handlers):
        return
    handler = logging.StreamHandler(sys.stderr)
    handler.debug_log = True
    handler.setFormatter(logging.Formatter(
        "trlc-gui: %(asctime)s %(threadName)s: %(message)s"))
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)


def parse_args(argv):
    parser = argparse.ArgumentParser(
        prog="trlc-gui",
        description="Browse the TRLC requirements in a directory.",
        # Raw for the description and --version only, which keeps its line
        # breaks; option help is still wrapped. Not RawTextHelpFormatter,
        # which would stop wrapping option help too.
        formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "directory", nargs="?", default=".", metavar="DIR",
        help="the project directory to load (default: the current"
             " directory)")
    parser.add_argument(
        "--debug", action="store_true",
        help="print detailed log messages to standard error: the files"
             " and records each load finds, how long it takes, and each"
             " diagnostic")
    parser.add_argument(
        "--version", action="version", version=versions(),
        help="show the versions of trlc-gui and trlc, for bug reports,"
             " and exit")
    args = parser.parse_args(argv)
    if args.directory == "":
        # Path("") is the current directory, so trlc-gui "$UNSET" in a
        # script would load it without a word: an error instead (status 2).
        parser.error("DIR must not be empty")
    return args


def versions():
    """The installed versions of trlc-gui and trlc, one per line, read from
    the package metadata so that trlc isn't imported."""
    return "\n".join(f"{name} {version(name)}"
                     for name in ("trlc-gui", "trlc"))
