"""BackgroundLoader: loads on a daemon thread (Responsive_While_Loading),
and keeps only the newest load's result (Latest_Load_Wins). Test plan,
section 4.1; sequence diagram 8. No display needed: it has no Tkinter."""

import itertools
import threading
import time

import pytest

from trlc_gui.model.background import BackgroundLoader, LoadResult
from trlc_gui.model.loader import ProjectLoader


class HeldLoader:
    """A ProjectLoader whose loads each wait until the test releases their
    directory, then return a marker naming it, or raise error."""

    def __init__(self, error=None):
        self.error = error
        self.released = {}
        self.done = {}
        self.threads = []

    def gate(self, table, directory):
        return table.setdefault(directory, threading.Event())

    def release(self, directory):
        self.gate(self.released, directory).set()

    def wait_done(self, directory):
        assert self.gate(self.done, directory).wait(30)

    def load(self, directory):
        self.threads.append(threading.current_thread())
        try:
            assert self.gate(self.released, directory).wait(30)
            if self.error is not None:
                raise self.error
            return f"project of {directory}"
        finally:
            self.gate(self.done, directory).set()


@pytest.fixture
def held():
    """A HeldLoader whose loads are all released when the test ends, so no
    load thread outlives its test to fail later, printing its trace into
    another test's stderr."""
    loader = HeldLoader()
    yield loader
    for event in list(loader.released.values()):
        event.set()


def poll_until_result(background, timeout=30):
    deadline = time.monotonic() + timeout
    while (result := background.poll()) is None:
        assert time.monotonic() < deadline, "no result"
        time.sleep(0.005)
    return result


def test_a_load_runs_on_a_daemon_thread_and_its_result_is_polled(held):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    loader = held
    background = BackgroundLoader(loader)
    assert not background.busy() and background.poll() is None
    assert background.start("a") == 1
    # start() returned while the load is held: it runs elsewhere.
    assert background.busy() and background.poll() is None
    loader.release("a")
    result = poll_until_result(background)
    assert result == LoadResult(1, "project of a", None)
    assert not background.busy() and background.poll() is None
    thread, = loader.threads
    assert thread is not threading.main_thread() and thread.daemon


def test_poll_never_blocks(held):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    background = BackgroundLoader(held)
    background.start("a")
    began = time.monotonic()
    for _ in range(100):
        assert background.poll() is None
    assert time.monotonic() - began < 0.1


def test_a_new_load_starts_while_one_runs(held):
    # lobster-trace: TRLC_GUI.Latest_Load_Wins
    # At once: the second load is running before the first is released.
    loader = held
    background = BackgroundLoader(loader)
    assert background.start("old") == 1
    assert background.start("new") == 2
    deadline = time.monotonic() + 30
    while len(loader.threads) < 2:
        assert time.monotonic() < deadline
        time.sleep(0.005)
    assert loader.threads[0] is not loader.threads[1]
    for directory in ("old", "new"):
        loader.release(directory)


@pytest.mark.parametrize("order", list(itertools.permutations("abc")))
def test_only_the_newest_loads_result_is_returned(order, held):
    # lobster-trace: TRLC_GUI.Latest_Load_Wins
    # Three loads started in a row, finishing in any order: poll() returns
    # only the third's result, and busy() stays true until it has.
    loader = held
    background = BackgroundLoader(loader)
    for directory in "abc":
        background.start(directory)
    returned = []
    for directory in order:
        loader.release(directory)
        loader.wait_done(directory)
        if directory == "c":
            returned.append(poll_until_result(background))
        else:
            assert background.poll() is None
        assert background.busy() == (not returned)
    assert returned == [LoadResult(3, "project of c", None)]
    assert background.poll() is None and not background.busy()


def test_a_load_started_after_a_result_is_busy_again(held):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    loader = held
    background = BackgroundLoader(loader)
    background.start("a")
    loader.release("a")
    poll_until_result(background)
    background.start("b")
    assert background.busy()
    loader.release("b")
    assert poll_until_result(background).project == "project of b"


@pytest.mark.parametrize("error", [RuntimeError("it broke"),
                                   SystemExit("stopped")])
def test_an_error_still_gives_a_result_and_its_trace(error, capsys):
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    # Even a BaseException: busy() can't stay true forever.
    loader = HeldLoader(error=error)
    background = BackgroundLoader(loader)
    background.start("a")
    loader.release("a")
    result = poll_until_result(background)
    name = type(error).__name__
    assert result == LoadResult(1, None, f"{name}: {error}")
    assert not background.busy()
    err = capsys.readouterr().err
    assert err.startswith("Traceback (most recent call last):")
    assert err.rstrip().endswith(f"{name}: {error}")


def test_by_default_it_loads_with_a_project_loader(project):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    directory = project("minimal")
    background = BackgroundLoader()
    background.start(directory)
    result = poll_until_result(background)
    assert result.error is None
    assert sorted(result.project.records) == sorted(
        ProjectLoader().load(directory).records)
