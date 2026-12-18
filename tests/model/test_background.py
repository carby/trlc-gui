"""BackgroundLoader: loads on a daemon thread (Responsive_While_Loading),
and keeps only the newest load's result (Latest_Load_Wins). Test plan,
section 4.1; sequence diagram 8. No display needed: it has no Tkinter.

CollectorPause is tested with a fake gc module, plus one load with the
real one. Its lock can't be shown to matter by a deterministic test: the
counting it guards is."""

import gc
import itertools
import logging
import re
import threading
import time

import pytest

from trlc_gui.model.background import (
    PAUSE,
    BackgroundLoader,
    CollectorPause,
    LoadResult,
)
from trlc_gui.model.loader import ProjectLoader


class FakeGC:
    """Stands in for the gc module: records the calls CollectorPause makes,
    and whether collection is on and anything is frozen."""

    def __init__(self, enabled=True, fail=None):
        self.enabled = enabled
        self.frozen = False
        self.fail = fail  # the name of a call that raises
        self.calls = []

    def call(self, name):
        self.calls.append(name)
        if name == self.fail:
            raise RuntimeError(f"{name} broke")

    def isenabled(self):
        self.call("isenabled")
        return self.enabled

    def freeze(self):
        self.call("freeze")
        self.frozen = True

    def unfreeze(self):
        self.call("unfreeze")
        self.frozen = False

    def disable(self):
        self.call("disable")
        self.enabled = False

    def enable(self):
        self.call("enable")
        self.enabled = True

    def collect(self):
        self.call("collect")
        return 0


class HeldLoader:
    """A ProjectLoader whose loads each wait until the test releases their
    directory, then return a marker naming it, or raise error."""

    def __init__(self, error=None):
        self.error = error
        self.released = {}
        self.done = {}
        self.threads = []
        self.thread_of = {}
        self.lock = threading.Lock()
        self.closed = False

    def gate(self, table, directory):
        with self.lock:
            event = table.setdefault(directory, threading.Event())
            if self.closed and table is self.released:
                event.set()
            return event

    def close(self):
        """Release every load, those not yet waiting included."""
        with self.lock:
            self.closed = True
            events = list(self.released.values())
        for event in events:
            event.set()

    def release(self, directory):
        self.gate(self.released, directory).set()

    def wait_done(self, directory):
        assert self.gate(self.done, directory).wait(30)

    def load(self, directory):
        self.threads.append(threading.current_thread())
        self.thread_of[directory] = threading.current_thread()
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
    loader.close()


def quiet(loader):
    """A BackgroundLoader whose CollectorPause works a FakeGC: only the
    tests about the pause itself touch the process's real gc."""
    return BackgroundLoader(loader, CollectorPause(FakeGC()))


def poll_until_result(background, timeout=30):
    deadline = time.monotonic() + timeout
    while (result := background.poll()) is None:
        assert time.monotonic() < deadline, "no result"
        time.sleep(0.005)
    return result


def test_a_load_runs_on_a_daemon_thread_and_its_result_is_polled(held):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    loader = held
    background = quiet(loader)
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
    background = quiet(held)
    background.start("a")
    began = time.monotonic()
    for _ in range(100):
        assert background.poll() is None
    assert time.monotonic() - began < 0.1


def test_a_new_load_starts_while_one_runs(held):
    # lobster-trace: TRLC_GUI.Latest_Load_Wins
    # At once: the second load is running before the first is released.
    loader = held
    background = quiet(loader)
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
    background = quiet(loader)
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
    background = quiet(loader)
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
    background = quiet(loader)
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


PAUSED = ["isenabled", "freeze", "disable"]
RESUMED = ["collect", "unfreeze", "enable"]


def paused_loader(held, fake):
    """A BackgroundLoader on held whose pause uses fake, and a record of
    whether collection was on and anything frozen as each load ran."""
    states = []
    load = held.load

    def recording(directory):
        states.append((directory, fake.enabled, fake.frozen))
        return load(directory)

    held.load = recording
    return BackgroundLoader(held, CollectorPause(fake)), states


def test_collection_is_paused_while_a_load_runs(held):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    fake = FakeGC()
    background, states = paused_loader(held, fake)
    put = background.results.put

    def recording(result):
        fake.calls.append("put")
        put(result)

    background.results.put = recording
    background.start("a")
    held.release("a")
    result = poll_until_result(background)
    assert states == [("a", False, True)]
    # Put after exit(): collection is back on once the result is in.
    assert fake.calls == PAUSED + RESUMED + ["put"]
    assert result.project == "project of a" and fake.enabled
    assert not fake.frozen


def wait_for_threads(held, count):
    deadline = time.monotonic() + 30
    while len(held.threads) < count:
        assert time.monotonic() < deadline
        time.sleep(0.005)


@pytest.mark.parametrize("first", ["old", "new"])
def test_overlapping_loads_pause_once_until_the_last_ends(held, first):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    # lobster-trace: TRLC_GUI.Latest_Load_Wins
    # Whichever ends first: only the last one to end collects and resumes.
    fake = FakeGC()
    background, states = paused_loader(held, fake)
    background.start("old")
    background.start("new")
    wait_for_threads(held, 2)
    assert fake.calls == PAUSED
    last = "new" if first == "old" else "old"
    held.release(first)
    held.wait_done(first)
    held.thread_of[first].join(30)
    assert fake.calls == PAUSED and not fake.enabled and fake.frozen
    held.release(last)
    assert poll_until_result(background).project == "project of new"
    for thread in held.threads:
        thread.join(30)
    assert fake.calls == PAUSED + RESUMED
    assert sorted(states) == [("new", False, True), ("old", False, True)]


