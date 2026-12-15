"""cli.main(): what the trlc-gui command runs (Command_Line_Launch;
activity diagram 1)."""

import tkinter
import tkinter.filedialog
import tkinter.ttk as ttk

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
