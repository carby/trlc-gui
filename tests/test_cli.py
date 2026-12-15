"""cli.main(): what the trlc-gui command runs (Command_Line_Launch;
activity diagram 1)."""

import os
import subprocess
import sys
import tkinter
import tkinter.filedialog
import tkinter.ttk as ttk

import pytest

from trlc_gui import cli
from trlc_gui.model.loader import ProjectLoader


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
        for _ in range(5):
            root.update()
        record_tree, *_ = [w for w in walk(root)
                           if isinstance(w, ttk.Treeview)]
        seen.update(title=root.title(),
                    records=sorted(record_rows(record_tree)),
                    toplevels=[w for w in walk(root)
                               if isinstance(w, tkinter.Toplevel)])
        root.destroy()

    # A directory dialog would wait for the user and hang the test: make
    # asking for one fail it instead.
    def no_dialog(*args, **kwargs):
        raise AssertionError("asked the user for a directory")

    for name in ("askdirectory", "askopenfilename", "askopenfilenames"):
        monkeypatch.setattr(tkinter.filedialog, name, no_dialog)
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


def test_without_a_display_says_so_and_returns_1(monkeypatch, capsys):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    # Not a bug, so one line and no stack trace (test plan, section 4.4).
    def no_display(*args, **kwargs):
        raise tkinter.TclError("no display name")

    monkeypatch.setattr(tkinter, "Tk", no_display)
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

    monkeypatch.setattr(tkinter, "Tk", no_window)
    assert cli.main([]) == 1
    assert capsys.readouterr() == (
        "", "trlc-gui: the current directory no longer exists\n")


def test_version_shows_the_versions_of_trlc_gui_and_trlc(capsys):
    # lobster-trace: TRLC_GUI.Command_Line_Options
    # Checked against the sources rather than the metadata main() reads:
    # pyproject.toml's version, and the one trlc reports about itself.
    import tomllib
    from pathlib import Path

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
    assert "--help" in out and "--version" in out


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
