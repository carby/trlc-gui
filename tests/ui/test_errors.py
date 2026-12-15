"""Errors_To_Stderr: an unexpected error in the GUI's own code prints its
stack trace to standard error, and the GUI keeps running if it happened
while handling an event (sequence diagram 7; test plan, section 4.4:
fault injection). Tkinter's default report_callback_exception does both,
so App must not replace it. Needs a display: see tk_root."""

import subprocess
import sys
import textwrap
import tkinter
import tkinter.filedialog

import pytest

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import Project
from trlc_gui.ui.app import App


class Fault(Exception):
    """The injected error."""


def fail(*args, **kwargs):
    raise Fault("injected fault")


@pytest.fixture
def app(tk_root, project):
    app = App(tk_root, loader=None, watcher=None)
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    tk_root.update()
    return app


def select_row(app):
    app.record_tree.tree.selection_set("Values.Every")


def press_ctrl_o(app):
    app.details.text.focus_force()
    app.root.update()
    app.details.text.event_generate("<Control-o>")


def open_menu_item(app):
    app.file_menu.invoke("Open…")


def type_search(app):
    app.search.set_text("level")


def timer(app):
    app.root.after(0, fail)


# Each kind of callback the GUI has, and the fault each one hits.
CALLBACKS = {
    "event binding": (select_row, (App, "show_record")),
    "key binding": (press_ctrl_o, (tkinter.filedialog, "askdirectory")),
    "menu command": (open_menu_item, (tkinter.filedialog, "askdirectory")),
    "variable trace": (type_search, (Project, "search")),
    "timer": (timer, None),
}


def test_app_keeps_tkinters_own_error_report(app):
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    assert "report_callback_exception" not in vars(app.root)
    assert (type(app.root).report_callback_exception
            is tkinter.Tk.report_callback_exception)


@pytest.mark.parametrize("callback", CALLBACKS)
def test_an_error_in_a_callback_is_printed_and_the_gui_runs_on(
        app, monkeypatch, capsys, callback):
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    trigger, target = CALLBACKS[callback]
    if target is not None:
        monkeypatch.setattr(*target, fail)
    ran_after = []

    def then():
        ran_after.append(True)
        app.root.quit()

    # Inside the real main loop, as the user gets it: the fault, then
    # another event, which runs only if the loop carried on.
    app.root.after(10, lambda: trigger(app))
    app.root.after(200, then)
    app.root.after(5000, app.root.quit)  # the test gives up
    app.root.mainloop()

    out, err = capsys.readouterr()
    assert ran_after == [True]
    assert "Traceback (most recent call last):" in err
    assert err.rstrip().endswith("Fault: injected fault")
    assert out == ""
    assert app.root.winfo_exists()


def run_gui(tmp_path, project, body):
    """Run trlc-gui's main() in a new Python, in the project directory,
    with body's setup first. Returns the finished process."""
    script = tmp_path / "run.py"
    script.write_text(textwrap.dedent(body) + textwrap.dedent("""
        import sys
        from trlc_gui import cli
        sys.exit(cli.main([]))
    """))
    return subprocess.run([sys.executable, str(script)],
                          cwd=project, capture_output=True, text=True,
                          timeout=60)


def test_the_real_gui_prints_an_event_error_and_runs_on(tk_root, tmp_path,
                                                        project):
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    # Through the real standard error, as a terminal or the journal sees
    # it: File › Open… fails, and the window still answers afterwards.
    done = run_gui(tmp_path, project("minimal"), """
        import tkinter, tkinter.filedialog

        def fail(**options):
            raise RuntimeError("injected fault")

        tkinter.filedialog.askdirectory = fail
        mainloop = tkinter.Tk.mainloop

        def driven(root, n=0):
            menubar = root.nametowidget(root.cget("menu"))
            menu = root.nametowidget(menubar.entrycget(0, "menu"))
            root.after(300, lambda: menu.invoke("Open…"))
            root.after(600, lambda: (print("still running"), root.quit()))
            root.after(20000, root.quit)
            mainloop(root, n)

        tkinter.Tk.mainloop = driven
    """)
    assert done.returncode == 0, done.stderr
    assert done.stdout == "still running\n"
    assert "Traceback (most recent call last):" in done.stderr
    assert done.stderr.rstrip().endswith("RuntimeError: injected fault")


def test_an_error_before_the_main_loop_ends_with_its_trace(tk_root,
                                                          tmp_path,
                                                          project):
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    # Not while handling an event: a bug at startup ends the process,
    # with status 1 and the stack trace (activity diagram 1).
    done = run_gui(tmp_path, project("minimal"), """
        from trlc_gui.ui import app

        def fail(*args, **kwargs):
            raise RuntimeError("injected fault")

        app.App.__init__ = fail
    """)
    assert done.returncode == 1
    assert done.stdout == ""
    assert "Traceback (most recent call last):" in done.stderr
    assert done.stderr.rstrip().endswith("RuntimeError: injected fault")
