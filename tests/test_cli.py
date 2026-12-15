"""cli.main(): what the trlc-gui command runs (Command_Line_Launch;
activity diagram 1)."""

import tkinter

from trlc_gui import cli


def test_opens_the_one_window_and_returns_0_when_it_closes(tk_root,
                                                           monkeypatch):
    # lobster-trace: TRLC_GUI.Command_Line_Launch
    # The tk_root fixture only proves there's a display; main() makes its
    # own root. Its main loop is replaced by one that checks the window
    # and closes it, as the user would.
    seen = []

    def mainloop(root, n=0):
        root.update()
        seen.append((root.title(), root.winfo_children() != []))
        root.destroy()

    monkeypatch.setattr(tkinter.Tk, "mainloop", mainloop)
    assert cli.main([]) == 0
    assert seen == [("TRLC GUI", True)]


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
