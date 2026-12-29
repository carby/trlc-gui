"""cli.main(): what the trlc-gui command runs (Command_Line_Launch;
activity diagram 1)."""

import io
import os
import platform
import re
import subprocess
import sys
import tkinter
import tkinter.filedialog
import tkinter.ttk as ttk
from pathlib import Path
from unittest import mock

import pytest

from conftest import (README_INSTALL_SECTION, README_PROBLEMS_SECTION,
                      wait_for_load)

from trlc_gui import cli
from trlc_gui.model.loader import ProjectLoader
from trlc_gui.ui.app import App


# The real one, for the test of it; the fixture below replaces it.
ENABLE_CRASH_TRACE = cli.enable_crash_trace


@pytest.fixture(autouse=True)
def keep_pytests_crash_trace(monkeypatch):
    """main() run in this process must not turn faulthandler on: with
    pytest's capture, stderr is a temporary file, and a later crash in
    the run would print its trace there, to be lost. The subprocess tests
    check the real call."""
    monkeypatch.setattr(cli, "enable_crash_trace", lambda: True)


@pytest.fixture(autouse=True)
def restore_environment():
    """main() and clean_environment() change os.environ: put it back."""
    with mock.patch.dict(os.environ):
        yield


def walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from walk(child)


def record_rows(tree, parent=""):
    for row in tree.get_children(parent):
        if "record" in tree.item(row, "tags"):
            yield row
        yield from record_rows(tree, row)


def run_main(monkeypatch, argv):
    """main(argv), with a main loop that lets the window load, notes what
    it shows and closes it, as the user would. Returns the status and what
    was seen: the title, the records listed, and any other window."""
    seen = {}

    def mainloop(root, n=0):
        wait_for_load(seen["app"])
        record_tree, *_, diagnostics_tree = [
            w for w in walk(root) if isinstance(w, ttk.Treeview)]
        assert "message" in diagnostics_tree["columns"]
        seen.update(title=root.title(),
                    records=sorted(record_rows(record_tree)),
                    diagnostics=[
                        (diagnostics_tree.set(row, "kind"),
                         diagnostics_tree.set(row, "message"))
                        for row in diagnostics_tree.get_children()],
                    toplevels=[w for w in walk(root)
                               if isinstance(w, tkinter.Toplevel)])
        root.destroy()

    # A directory dialog would wait for the user and hang the test: make
    # asking for one fail it instead.
    def no_dialog(*args, **kwargs):
        raise AssertionError("asked the user for a directory")

    real_run = App.run

    def run(app, directory):
        seen.update(app=app, directory=directory)
        real_run(app, directory)

    for name in ("askdirectory", "askopenfilename", "askopenfilenames"):
        monkeypatch.setattr(tkinter.filedialog, name, no_dialog)
    monkeypatch.setattr(App, "run", run)
    monkeypatch.setattr(tkinter.Tk, "mainloop", mainloop)
    return cli.main(argv), seen


def test_opens_the_one_window_and_returns_0_when_it_closes(
        tk_root, monkeypatch, project):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    # The tk_root fixture only proves there's a display; main() makes its
    # own root.
    monkeypatch.chdir(project("minimal"))
    status, seen = run_main(monkeypatch, [])
    assert (status, seen["title"]) == (0, "TRLC GUI")


def test_without_an_argument_loads_the_current_directory(
        tk_root, monkeypatch, project):
    # lobster-trace: TRLC_GUI.Default_To_Current_Directory
    # Standing in a project whose requirements are at several depths:
    # they are all listed, and no dialog asked for a directory.
    directory = project("layout")
    monkeypatch.chdir(directory)
    status, seen = run_main(monkeypatch, [])
    expected = sorted(ProjectLoader().load(directory).records)
    assert status == 0 and len(expected) > 1
    assert seen["records"] == expected
    assert seen["toplevels"] == []


def test_loads_the_directory_given_as_an_argument(
        tk_root, monkeypatch, project):
    # lobster-trace: TRLC_GUI.Directory_Argument
    # Standing in another project: DIR's records are listed, all of them
    # at every depth and none of the current directory's, and no dialog
    # asked for a directory.
    monkeypatch.chdir(project("minimal"))
    directory = project("layout")
    status, seen = run_main(monkeypatch, [str(directory)])
    expected = sorted(ProjectLoader().load(directory).records)
    assert status == 0 and len(expected) > 1
    assert seen["records"] == expected
    assert seen["toplevels"] == []


