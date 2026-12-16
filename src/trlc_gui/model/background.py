"""Load a project on a daemon thread (Responsive_While_Loading), so the
window stays responsive, and keep only the newest load's result
(Latest_Load_Wins). Sequence diagram 8.

No Tkinter here: App polls the queue from the Tk main thread with
root.after(), since Tk is not thread-safe, and the load thread never
touches a widget. A Project is immutable, so handing it across threads
needs no lock.
"""

import queue
import threading
import traceback
from dataclasses import dataclass

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import Project


@dataclass(frozen=True)
class LoadResult:
    """What one load came to: its project, or the error that stopped the
    GUI's own loading code."""

    generation: int
    project: Project | None
    error: str | None


class BackgroundLoader:
    """Runs ProjectLoader.load() on a daemon thread per load.

    Only the main thread calls start(), poll() and busy(), so generation
    and latest need no lock; results cross over through a Queue.
    """

    def __init__(self, loader=None):
        """loader is a ProjectLoader, or a fake for tests."""
        self.loader = loader if loader is not None else ProjectLoader()
        self.generation = 0  # of the newest load started
        self.latest = 0  # the generation poll() returned last
        self.results = queue.Queue()

    def start(self, directory):
        """Start loading directory, and return the load's generation. An
        older load keeps running, since a Python thread can't be
        cancelled, but its result will be dropped (Latest_Load_Wins)."""
        self.generation += 1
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
                return result

    def run(self, directory, generation):
        """The load thread: always puts exactly one LoadResult, so busy()
        can't stay true forever. ProjectLoader already turns trlc's
        failures into diagnostics (Contain_TRLC_Failures); anything that
        still gets here is a bug in the GUI, so its stack trace goes to
        stderr (Errors_To_Stderr)."""
        project = error = None
        try:
            project = self.loader.load(directory)
        except BaseException as exception:
            traceback.print_exception(exception)
            error = f"{type(exception).__name__}: {exception}"
        finally:
            self.results.put(LoadResult(generation, project, error))
