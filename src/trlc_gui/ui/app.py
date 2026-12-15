"""The main window and its controller (class diagrams, section 4).

App lays out every view in the one Tk root: the record list, the selected
record's details and the diagnostics are on screen together, at every size
the window allows (One_Window).

    banners                  StaleBanner, ChecksBanner
    +--------------+------------------+
    | search bar   |                  |
    | record list  |  details         |   columns: horizontal
    +--------------+------------------+   panes: vertical
    | diagnostics                     |
    +---------------------------------+
    status bar

An area whose view isn't built yet is an empty frame, which that view's
roadmap item replaces: details (record-details), diagnostics
(show-diagnostics), search bar (search), banners (prompt-reload-on-change,
checks-not-run) and status bar (responsive-while-loading).
"""

import tkinter.ttk as ttk

from trlc_gui.ui.record_tree import RecordTree

# The smallest each area may get, in pixels. ttk.PanedWindow has no
# per-pane minimum, so clamp_panes() keeps the dividers within these.
MIN_LIST_WIDTH = 200
MIN_DETAILS_WIDTH = 200
MIN_ROW_HEIGHT = 150  # the list and the details, below the search bar
MIN_DIAGNOSTICS_HEIGHT = 100

# Room left for a divider, more than ttk's themes draw.
SASH = 10

DEFAULT_SIZE = "1000x700"


class App:
    """The one main window, and what happens in it."""

    def __init__(self, root, loader, watcher):
        self.root = root
        self.loader = loader
        self.watcher = watcher
        self.project = None

        root.title("TRLC GUI")
        root.geometry(DEFAULT_SIZE)

        # Top and bottom first, so a shrinking window takes its space
        # from the panes, which clamp_panes() then keeps usable.
        self.banners = ttk.Frame(root)
        self.banners.pack(side="top", fill="x")
        self.status = ttk.Frame(root)
        self.status.pack(side="bottom", fill="x")

        self.panes = ttk.PanedWindow(root, orient="vertical")
        self.panes.pack(side="top", fill="both", expand=True)
        self.columns = ttk.PanedWindow(self.panes, orient="horizontal")

        # Created in tab order (Keyboard_Navigation): search bar, record
        # list, details, diagnostics.
        self.list_area = ttk.Frame(self.columns)
        self.search_area = ttk.Frame(self.list_area)
        self.search_area.pack(side="top", fill="x")
        self.record_tree = RecordTree(self.list_area)
        self.record_tree.frame.pack(side="top", fill="both", expand=True)
        self.details_area = ttk.Frame(self.columns, width=MIN_DETAILS_WIDTH,
                                      height=MIN_ROW_HEIGHT)
        self.diagnostics_area = ttk.Frame(self.panes,
                                          height=MIN_DIAGNOSTICS_HEIGHT)

        self.columns.add(self.list_area, weight=1)
        self.columns.add(self.details_area, weight=2)
        self.panes.add(self.columns, weight=3)
        self.panes.add(self.diagnostics_area, weight=1)

        for paned in (self.panes, self.columns):
            paned.bind("<ButtonRelease-1>", self.clamp_panes, add="+")
            # After the resize is done: a divider moved during <Configure>
            # itself is placed, but the panes keep their old sizes.
            paned.bind("<Configure>", self.clamp_when_idle, add="+")
        self.update_minsize()

    def update_minsize(self):
        """Let the window shrink only as far as every area still fits.

        Counts the banners and the status bar at their requested size, so
        the banner items call this again once both banners can show.
        """
        self.root.update_idletasks()
        width = MIN_LIST_WIDTH + SASH + MIN_DETAILS_WIDTH
        height = (self.banners.winfo_reqheight()
                  + self.search_area.winfo_reqheight() + MIN_ROW_HEIGHT
                  + SASH + MIN_DIAGNOSTICS_HEIGHT
                  + self.status.winfo_reqheight())
        self.root.minsize(width, height)

    def clamp_panes(self, event=None):
        """Move any divider that leaves an area below its minimum back.

        Bound to <ButtonRelease-1>, after the user drags a divider, and
        run once the window is idle after <Configure>, when it shrinks.
        """
        clamp(self.columns, self.columns.winfo_width(),
              MIN_LIST_WIDTH, MIN_DETAILS_WIDTH)
        clamp(self.panes, self.panes.winfo_height(),
              self.search_area.winfo_reqheight() + MIN_ROW_HEIGHT,
              MIN_DIAGNOSTICS_HEIGHT)

    def clamp_when_idle(self, event=None):
        self.root.after_idle(self.clamp_panes)

    def swap_in(self, project):
        """Show a newly loaded project (Record_List)."""
        self.project = project
        self.record_tree.show(project)


def clamp(paned, size, first, second):
    """Keep paned's divider at least first from its start and second plus a
    divider from its end. A window too small for both, which minsize rules
    out once it is shown, keeps its divider."""
    highest = size - second - SASH
    if highest < first:
        return
    position = paned.sashpos(0)
    wanted = min(max(position, first), highest)
    if wanted != position:
        paned.sashpos(0, wanted)
