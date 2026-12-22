"""The main window and its controller (class diagrams, section 4).

App lays out every view in the one Tk root: the record list, the selected
record's details and the diagnostics are on screen together, at every size
the window allows (One_Window), and at every text size (Zoom_Text), which
zoom() changes.

    banners                  StaleBanner, ChecksBanner
    +--------------+------------------+
    | search bar   |                  |
    | record list  |  details         |   columns: horizontal
    +--------------+------------------+   panes: vertical
    | diagnostics                     |
    +---------------------------------+
    status bar

Loads run on the BackgroundLoader's threads; App polls for the result on
the Tk main thread, and the project on screen stays usable meanwhile
(Responsive_While_Loading, activity diagram 4).
"""

import tkinter as tk
import tkinter.filedialog
import tkinter.ttk as ttk
from pathlib import Path

from trlc_gui.ui.banners import ChecksBanner, StaleBanner, StatusBar
from trlc_gui.ui.details_pane import DetailsPane
from trlc_gui.ui.diagnostics_pane import DiagnosticsPane
from trlc_gui.ui.record_tree import RecordTree
from trlc_gui.ui.search_bar import SearchBar
from trlc_gui.ui.text_size import TextSize

# The smallest each area may get, in pixels at the default text size, and
# times the zoom factor at others. ttk.PanedWindow has no per-pane minimum,
# so clamp_panes() keeps the dividers within these.
MIN_LIST_WIDTH = 200
MIN_DETAILS_WIDTH = 200
MIN_ROW_HEIGHT = 150  # the list and the details, below the search bar
MIN_DIAGNOSTICS_HEIGHT = 100

# Room left for a divider. No ttk theme reports its sash thickness, so this
# is an allowance; a test measures every installed theme against it. Tk
# 8.6 draws 5 or 6 pixels, and 12 in the classic theme.
SASH = 16

# Room kept free when the text is zoomed in, in pixels, for the window's
# title bar and the desktop's panel, whose sizes Tk can't tell.
SCREEN_MARGIN = 64

# How often poll_files() asks the watcher whether the files changed, in
# milliseconds.
FILES_POLL_MS = 1000

# How often poll_load() looks for a load's result while one runs, in
# milliseconds: well within the 100 ms Responsive_While_Loading allows.
POLL_MS = 50

# The first size of the window; the user and the window manager can change
# it, but no smaller than update_minsize() allows.
DEFAULT_SIZE = "1000x700"


