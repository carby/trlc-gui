"""The tk_root fixture: UI tests are skipped without a display when run by
hand, and never skipped in the CI run (test plan, section 2)."""

import gc
from pathlib import Path

import pytest

CONFTEST = Path(__file__).resolve().parents[1].joinpath("conftest.py").read_text()

UI_CASE = """
    import tkinter.ttk as ttk

    def test_ui(tk_root):
        ttk.Label(tk_root, text="shown").pack()
        tk_root.update()
"""


@pytest.fixture(autouse=True)
def collect_tk_here():
    """The runs inside these tests leave Tk objects in reference cycles.
    Tcl 8.6 aborts the process if another thread collects them later."""
    yield
    gc.collect()


def run_ui_case(pytester, monkeypatch, display, ci):
    if not display:
        monkeypatch.delenv("DISPLAY", raising=False)
    if ci:
        monkeypatch.setenv("TRLC_GUI_CI", "1")
    else:
        monkeypatch.delenv("TRLC_GUI_CI", raising=False)
    pytester.makeconftest(CONFTEST)
    pytester.makepyfile(UI_CASE)
    return pytester.runpytest("-rs")


def test_without_a_display_a_hand_run_skips(pytester, monkeypatch):
    # lobster-exclude: tests the test harness, which keeps UI tests from being skipped in the CI run
    result = run_ui_case(pytester, monkeypatch, display=False, ci=False)
    result.assert_outcomes(skipped=1)
    result.stdout.fnmatch_lines(["*needs a display*"])


def test_without_a_display_the_ci_run_fails(pytester, monkeypatch):
    # lobster-exclude: tests the test harness, which keeps UI tests from being skipped in the CI run
    # A skip would let LOBSTER count the test as covering its requirement.
    result = run_ui_case(pytester, monkeypatch, display=False, ci=True)
    result.assert_outcomes(errors=1)
    result.stdout.fnmatch_lines(["*no display in the CI run*"])


def test_with_a_display_the_test_runs(tk_root, pytester, monkeypatch):
    # lobster-exclude: tests the test harness, which keeps UI tests from being skipped in the CI run
    # tk_root here makes this test itself need a display.
    for ci in (False, True):
        result = run_ui_case(pytester, monkeypatch, display=True, ci=ci)
        result.assert_outcomes(passed=1)


def test_the_root_is_destroyed_after_the_test(tk_root, pytester):
    # lobster-exclude: tests the test harness, which keeps UI tests from being skipped in the CI run
    # So no window is left over from one test to the next.
    pytester.makeconftest(CONFTEST)
    pytester.makepyfile("""
        import tkinter
        import pytest

        roots = []

        def test_uses_a_root(tk_root):
            roots.append(tk_root)
            assert tk_root.winfo_exists()

        def test_it_is_gone_afterwards():
            with pytest.raises(tkinter.TclError, match="destroyed"):
                roots[0].winfo_exists()
    """)
    pytester.runpytest().assert_outcomes(passed=2)


def test_a_root_the_test_destroyed_is_fine(pytester):
    # lobster-exclude: tests the test harness, which keeps UI tests from being skipped in the CI run
    pytester.makeconftest(CONFTEST)
    pytester.makepyfile("""
        def test_quits(tk_root):
            tk_root.destroy()
    """)
    pytester.runpytest().assert_outcomes(passed=1)