def test_a_relative_directory_is_taken_from_the_current_one(
        tk_root, monkeypatch, project):
    # lobster-trace: TRLC_GUI.Directory_Argument
    # Made absolute before any window opens, not left for the load.
    directory = project("layout")
    monkeypatch.chdir(directory.parent)
    status, seen = run_main(monkeypatch, [directory.name])
    assert (status, seen["directory"]) == (0, directory)
    assert seen["records"] == sorted(ProjectLoader().load(directory).records)


def test_a_missing_directory_opens_the_window_with_an_error(
        tk_root, tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI.Directory_Argument
    # Activity diagram 1: no dialog and no early exit; the load reports
    # the directory as an error diagnostic, and the window stays usable.
    monkeypatch.chdir(tmp_path)
    missing = tmp_path / "missing"
    status, seen = run_main(monkeypatch, [str(missing)])
    assert (status, seen["records"], seen["toplevels"]) == (0, [], [])
    assert seen["diagnostics"] == [
        ("error", f"cannot read {missing}: No such file or directory")]


def test_an_absolute_directory_needs_no_current_directory(
        tmp_path, tk_root, project):
    # lobster-trace: TRLC_GUI.Directory_Argument
    # Started from a directory deleted since: an absolute DIR still loads.
    # In a fresh process, as a user would start it, and because Tcl 9.0.3
    # crashes this process's next Tk() if a second interpreter is created
    # beside tk_root while the current directory is deleted. tk_root is
    # here only to make the test need a display, like the in-process ones.
    directory = project("minimal")
    gone = tmp_path / "gone"
    check = (
        "import os, sys, time, tkinter\n"
        "from trlc_gui import cli\n"
        "from trlc_gui.ui.app import App\n"
        "def mainloop(root, n=0):\n"
        "    while not shown:\n"
        "        root.update()\n"
        "        time.sleep(0.005)\n"
        "    root.destroy()\n"
        "shown = []\n"
        "def swap_in(app, project, swap_in=App.swap_in):\n"
        "    shown.append(project)\n"
        "    print(sorted(project.records), file=sys.stderr)\n"
        "    swap_in(app, project)\n"
        "tkinter.Tk.mainloop = mainloop\n"
        "App.swap_in = swap_in\n"
        f"os.mkdir({str(gone)!r})\n"
        f"os.chdir({str(gone)!r})\n"
        f"os.rmdir({str(gone)!r})\n"
        f"sys.exit(cli.main([{str(directory)!r}]))\n")
    result = subprocess.run([sys.executable, "-c", check],
                            capture_output=True, text=True, timeout=60)
    expected = sorted(ProjectLoader().load(directory).records)
    assert expected
    # fontconfig prints "Fontconfig error:" lines when there is no current
    # directory, and Tk still gets the right font.
    stderr = "".join(line for line in result.stderr.splitlines(keepends=True)
                     if not line.startswith("Fontconfig error:"))
    assert (result.returncode, stderr) == (0, f"{expected}\n")


def test_a_relative_directory_needs_the_current_directory(
        tmp_path, monkeypatch, capsys):
    # lobster-trace: TRLC_GUI.Directory_Argument
    # Checked before any window opens, as without an argument.
    gone = tmp_path / "gone"
    gone.mkdir()
    monkeypatch.chdir(gone)
    gone.rmdir()

    def no_window(*args, **kwargs):
        raise AssertionError("opened a window")

    monkeypatch.setattr(cli, "create_root", no_window)
    assert cli.main(["requirements"]) == 1
    assert capsys.readouterr() == (
        "", "trlc-gui: the current directory no longer exists\n")


def test_more_than_one_directory_is_a_bad_argument(capsys):
    # lobster-trace: TRLC_GUI.Directory_Argument
    assert cli.main(["a", "b"]) == 2
    assert "unrecognized arguments: b" in capsys.readouterr().err


def test_an_empty_directory_is_a_bad_argument(monkeypatch, capsys):
    # lobster-trace: TRLC_GUI.Directory_Argument
    # Such as trlc-gui "$UNSET" in a script: not the current directory.
    def no_window(*args, **kwargs):
        raise AssertionError("opened a window")

    monkeypatch.setattr(cli, "create_root", no_window)
    assert cli.main([""]) == 2
    assert "DIR must not be empty" in capsys.readouterr().err


def test_without_a_display_says_so_and_returns_1(monkeypatch, capsys):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    # Not a bug, so one line and no stack trace (test plan, section 4.4).
    def no_display(*args, **kwargs):
        raise tkinter.TclError("no display name")

    monkeypatch.setattr(cli, "create_root", no_display)
    assert cli.main([]) == 1
    out, err = capsys.readouterr()
    assert (out, err) == ("", "trlc-gui: cannot open a window:"
                              " no display name\n")


def test_returns_the_status_of_help_and_of_bad_arguments(capsys):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    assert cli.main(["--help"]) == 0
    assert capsys.readouterr().out.startswith("usage: trlc-gui")
    assert cli.main(["--no-such-option"]) == 2
    assert "unrecognized arguments" in capsys.readouterr().err


def test_a_deleted_current_directory_says_so_and_returns_1(
        tmp_path, monkeypatch, capsys):
    # lobster-trace: TRLC_GUI.Default_To_Current_Directory
    # Checked before any window opens.
    gone = tmp_path / "gone"
    gone.mkdir()
    monkeypatch.chdir(gone)
    gone.rmdir()

    def no_window(*args, **kwargs):
        raise AssertionError("opened a window")

    monkeypatch.setattr(cli, "create_root", no_window)
    assert cli.main([]) == 1
    assert capsys.readouterr() == (
        "", "trlc-gui: the current directory no longer exists\n")


def test_version_shows_the_versions_of_trlc_gui_and_trlc(capsys):
    # lobster-trace: TRLC_GUI.Command_Line_Options
    # Checked against the sources rather than the metadata main() reads:
    # pyproject.toml's version, and the one trlc reports about itself.
    import tomllib

    import trlc.version

    pyproject = Path(__file__).resolve().parent.parent / "pyproject.toml"
    with open(pyproject, "rb") as f:
        ours = tomllib.load(f)["project"]["version"]
    assert cli.main(["--version"]) == 0
    assert capsys.readouterr() == (
        f"trlc-gui {ours}\ntrlc {trlc.version.TRLC_VERSION}\n", "")


def test_help_names_the_options(capsys):
    # lobster-trace: TRLC_GUI.Command_Line_Options
    assert cli.main(["--help"]) == 0
    out, err = capsys.readouterr()
    assert out.startswith("usage: trlc-gui") and err == ""
    assert "--help" in out and "--version" in out and "[DIR]" in out
    assert "--debug" in out


@pytest.mark.parametrize("option", ["--help", "--version"])
def test_help_and_version_need_no_display_tkinter_or_trlc(option):
    # lobster-trace: TRLC_GUI.Command_Line_Options
    # In a fresh process without a display: the option exits 0 without
    # loading Tkinter or trlc, so no window can open and it starts quickly.
    check = (
        "import sys\n"
        "from trlc_gui import cli\n"
        f"status = cli.main([{option!r}])\n"
        "loaded = sorted(m for m in sys.modules\n"
        "                if m.split('.')[0] in ('tkinter', '_tkinter', 'trlc'))\n"
        "print(status, loaded, file=sys.stderr)\n")
    env = {k: v for k, v in os.environ.items()
           if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
    result = subprocess.run([sys.executable, "-c", check], env=env,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0
    assert result.stdout
    assert result.stderr == "0 []\n"


def test_ctrl_q_ends_the_program_with_a_load_still_running(tmp_path, tk_root,
                                                           project):
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    # Activity diagram 1: Ctrl+Q ends the real main loop, and the program
    # returns 0 though the load never finishes and the watcher still
    # runs, as both threads are daemons. In a fresh process, so that its
    # exit is what is checked; tk_root only makes the test need a display.
    directory = project("minimal")
    check = (
        "import sys, threading\n"
        "from trlc_gui import cli\n"
        "from trlc_gui.model.loader import ProjectLoader\n"
        "from trlc_gui.ui.app import App\n"
        "started = threading.Event()\n"
        "def load(self, directory):\n"
        "    started.set()\n"
        "    threading.Event().wait()  # never finishes\n"
        "ProjectLoader.load = load\n"
        "def run(app, directory, run=App.run):\n"
        "    def quit_when_loading():\n"
        "        if not started.is_set():\n"
        "            app.root.after(20, quit_when_loading)\n"
        "            return\n"
        "        app.root.focus_force()\n"
        "        app.root.update()\n"
        "        app.root.event_generate('<KeyPress>', keysym='q', state=4)\n"
        "    app.root.after(20, quit_when_loading)\n"
        "    run(app, directory)\n"
        "App.run = run\n"
        f"sys.exit(cli.main([{str(directory)!r}]))\n")
    result = subprocess.run([sys.executable, "-c", check],
                            capture_output=True, text=True, timeout=60)
    assert (result.returncode, result.stderr) == (0, "")


def test_crash_trace_is_on_after_the_arguments_and_off_before(tmp_path):
    # lobster-trace: TRLC_GUI.Fatal_Crash_Trace
    # Activity diagram 1: faulthandler is turned on once the arguments
    # are parsed, not for --help or --version, which end before. In a
    # fresh process without PYTHONFAULTHANDLER or PYTHONDEVMODE, as
    # pytest has it on.
    check = (
        "import faulthandler, sys\n"
        "from trlc_gui import cli\n"
        "cli.main(['--version'])\n"
        "print(faulthandler.is_enabled())\n"
        "class Stop(Exception): pass\n"
        "def stop(): raise Stop\n"
        "cli.create_root = lambda: stop()\n"
        "try:\n"
        f"    cli.main([{str(tmp_path)!r}])\n"
        "except Stop:\n"
        "    print(faulthandler.is_enabled())\n")
    env = {name: value for name, value in os.environ.items()
           if name not in ("PYTHONFAULTHANDLER", "PYTHONDEVMODE")}
    result = subprocess.run([sys.executable, "-c", check], env=env,
                            capture_output=True, text=True, timeout=60)
    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout.splitlines()[-2:] == ["False", "True"]


@pytest.mark.parametrize("stderr", [None, "not a file"])
def test_without_a_usable_stderr_the_gui_starts_anyway(monkeypatch,
                                                       stderr):
    # lobster-trace: TRLC_GUI.Fatal_Crash_Trace
    # Nowhere to print a trace to: no reason to refuse to start.
    import io

    monkeypatch.setattr(sys, "stderr",
                        None if stderr is None else io.StringIO())
    assert ENABLE_CRASH_TRACE() is False


def test_crash_trace_covers_every_thread(monkeypatch):
    # lobster-trace: TRLC_GUI.Fatal_Crash_Trace
    # faulthandler itself stubbed, so pytest's own crash trace stays put.
    calls = []
    monkeypatch.setattr(cli.faulthandler, "enable",
                        lambda **options: calls.append(options))
    assert ENABLE_CRASH_TRACE() is True
    assert calls == [{"all_threads": True}]


def run_and_close(tmp_path, argv):
    """trlc-gui's main(argv) in a fresh process, as the user starts it,
    with a main loop that closes the window once the first load is shown.
    Returns the finished process."""
    script = tmp_path / "run_and_close.py"
    script.write_text(
        "import sys, time, tkinter\n"
        "from trlc_gui import cli\n"
        "from trlc_gui.ui.app import App\n"
        "shown = []\n"
        "def swap_in(app, project, swap_in=App.swap_in):\n"
        "    shown.append(project)\n"
        "    swap_in(app, project)\n"
        "def mainloop(root, *args):\n"
        "    while not shown:\n"
        "        root.update()\n"
        "        time.sleep(0.005)\n"
        "    root.destroy()\n"
        "App.swap_in = swap_in\n"
        "tkinter.Tk.mainloop = mainloop\n"
        f"sys.exit(cli.main({argv!r}))\n")
    return subprocess.run([sys.executable, str(script)],
                          capture_output=True, text=True, timeout=60)


def test_debug_logs_the_load_to_stderr(tmp_path, tk_root, project):
    # lobster-trace: TRLC_GUI.Debug_Option
    # Activity diagram 1 and sequence diagram 7, through the real
    # command's stderr: the files and records the load found, each
    # diagnostic's location and kind, and how long the load took.
    directory = project("check_results").resolve()
    done = run_and_close(tmp_path, ["--debug", str(directory)])
    assert (done.returncode, done.stdout) == (0, "")
    lines = done.stderr.splitlines()
    prefix = r"trlc-gui: \d{4}-\d\d-\d\d \d\d:\d\d:\d\d,\d{3} "
    assert all(re.match(prefix, line) for line in lines), lines
    body = [re.sub(prefix, "", line) for line in lines]
    loaded = ProjectLoader().load(directory)
    for line in (f"MainThread: load 1 started: {directory}",
                 "load-1: found 2 files",
                 f"load-1: file {directory / 'model.rsl'}",
                 "load-1: record Checked.Fine",
                 "load-1: items.trlc:12: check error: "
                 + next(d.message for d in loaded.diagnostics
                        if d.line == 12)):
        assert line in body, line
    assert any(re.fullmatch(r"load-1: loaded .* in \d+\.\d{3} s: .*", line)
               for line in body)
    assert re.fullmatch(r"load-1: load 1 finished in \d+\.\d{3} s",
                        body[-2])
    assert body[-1] == "MainThread: load 1 shown"


def test_without_debug_nothing_is_logged(tmp_path, tk_root, project):
    # lobster-trace: TRLC_GUI.Debug_Option
    done = run_and_close(tmp_path, [str(project("check_results"))])
    assert (done.returncode, done.stdout, done.stderr) == (0, "", "")


@pytest.fixture
def gui_logger():
    """The trlc_gui logger, put back as it was when the test ends."""
    import logging

    logger = logging.getLogger("trlc_gui")
    handlers, level = list(logger.handlers), logger.level
    yield logger
    logger.handlers[:] = handlers
    logger.setLevel(level)


def test_log_to_stderr_prints_the_guis_debug_messages_only(gui_logger,
                                                         monkeypatch):
    # lobster-trace: TRLC_GUI.Debug_Option
    import io
    import logging

    err = io.StringIO()
    monkeypatch.setattr(sys, "stderr", err)
    cli.log_to_stderr()
    logging.getLogger("trlc_gui.model.loader").debug("found %d files", 2)
    logging.getLogger("elsewhere").warning("not ours")
    assert re.fullmatch(r"trlc-gui: \S+ \S+ MainThread: found 2 files\n",
                        err.getvalue())
    # A second call adds no second handler: still one line per message.
    cli.log_to_stderr()
    logging.getLogger("trlc_gui").debug("once")
    assert err.getvalue().count("once") == 1


@pytest.mark.parametrize("argv, logs", [(["--debug"], True), ([], False)])
def test_main_logs_only_with_debug(tk_root, monkeypatch, gui_logger,
                                   tmp_path, argv, logs):
    # lobster-trace: TRLC_GUI.Debug_Option
    calls = []
    monkeypatch.setattr(cli, "log_to_stderr", lambda: calls.append(1))
    status, seen = run_main(monkeypatch, argv + [str(tmp_path)])
    assert (status, calls) == (0, [1] if logs else [])


def cannot_import(monkeypatch, module, reason):
    """Make the next import of module raise ImportError(reason)."""
    class Refuse:
        def find_spec(self, name, path=None, target=None):
            if name == module:
                raise ImportError(reason)

    monkeypatch.delitem(sys.modules, module, raising=False)
    monkeypatch.setattr(sys, "meta_path", [Refuse(), *sys.meta_path])


def assert_names_this_python_and_what_to_install(message):
    # Whatever the lines are broken at.
    message = " ".join(message.split())
    assert (f"trlc-gui runs on Python {platform.python_version()} in"
            f" {sys.base_prefix}." in message)
    assert ("your Linux distribution's own Python, in /usr, install the"
            " distribution's Tkinter package: python3-tk on Debian."
            in message)
    assert ("any other Python, install trlc-gui again on a Python that has"
            " Tkinter, such as uv's, as \"Install, update and uninstall\""
            " in trlc-gui's README.md"
            ' says.'
            in message)
    assert "/usr/bin/python3" not in message


def test_without_tkinter_says_what_to_install_and_returns_1(monkeypatch,
                                                            capsys):
    # lobster-trace: TRLC_GUI.Missing_Tkinter_Hint
    # None in sys.modules makes the import raise ImportError.
    monkeypatch.setitem(sys.modules, "tkinter", None)
    assert cli.main([]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith("trlc-gui: cannot load Tkinter: import of tkinter"
                          " halted")
    assert_names_this_python_and_what_to_install(err)
    assert "Traceback" not in err


def test_without_libtk_gives_the_reason_python_reported(monkeypatch, capsys):
    # lobster-trace: TRLC_GUI.Missing_Tkinter_Hint
    # Tkinter is there, and the library it loads isn't.
    reason = "libtk8.6.so: cannot open shared object file"
    cannot_import(monkeypatch, "tkinter", reason)
    assert cli.main([]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith(f"trlc-gui: cannot load Tkinter: {reason}\n")
    assert_names_this_python_and_what_to_install(err)


def test_a_process_without_tkinter_still_has_help_and_version(tmp_path):
    # lobster-trace: TRLC_GUI.Missing_Tkinter_Hint
    # A real process, with a stand-in tkinter found before the real one.
    (tmp_path / "tkinter.py").write_text(
        "raise ImportError('no Tkinter here')\n")

    def run(*argv):
        return subprocess.run(
            [sys.executable, "-c",
             "import sys\nfrom trlc_gui import cli\nsys.exit(cli.main())",
             *argv],
            env={**os.environ, "PYTHONPATH": str(tmp_path)}, cwd=tmp_path,
            capture_output=True, text=True, timeout=60)

    done = run()
    assert (done.returncode, done.stdout) == (1, "")
    assert done.stderr.startswith(
        "trlc-gui: cannot load Tkinter: no Tkinter here\n")
    assert "Traceback" not in done.stderr
    for option in ("--help", "--version"):
        done = run(option)
        assert (done.returncode, done.stderr) == (0, ""), option
        assert "trlc" in done.stdout


# What Tk says when it finds no font: Tk 8.6 when a font is first measured,
# Tk 9 already in Tk(), inside the report on its startup script.
FONT_ERROR = ("failed to allocate font due to internal system font engine"
              " problem")
FONT_ERROR_FROM_TK_9 = (
    "Can't find a usable tk.tcl in the following directories: \n"
    "    /usr/lib/tk9.0\n\n"
    f"/usr/lib/tk9.0/tk.tcl: {FONT_ERROR}\n{FONT_ERROR}\n"
    "    while executing\n\"font metrics $font -linespace\"")


def stand_in_tk(monkeypatch, from_tk=None, from_measuring=None):
    """Replace create_root() with a stand-in that needs no display: it, or
    measuring its default font, raises a TclError with the given text."""
    class Root:
        class tk:
            def call(*command):
                assert command == ("font", "metrics", "TkDefaultFont",
                                   "-linespace")
                if from_measuring:
                    raise tkinter.TclError(from_measuring)
                return 15

    def make():
        if from_tk:
            raise tkinter.TclError(from_tk)
        return Root()

    monkeypatch.setattr(cli, "create_root", make)


def test_an_import_error_in_trlc_guis_own_code_is_not_caught(monkeypatch):
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    # A bug, so it reaches Python, which prints its stack trace.
    stand_in_tk(monkeypatch)
    cannot_import(monkeypatch, "trlc_gui.ui.app", "a bug")
    with pytest.raises(ImportError, match="a bug"):
        cli.main([])


@pytest.mark.parametrize("errors", [
    {"from_tk": FONT_ERROR_FROM_TK_9}, {"from_measuring": FONT_ERROR}],
    ids=["Tk()", "measuring"])
def test_without_fonts_says_what_to_install_and_returns_1(monkeypatch,
                                                          capsys, errors):
    # lobster-trace: TRLC_GUI.Missing_Fonts_Hint
    stand_in_tk(monkeypatch, **errors)
    assert cli.main([]) == 1
    out, err = capsys.readouterr()
    assert out == ""
    assert err.startswith("trlc-gui: cannot open a window: no font was"
                          " found.\n")
    message = " ".join(err.split())
    assert "Install fontconfig and a font" in message
    assert "on Debian, the package fontconfig brings both" in message
    assert "start trlc-gui again" in message
    assert '"Known problems" in trlc-gui\'s README.md' in message
    # None of Tcl's text, and no stack trace.
    assert "allocate" not in err and "Traceback" not in err


@pytest.mark.parametrize("where", ["from_tk", "from_measuring"])
def test_any_other_tcl_error_is_printed_as_it_is(monkeypatch, capsys, where):
    # lobster-trace: TRLC_GUI.Missing_Fonts_Hint
    stand_in_tk(monkeypatch, **{where: "something else"})
    assert cli.main([]) == 1
    assert capsys.readouterr() == (
        "", "trlc-gui: cannot open a window: something else\n")


def test_a_machine_without_fonts_gets_the_message(tmp_path, tk_root):
    # lobster-trace: TRLC_GUI.Missing_Fonts_Hint
    # A real process whose fontconfig is configured with no font directory:
    # the file must exist, or fontconfig falls back to the system's fonts.
    # tk_root only makes the test need a display.
    config = tmp_path / "fonts.conf"
    config.write_text('<?xml version="1.0"?>\n<fontconfig>'
                      f"<cachedir>{tmp_path / 'cache'}</cachedir>"
                      "</fontconfig>\n")
    check = (
        "import sys, tkinter\n"
        "from trlc_gui import cli\n"
        "tkinter.Tk.mainloop = lambda root, n=0: None\n"
        f"sys.exit(cli.main([{str(tmp_path)!r}]))\n")
    result = subprocess.run(
        [sys.executable, "-c", check],
        env={**os.environ, "FONTCONFIG_FILE": str(config)},
        capture_output=True, text=True, timeout=60)
    # fontconfig may print lines of its own about its configuration.
    stderr = "".join(line for line in result.stderr.splitlines(keepends=True)
                     if not line.startswith("Fontconfig "))
    assert (result.returncode, result.stdout, stderr) == (
        1, "", cli.missing_fonts() + "\n")


def test_a_normal_start_prints_nothing_to_stderr(tk_root, monkeypatch,
                                                 capsys, tmp_path):
    # lobster-trace: TRLC_GUI.Missing_Fonts_Hint
    # The message is only for a machine without fonts.
    status, seen = run_main(monkeypatch, [str(tmp_path)])
    assert (status, capsys.readouterr()) == (0, ("", ""))


class Unwritable(io.TextIOBase):
    """A stderr on a full disk."""

    def write(self, text):
        raise OSError(28, "No space left on device")

    def flush(self):
        raise OSError(28, "No space left on device")

    def close(self):
        """Nothing: else it is flushed again when garbage collected, and
        pytest warns of the error."""


def closed_stream():
    stream = io.StringIO()
    stream.close()
    return stream


@pytest.mark.parametrize("stderr", [
    lambda: None, Unwritable, closed_stream],
    ids=["none", "full disk", "closed"])
def test_without_a_usable_stderr_missing_fonts_still_returns_1(
        monkeypatch, capsys, stderr):
    # lobster-trace: TRLC_GUI.Missing_Fonts_Hint
    stand_in_tk(monkeypatch, from_measuring=FONT_ERROR)
    monkeypatch.setattr(sys, "stderr", stderr())
    assert cli.main([]) == 1
    assert capsys.readouterr().out == ""


def test_without_a_stderr_an_error_does_not_go_to_stdout(monkeypatch,
                                                         capsys):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    # print() to a stderr of None would write to stdout.
    def no_display(*args, **kwargs):
        raise tkinter.TclError("no display name")

    monkeypatch.setattr(cli, "create_root", no_display)
    monkeypatch.setattr(sys, "stderr", None)
    assert cli.main([]) == 1
    assert capsys.readouterr().out == ""


def test_the_messages_name_sections_of_the_readme():
    # lobster-trace: TRLC_GUI.Missing_Tkinter_Hint
    # lobster-trace: TRLC_GUI.Missing_Fonts_Hint
    # tests/process/test_readme.py holds README.md to the same names.
    assert cli.INSTALL_SECTION == README_INSTALL_SECTION
    assert cli.PROBLEMS_SECTION == README_PROBLEMS_SECTION


# No_Code_From_Current_Directory. "." stands for the current directory,
# here the fixture's, and {tmp} for its parent, which holds what is safe.
PATHS = {
    "empty": "",
    "dot": ".",
    "relative": "sub",
    "current": "{tmp}/current",
    "symlink": "{tmp}/link",
    "trailing dot": "{tmp}/current/.",
    "missing": "{tmp}/missing",
    "safe": "{tmp}/safe",
}
UNSAFE = {"empty", "dot", "relative", "current", "symlink", "trailing dot"}


@pytest.fixture
def current_directory(tmp_path, monkeypatch):
    """Make tmp_path/current the current directory, with a safe directory
    and a symlink to the current one beside it, and empty the environment.
    Returns tmp_path."""
    for name in ("current", "current/sub", "safe", "safe/tcl"):
        (tmp_path / name).mkdir()
    (tmp_path / "link").symlink_to(tmp_path / "current")
    monkeypatch.chdir(tmp_path / "current")
    os.environ.clear()
    return tmp_path


def cleaned(**variables):
    """The environment clean_environment() leaves of these variables."""
    os.environ.clear()
    os.environ.update(variables)
    cli.clean_environment()
    return dict(os.environ)


def test_an_unset_variable_stays_unset(current_directory):
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    assert cleaned() == {}


@pytest.mark.parametrize("form", PATHS)
@pytest.mark.parametrize("name", ["TCL_LIBRARY", "TK_LIBRARY"])
def test_a_library_is_dropped_if_it_leads_to_the_current_directory(
        current_directory, name, form):
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    value = PATHS[form].format(tmp=current_directory)
    expected = {} if form in UNSAFE else {name: value}
    assert cleaned(**{name: value}) == expected


@pytest.mark.parametrize("parent", ["current", "link", "current/."])
def test_tcl_library_is_dropped_if_its_parent_is_the_current_directory(
        current_directory, parent):
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    # Tcl tries the directories beside it, Tk doesn't: TK_LIBRARY stays.
    value = f"{current_directory}/{parent}/tcl9.0/"
    assert cleaned(TCL_LIBRARY=value, TK_LIBRARY=value) == {
        "TK_LIBRARY": value}


@pytest.mark.parametrize("form", PATHS)
def test_home_is_dropped_only_if_it_is_not_absolute(current_directory,
                                                    form):
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    # Started in the home directory, HOME stays.
    value = PATHS[form].format(tmp=current_directory)
    expected = ({} if form in ("empty", "dot", "relative")
                else {"HOME": value})
    assert cleaned(HOME=value) == expected


@pytest.mark.parametrize("form", PATHS)
def test_path_keeps_only_its_safe_entries(current_directory, form):
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    value = PATHS[form].format(tmp=current_directory)
    first, last = f"{current_directory}/safe", "/usr/bin"
    path = os.pathsep.join([first, value, last])
    kept = [first, last] if form in UNSAFE else [first, value, last]
    assert cleaned(PATH=path) == {"PATH": os.pathsep.join(kept)}
    # Alone, with nothing left, it isn't empty: that would mean the current
    # directory.
    assert cleaned(PATH=value) == {
        "PATH": os.defpath if form in UNSAFE else value}
    assert os.defpath


@pytest.mark.parametrize("name", [
    "TCLLIBPATH", "TCL8_6_TM_PATH", "TCL9_0_TM_PATH", "TCL8.6_TM_PATH"])
@pytest.mark.parametrize("form", PATHS)
def test_places_for_tcl_packages_are_always_dropped(current_directory,
                                                    name, form):
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    value = PATHS[form].format(tmp=current_directory)
    assert cleaned(**{name: value}) == {}


def test_a_normal_environment_is_left_as_it_was(current_directory):
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    safe = f"{current_directory}/safe"
    normal = {"PATH": f"/usr/bin{os.pathsep}{safe}", "HOME": safe,
              "TCL_LIBRARY": f"{safe}/tcl", "TK_LIBRARY": f"{safe}/tk",
              "DISPLAY": ":0", "LANG": "C.UTF-8", "OTHER": "."}
    assert cleaned(**normal) == normal


def test_the_environment_is_cleaned_in_a_deleted_current_directory(
        tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    gone = tmp_path / "gone"
    gone.mkdir()
    monkeypatch.chdir(gone)
    gone.rmdir()
    assert cleaned(PATH=os.pathsep.join([".", "/usr/bin"]), HOME=".",
                   TCL_LIBRARY=".", TK_LIBRARY=str(tmp_path)) == {
        "PATH": "/usr/bin", "TK_LIBRARY": str(tmp_path)}


def test_main_cleans_the_environment_before_it_opens_the_window(
        current_directory, monkeypatch, capsys):
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    seen = []

    def make():
        seen.append((os.environ["PATH"], "TCLLIBPATH" in os.environ))
        raise tkinter.TclError("stop here")

    monkeypatch.setattr(cli, "create_root", make)
    os.environ.update(PATH=".", TCLLIBPATH=".")
    assert cli.main([]) == 1
    assert seen == [(os.defpath, False)]


def test_the_window_reads_no_profile_file(tk_root, tmp_path):
    # lobster-trace: TRLC_GUI.No_Code_From_Current_Directory
    # The files Tkinter's readprofile() would run from HOME, for the class
    # Tk and for this program's name. tk_root only makes the test need a
    # display.
    log = tmp_path / "log"
    program = os.path.splitext(os.path.basename(sys.argv[0]))[0]
    for name in ("Tk", program):
        (tmp_path / f".{name}.py").write_text(
            f"open({str(log)!r}, 'a').write('py ')\n")
        (tmp_path / f".{name}.tcl").write_text(
            f"close [open {{{tmp_path / 'tcl-log'}}} a]\n")
    # Where the display's key is, if HOME alone says so.
    os.environ.setdefault("XAUTHORITY",
                          os.path.expanduser("~/.Xauthority"))
    os.environ["HOME"] = str(tmp_path)
    root = cli.create_root()
    try:
        assert isinstance(root, tkinter.Tk)
    finally:
        root.destroy()
    assert not log.exists()
    assert not (tmp_path / "tcl-log").exists()
