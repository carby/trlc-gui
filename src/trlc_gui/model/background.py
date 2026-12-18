"""Load a project on a daemon thread (Responsive_While_Loading), so the
window stays responsive, and keep only the newest load's result
(Latest_Load_Wins). Sequence diagram 8.

No Tkinter here: App polls the queue from the Tk main thread with
root.after(), since Tk is not thread-safe, and the load thread never
touches a widget. A Project is immutable, so handing it across threads
needs no lock.

While any load runs, the cyclic garbage collector is paused
(CollectorPause): trlc leaves its whole parse tree as cyclic garbage, and
the collector's full passes over a heap holding two projects held the
GIL long enough to keep the window waiting (Responsive_While_Loading).
"""

import gc
import logging
import queue
import threading
import time
import traceback
from dataclasses import dataclass

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import Project

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class LoadResult:
    """What one load came to: its project, or the error that stopped the
    GUI's own loading code."""

    generation: int
    project: Project | None
    error: str | None


class CollectorPause:
    """Pauses Python's cyclic garbage collector while any load runs.

    gc's state is process-wide, so there is one CollectorPause for the
    process (PAUSE), shared by every BackgroundLoader, and it counts the
    running loads under a lock. Only load threads call enter() and
    exit(). The first load to enter freezes everything already in memory,
    so no collection walks the shown project, and turns automatic
    collection off. The last load to exit collects once, which walks only
    what the loads made since the freeze, chiefly trlc's parse trees, then
    unfreezes and turns collection back on, unless it was off before.

    This code owns gc.freeze() for the process: nothing else may freeze or
    unfreeze. A replaced Project has no cycles, so refcounting frees it at
    once, frozen or not.
    """

    def __init__(self, collector=gc):
        """collector is the gc module, or a fake for tests."""
        self.gc = collector
        self.lock = threading.Lock()
        self.count = 0  # loads between enter() and exit()
        self.was_enabled = False

    def enter(self):
        """A load starts: pause collection, unless another load has."""
        with self.lock:
            if self.count == 0:
                self.was_enabled = self.gc.isenabled()
                self.gc.freeze()
                try:
                    self.gc.disable()
                except BaseException:
                    # Not paused after all: leave nothing frozen.
                    self.gc.unfreeze()
                    raise
            self.count += 1

    def exit(self):
        """A load ends: if it was the last one running, collect its
        garbage, then resume collection, even if the collection raises."""
        with self.lock:
            self.count -= 1
            if self.count == 0:
                try:
                    self.gc.collect()
                finally:
                    # Never gc.collect() after unfreeze(): that would walk
                    # the whole heap, the very pause this avoids.
                    self.gc.unfreeze()
                    if self.was_enabled:
                        self.gc.enable()


PAUSE = CollectorPause()


class BackgroundLoader:
    """Runs ProjectLoader.load() on a daemon thread per load.

    Only the main thread calls start(), poll() and busy(), so generation
    and latest need no lock; results cross over through a Queue.
    """

    def __init__(self, loader=None, pause=None):
        """loader is a ProjectLoader, and pause a CollectorPause, or fakes
        for tests."""
        self.loader = loader if loader is not None else ProjectLoader()
        self.pause = pause if pause is not None else PAUSE
        self.generation = 0  # of the newest load started
        self.latest = 0  # the generation poll() returned last
        self.results = queue.Queue()

    def start(self, directory):
        """Start loading directory, and return the load's generation. An
        older load keeps running, since a Python thread can't be
        cancelled, but its result will be dropped (Latest_Load_Wins)."""
        self.generation += 1
        log.debug("load %d started: %s", self.generation, directory)
        # Daemon: Ctrl+Q ends the process even during a load.
        threading.Thread(target=self.run,
                         args=(directory, self.generation),
                         name=f"load-{self.generation}", daemon=True).start()
        return self.generation

    def busy(self):
        """True until the newest load's result has been returned by
        poll()."""
        return self.latest != self.generation

    def poll(self):
        """Return the newest load's LoadResult once it is in, else None.
        Never blocks. Results of older loads are dropped."""
        while True:
            try:
                result = self.results.get_nowait()
            except queue.Empty:
                return None
            if result.generation == self.generation:
                self.latest = result.generation
                log.debug("load %d shown", result.generation)
                return result
            log.debug("load %d dropped: load %d is newer", result.generation,
                      self.generation)

    def run(self, directory, generation):
        """The load thread: always puts exactly one LoadResult, so busy()
        can't stay true forever. ProjectLoader already turns trlc's
        failures into diagnostics (Contain_TRLC_Failures); anything that
        still gets here is a bug in the GUI, so its stack trace goes to
        stderr (Errors_To_Stderr).

        Collection is paused around the load, and resumed before the
        result is put, so the end-of-load collection falls within the load
        and collection is back on once poll() returns the result."""
        project = error = None
        entered = False
        start = time.perf_counter()
        try:
            self.pause.enter()
            entered = True
            project = self.loader.load(directory)
        except BaseException as exception:
            traceback.print_exception(exception)
            error = f"{type(exception).__name__}: {exception}"
        finally:
            if entered:
                try:
                    self.pause.exit()
                except BaseException as exception:
                    # A bug too; exit() has already resumed collection.
                    traceback.print_exception(exception)
            # With the end-of-load collection, which load() doesn't time.
            seconds = time.perf_counter() - start
            if error is None:
                log.debug("load %d finished in %.3f s", generation, seconds)
            else:
                log.debug("load %d failed after %.3f s: %s", generation,
                          seconds, error)
            self.results.put(LoadResult(generation, project, error))
