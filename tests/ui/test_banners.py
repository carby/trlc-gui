"""ChecksBanner: says when the checks didn't run or didn't finish, and why
(Checks_Not_Run; test plan, section 4.3). Needs a display: see tk_root."""

from pathlib import Path

import pytest

from trlc_gui.model.project import ChecksStatus, Diagnostic, DiagnosticKind
from trlc_gui.ui.banners import BACKGROUND, ChecksBanner, text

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