class App:
    """The one main window, and what happens in it."""

    def __init__(self, root, loader, watcher):
        self.root = root
        self.loader = loader
        self.watcher = watcher
        self.project = None
        self.requested = None  # the directory last asked for
        self.poll_job = None  # poll_load()'s next run, while a load runs
        self.stale = False  # the files on disk differ from the shown ones
        # The watcher hasn't answered since swap_in() told it what to
        # compare: state diagram 2's Checking states.
        self.checking = False
        self.current = None  # the fqn of the record in the details
        self.listed = None  # (project, the fqns the RecordTree lists)
        self.clamp_job = None
        self.zoom_job = None  # finish_zoom()'s run, while one is pending
        # Each view's place(), from before the first zoom that
        # finish_zoom() hasn't yet brought back into view.
        self.places = None
        # Before the views, which measure their columns as they are built.
        self.text_size = TextSize(root)

        root.title("TRLC GUI")
        root.geometry(DEFAULT_SIZE)

        # Select_Directory: File › Open…, and Ctrl+O. Reload: File ›
        # Reload, and F5. Standard_Shortcuts: those two, Ctrl+F, Escape and
        # Ctrl+Q here, on the window, so they work wherever the focus is;
        # Enter on a link is the DetailsPane's. Each letter in either case,
        # so Caps Lock doesn't stop it. Zoom_Text: the View menu and the
        # zoom keys, on the window too.
        menubar = tk.Menu(root, tearoff=False)
        self.file_menu = tk.Menu(menubar, tearoff=False)
        self.file_menu.add_command(label="Open…", underline=0,
                                   accelerator="Ctrl+O",
                                   command=self.choose_directory)
        self.file_menu.add_command(label="Reload", underline=0,
                                   accelerator="F5", command=self.reload)
        self.file_menu.add_separator()
        self.file_menu.add_command(label="Quit", underline=0,
                                   accelerator="Ctrl+Q", command=self.quit)
        menubar.add_cascade(label="File", underline=0, menu=self.file_menu)
        self.view_menu = tk.Menu(menubar, tearoff=False)
        for label, underline, accelerator, step in (
                ("Zoom In", 5, "Ctrl++", 1),
                ("Zoom Out", 5, "Ctrl+-", -1),
                ("Default Size", 0, "Ctrl+0", 0)):
            self.view_menu.add_command(
                label=label, underline=underline, accelerator=accelerator,
                command=lambda step=step: self.zoom(step))
        menubar.add_cascade(label="View", underline=0, menu=self.view_menu)
        root.configure(menu=menubar)
        # By name: the search bar is built further down.
        for letter, action in (("o", self.choose_directory),
                               ("f", lambda: self.search.focus()),
                               ("q", self.quit)):
            for key in (f"<Control-{letter}>", f"<Control-{letter.upper()}>"):
                root.bind(key, lambda event, action=action: action())
        root.bind("<F5>", lambda event: self.reload())
        root.bind("<Escape>", self.on_escape)
        # + is Shift+= on some keyboards, so = will do too; the keypad's 0
        # is KP_Insert with Num Lock off. "Key-0", as <Control-0> would be
        # a mouse button.
        for step, keys in ((1, ("plus", "equal", "KP_Add")),
                           (-1, ("minus", "KP_Subtract")),
                           (0, ("Key-0", "KP_0", "KP_Insert"))):
            for key in keys:
                root.bind(f"<Control-{key}>",
                          lambda event, step=step: self.zoom(step))
        # One way out, so whatever quit() does, closing the window does too.
        root.protocol("WM_DELETE_WINDOW", self.quit)

        # Top and bottom first, so a shrinking window takes its space
        # from the panes, which clamp_panes() then keeps usable.
        self.banners = ttk.Frame(root)
        self.banners.pack(side="top", fill="x")
        # The StaleBanner puts itself above the ChecksBanner when shown.
        self.stale_banner = StaleBanner(self.banners, on_reload=self.reload)
        self.checks_banner = ChecksBanner(self.banners,
                                          on_click=self.show_checks_cause)
        self.status_frame = ttk.Frame(root)
        self.status_frame.pack(side="bottom", fill="x")
        self.status = StatusBar(self.status_frame)
        self.status.frame.pack(fill="x")

        self.panes = ttk.PanedWindow(root, orient="vertical")
        self.panes.pack(side="top", fill="both", expand=True)
        self.columns = ttk.PanedWindow(self.panes, orient="horizontal")

        # Created in tab order (Keyboard_Navigation): search bar, record
        # list, details, diagnostics.
        self.list_area = ttk.Frame(self.columns)
        self.search_area = ttk.Frame(self.list_area)
        self.search_area.pack(side="top", fill="x")
        self.search = SearchBar(self.search_area, on_change=self.on_search)
        self.search.frame.pack(fill="x", padx=2, pady=2)
        self.record_tree = RecordTree(self.list_area,
                                      on_select=self.on_record_selected)
        self.record_tree.frame.pack(side="top", fill="both", expand=True)
        self.details_area = ttk.Frame(self.columns, width=MIN_DETAILS_WIDTH,
                                      height=MIN_ROW_HEIGHT)
        # Its own size, not the details': the panes share the window by
        # weight, whatever the record's text asks for.
        self.details_area.pack_propagate(False)
        self.details = DetailsPane(self.details_area,
                                   on_follow=self.on_follow)
        self.details.frame.pack(fill="both", expand=True)
        self.diagnostics_area = ttk.Frame(self.panes,
                                          height=MIN_DIAGNOSTICS_HEIGHT)
        # As details_area: the panes share the window by weight.
        self.diagnostics_area.pack_propagate(False)
        self.diagnostics = DiagnosticsPane(
            self.diagnostics_area, on_select=self.on_diagnostic_selected)
        self.diagnostics.frame.pack(fill="both", expand=True)

        # The banners last in the tab order, though shown first: the
        # Reload button comes after the diagnostics (Keyboard_Navigation).
        # Tab follows the stacking order, which lift() changes.
        self.banners.lift()

        self.columns.add(self.list_area, weight=1)
        self.columns.add(self.details_area, weight=2)
        self.panes.add(self.columns, weight=3)
        self.panes.add(self.diagnostics_area, weight=1)

        for paned in (self.panes, self.columns):
            # While and after the user drags a divider.
            paned.bind("<B1-Motion>", self.clamp_panes, add="+")
            paned.bind("<ButtonRelease-1>", self.clamp_panes, add="+")
            # After the resize is done: a divider moved during <Configure>
            # itself is placed, but the panes keep their old sizes.
            paned.bind("<Configure>", self.clamp_when_idle, add="+")
        # The search bar and status bar change the minimum when their views
        # are packed in; the banners call update_minsize() themselves.
        for frame in (self.search_area, self.status_frame):
            frame.bind("<Configure>", self.update_minsize, add="+")
        self.update_minsize()
        # Last: whether a larger size fits the screen takes the bars'
        # heights.
        self.update_view_menu()

    def update_minsize(self, event=None):
        """Let the window shrink only as far as every area still fits, at
        the present text size.

        Counts every banner in the banners frame at its requested height,
        shown or not, so the minimum holds while both banners show. Each
        banner's item calls this once its banner is built.
        """
        self.root.update_idletasks()
        factor = self.text_size.factor
        self.root.minsize(
            min_width(factor),
            min_height(factor) + self.fixed_height())

    def fixed_height(self):
        """The height of what isn't a pane: the banners, the search bar and
        the status bar. The menu bar isn't part of the window's own size.
        """
        # What the frame takes now (1 pixel when empty), or every banner
        # in it shown, whichever is more.
        banners = max(self.banners.winfo_reqheight(),
                      sum(banner.winfo_reqheight()
                          for banner in self.banners.winfo_children()))
        return (banners + self.search_area.winfo_reqheight()
                + self.status_frame.winfo_reqheight())

    def menu_height(self):
        """The height of the menu bar. Tk shows a copy of it, a child of
        the window whose name starts with ".#", and the original reports a
        wrong height. Python's winfo_children() leaves the copy out."""
        tk_ = self.root.tk
        return sum(int(tk_.call("winfo", "reqheight", child))
                   for child in tk_.splitlist(
                       tk_.call("winfo", "children", self.root))
                   if str(child).rsplit(".", 1)[-1].startswith("#"))

    def fits_screen(self, factor):
        """Whether the window at its smallest would fit on the screen with
        the text factor times the default size, so that all three areas can
        be seen whole at every size offered. Never refuses the default or
        a smaller size.

        What isn't a pane is taken at its present height, scaled by the
        change.
        """
        if factor <= 1:
            return True
        fixed = ((self.fixed_height() + self.menu_height())
                 * factor / self.text_size.factor)
        height = min_height(factor) + round(fixed) + SCREEN_MARGIN
        return (min_width(factor) <= self.root.winfo_screenwidth()
                and height <= self.root.winfo_screenheight())

    def can_zoom(self, step):
        """Whether there is such a step: another size than the present one,
        and, if larger, one that fits the screen."""
        factor = self.text_size.after(step)
        if factor > self.text_size.factor:
            return self.fits_screen(factor)
        return factor < self.text_size.factor

    def zoom(self, step):
        """Make the text one step larger (1) or smaller (-1), or the
        default size (0): Zoom_Text, from the keys and the View menu.

        finish_zoom() runs once Tk is idle. Until it has, as while a key
        is held, the views' places from before the first step are kept:
        asked again, they would say what the step before pushed out of
        view.
        """
        if not self.can_zoom(step):
            return
        factor = self.text_size.after(step)
        if self.zoom_job is not None:
            # Before update_minsize(), which would run it halfway through.
            self.root.after_cancel(self.zoom_job)
        views = (self.record_tree, self.details, self.diagnostics)
        if self.places is None:
            # Before the fonts change: it can't be told afterwards.
            self.places = [(view, view.place()) for view in views]
        self.text_size.set(factor)
        for view in views:
            view.rescale(factor)
        self.update_minsize()
        self.zoom_job = self.root.after_idle(self.finish_zoom)
        self.update_view_menu()

    def finish_zoom(self):
        """Once the window has its new layout: keep every area at its new
        minimum, then bring back into view what was. In that order, as a
        moved divider can push a row or link out of view."""
        self.zoom_job = None
        self.clamp_panes()
        self.root.update_idletasks()
        places, self.places = self.places, None
        for view, place in places:
            view.restore(place)

    def update_view_menu(self):
        """Disable Zoom In and Zoom Out while there is no such step."""
        for label, step in (("Zoom In", 1), ("Zoom Out", -1)):
            self.view_menu.entryconfigure(
                label, state="normal" if self.can_zoom(step) else "disabled")

    def clamp_panes(self, event=None):
        """Move any divider that leaves an area below its minimum back.

        Bound to <B1-Motion> and <ButtonRelease-1>, as the user drags a
        divider, and run once the window is idle after <Configure>, when
        it shrinks.
        """
        self.clamp_job = None
        factor = self.text_size.factor
        clamp(self.columns, self.columns.winfo_width(),
              scaled(MIN_LIST_WIDTH, factor),
              scaled(MIN_DETAILS_WIDTH, factor))
        clamp(self.panes, self.panes.winfo_height(),
              self.search_area.winfo_reqheight()
              + scaled(MIN_ROW_HEIGHT, factor),
              scaled(MIN_DIAGNOSTICS_HEIGHT, factor))

    def clamp_when_idle(self, event=None):
        # One pending clamp, however many resizes come in: the latest
        # replaces it, so it runs after the last resize's layout.
        if self.clamp_job is not None:
            self.root.after_cancel(self.clamp_job)
        self.clamp_job = self.root.after_idle(self.clamp_panes)

    def run(self, directory):
        """Start watching the files, load directory as soon as the window
        is on screen, then handle events until the window is closed
        (activity diagram 1)."""
        self.watcher.start()
        self.poll_files()
        self.root.after_idle(self.load, directory)
        self.root.mainloop()

    def poll_files(self):
        """Every second: show the StaleBanner while the files on disk
        differ from the shown project's, and hide it once a reload's files
        match (Prompt_Reload_On_Change, state diagram 2). Never reloads.

        The only place stale is set from the watcher. changed() is None
        until the watcher has compared the project just swapped in: then
        the banner stays as it was, so it doesn't flicker when a file
        changed during the reload. Only that first answer can hide it:
        once stale, only a swap leads out, so a later False, which the
        watcher never gives, changes nothing. Reschedules first, so an
        error here, which Tkinter prints, doesn't stop the polling.
        """
        self.root.after(FILES_POLL_MS, self.poll_files)
        changed = self.watcher.changed()
        if changed is None:
            return
        checking, self.checking = self.checking, False
        if changed:
            self.stale = True
            self.stale_banner.show()
        elif checking:
            self.stale = False
            self.stale_banner.hide()

    def load(self, directory):
        """Start loading directory, and show it once it is in.

        Never blocks: the load runs on the loader's thread, and
        poll_load() picks up its result. Until then the project on screen
        stays, usable, and the status bar says what is loading
        (Responsive_While_Loading). A load asked for while one runs
        starts at once, and the older one's result is dropped
        (Latest_Load_Wins). The watcher isn't told: it keeps comparing
        against the project on screen.
        """
        self.requested = directory
        self.loader.start(directory)
        self.status.show_loading(directory)
        if self.poll_job is None:
            self.poll_job = self.root.after(POLL_MS, self.poll_load)

    def poll_load(self):
        """Every POLL_MS while a load runs: show its result once it is in.

        Reschedules first, so that if poll() raises, polling goes on. If
        showing the project raises, a bug, the status bar says the load
        failed rather than "Loading…" for ever, and the exception goes on
        to Tkinter, which prints it (Errors_To_Stderr).
        """
        self.poll_job = None
        if not self.loader.busy():
            return
        self.poll_job = self.root.after(POLL_MS, self.poll_load)
        result = self.loader.poll()
        if result is None:
            return
        if result.error is not None:
            # The project on screen stays; the stack trace is on stderr.
            self.status.show_error(result.error)
        else:
            try:
                self.swap_in(result.project)
            except BaseException as error:
                self.status.show_error(f"{type(error).__name__}: {error}")
                raise
            self.status.clear()

    def reload(self):
        """Load the directory on screen again, to pick up changes made to
        its files (Reload): the shown project's directory, or the one asked
        for before the first project arrived, such as after a failed
        first load. Does nothing before anything was asked for.

        While a load runs, it restarts that load instead, the directory
        last asked for: F5 during an Open must not drop the Open, which
        the newer load would otherwise do (Latest_Load_Wins).

        swap_in() keeps the search and the record shown
        (Keep_State_On_Reload).
        """
        if self.loader.busy() or self.project is None:
            directory = self.requested
        else:
            directory = self.project.directory
        if directory is not None:
            self.load(directory)

    def choose_directory(self):
        """Ask the user for a project directory and load it
        (Select_Directory). Cancelling changes nothing."""
        shown = self.project.directory if self.project else self.requested
        chosen = tkinter.filedialog.askdirectory(
            parent=self.root, title="Open project directory",
            initialdir=shown, mustexist=True)
        # "" when cancelled; some Tk versions give an empty tuple.
        if chosen:
            self.load(Path(chosen))

    def swap_in(self, project):
        """Show a newly loaded project (Record_List), and have the watcher
        compare the disk with it from now on.

        A reload of the directory shown keeps the search text and the
        record in the details, read now rather than when the load started,
        so browsing during the load is kept (Keep_State_On_Reload,
        activity diagram 4). The record is shown again from the new
        project if it still has one of that name, its row selected unless
        the search now hides it; otherwise the details are cleared.

        Another directory than the one shown, or the first project,
        starts fresh: no search text and nothing selected
        (Fresh_State_On_Open). That is decided here, when the project
        arrives, so text typed during the load is cleared too. The loader
        resolves directories, so one directory however named is the same.
        """
        another = (self.project is None
                   or project.directory != self.project.directory)
        fqn = None if another else self.current
        if another:
            # The StaleBanner was about the old directory's files, and
            # nothing in the new one has been compared yet. Reloading the
            # same directory keeps it until the files are seen to match.
            self.stale = False
            self.stale_banner.hide()
        self.project = project
        # Before the views: should one of them raise, the watcher still
        # compares the disk with the project now in self.project.
        self.watcher.watch(project.directory, project.stamps)
        self.checking = True
        # Nothing of the old project's stays shown, even if a view below
        # raises; and show_record() at the end shows the new project's
        # record, rather than returning at its first check as for the
        # record already shown. Tk redraws only when idle, so the details
        # don't flicker. Before search.clear(): its on_search() selects
        # current again, and a record of that name in another directory
        # isn't it.
        self.clear_record()
        if another:
            # After project is set, so the on_search("") this fires lists
            # the new project rather than the old one once more. A reload
            # keeps the text.
            self.search.clear()
        self.on_search(self.search.text())
        self.diagnostics.show(project.diagnostics, project.directory)
        self.checks_banner.show(project.checks, project.checks_skipped_by,
                                project.directory)
        if fqn is not None:
            self.show_record(fqn)

    def quit(self):
        """End the main loop and close the window: Ctrl+Q, File › Quit, and
        closing the window. A load or a scan still running is on a daemon
        thread, which ends with the process (Standard_Shortcuts)."""
        # Tk would report them as errors once the window is gone.
        for job in (self.zoom_job, self.clamp_job):
            if job is not None:
                self.root.after_cancel(job)
        self.root.destroy()

    def on_escape(self, event):
        """Escape clears the search, wherever the focus is in the window
        (Standard_Shortcuts); with no search text it changes nothing, so
        the list isn't rebuilt. Escape that closes a menu never gets
        here: a menu's bindtags don't include the window."""
        if self.search.text():
            self.search.clear()

    def show_checks_cause(self):
        """Select the error the ChecksBanner names in the diagnostics,
        where its full message and explanation show (Checks_Not_Run). The
        banner is only shown, and so clicked, while it names one."""
        self.diagnostics.select(self.project.checks_skipped_by)

    def on_record_selected(self, fqn):
        """Show the record whose row the user selected. fqn is None for a
        package or section row, which clears the details
        (Clear_Details_On_Group)."""
        if fqn is None:
            self.clear_record()
        else:
            self.show_record(fqn)

    def on_search(self, text):
        """List only the records that match text (Search).

        current doesn't change: if its row is still listed it is selected
        and scrolled into view, otherwise the details keep showing it with
        no row selected (state diagram 3).
        """
        if self.project is None:
            return
        matches = frozenset(record.fqn
                            for record in self.project.search(text))
        # Typing on while the same records match changes nothing. By
        # identity: a reload of unchanged files gives an equal Project,
        # which must still replace the list and its selection.
        if (self.listed is not None and self.listed[0] is self.project
                and self.listed[1] == matches):
            return
        # Noted only once shown: should show() raise inside the search
        # field's trace, where Tk only prints the error, swap_in()'s own
        # call tries again and raises to poll_load().
        self.record_tree.show(self.project, matches)
        self.listed = (self.project, matches)
        if self.current is not None:
            self.record_tree.select(self.current)

    def on_follow(self, fqn):
        """Show the record a clicked link leads to, clearing the search
        first if it hides it (Follow_References). Only resolved references
        are links, so fqn is always in the project."""
        self.show_record(fqn, clear_search=True)

    def on_diagnostic_selected(self, diagnostic):
        """Show the record a selected diagnostic belongs to, clearing the
        search first if it hides it (Jump_To_Diagnostic). A diagnostic
        that belongs to no record changes nothing. The focus stays in the
        diagnostics, so the arrow keys move on while the details follow.
        """
        if diagnostic.record is not None:
            self.show_record(diagnostic.record, clear_search=True)

    def show_record(self, fqn, clear_search=False):
        """Show the record named fqn in the details (Record_Details).

        Activity diagram 5: its row is selected if the search lists it.
        If the search hides it, clear_search clears the search first, as
        following a link and jumping to a diagnostic do; otherwise no row
        is selected. A name the project no longer has, the record shown
        before a reload that deleted it, clears the details
        (Keep_State_On_Reload).
        """
        # Nothing to do for the record shown, unless a jump to it must
        # clear the search that hides it.
        if fqn == self.current and not (
                clear_search and self.record_tree.selected() is None):
            return
        if fqn not in self.project.records:
            # Its row is gone with it: the list shows only this project.
            self.clear_record()
            return
        # Fires <<TreeviewSelect>>, which calls this again: the check
        # above ends that call, as fqn is current by then and selected.
        if not self.record_tree.select(fqn) and clear_search:
            self.search.clear()
            self.record_tree.select(fqn)
        if fqn != self.current:
            self.details.show(self.project.records[fqn],
                              self.project.directory)
            self.current = fqn

    def clear_record(self):
        """Show no record from now on: for a selected group row
        (Clear_Details_On_Group), at the start of swap_in(), and for a
        record that is gone."""
        self.current = None
        self.details.clear()


def scaled(pixels, factor):
    """A size in pixels at the default text size, at factor times it."""
    return round(pixels * factor)


def min_width(factor):
    """The width of the window at its smallest."""
    return (scaled(MIN_LIST_WIDTH, factor) + SASH
            + scaled(MIN_DETAILS_WIDTH, factor))


def min_height(factor):
    """The height of the window's two rows of panes at their smallest, and
    the divider between them."""
    return (scaled(MIN_ROW_HEIGHT, factor) + SASH
            + scaled(MIN_DIAGNOSTICS_HEIGHT, factor))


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