def test_a_new_pause_after_the_last_load_ended_freezes_again(held):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    fake = FakeGC()
    background, states = paused_loader(held, fake)
    for directory in "ab":
        background.start(directory)
        held.release(directory)
        poll_until_result(background)
    assert fake.calls == 2 * (PAUSED + RESUMED)


def test_a_failed_load_still_resumes_collection(capsys):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    loader = HeldLoader(error=RuntimeError("it broke"))
    fake = FakeGC()
    background = BackgroundLoader(loader, CollectorPause(fake))
    background.start("a")
    loader.release("a")
    assert poll_until_result(background).error == "RuntimeError: it broke"
    assert fake.calls == PAUSED + RESUMED
    assert "RuntimeError: it broke" in capsys.readouterr().err


def test_a_failed_collection_still_resumes_and_gives_a_result(held,
                                                              capsys):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    fake = FakeGC(fail="collect")
    background, states = paused_loader(held, fake)
    background.start("a")
    held.release("a")
    assert poll_until_result(background).project == "project of a"
    held.threads[0].join(30)
    assert fake.calls == PAUSED + RESUMED
    assert fake.enabled and not fake.frozen
    # A bug in the GUI: its trace goes to stderr.
    assert "RuntimeError: collect broke" in capsys.readouterr().err


def test_a_failed_pause_still_gives_a_result_and_no_resume(held, capsys):
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    # enter() never finished, so exit() mustn't run: the count would go
    # below zero, and the next load would never pause.
    fake = FakeGC(fail="freeze")
    background, states = paused_loader(held, fake)
    background.start("a")
    result = poll_until_result(background)
    assert result == LoadResult(1, None, "RuntimeError: freeze broke")
    assert fake.calls == ["isenabled", "freeze"] and states == []
    assert "RuntimeError: freeze broke" in capsys.readouterr().err
    fake.fail = None
    fake.calls.clear()
    background.start("b")
    held.release("b")
    poll_until_result(background)
    assert fake.calls == PAUSED + RESUMED


def test_a_pause_that_fails_after_freezing_unfreezes(held, capsys):
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    fake = FakeGC(fail="disable")
    background, states = paused_loader(held, fake)
    background.start("a")
    result = poll_until_result(background)
    assert result.error == "RuntimeError: disable broke"
    assert fake.calls == ["isenabled", "freeze", "disable", "unfreeze"]
    assert not fake.frozen and fake.enabled
    assert "RuntimeError: disable broke" in capsys.readouterr().err


def test_collection_left_off_by_someone_else_stays_off(held):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    fake = FakeGC(enabled=False)
    background, states = paused_loader(held, fake)
    background.start("a")
    held.release("a")
    poll_until_result(background)
    assert fake.calls == PAUSED + ["collect", "unfreeze"]
    assert not fake.enabled and not fake.frozen


def test_a_real_load_leaves_no_trlc_garbage_and_collection_on(project):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    # With the real gc: the end-of-load collection frees trlc's parse
    # tree, and nothing stays frozen or off.
    directory = project("minimal")
    # Garbage from earlier tests would be frozen, and survive, with ours.
    gc.collect()
    background = BackgroundLoader()
    assert background.pause is PAUSE
    background.start(directory)
    assert poll_until_result(background).error is None
    for thread in threading.enumerate():
        if thread.name.startswith("load-"):
            thread.join(30)
    assert gc.isenabled() and gc.get_freeze_count() == 0
    from trlc.lexer import Token
    assert not any(isinstance(o, Token) for o in gc.get_objects())


def logged(caplog):
    return [record.getMessage() for record in caplog.records
            if record.name == "trlc_gui.model.background"]


def test_debug_logs_each_start_drop_finish_and_shown_load(caplog, held):
    # lobster-trace: TRLC_GUI.Debug_Option
    # Latest_Load_Wins made visible: which loads ran, how long each took
    # with the end-of-load collection, which lost, and which was shown.
    caplog.set_level(logging.DEBUG, logger="trlc_gui")
    background = quiet(held)
    background.start("old")
    background.start("new")
    # The old load's result queued, its thread ended, before the new one
    # finishes: poll() drops it on the way.
    held.release("old")
    held.wait_done("old")
    held.thread_of["old"].join(30)
    held.release("new")
    poll_until_result(background)
    messages = logged(caplog)
    timed = [re.sub(r"\d+\.\d{3} s", "T s", m) for m in messages]
    assert timed[:3] == ["load 1 started: old", "load 2 started: new",
                         "load 1 finished in T s"]
    # poll() may drop the old result before the new load ends, or after.
    assert sorted(timed[3:5]) == ["load 1 dropped: load 2 is newer",
                                  "load 2 finished in T s"]
    assert timed[5:] == ["load 2 shown"]


def test_debug_logs_a_failed_load(caplog, capsys):
    # lobster-trace: TRLC_GUI.Debug_Option
    # Which load-N the stack trace on stderr belongs to.
    caplog.set_level(logging.DEBUG, logger="trlc_gui")
    loader = HeldLoader(error=RuntimeError("it broke"))
    background = quiet(loader)
    background.start("a")
    loader.release("a")
    poll_until_result(background)
    assert re.fullmatch(r"load 1 failed after \d+\.\d{3} s:"
                        r" RuntimeError: it broke", logged(caplog)[1])
