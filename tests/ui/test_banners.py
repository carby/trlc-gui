"""ChecksBanner: says when the checks didn't run or didn't finish, and why
(Checks_Not_Run); StatusBar: says while a load runs and when one failed
(Responsive_While_Loading). Test plan, section 4.3. Needs a display: see
tk_root."""

from pathlib import Path

import pytest

from trlc_gui.model.project import ChecksStatus, Diagnostic, DiagnosticKind
from trlc_gui.ui.banners import BACKGROUND, ChecksBanner, StatusBar, text

MODEL_ERROR = Diagnostic("/p/model.rsl", 4, DiagnosticKind.ERROR,
                         "unknown symbol Integr")
INTERNAL = Diagnostic("/elsewhere/x.trlc", None,
                      DiagnosticKind.INTERNAL_ERROR, "it broke\nbadly")


@pytest.mark.parametrize("status, cause, expected", [
    (ChecksStatus.NOT_RUN, MODEL_ERROR, "Checks were not run, because of "
     "this error: model.rsl:4: unknown symbol Integr"),
    # No line, a file outside the project, a message on two lines.
    (ChecksStatus.STOPPED, INTERNAL, "Not all checks were run, because of "
     "this internal error: /elsewhere/x.trlc: it broke badly"),
    (ChecksStatus.NOT_RUN, None, "Checks were not run."),
    # About the whole project: no location to name.
    (ChecksStatus.NOT_RUN, Diagnostic("/p", None, DiagnosticKind.ERROR,
                                      "cannot read /p: gone"),
     "Checks were not run, because of this error: cannot read /p: gone"),
    (ChecksStatus.STOPPED, None, "Not all checks were run."),
])
def test_states_the_checks_were_not_run_and_names_the_cause(status, cause,
                                                            expected):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    assert text(status, cause, Path("/p")) == expected


def test_shows_only_while_the_checks_did_not_complete(tk_root):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    banner = ChecksBanner(tk_root)
    tk_root.update()
    assert not banner.frame.winfo_ismapped()
    banner.show(ChecksStatus.NOT_RUN, MODEL_ERROR, Path("/p"))
    tk_root.update()
    banner.show(ChecksStatus.STOPPED, INTERNAL, Path("/p"))  # stays shown
    tk_root.update()
    assert banner.frame.winfo_ismapped()
    assert banner.label.cget("text").startswith("Not all checks were run")
    assert str(banner.label.cget("style")) == "Banner.TLabel"
    assert banner.label.tk.call("ttk::style", "lookup", "Banner.TLabel",
                                "-background") == BACKGROUND
    banner.show(ChecksStatus.COMPLETE, None, Path("/p"))
    tk_root.update()
    assert not banner.frame.winfo_ismapped()


def test_a_click_calls_on_click(tk_root):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    clicked = []
    banner = ChecksBanner(tk_root, on_click=lambda: clicked.append(1))
    banner.show(ChecksStatus.NOT_RUN, MODEL_ERROR, Path("/p"))
    tk_root.update()
    banner.label.event_generate("<Button-1>", x=2, y=2)
    banner.frame.event_generate("<Button-1>", x=1, y=1)
    tk_root.update()
    assert clicked == [1, 1]
    assert str(banner.label.cget("cursor")) == "hand2"


def test_a_long_message_does_not_widen_the_window(tk_root):
    # lobster-trace: TRLC_GUI.One_Window
    banner = ChecksBanner(tk_root)
    banner.frame.pack()
    long = Diagnostic("/p/a.trlc", 1, DiagnosticKind.ERROR, "x" * 2000)
    banner.show(ChecksStatus.NOT_RUN, long, Path("/p"))
    tk_root.update()
    assert banner.frame.winfo_reqwidth() < 200


def test_the_status_bar_says_what_is_loading_and_what_failed(tk_root):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    bar = StatusBar(tk_root)
    bar.frame.pack()
    tk_root.update()
    height = bar.frame.winfo_height()
    assert bar.text() == "" and height > 1
    bar.show_loading(Path("/p"))
    assert bar.text() == "Loading /p…"
    # On one line: the stack trace is on stderr.
    bar.show_error("RuntimeError: it broke\nbadly")
    assert bar.text() == (
        "Loading failed, see the terminal: RuntimeError: it broke badly")
    bar.show_loading(Path("/a/very/long/path/" * 40))
    tk_root.update()
    # The same height whatever it says, and a long path doesn't make the
    # window ask to be wider.
    assert bar.frame.winfo_height() == height
    assert bar.frame.winfo_reqwidth() < 100
    bar.clear()
    assert bar.text() == ""


def test_the_show_error_button_is_enabled_only_with_an_error(tk_root):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # The keyboard's way to the error; disabled, ttk leaves it out of the
    # tab order.
    clicked = []
    banner = ChecksBanner(tk_root, on_click=lambda: clicked.append(1))
    banner.show(ChecksStatus.NOT_RUN, MODEL_ERROR, Path("/p"))
    tk_root.update()
    assert banner.button.winfo_ismapped()
    assert not banner.button.instate(["disabled"])
    banner.button.invoke()
    assert clicked == [1]
    banner.show(ChecksStatus.NOT_RUN, None, Path("/p"))
    assert banner.button.instate(["disabled"])
    banner.button.invoke()
    assert clicked == [1]
    # Without on_click there is nothing for it to do.
    quiet = ChecksBanner(tk_root)
    quiet.show(ChecksStatus.NOT_RUN, MODEL_ERROR, Path("/p"))
    assert quiet.button.instate(["disabled"])
