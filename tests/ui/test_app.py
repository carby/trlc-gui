"""App: the one main window (One_Window), and the record list in it
(Record_List). Test plan, section 4.3. Needs a display: see tk_root."""

import itertools
import os
import shutil
import threading
import time
import tkinter
import tkinter.font
import tkinter.ttk as ttk
from pathlib import Path

import pytest
from conftest import PROJECTS, FakeWatcher, snapshot, wait_for_load

from trlc_gui.model.background import BackgroundLoader
from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import (ChecksStatus, Diagnostic, DiagnosticKind,
                                    Project, Record)
from trlc_gui.ui.app import (MIN_DETAILS_WIDTH, MIN_DIAGNOSTICS_HEIGHT,
                             MIN_LIST_WIDTH, MIN_ROW_HEIGHT, SASH,
                             SCREEN_MARGIN, App, clamp)
from trlc_gui.ui.record_tree import (NAME_MIN_WIDTH, PROBLEMS_MAX_WIDTH,
                                     TYPE_MAX_WIDTH)
from trlc_gui.ui.text_size import TextSize


class FakeLoader:
    """Stands in for BackgroundLoader (test plan, decision 6)."""


def settle(root):
    """Run Tk until the window's layout stops changing. A window manager
    answers geometry requests when it likes, so a fixed number of passes
    isn't enough everywhere."""
    def sizes():
        return [(w.winfo_width(), w.winfo_height(), w.winfo_rootx(),
                 w.winfo_rooty()) for w in walk(root)]
    previous = None
    for _ in range(50):
        root.update()
        current = sizes()
        if current == previous:
            return
        previous = current


def walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from walk(child)


@pytest.fixture
def app(tk_root):
    app = App(tk_root, FakeLoader(), FakeWatcher())
    settle(tk_root)
    return app


def assert_all_three_visible(app):
    """The record list, details and diagnostics areas are all shown in the
    one window, each at least its minimum size at the present text size,
    laid out as designed."""
    root = app.root
    factor = app.text_size.factor
    areas = {"list": app.list_area, "details": app.details_area,
             "diagnostics": app.diagnostics_area}
    for name, area in areas.items():
        assert area.winfo_ismapped(), name
        assert area.winfo_toplevel() is root, name
    assert app.list_area.winfo_width() >= round(MIN_LIST_WIDTH * factor)
    assert app.details_area.winfo_width() >= round(MIN_DETAILS_WIDTH * factor)
    row = round(MIN_ROW_HEIGHT * factor)
    assert app.record_tree.frame.winfo_height() >= row
    assert app.details_area.winfo_height() >= row
    assert (app.diagnostics_area.winfo_height()
            >= round(MIN_DIAGNOSTICS_HEIGHT * factor))
    # Side by side, with the diagnostics below both, none overlapping.
    list_ = app.list_area
    assert app.details_area.winfo_rootx() >= (list_.winfo_rootx()
                                              + list_.winfo_width())
    assert app.details_area.winfo_rooty() == list_.winfo_rooty()
    row_bottom = list_.winfo_rooty() + max(list_.winfo_height(),
                                           app.details_area.winfo_height())
    assert app.diagnostics_area.winfo_rooty() >= row_bottom
    # All of it inside the window.
    for area in areas.values():
        assert (area.winfo_rootx() + area.winfo_width()
                <= root.winfo_rootx() + root.winfo_width())
        assert (area.winfo_rooty() + area.winfo_height()
                <= root.winfo_rooty() + root.winfo_height())


def shrink_to_minimum(app):
    width, height = app.root.minsize()
    app.root.geometry(f"{width}x{height}")
    settle(app.root)
    assert (app.root.winfo_width(), app.root.winfo_height()) == (width,
                                                                 height)


def test_list_details_and_diagnostics_share_one_window(app):
    # lobster-trace: TRLC_GUI.One_Window
    assert_all_three_visible(app)
    # No other window for any of them.
    assert not [child for child in app.root.winfo_children()
                if isinstance(child, tkinter.Toplevel)]


def test_all_three_fit_at_the_smallest_size(app):
    # lobster-trace: TRLC_GUI.One_Window
    shrink_to_minimum(app)
    assert_all_three_visible(app)


def test_the_window_cannot_get_smaller_than_its_minimum(app):
    # lobster-trace: TRLC_GUI.One_Window
    # Tk itself holds a geometry request to minsize, window manager or not.
    app.root.geometry("1x1")
    settle(app.root)
    assert (app.root.winfo_width(), app.root.winfo_height()) == \
        app.root.minsize()
    assert_all_three_visible(app)


def test_all_three_fit_at_the_smallest_size_with_both_banners(app):
    # lobster-trace: TRLC_GUI.One_Window
    # The minimum counts both banners while hidden, so showing them needs
    # no new minimum.
    minimum = app.root.minsize()
    app.stale_banner.show()
    app.checks_banner.show(ChecksStatus.NOT_RUN, None, Path("/p"))
    settle(app.root)
    assert app.root.minsize() == minimum
    shrink_to_minimum(app)
    assert_all_three_visible(app)


@pytest.mark.parametrize("area", ["search_area", "status_frame"])
def test_the_minimum_follows_the_search_and_status_bars(app, area):
    # lobster-trace: TRLC_GUI.One_Window
    # Their views are packed in later, without App being told.
    before = app.root.minsize()[1]
    ttk.Frame(getattr(app, area), height=30).pack(fill="x")
    settle(app.root)
    assert app.root.minsize()[1] >= before + 29
    shrink_to_minimum(app)
    assert_all_three_visible(app)


def test_every_theme_draws_a_divider_within_the_allowance(app):
    # lobster-trace: TRLC_GUI.One_Window
    style = ttk.Style(app.root)
    for theme in style.theme_names():
        style.theme_use(theme)
        settle(app.root)
        across = (app.columns.winfo_width() - app.list_area.winfo_width()
                  - app.details_area.winfo_width())
        down = (app.panes.winfo_height() - app.columns.winfo_height()
                - app.diagnostics_area.winfo_height())
        assert 0 <= across <= SASH and 0 <= down <= SASH, theme


@pytest.mark.parametrize("paned, to", [
    ("columns", 0), ("columns", 10_000), ("panes", 0), ("panes", 10_000)])
def test_a_divider_dragged_too_far_is_moved_back(app, paned, to):
    # lobster-trace: TRLC_GUI.One_Window
    # ttk.PanedWindow lets a divider go anywhere; releasing it clamps it.
    widget = getattr(app, paned)
    widget.sashpos(0, to)
    widget.event_generate("<ButtonRelease-1>")
    settle(app.root)
    assert_all_three_visible(app)


def test_a_divider_is_held_at_the_minimum_while_dragging(app):
    # lobster-trace: TRLC_GUI.One_Window
    app.columns.sashpos(0, 0)
    app.columns.event_generate("<B1-Motion>", x=0, y=10)
    assert app.columns.sashpos(0) == MIN_LIST_WIDTH


def test_shrinking_after_a_drag_keeps_all_three(app):
    # lobster-trace: TRLC_GUI.One_Window
    # The details squeezed by a wide list, the diagnostics by a tall row:
    # a smaller window must not push either below its minimum.
    app.columns.sashpos(0, app.columns.winfo_width() - MIN_DETAILS_WIDTH)
    app.panes.sashpos(0, app.panes.winfo_height() - MIN_DIAGNOSTICS_HEIGHT)
    settle(app.root)
    shrink_to_minimum(app)
    assert_all_three_visible(app)


def record_rows(tree, parent=""):
    for row in tree.get_children(parent):
        if "record" in tree.item(row, "tags"):
            yield row
        yield from record_rows(tree, row)


def test_a_loaded_project_is_listed_in_the_window(app, project):
    # lobster-trace: TRLC_GUI.Record_List
    loaded = ProjectLoader().load(project("sections"))
    app.swap_in(loaded)
    settle(app.root)
    tree = app.record_tree.tree
    assert sorted(record_rows(tree)) == sorted(loaded.records)
    assert tree.winfo_ismapped() and tree.winfo_toplevel() is app.root
    assert app.project is loaded


def test_the_next_project_replaces_the_list(app, project):
    # lobster-trace: TRLC_GUI.Record_List
    app.swap_in(ProjectLoader().load(project("sections")))
    app.swap_in(ProjectLoader().load(project("minimal")))
    assert list(record_rows(app.record_tree.tree)) == [
        "Minimal.Parent", "Minimal.Child"]


def test_a_divider_too_small_to_clamp_is_left_alone(app):
    # lobster-trace: TRLC_GUI.One_Window
    # Before the window is first shown it can be smaller than both minimums
    # together; minsize rules that out after. Clamping one end there would
    # break the other, so the divider stays where it is.
    before = app.columns.sashpos(0)
    clamp(app.columns, MIN_LIST_WIDTH, MIN_LIST_WIDTH, MIN_DETAILS_WIDTH)
    assert app.columns.sashpos(0) == before


def details_title(app):
    return app.details.text.get("1.0", "1.end")


def test_selecting_a_record_shows_its_details_in_the_window(app, project):
    # lobster-trace: TRLC_GUI.Record_Details
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.record_tree.tree.selection_set("Values.Every")
    settle(app.root)
    assert details_title(app) == "Values.Every"
    assert app.current == "Values.Every"
    text = app.details.text
    assert text.winfo_ismapped() and text.winfo_toplevel() is app.root
    app.record_tree.tree.selection_set("Values.Base")
    settle(app.root)
    assert details_title(app) == "Values.Base"


def group_row(tree, kind):
    """The package Docs, or its section Design, in the sections project."""
    section = tree.parent("Docs.Layers")
    return tree.parent(section) if kind == "package" else section


def assert_cleared(app):
    """No record in the details, and none to be shown."""
    assert details_text(app) == "" and app.current is None


@pytest.mark.parametrize("kind", ["package", "section"])
def test_selecting_a_group_row_clears_the_details(app, project, kind):
    # lobster-trace: TRLC_GUI.Clear_Details_On_Group
    app.swap_in(ProjectLoader().load(project("sections")))
    tree = app.record_tree.tree
    tree.selection_set("Docs.Layers")
    settle(app.root)
    group = group_row(tree, kind)
    tree.selection_set(group)
    settle(app.root)
    assert tree.selection() == (group,)
    assert_cleared(app)
    # The same record again is a new one to show.
    tree.selection_set("Docs.Layers")
    settle(app.root)
    assert details_title(app) == "Docs.Layers"
    assert app.current == "Docs.Layers"


def test_the_same_record_again_is_not_shown_again(app, project,
                                                  monkeypatch):
    # lobster-trace: TRLC_GUI.Record_Details
    # Activity diagram 5: RecordTree.select() fires <<TreeviewSelect>>,
    # which must end there.
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.show_record("Values.Every")
    shown = []
    monkeypatch.setattr(app.details, "show", lambda *args: shown.append(args))
    app.show_record("Values.Every")
    assert shown == []


def test_a_new_project_starts_with_no_record_shown(app, tmp_path):
    # lobster-trace: TRLC_GUI.Record_Details
    # lobster-trace: TRLC_GUI.Keep_State_On_Reload
    # Another directory, though it has a record of the same name: only a
    # reload of the same one keeps the record.
    first, second = tmp_path / "first", tmp_path / "second"
    for directory in (first, second):
        shutil.copytree(PROJECTS / "minimal", directory, symlinks=True)
    app.swap_in(ProjectLoader().load(first))
    app.show_record("Minimal.Child")
    app.swap_in(ProjectLoader().load(second))
    settle(app.root)
    assert "Minimal.Child" in app.project.records
    assert details_title(app) == "" and app.current is None
    assert app.record_tree.selected() is None


def test_a_loaded_projects_diagnostics_are_shown_in_the_window(app,
                                                               project):
    # lobster-trace: TRLC_GUI.Show_Diagnostics
    directory = project("lint_issues")
    loaded = ProjectLoader().load(directory)
    app.swap_in(loaded)
    settle(app.root)
    tree = app.diagnostics.tree
    assert len(tree.get_children("")) == len(loaded.diagnostics) > 0
    assert tree.winfo_ismapped() and tree.winfo_toplevel() is app.root
    app.swap_in(ProjectLoader().load(project("minimal")))
    assert tree.get_children("") == ()


def test_the_views_do_not_change_how_the_panes_share_the_window(app,
                                                                 project):
    # lobster-trace: TRLC_GUI.One_Window
    # The areas ask for their minimum, whatever their view asks for, so
    # the space is shared by the panes' weights alone.
    app.swap_in(ProjectLoader().load(project("lint_issues")))
    settle(app.root)
    assert app.details_area.winfo_reqwidth() == MIN_DETAILS_WIDTH
    assert app.details_area.winfo_reqheight() == MIN_ROW_HEIGHT
    assert app.diagnostics_area.winfo_reqheight() == MIN_DIAGNOSTICS_HEIGHT


class ScriptedLoader:
    """Stands in for ProjectLoader inside a real BackgroundLoader: notes
    each directory asked for, then returns its project from projects, or
    project, or raises error. With hold, a load waits until its directory
    is released, so a test can look at the window while it runs, and
    choose which load ends first. It runs on the load thread, so it never
    touches Tk; lock keeps hold and the events consistent between the
    threads."""

    def __init__(self, project=None, error=None, hold=False, projects=None):
        self.project, self.error = project, error
        self.projects = projects or {}
        self.hold = hold
        self.lock = threading.Lock()
        self.calls = []
        self.released = {}  # directory -> Event, set when it may finish
        self.started = {}  # directory -> Event, set once its load began
        self.done = {}  # directory -> Event, set once its load returned

    def event(self, table, directory):
        with self.lock:
            if directory not in table:
                table[directory] = threading.Event()
                if table is self.released and not self.hold:
                    table[directory].set()
            return table[directory]

    def release(self, directory=None):
        """Let directory's load, or every load from now on, finish."""
        if directory is not None:
            self.event(self.released, directory).set()
            return
        with self.lock:
            self.hold = False
            events = list(self.released.values())
        for event in events:
            event.set()

    def wait(self, table, directory):
        assert self.event(table, directory).wait(30), \
            f"{directory} never got there"

    def load(self, directory):
        self.calls.append(directory)
        self.event(self.started, directory).set()
        try:
            self.wait(self.released, directory)
            if self.error:
                raise self.error
            return self.projects.get(directory, self.project)
        finally:
            self.event(self.done, directory).set()


SCRIPTED = []  # every ScriptedLoader the running test made


@pytest.fixture(autouse=True)
def release_scripted_loads():
    """Release every held load when the test ends, even a failed test's,
    so no load thread outlives its test to fail later, printing its trace
    into another test's stderr."""
    yield
    while SCRIPTED:
        SCRIPTED.pop().release()


def scripted(app, **kwargs):
    """Give app a BackgroundLoader around a new ScriptedLoader; return the
    ScriptedLoader."""
    loader = ScriptedLoader(**kwargs)
    SCRIPTED.append(loader)
    app.loader = BackgroundLoader(loader)
    return loader


def test_run_loads_the_directory_from_the_main_loop(tk_root, project):
    # lobster-trace: TRLC_GUI.Default_To_Current_Directory
    # lobster-trace: TRLC_GUI.Directory_Argument
    loaded = ProjectLoader().load(project("minimal"))
    app = App(tk_root, FakeLoader(), FakeWatcher())
    loader = scripted(app, project=loaded)
    started = []

    def mainloop(n=0):
        started.append(list(loader.calls))
        wait_for_load(app)

    tk_root.mainloop = mainloop
    app.run(loaded.directory)
    # Not before the main loop runs; then shown, with no dialog.
    assert started == [[]] and loader.calls == [loaded.directory]
    assert app.project is loaded and app.requested == loaded.directory
    assert sorted(record_rows(app.record_tree.tree)) == sorted(
        loaded.records)
    assert not [child for child in tk_root.winfo_children()
                if isinstance(child, tkinter.Toplevel)]
    assert app.status.text() == ""


def test_while_loading_the_shown_project_stays_usable(opened, project,
                                                      capsys):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    # The status bar says what is loading; meanwhile the old project
    # stays listed, and the user can search and select in it. Then the
    # new one replaces it, and the status bar is cleared.
    shown = opened.project
    sections = project("sections")
    loaded = ProjectLoader().load(sections)
    loader = scripted(opened, project=loaded, hold=True)
    opened.load(sections)
    settle(opened.root)
    assert opened.status.text() == f"Loading {sections}…"
    assert opened.project is shown
    type_search(opened, "child")
    assert listed(opened) == ["Minimal.Child"]
    opened.record_tree.tree.selection_set("Minimal.Child")
    settle(opened.root)
    assert details_title(opened) == "Minimal.Child"
    loader.release()
    wait_for_load(opened)
    assert opened.project is loaded and opened.status.text() == ""
    assert capsys.readouterr().err == ""


def test_a_failed_load_keeps_the_shown_project_and_says_so(opened,
                                                           capsys):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    shown = opened.project
    scripted(opened, error=RuntimeError("it broke"))
    opened.load(Path("/failed"))
    wait_for_load(opened)
    assert opened.project is shown
    assert sorted(listed(opened)) == sorted(shown.records)
    assert opened.status.text() == (
        "Loading failed, see the terminal: RuntimeError: it broke")
    assert "Traceback" in capsys.readouterr().err
    # The next load clears it.
    scripted(opened, project=shown)
    opened.reload()
    assert opened.status.text() == f"Loading {shown.directory}…"
    wait_for_load(opened)
    assert opened.status.text() == ""


def test_before_the_first_project_the_window_says_it_is_loading(tk_root):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    app = App(tk_root, FakeLoader(), FakeWatcher())
    loader = scripted(app, hold=True)
    app.load(Path("/somewhere"))
    settle(tk_root)
    assert app.project is None and listed(app) == []
    assert app.status.text() == "Loading /somewhere…"
    loader.release()
    wait_for_load(app)


def test_polling_stops_once_the_result_is_in(opened):
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    # And starts again with the next load, once.
    assert opened.poll_job is None
    loader = scripted(opened, project=opened.project, hold=True)
    opened.reload()
    job = opened.poll_job
    opened.reload()
    assert opened.poll_job == job is not None
    loader.release()
    wait_for_load(opened)
    assert opened.poll_job is None


@pytest.fixture
def dialog(monkeypatch):
    """A faked directory dialog: answers with .answer, and notes how it
    was asked."""
    import tkinter.filedialog

    class Dialog:
        answer = ""
        asked = []

        def __call__(self, **options):
            self.asked.append(options)
            return self.answer

    fake = Dialog()
    fake.asked = []
    monkeypatch.setattr(tkinter.filedialog, "askdirectory", fake)
    return fake


@pytest.fixture
def opened(tk_root, project):
    """An App showing the minimal project, with a real ProjectLoader."""
    app = App(tk_root, BackgroundLoader(), FakeWatcher())
    app.load(project("minimal"))
    wait_for_load(app)
    settle(tk_root)
    return app


def test_choosing_a_directory_loads_it(opened, dialog, project):
    # lobster-trace: TRLC_GUI.Select_Directory
    first = opened.project.directory
    sections = project("sections")
    dialog.answer = str(sections)
    opened.choose_directory()
    wait_for_load(opened)
    assert opened.project.directory == sections.resolve()
    assert sorted(record_rows(opened.record_tree.tree)) == sorted(
        opened.project.records)
    # Asked over the window, starting where the shown project is.
    asked, = dialog.asked
    assert asked["parent"] is opened.root
    assert asked["initialdir"] == first and asked["mustexist"] is True


@pytest.mark.parametrize("cancelled", ["", ()])
def test_cancelling_the_dialog_changes_nothing(opened, dialog, cancelled):
    # lobster-trace: TRLC_GUI.Select_Directory
    shown = opened.project
    loader = scripted(opened)
    dialog.answer = cancelled
    opened.choose_directory()
    wait_for_load(opened)
    assert opened.project is shown and loader.calls == []


@pytest.mark.parametrize("key", ["<Control-o>", "<Control-O>"])
def test_ctrl_o_and_file_open_ask_for_a_directory(opened, dialog, key):
    # lobster-trace: TRLC_GUI.Select_Directory
    # Ctrl+O from anywhere in the window, Caps Lock or not, and the menu.
    opened.details.text.focus_force()
    settle(opened.root)
    # Tk drops a generated key event when the window hasn't the focus.
    assert opened.root.focus_get() is opened.details.text
    opened.details.text.event_generate(key)
    assert len(dialog.asked) == 1
    opened.file_menu.invoke("Open…")
    assert len(dialog.asked) == 2
    assert opened.file_menu.entrycget("Open…", "accelerator") == "Ctrl+O"


def test_before_any_project_the_dialog_starts_where_asked(tk_root, dialog):
    # lobster-trace: TRLC_GUI.Select_Directory
    app = App(tk_root, BackgroundLoader(ScriptedLoader()), FakeWatcher())
    app.requested = Path("/somewhere")
    app.choose_directory()
    assert dialog.asked[0]["initialdir"] == Path("/somewhere")


def test_another_directory_can_be_chosen_while_loading(opened, dialog,
                                                       project):
    # lobster-trace: TRLC_GUI.Select_Directory
    # lobster-trace: TRLC_GUI.Latest_Load_Wins
    # The dialog opens during a load, and the directory chosen is the one
    # shown in the end, even when the older load ends last.
    first = opened.project.directory
    sections = project("sections")
    chosen = ProjectLoader().load(sections)
    stale = ProjectLoader().load(first)
    loader = scripted(opened, hold=True,
                      projects={first: stale, sections: chosen})
    opened.reload()
    dialog.answer = str(sections)
    opened.choose_directory()
    assert len(dialog.asked) == 1
    loader.release(sections)
    wait_for_load(opened)
    assert opened.project is chosen
    loader.release(first)
    loader.wait(loader.done, first)
    settle(opened.root)
    assert opened.loader.poll() is None and opened.project is chosen
    assert loader.calls == [first, sections]


def test_the_window_has_a_file_menu_with_open(opened):
    # lobster-trace: TRLC_GUI.Select_Directory
    menubar = opened.root.nametowidget(opened.root.cget("menu"))
    assert menubar.entrycget(0, "label") == "File"
    assert opened.root.nametowidget(
        menubar.entrycget(0, "menu")) is opened.file_menu


def test_after_a_failed_load_the_dialog_starts_at_the_shown_project(
        opened, dialog):
    # lobster-trace: TRLC_GUI.Select_Directory
    # The failed load set requested; the project on screen is still the old.
    scripted(opened, error=RuntimeError("no"))
    opened.load(Path("/failed"))
    wait_for_load(opened)
    opened.choose_directory()
    assert dialog.asked[0]["initialdir"] == opened.project.directory


@pytest.fixture
def edited(tk_root, tmp_path):
    """An App showing a copy of the minimal project that the test edits,
    as the user would in a text editor while the GUI is open. Not the
    project fixture, which fails a test that changes the copy: the test
    checks Read_Only itself, from after its edit."""
    directory = tmp_path / "edited"
    shutil.copytree(PROJECTS / "minimal", directory, symlinks=True)
    app = App(tk_root, BackgroundLoader(), FakeWatcher())
    app.load(directory)
    wait_for_load(app)
    settle(tk_root)
    return app


def details_text(app):
    return app.details.text.get("1.0", "end-1c")


def edit(directory, old, new):
    """Change the minimal copy's requirements.trlc, as the user would, and
    return a snapshot of directory after it, for the test to check
    Read_Only against once the app has reloaded it."""
    requirements = directory / "requirements.trlc"
    text = requirements.read_text()
    assert old in text
    requirements.write_text(text.replace(old, new))
    # Back in time, so a write by the app shows even within the clock tick
    # of this edit: file times here are coarser than nanoseconds.
    os.utime(requirements, ns=(10**18, 10**18))
    return snapshot(directory)


def reload_edited(app, before):
    """Reload app, and check the reload left its files as they were."""
    app.reload()
    wait_for_load(app)
    settle(app.root)
    assert snapshot(app.project.directory) == before


def test_reloading_picks_up_changes_to_the_files(edited):
    # lobster-trace: TRLC_GUI.Reload
    # A record added, one removed, and an error made: the list and the
    # diagnostics show the files as they are now.
    shown = edited.project
    assert "Minimal.Child" in shown.records and not shown.diagnostics
    edit(shown.directory, "Requirement Child {", "Requirement Sibling {")
    before = edit(shown.directory, "parent      = Parent",
                  "parent      = Nowhere")
    edited.reload()
    wait_for_load(edited)
    assert snapshot(shown.directory) == before
    assert edited.project is not shown
    assert edited.project.directory == shown.directory
    assert sorted(record_rows(edited.record_tree.tree)) == [
        "Minimal.Parent", "Minimal.Sibling"]
    messages = [edited.diagnostics.tree.set(row, "message")
                for row in edited.diagnostics.tree.get_children()]
    assert any("Nowhere" in message for message in messages)


@pytest.mark.parametrize("how", ["F5", "menu"])
def test_f5_and_file_reload_load_the_shown_directory(opened, how):
    # lobster-trace: TRLC_GUI.Reload
    # F5 from anywhere in the window, and the menu, which shows F5.
    loader = scripted(opened, project=opened.project)
    if how == "F5":
        opened.details.text.focus_force()
        settle(opened.root)
        # Tk drops a generated key event when the window hasn't the focus.
        assert opened.root.focus_get() is opened.details.text
        opened.details.text.event_generate("<F5>")
    else:
        opened.file_menu.invoke("Reload")
        assert opened.file_menu.entrycget("Reload", "accelerator") == "F5"
    wait_for_load(opened)
    assert loader.calls == [opened.project.directory]


def test_after_a_failed_load_reload_loads_the_shown_project(opened):
    # lobster-trace: TRLC_GUI.Reload
    # Not the directory that failed: the view on screen is the old one.
    shown = opened.project
    scripted(opened, error=RuntimeError("no"))
    opened.load(Path("/failed"))
    wait_for_load(opened)
    loader = scripted(opened, project=shown)
    opened.reload()
    wait_for_load(opened)
    assert loader.calls == [shown.directory]


def test_before_any_project_reload_retries_the_directory_asked_for(
        tk_root, project):
    # lobster-trace: TRLC_GUI.Reload
    # Such as a first load that failed: reloading tries it again.
    app = App(tk_root, FakeLoader(), FakeWatcher())
    scripted(app, error=RuntimeError("no"))
    directory = project("minimal")
    app.load(directory)
    wait_for_load(app)
    assert app.project is None
    app.loader = BackgroundLoader()
    app.reload()
    wait_for_load(app)
    assert app.project.directory == directory.resolve()
    assert sorted(record_rows(app.record_tree.tree)) == sorted(
        app.project.records)


def test_with_nothing_asked_for_reload_does_nothing(tk_root):
    # lobster-trace: TRLC_GUI.Reload
    app = App(tk_root, FakeLoader(), FakeWatcher())
    loader = scripted(app)
    app.reload()
    wait_for_load(app)
    assert loader.calls == [] and app.project is None


def test_a_reload_while_loading_starts_at_once(opened):
    # lobster-trace: TRLC_GUI.Reload
    # lobster-trace: TRLC_GUI.Latest_Load_Wins
    # The second runs while the first is still held: it didn't wait.
    shown = opened.project.directory
    loader = scripted(opened, project=opened.project, hold=True)
    opened.reload()
    loader.wait(loader.started, shown)
    opened.reload()
    deadline = time.monotonic() + 30
    while len(loader.calls) < 2:
        assert time.monotonic() < deadline, "the second load never began"
        time.sleep(0.005)
    assert loader.calls == [shown, shown]
    loader.release()
    wait_for_load(opened)


def test_f5_during_an_open_restarts_the_open(opened, dialog, project):
    # lobster-trace: TRLC_GUI.Reload
    # lobster-trace: TRLC_GUI.Latest_Load_Wins
    # Not the directory on screen, which would drop the Open.
    sections = project("sections")
    chosen = ProjectLoader().load(sections)
    loader = scripted(opened, projects={sections: chosen}, hold=True)
    dialog.answer = str(sections)
    opened.choose_directory()
    opened.reload()
    loader.release()
    wait_for_load(opened)
    assert loader.calls == [sections, sections]
    assert opened.project is chosen


def test_an_error_showing_a_project_says_the_load_failed(opened,
                                                         monkeypatch):
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    # lobster-trace: TRLC_GUI.Responsive_While_Loading
    # A bug: Tkinter reports it, and the status bar doesn't say
    # "Loading…" for ever.
    reported = []
    monkeypatch.setattr(opened.root, "report_callback_exception",
                        lambda *exc: reported.append(exc[1]))

    def broken(project):
        raise RuntimeError("cannot show")

    monkeypatch.setattr(opened, "swap_in", broken)
    scripted(opened, project=opened.project)
    opened.reload()
    wait_for_load(opened)
    assert [str(error) for error in reported] == ["cannot show"]
    assert opened.status.text() == (
        "Loading failed, see the terminal: RuntimeError: cannot show")


def stale_app(tk_root, directory=Path("/p")):
    """An App showing an empty project of directory, its watcher a fake."""
    app = App(tk_root, FakeLoader(), FakeWatcher())
    app.swap_in(empty_project(directory))
    return app


def empty_project(directory, stamps=None):
    return Project(directory, {}, (), stamps or {}, ChecksStatus.COMPLETE,
                   None)


def answer(app, changed):
    """The watcher answers changed, and App polls it, as each second."""
    app.watcher.answer = changed
    app.poll_files()
    settle(app.root)


def banner_shown(app):
    return app.stale_banner.frame.winfo_ismapped() == 1


def test_swap_in_has_the_watcher_compare_the_shown_project(tk_root):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    stamps = {Path("/p/a.trlc"): (1, 2)}
    app = App(tk_root, FakeLoader(), FakeWatcher())
    app.swap_in(empty_project(Path("/p"), stamps))
    assert app.watcher.watched == [(Path("/p"), stamps)]


def test_run_starts_the_watcher_and_polls_it_every_second(tk_root,
                                                          monkeypatch):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    app = stale_app(tk_root)
    scheduled = []
    real_after = tk_root.after
    monkeypatch.setattr(tk_root, "after", lambda ms, *args: (
        scheduled.append((ms, *args)), real_after(ms, *args))[1])
    tk_root.mainloop = lambda n=0: None
    scripted(app, project=app.project)
    app.run(Path("/p"))
    assert app.watcher.started
    assert (1000, app.poll_files) in scheduled
    # Polling goes on, rescheduled first.
    scheduled.clear()
    app.poll_files()
    assert scheduled == [(1000, app.poll_files)]


@pytest.mark.parametrize("answers, shown", [
    # State diagram 2, from Checking after the first swap_in.
    ([None], False),
    ([False], False),  # CheckingFresh -> Fresh
    ([True], True),  # CheckingFresh -> Stale
    ([False, True], True),  # Fresh -> Stale
    ([True, None], True),  # Stale stays: the watcher never goes back
    # Changes nothing: a False while stale can't happen, but mustn't hide.
    ([True, False], True),
])
def test_the_banner_follows_the_watcher(tk_root, answers, shown):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    app = stale_app(tk_root)
    for changed in answers:
        answer(app, changed)
    assert banner_shown(app) == shown and app.stale == shown


def test_a_reload_of_the_same_directory_keeps_the_banner_until_checked(
        tk_root):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # Stale -> CheckingStale -> Fresh, or -> Stale again: no flicker while
    # the watcher compares the new project.
    app = stale_app(tk_root)
    answer(app, True)
    app.swap_in(empty_project(Path("/p")))
    answer(app, None)
    assert banner_shown(app) and app.stale
    answer(app, True)
    assert banner_shown(app)
    app.swap_in(empty_project(Path("/p")))
    answer(app, False)
    assert not banner_shown(app) and not app.stale


def test_another_directory_hides_the_banner_at_once(tk_root):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # Stale -> CheckingFresh: the banner was about the old directory.
    app = stale_app(tk_root)
    answer(app, True)
    app.swap_in(empty_project(Path("/elsewhere")))
    settle(app.root)
    assert not banner_shown(app) and not app.stale
    # Fresh -> CheckingFresh, and Checking -> Fresh.
    answer(app, False)
    app.swap_in(empty_project(Path("/elsewhere")))
    answer(app, False)
    assert not banner_shown(app)


def test_a_failed_load_leaves_the_banner_as_it_was(tk_root):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    app = stale_app(tk_root)
    answer(app, True)
    scripted(app, error=RuntimeError("no"))
    app.reload()
    wait_for_load(app)
    assert banner_shown(app) and len(app.watcher.watched) == 1


def test_a_view_failing_in_swap_in_still_watches_the_new_project(
        tk_root, monkeypatch):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # The watcher is told first, so it compares the project in
    # app.project, not the one before.
    app = stale_app(tk_root)

    def broken(*args):
        raise RuntimeError("view broke")

    monkeypatch.setattr(app.diagnostics, "show", broken)
    with pytest.raises(RuntimeError):
        app.swap_in(empty_project(Path("/next")))
    assert app.watcher.watched[-1][0] == Path("/next") == \
        app.project.directory


def test_the_banner_never_reloads_by_itself_nor_can_be_dismissed(tk_root):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # Its only button reloads; clicking the text or Escape leaves it.
    app = stale_app(tk_root)
    loader = scripted(app, project=app.project)
    for _ in range(3):
        answer(app, True)
    assert loader.calls == []
    banner = app.stale_banner
    assert [w for w in walk(banner.frame) if isinstance(w, ttk.Button)] == [
        banner.button]
    banner.label.event_generate("<Button-1>", x=2, y=2)
    app.search.entry.focus_force()
    settle(app.root)
    app.search.entry.event_generate("<Escape>")
    settle(app.root)
    assert banner_shown(app) and loader.calls == []


def test_the_reload_button_reloads_and_a_match_hides_it(tk_root):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    app = stale_app(tk_root)
    answer(app, True)
    reloaded = empty_project(Path("/p"))
    loader = scripted(app, project=reloaded)
    app.stale_banner.button.invoke()
    wait_for_load(app)
    assert loader.calls == [Path("/p")] and app.project is reloaded
    assert banner_shown(app)
    answer(app, False)
    assert not banner_shown(app)


@pytest.mark.parametrize("first", ["stale", "checks"])
def test_the_stale_banner_is_always_above_the_checks_banner(tk_root, first):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    app = stale_app(tk_root)
    show = {"stale": app.stale_banner.show,
            "checks": lambda: app.checks_banner.show(
                ChecksStatus.NOT_RUN, None, Path("/p"))}
    show[first]()
    show["checks" if first == "stale" else "stale"]()
    assert app.banners.pack_slaves() == [app.stale_banner.frame,
                                         app.checks_banner.frame]
    # And again after hiding and showing one.
    app.stale_banner.hide()
    app.stale_banner.show()
    assert app.banners.pack_slaves()[0] is app.stale_banner.frame


def test_the_reload_button_comes_after_the_diagnostics_in_tab_order(
        tk_root):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # Tab is a cycle: what matters is where it starts. The search field
    # stays first though the banner is shown above it.
    app = stale_app(tk_root)
    answer(app, True)
    assert tk_root.tk_focusNext() is app.search.entry
    assert app.diagnostics.tree.tk_focusNext() is app.stale_banner.button


def test_a_real_watcher_shows_the_banner_and_a_reload_clears_it(edited):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # With the real FileWatcher and loader: an edit shows the banner
    # within a few seconds, and reloading hides it once the files match.
    from trlc_gui.model.watcher import FileWatcher

    app = edited
    app.watcher = FileWatcher()
    app.watcher.start()
    app.swap_in(app.project)
    app.poll_files()
    requirements = app.project.directory / "requirements.trlc"

    def wait_until(condition):
        deadline = time.monotonic() + 15
        while not condition():
            assert time.monotonic() < deadline, "the banner never changed"
            time.sleep(0.02)
            app.root.update()

    wait_until(lambda: app.checking is False)
    assert not banner_shown(app)
    requirements.write_text(requirements.read_text() + "\n")
    wait_until(lambda: banner_shown(app))
    app.reload()
    wait_for_load(app)
    wait_until(lambda: not banner_shown(app))
    # Leave the thread idle for the rest of the run: against no stamps the
    # copy differs, and then it stops scanning.
    app.watcher.watch(app.project.directory, {})


def type_search(app, text):
    """Type text into the search field, as the user would."""
    entry = app.search.entry
    entry.delete(0, "end")
    entry.insert(0, text)
    settle(app.root)


def listed(app):
    return list(record_rows(app.record_tree.tree))


def test_typing_in_the_search_field_filters_the_list(app, project):
    # lobster-trace: TRLC_GUI.Search
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    entry = app.search.entry
    assert entry.winfo_ismapped() and isinstance(entry, ttk.Entry)
    type_search(app, "LEVEL.HIGH")
    assert listed(app) == ["Values.Every"]
    type_search(app, "")
    assert len(listed(app)) == 4


def test_the_search_field_comes_first_in_the_tab_order(app):
    # lobster-trace: TRLC_GUI.Search
    settle(app.root)
    assert app.root.tk_focusNext() is app.search.entry
    assert app.search.entry.tk_focusNext() is app.record_tree.tree


def test_a_hidden_record_stays_in_the_details_with_no_row_selected(
        app, project):
    # lobster-trace: TRLC_GUI.Search
    # State diagram 3: Selected -> Hidden -> Selected.
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.record_tree.tree.selection_set("Values.Base")
    settle(app.root)
    type_search(app, "level.high")
    assert details_title(app) == "Values.Base"
    assert app.current == "Values.Base"
    assert app.record_tree.selected() is None
    type_search(app, "level.low")
    assert app.record_tree.selected() == "Values.Base"
    assert details_title(app) == "Values.Base"


def test_selecting_a_listed_record_selects_its_row(app, project):
    # lobster-trace: TRLC_GUI.Search
    # show_record() from anywhere but the list selects the row too.
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.show_record("Values.Other")
    settle(app.root)
    assert app.record_tree.selected() == "Values.Other"
    assert details_title(app) == "Values.Other"


def test_a_new_project_is_listed_through_the_search(app, project):
    # lobster-trace: TRLC_GUI.Search
    # Before any project there is nothing to filter. Called directly too:
    # Tk only prints an error raised in the variable's trace.
    app.on_search("refers")
    type_search(app, "refers")
    assert listed(app) == []
    # A reload keeps the text, so the new project is listed through it.
    directory = project("minimal")
    app.swap_in(ProjectLoader().load(directory))
    type_search(app, "refers")
    app.swap_in(ProjectLoader().load(directory))
    assert app.search.text() == "refers"
    assert listed(app) == ["Minimal.Child"]


def search_and_select(app, text, fqn):
    """Type text into the search field and select fqn's row."""
    type_search(app, text)
    app.record_tree.tree.selection_set(fqn)
    settle(app.root)
    assert app.current == fqn and details_title(app) == fqn


def assert_fresh(app):
    """No search text, every record listed, nothing selected or shown."""
    assert app.search.text() == "" and app.search.entry.get() == ""
    assert sorted(listed(app)) == sorted(app.project.records)
    assert app.current is None and details_title(app) == ""
    assert app.record_tree.tree.selection() == ()


def test_opening_another_directory_clears_the_search_and_selection(
        opened, dialog, project):
    # lobster-trace: TRLC_GUI.Fresh_State_On_Open
    # Through Ctrl+O, as the user does it: the new project is listed
    # whole, with nothing selected.
    search_and_select(opened, "child", "Minimal.Child")
    sections = project("sections")
    dialog.answer = str(sections)
    opened.choose_directory()
    wait_for_load(opened)
    settle(opened.root)
    assert opened.project.directory == sections.resolve()
    assert_fresh(opened)


def test_the_search_and_selection_stay_until_the_new_project_is_shown(
        opened, project):
    # lobster-trace: TRLC_GUI.Fresh_State_On_Open
    # "Once the new project is shown": while it loads, the old project
    # keeps its search and selection, and what is typed meanwhile is
    # cleared with them when it arrives.
    sections = project("sections")
    loader = scripted(opened, project=ProjectLoader().load(sections),
                      hold=True)
    search_and_select(opened, "child", "Minimal.Child")
    opened.load(sections)
    settle(opened.root)
    assert opened.search.text() == "child"
    assert opened.current == "Minimal.Child"
    type_search(opened, "parent")
    loader.release()
    wait_for_load(opened)
    settle(opened.root)
    assert_fresh(opened)


def test_the_same_directory_under_another_name_keeps_the_search(
        app, project, monkeypatch):
    # lobster-trace: TRLC_GUI.Fresh_State_On_Open
    # Not another directory: the loader resolves the name, so "./minimal"
    # and a link to it are a reload (Keep_State_On_Reload).
    directory = project("minimal")
    (directory.parent / "link").symlink_to(directory)
    monkeypatch.chdir(directory.parent)
    app.swap_in(ProjectLoader().load(directory))
    for name in ("./minimal/", "link"):
        type_search(app, "refers")
        app.swap_in(ProjectLoader().load(name))
        assert app.search.text() == "refers"
        assert listed(app) == ["Minimal.Child"]


def test_the_first_project_starts_fresh(app, project):
    # lobster-trace: TRLC_GUI.Fresh_State_On_Open
    # The first load counts as another directory: text typed before it
    # arrives is cleared.
    type_search(app, "refers")
    app.swap_in(ProjectLoader().load(project("minimal")))
    settle(app.root)
    assert_fresh(app)


def test_a_failed_load_of_another_directory_keeps_both(opened):
    # lobster-trace: TRLC_GUI.Fresh_State_On_Open
    # Nothing new is shown, so nothing is cleared.
    search_and_select(opened, "child", "Minimal.Child")
    scripted(opened, error=RuntimeError("no"))
    opened.load(Path("/elsewhere"))
    wait_for_load(opened)
    settle(opened.root)
    assert opened.search.text() == "child"
    assert listed(opened) == ["Minimal.Child"]
    assert opened.current == "Minimal.Child"
    assert opened.record_tree.selected() == "Minimal.Child"


def test_a_record_of_the_same_name_elsewhere_is_not_selected(
        app, project, tmp_path):
    # lobster-trace: TRLC_GUI.Fresh_State_On_Open
    # Another copy of the project has the same full names, but is another
    # directory: its Minimal.Child isn't the one that was selected.
    directory = project("minimal")
    other = tmp_path / "other"
    shutil.copytree(directory, other)
    app.swap_in(ProjectLoader().load(directory))
    search_and_select(app, "child", "Minimal.Child")
    app.swap_in(ProjectLoader().load(other))
    settle(app.root)
    assert_fresh(app)


def test_a_list_failing_to_show_for_another_directory_still_raises(
        app, project, monkeypatch):
    # lobster-trace: TRLC_GUI.Fresh_State_On_Open
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    # Clearing the search lists the new project inside the field's trace,
    # where Tk only prints an error. swap_in() must still raise, so the
    # status bar says the load failed.
    app.swap_in(ProjectLoader().load(project("minimal")))
    type_search(app, "child")

    def broken(*args):
        raise RuntimeError("list broke")

    monkeypatch.setattr(app.record_tree, "show", broken)
    with pytest.raises(RuntimeError, match="list broke"):
        app.swap_in(ProjectLoader().load(project("sections")))


def test_another_directory_lists_the_new_project_only_once(
        app, project, monkeypatch):
    # lobster-trace: TRLC_GUI.Fresh_State_On_Open
    # Clearing the search must not rebuild the old project's list first:
    # on a large project that is a wasted rebuild.
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    type_search(app, "level.high")
    shown = []
    real = app.record_tree.show
    monkeypatch.setattr(app.record_tree, "show",
                        lambda p, records: (shown.append(p),
                                            real(p, records)))
    loaded = ProjectLoader().load(project("minimal"))
    app.swap_in(loaded)
    assert shown == [loaded]


def test_set_text_clear_and_focus(app, project):
    # lobster-trace: TRLC_GUI.Search
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.search.set_text("other")
    assert listed(app) == ["Values.Every", "Values.Other", "Values.Derived"]
    app.search.clear()
    assert len(listed(app)) == 4
    app.search.set_text("text")
    app.root.focus_force()
    app.search.focus()
    settle(app.root)
    assert app.root.focus_get() is app.search.entry
    assert app.search.entry.selection_present()


def test_clicking_a_row_while_the_record_is_hidden_shows_it(app, project):
    # lobster-trace: TRLC_GUI.Search
    # State diagram 3: Hidden -> Selected by selecting a row.
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.show_record("Values.Base")
    type_search(app, "level.high")
    app.record_tree.tree.selection_set("Values.Every")
    settle(app.root)
    assert details_title(app) == "Values.Every"
    assert app.record_tree.selected() == "Values.Every"


def test_typing_with_nothing_selected_shows_no_details(app, project):
    # lobster-trace: TRLC_GUI.Search
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    type_search(app, "level.high")
    type_search(app, "")
    assert app.current is None and details_title(app) == ""
    assert app.record_tree.selected() is None


def test_searching_never_shows_the_record_again(app, project, monkeypatch):
    # lobster-trace: TRLC_GUI.Search
    # The selection events the rebuild and select() fire end at
    # show_record()'s first check.
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.show_record("Values.Base")
    settle(app.root)
    shown = []
    monkeypatch.setattr(app.details, "show", lambda *args: shown.append(args))
    for text in ("level", "level.high", "level.low", ""):
        type_search(app, text)
    assert shown == []
    assert app.record_tree.selected() == "Values.Base"


def test_the_same_matches_do_not_rebuild_the_list(app, project,
                                                  monkeypatch):
    # lobster-trace: TRLC_GUI.Search
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.search.set_text("level.h")
    rebuilt = []
    monkeypatch.setattr(app.record_tree, "show",
                        lambda *args: rebuilt.append(args))
    app.search.set_text("level.hi")
    assert rebuilt == []
    app.search.set_text("level")
    assert len(rebuilt) == 1
    # A reload is listed again, though it is equal to the project shown.
    reloaded = Project(app.project.directory, app.project.records,
                       app.project.diagnostics, app.project.stamps,
                       app.project.checks, app.project.checks_skipped_by)
    assert reloaded == app.project
    app.swap_in(reloaded)
    assert len(rebuilt) == 2


def select_diagnostic(app, line):
    """Select the diagnostic on line, as a click or arrow key would."""
    tree = app.diagnostics.tree
    row = next(row for row in tree.get_children("")
               if tree.set(row, "line") == str(line))
    tree.focus_force()
    tree.focus(row)
    tree.selection_set(row)
    settle(app.root)


def test_selecting_a_diagnostic_shows_its_record(app, project):
    # lobster-trace: TRLC_GUI.Jump_To_Diagnostic
    app.swap_in(ProjectLoader().load(project("check_results")))
    select_diagnostic(app, 12)
    assert details_title(app) == "Checked.Large"
    assert app.record_tree.selected() == "Checked.Large"
    # The diagnostics keep the focus, so the arrow keys move on.
    assert app.root.focus_get() is app.diagnostics.tree
    select_diagnostic(app, 8)
    assert details_title(app) == "Checked.Negative"


def test_a_jump_clears_the_search_only_if_it_hides_the_record(app,
                                                             project):
    # lobster-trace: TRLC_GUI.Jump_To_Diagnostic
    # State diagram 3: Filtering -> NoFilter on a jump to a hidden record.
    app.swap_in(ProjectLoader().load(project("check_results")))
    app.search.set_text("checked.large")
    select_diagnostic(app, 12)
    assert app.search.text() == "checked.large"
    select_diagnostic(app, 8)
    assert app.search.text() == ""
    assert app.record_tree.selected() == "Checked.Negative"
    assert details_title(app) == "Checked.Negative"


def test_a_diagnostic_of_no_record_leaves_the_selection(app, project):
    # lobster-trace: TRLC_GUI.Jump_To_Diagnostic
    app.swap_in(ProjectLoader().load(project("parse_errors")))
    app.search.set_text("broken.bad")
    select_diagnostic(app, 9)
    select_diagnostic(app, 15)  # the section header: no record
    # Called directly too: Tk only prints an error raised in a handler.
    app.on_diagnostic_selected(app.project.unattached()[0])
    assert details_title(app) == "Broken.Bad"
    assert app.record_tree.selected() == "Broken.Bad"
    assert app.search.text() == "broken.bad"


CLICK_TIMES = itertools.count(1_000_000, 1000)


def click_link(app, target):
    """Click the first link to target in the details, as the mouse would."""
    text = app.details.text
    tag = next(tag for tag, fqn in app.details.links if fqn == target)
    text.see(f"{tag}.first")
    settle(app.root)
    x, y, width, height = text.bbox(f"{tag}.first")
    x, y = x + width // 2, y + height // 2
    # Tk finds the tags under the mouse from where it last moved to. Each
    # click a second after the last, so Tk never sees a double click.
    time = next(CLICK_TIMES)
    text.event_generate("<Motion>", x=x, y=y)
    text.event_generate("<Button-1>", x=x, y=y, time=time)
    text.event_generate("<ButtonRelease-1>", x=x, y=y, time=time + 5)
    settle(app.root)


def test_clicking_a_link_shows_and_selects_its_record(app, project):
    # lobster-trace: TRLC_GUI.Follow_References
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.record_tree.tree.selection_set("Values.Every")
    settle(app.root)
    click_link(app, "Values.Other")
    assert details_title(app) == "Values.Other"
    assert app.current == "Values.Other"
    assert app.record_tree.selected() == "Values.Other"
    # The new record's links replace the old ones: Other has none.
    assert app.details.links == []


def test_following_a_link_clears_the_search_only_if_it_hides_the_record(
        app, project):
    # lobster-trace: TRLC_GUI.Follow_References
    # State diagram 3: Filtering -> NoFilter on following a link to a
    # record the search hides; a search that lists it is kept.
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    type_search(app, "values.")
    app.show_record("Values.Every")
    click_link(app, "Values.Base")
    assert app.search.text() == "values."
    assert app.record_tree.selected() == "Values.Base"
    app.show_record("Values.Every")
    type_search(app, "level.high")
    assert app.record_tree.selected() == "Values.Every"
    click_link(app, "Values.Other")
    assert app.search.text() == ""
    assert app.record_tree.selected() == "Values.Other"
    assert details_title(app) == "Values.Other"


def test_following_a_link_from_a_hidden_record_selects_the_target(
        app, project):
    # lobster-trace: TRLC_GUI.Follow_References
    # State diagram 3: Hidden -> Selected by following a link.
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.show_record("Values.Every")
    type_search(app, "level.low")
    assert app.record_tree.selected() is None
    click_link(app, "Values.Base")
    assert app.search.text() == "level.low"
    assert app.record_tree.selected() == "Values.Base"
    assert details_title(app) == "Values.Base"


def test_an_unresolved_reference_cannot_be_followed(app, project):
    # lobster-trace: TRLC_GUI.Unresolved_References
    # Sequence diagram 4: marked, and a click on it changes nothing.
    app.swap_in(ProjectLoader().load(project("unresolved")))
    app.record_tree.tree.selection_set("Gaps.Pointer")
    settle(app.root)
    text = app.details.text
    # The parent field's name, not the same name in the markup above it.
    start = text.index(text.search("parent: ", "1.0") + " + 8c")
    assert text.get(start, f"{start} lineend") == (
        "Gaps.Missing (unresolved)")
    assert "unresolved" in text.tag_names(start)
    text.see(start)
    settle(app.root)
    x, y, width, height = text.bbox(start)
    x, y = x + width // 2, y + height // 2
    time = next(CLICK_TIMES)
    text.event_generate("<Motion>", x=x, y=y)
    assert text.cget("cursor") != "hand2"
    text.event_generate("<Button-1>", x=x, y=y, time=time)
    text.event_generate("<ButtonRelease-1>", x=x, y=y, time=time + 5)
    settle(app.root)
    assert app.current == "Gaps.Pointer"
    assert details_title(app) == "Gaps.Pointer"
    assert app.record_tree.selected() == "Gaps.Pointer"


def click_row(app, row, element):
    """Click element, "text" or "indicator", of row in the record list, as
    the mouse would."""
    tree = app.record_tree.tree
    left, top, width, height = tree.bbox(row, "#0")
    y = top + height // 2
    x = next(x for x in range(left, left + width)
             if str(tree.identify_element(x, y)).endswith(element))
    # A second after the last click, as in click_link().
    time = next(CLICK_TIMES)
    tree.event_generate("<Motion>", x=x, y=y)
    tree.event_generate("<Button-1>", x=x, y=y, time=time)
    tree.event_generate("<ButtonRelease-1>", x=x, y=y, time=time + 5)
    settle(app.root)


@pytest.mark.parametrize("element, stays_open", [("text", True),
                                                 ("indicator", False)])
def test_clicking_a_group_row_clears_the_details(app, project, element,
                                                 stays_open):
    # lobster-trace: TRLC_GUI.Clear_Details_On_Group
    # The arrow closes the group and selects its row too.
    app.swap_in(ProjectLoader().load(project("sections")))
    tree = app.record_tree.tree
    app.show_record("Docs.Layers")
    settle(app.root)
    group = group_row(tree, "package")
    click_row(app, group, element)
    assert tree.tk.getboolean(tree.item(group, "open")) is stays_open
    assert tree.selection() == (group,)
    assert_cleared(app)


def test_the_arrow_keys_onto_a_group_row_clear_the_details(app, project):
    # lobster-trace: TRLC_GUI.Clear_Details_On_Group
    keyboard(app, project, "sections")
    app.show_record("Docs.Intro")
    press(app, "Tab")
    press(app, "Tab")
    tree = app.record_tree.tree
    assert app.root.focus_get() is tree
    package = tree.parent("Docs.Intro")
    press(app, "Up")
    assert tree.selection() == (package,)
    assert_cleared(app)
    press(app, "Down")
    assert details_title(app) == "Docs.Intro"
    assert app.record_tree.selected() == "Docs.Intro"


def test_selecting_a_group_row_drops_a_hidden_record(app, project):
    # lobster-trace: TRLC_GUI.Clear_Details_On_Group
    # State diagram 3: Hidden -> No record selected.
    app.swap_in(ProjectLoader().load(project("sections")))
    tree = app.record_tree.tree
    app.show_record("Docs.Layers")
    type_search(app, "outside")
    assert listed(app) == ["Docs.Intro"]
    assert details_title(app) == "Docs.Layers"
    package = tree.parent("Docs.Intro")
    tree.selection_set(package)
    settle(app.root)
    assert tree.selection() == (package,)
    assert_cleared(app)
    type_search(app, "")
    assert tree.selection() == ()
    assert_cleared(app)


def test_after_a_group_row_no_search_or_reload_brings_the_record_back(
        app, project):
    # lobster-trace: TRLC_GUI.Clear_Details_On_Group
    # State diagram 3: Selected -> No record selected, which stays.
    sections = project("sections")
    app.swap_in(ProjectLoader().load(sections))
    tree = app.record_tree.tree
    app.show_record("Docs.Layers")
    settle(app.root)
    group = group_row(tree, "section")
    tree.selection_set(group)
    settle(app.root)
    assert tree.selection() == (group,)
    assert_cleared(app)
    for text in ("layers", ""):
        type_search(app, text)
        assert "Docs.Layers" in listed(app)
        assert tree.selection() == ()
        assert_cleared(app)
    app.swap_in(ProjectLoader().load(sections))
    settle(app.root)
    assert tree.selection() == ()
    assert_cleared(app)


def test_a_jump_after_a_group_row_shows_the_record_again(app, project):
    # lobster-trace: TRLC_GUI.Clear_Details_On_Group
    app.swap_in(ProjectLoader().load(project("check_results")))
    tree = app.record_tree.tree
    select_diagnostic(app, 12)
    assert details_title(app) == "Checked.Large"
    package = tree.get_children("")[0]
    tree.selection_set(package)
    settle(app.root)
    assert tree.selection() == (package,)
    assert_cleared(app)
    # The same diagnostic again, its row still selected.
    select_diagnostic(app, 12)
    assert details_title(app) == "Checked.Large"
    assert app.record_tree.selected() == "Checked.Large"


def test_a_record_hidden_without_clearing_has_no_row_selected(app,
                                                              project):
    # lobster-trace: TRLC_GUI.Search
    # show_record() from a reload keeps the search (activity diagram 5).
    app.swap_in(ProjectLoader().load(project("check_results")))
    app.search.set_text("checked.large")
    app.show_record("Checked.Fine")
    assert app.search.text() == "checked.large"
    assert app.record_tree.selected() is None
    assert details_title(app) == "Checked.Fine"


def test_a_jump_to_the_shown_record_clears_the_search_hiding_it(app,
                                                                project):
    # lobster-trace: TRLC_GUI.Jump_To_Diagnostic
    # Hidden -> Selected and Filtering -> NoFilter, for the record shown.
    app.swap_in(ProjectLoader().load(project("check_results")))
    select_diagnostic(app, 12)
    app.search.set_text("checked.negative")
    assert app.record_tree.selected() is None
    shown = []
    real = app.details.show
    app.details.show = lambda *args: (shown.append(args), real(*args))
    # Another row first, so selecting line 12 is a new selection.
    app.diagnostics.tree.selection_set(())
    select_diagnostic(app, 12)
    assert app.search.text() == ""
    assert app.record_tree.selected() == "Checked.Large"
    assert details_title(app) == "Checked.Large"
    assert shown == []  # the record shown isn't shown again


def test_arrow_keys_through_explanation_rows_keep_the_record(app, tmp_path):
    # lobster-trace: TRLC_GUI.Jump_To_Diagnostic
    from trlc_gui.model.project import Diagnostic, DiagnosticKind, Record
    record = Record("P.A", "A", "T", "P", (), str(tmp_path / "a.trlc"), 1)
    other = Record("P.B", "B", "T", "P", (), str(tmp_path / "a.trlc"), 5)
    project = Project(tmp_path, {"P.A": record, "P.B": other}, (
        Diagnostic(record.file, 1, DiagnosticKind.WARNING, "one",
                   explanation="first\nsecond", record="P.A"),
        Diagnostic(record.file, 5, DiagnosticKind.ERROR, "two",
                   record="P.B"),
    ), {}, ChecksStatus.COMPLETE, None)
    app.swap_in(project)
    select_diagnostic(app, 1)
    tree = app.diagnostics.tree
    shown = []
    real = app.details.show
    app.details.show = lambda *args: (shown.append(args), real(*args))
    for _ in range(2):  # down through the two explanation rows
        tree.event_generate("<Down>")
        settle(app.root)
        assert details_title(app) == "P.A"
    assert tree.parent(tree.selection()[0]) != ""
    tree.event_generate("<Down>")
    settle(app.root)
    assert details_title(app) == "P.B"
    assert len(shown) == 1


def test_a_project_whose_checks_did_not_run_says_so(app, project):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    # model_error: the banner names the error, above the panes, until a
    # project whose checks ran.
    app.swap_in(ProjectLoader().load(project("model_error")))
    settle(app.root)
    banner = app.checks_banner
    assert banner.frame.winfo_ismapped()
    assert banner.frame.winfo_toplevel() is app.root
    assert banner.label.cget("text") == (
        "Checks were not run, because of this error: "
        "model.rsl:4: unknown symbol Integr")
    assert banner.frame.winfo_rooty() < app.list_area.winfo_rooty()
    app.swap_in(ProjectLoader().load(project("minimal")))
    settle(app.root)
    assert not banner.frame.winfo_ismapped()


def test_all_three_fit_at_the_smallest_size_with_the_checks_banner(
        app, project):
    # lobster-trace: TRLC_GUI.One_Window
    app.swap_in(ProjectLoader().load(project("model_error")))
    shrink_to_minimum(app)
    assert app.checks_banner.frame.winfo_ismapped()
    assert_all_three_visible(app)


def test_clicking_the_checks_banner_shows_its_error(app, project):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    # The full message is in the diagnostics: the click selects it there.
    app.swap_in(ProjectLoader().load(project("parse_errors")))
    settle(app.root)
    label = app.checks_banner.label
    label.event_generate("<Button-1>", x=2, y=2)
    settle(app.root)
    tree = app.diagnostics.tree
    [row] = tree.selection()
    assert app.diagnostics.rows[row] is app.project.checks_skipped_by
    assert app.root.focus_get() is tree
    # It belongs to Broken.Bad, which the jump shows.
    assert details_title(app) == "Broken.Bad"


def test_the_banners_error_is_found_among_the_others(app, tmp_path):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    from trlc_gui.model.project import Diagnostic, DiagnosticKind
    first = Diagnostic(str(tmp_path / "a.trlc"), 1, DiagnosticKind.WARNING,
                       "first")
    cause = Diagnostic(str(tmp_path / "a.trlc"), 2, DiagnosticKind.ERROR,
                       "the cause")
    app.swap_in(Project(tmp_path, {}, (first, cause), {},
                        ChecksStatus.NOT_RUN, cause))
    app.show_checks_cause()
    [row] = app.diagnostics.tree.selection()
    assert app.diagnostics.rows[row] is cause


def test_a_reload_keeps_the_search_and_the_selected_record(edited):
    # lobster-trace: TRLC_GUI.Keep_State_On_Reload
    # The details show the record as the reload read it, its row
    # selected, and the search text and filter stay.
    type_search(edited, "refers")
    edited.show_record("Minimal.Child")
    settle(edited.root)
    before = edit(edited.project.directory, "refers to its parent",
                  "refers to its parent, edited")
    reload_edited(edited, before)
    assert edited.search.text() == "refers"
    assert listed(edited) == ["Minimal.Child"]
    assert edited.current == "Minimal.Child"
    assert edited.record_tree.selected() == "Minimal.Child"
    assert details_title(edited) == "Minimal.Child"
    assert "refers to its parent, edited" in details_text(edited)


def test_a_reload_redraws_a_reference_that_resolves_or_not(edited):
    # lobster-trace: TRLC_GUI.Unresolved_References
    # lobster-trace: TRLC_GUI.Keep_State_On_Reload
    # The record kept by a reload is shown as the new project has it: a
    # stale mark, or a link to nowhere, would be wrong.
    edited.show_record("Minimal.Child")
    settle(edited.root)
    assert [target for _, target in edited.details.links] == [
        "Minimal.Parent"]
    before = edit(edited.project.directory, "parent      = Parent",
                  "parent      = Nowhere")
    reload_edited(edited, before)
    assert edited.current == "Minimal.Child"
    assert "Minimal.Nowhere (unresolved)" in details_text(edited)
    assert edited.details.links == []
    before = edit(edited.project.directory, "parent      = Nowhere",
                  "parent      = Parent")
    reload_edited(edited, before)
    assert "(unresolved)" not in details_text(edited)
    assert [target for _, target in edited.details.links] == [
        "Minimal.Parent"]


def test_a_reload_without_the_record_clears_the_details(edited):
    # lobster-trace: TRLC_GUI.Keep_State_On_Reload
    # State diagram 3: Selected -> No selection.
    edited.show_record("Minimal.Child")
    settle(edited.root)
    before = edit(edited.project.directory, "Requirement Child {",
                  "Requirement Sibling {")
    reload_edited(edited, before)
    assert "Minimal.Child" not in edited.project.records
    assert edited.current is None and details_text(edited) == ""
    assert edited.record_tree.selected() is None


def test_a_record_the_search_now_hides_stays_in_the_details(edited):
    # lobster-trace: TRLC_GUI.Keep_State_On_Reload
    # State diagram 3: Selected -> Hidden by a reload; the search shows
    # it again later.
    type_search(edited, "refers")
    edited.show_record("Minimal.Child")
    settle(edited.root)
    assert edited.record_tree.selected() == "Minimal.Child"
    before = edit(edited.project.directory, "refers to its parent",
                  "names its parent")
    reload_edited(edited, before)
    assert edited.search.text() == "refers"
    assert listed(edited) == []
    assert edited.current == "Minimal.Child"
    assert edited.record_tree.selected() is None
    assert "names its parent" in details_text(edited)
    type_search(edited, "names")
    assert edited.record_tree.selected() == "Minimal.Child"


def test_a_hidden_record_that_a_reload_lists_again_is_selected(edited):
    # lobster-trace: TRLC_GUI.Keep_State_On_Reload
    # State diagram 3: Hidden -> Selected, by an edit that makes it match.
    edited.show_record("Minimal.Child")
    type_search(edited, "sibling")
    assert edited.record_tree.selected() is None
    before = edit(edited.project.directory, "refers to its parent",
                  "refers to its sibling")
    reload_edited(edited, before)
    assert listed(edited) == ["Minimal.Child"]
    assert edited.record_tree.selected() == "Minimal.Child"
    assert details_title(edited) == "Minimal.Child"


def test_the_state_is_read_when_the_reload_arrives(opened):
    # lobster-trace: TRLC_GUI.Keep_State_On_Reload
    # Not when it starts: what the user selects and types during the
    # load is kept.
    opened.show_record("Minimal.Parent")
    reloaded = ProjectLoader().load(opened.project.directory)
    loader = scripted(opened, project=reloaded, hold=True)
    opened.reload()
    settle(opened.root)
    type_search(opened, "child")
    opened.show_record("Minimal.Child")
    settle(opened.root)
    loader.release()
    wait_for_load(opened)
    settle(opened.root)
    assert opened.project is reloaded
    assert opened.search.text() == "child"
    assert listed(opened) == ["Minimal.Child"]
    assert opened.current == "Minimal.Child"
    assert opened.record_tree.selected() == "Minimal.Child"


def test_a_reload_with_nothing_selected_selects_nothing(opened):
    # lobster-trace: TRLC_GUI.Keep_State_On_Reload
    opened.reload()
    wait_for_load(opened)
    settle(opened.root)
    assert opened.current is None and details_text(opened) == ""
    assert opened.record_tree.selected() is None


def test_a_reload_shows_the_kept_record_once(opened, monkeypatch):
    # lobster-trace: TRLC_GUI.Keep_State_On_Reload
    # From the new project, and the selection events that follow end at
    # show_record()'s first check.
    opened.show_record("Minimal.Child")
    settle(opened.root)
    shown = []
    real = opened.details.show
    monkeypatch.setattr(opened.details, "show",
                        lambda *args: (shown.append(args), real(*args)))
    opened.reload()
    wait_for_load(opened)
    settle(opened.root)
    assert [record for record, directory in shown] == [
        opened.project.records["Minimal.Child"]]


def test_a_hidden_record_the_reload_deletes_clears_the_details(edited):
    # lobster-trace: TRLC_GUI.Keep_State_On_Reload
    # State diagram 3: Hidden -> No selection.
    edited.show_record("Minimal.Child")
    type_search(edited, "parent requirement")
    assert edited.record_tree.selected() is None
    before = edit(edited.project.directory, "Requirement Child {",
                  "Requirement Sibling {")
    reload_edited(edited, before)
    assert edited.current is None and details_text(edited) == ""
    assert edited.record_tree.selected() is None
    assert edited.search.text() == "parent requirement"


def test_a_view_failing_in_a_reload_leaves_no_record_shown(opened,
                                                           monkeypatch):
    # lobster-trace: TRLC_GUI.Keep_State_On_Reload
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    # The details never show a record that current doesn't name.
    reported = []
    monkeypatch.setattr(opened.root, "report_callback_exception",
                        lambda *exc: reported.append(exc[1]))
    opened.show_record("Minimal.Child")
    settle(opened.root)

    def broken(*args):
        raise RuntimeError("view broke")

    monkeypatch.setattr(opened.diagnostics, "show", broken)
    reloaded = ProjectLoader().load(opened.project.directory)
    scripted(opened, project=reloaded)
    opened.reload()
    wait_for_load(opened)
    assert [str(error) for error in reported] == ["view broke"]
    assert opened.project is reloaded
    assert opened.watcher.watched[-1] == (reloaded.directory,
                                          dict(reloaded.stamps))
    assert opened.current is None and details_text(opened) == ""
    assert opened.status.text() == (
        "Loading failed, see the terminal: RuntimeError: view broke")


def test_the_names_keep_room_at_the_first_window_size(tk_root):
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    # lobster-trace: TRLC_GUI.One_Window
    # The longest texts there are, in both columns, in the list the App
    # lays out at DEFAULT_SIZE.
    app = App(tk_root, FakeLoader(), FakeWatcher())
    record = Record("P.A", "A", "T" * 80, "P", (), "/p/a.trlc", 1,
                    checks_stopped=True)
    app.swap_in(Project(Path("/p"), {"P.A": record},
                        [Diagnostic("/p/a.trlc", 1, kind, "m", record="P.A")
                         for kind in [DiagnosticKind.ERROR] * 120
                         + [DiagnosticKind.WARNING] * 300],
                        {}, ChecksStatus.COMPLETE, None))
    settle(tk_root)
    tree = app.record_tree.tree
    assert tree.column("type", "width") == TYPE_MAX_WIDTH
    assert tree.column("problems", "width") == PROBLEMS_MAX_WIDTH
    assert tree.column("#0", "width") > NAME_MIN_WIDTH
    # Every column is within the list, none running off its right edge.
    assert tree.xview() == (0.0, 1.0)


def press(app, keysym, state=0):
    """Press keysym in whichever widget has the focus, as the user would."""
    widget = app.root.focus_get()
    assert widget is not None, "nothing has the focus"
    widget.event_generate("<KeyPress>", keysym=keysym, state=state)
    settle(app.root)


def keyboard(app, project, name):
    """app showing project name, the window focused but no widget in it,
    as the user finds it before pressing Tab. Xvfb runs no window manager,
    and Tk sends key events only to a focused window."""
    app.swap_in(ProjectLoader().load(project(name)))
    app.root.focus_force()
    settle(app.root)
    assert app.root.focus_get() is app.root
    return app


def test_tab_reaches_every_area_and_each_link_in_order(app, project):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    keyboard(app, project, "all_value_kinds")
    app.show_record("Values.Every")
    stops = []
    for _ in range(4 + len(app.details.links)):
        press(app, "Tab")
        stops.append((app.root.focus_get(), app.details.current_link))
    details = app.details.text
    assert stops == (
        [(app.search.entry, None), (app.record_tree.tree, None),
         (details, None)]
        + [(details, index) for index in range(len(app.details.links))]
        + [(app.diagnostics.tree, None)])
    # And back: into the details, then to their last link.
    press(app, "Tab", state=0x1)
    assert (app.root.focus_get(), app.details.current_link) == (
        details, None)
    press(app, "Tab", state=0x1)
    assert (app.root.focus_get(), app.details.current_link) == (
        details, len(app.details.links) - 1)


def test_arrow_keys_move_through_the_list_once_tabbed_into(app, project):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # ttk ignores the arrow keys in a Treeview with no focus row.
    keyboard(app, project, "all_value_kinds")
    press(app, "Tab")
    press(app, "Tab")
    assert app.root.focus_get() is app.record_tree.tree
    press(app, "Down")  # from the package row to its first record
    assert details_title(app) == "Values.Base"
    press(app, "Down")
    assert details_title(app) == "Values.Every"
    assert app.record_tree.selected() == "Values.Every"


def test_arrow_keys_go_on_from_the_record_shown(app, project):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # A record shown by a jump or a link: the arrows go on from its row.
    keyboard(app, project, "all_value_kinds")
    app.show_record("Values.Other")
    app.record_tree.tree.focus_set()
    settle(app.root)
    press(app, "Up")
    assert details_title(app) == "Values.Every"


def test_arrow_keys_still_work_after_a_rebuild_with_nothing_shown(
        app, project):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # The rows the arrows went on from are gone: the first row is the
    # focus row now.
    keyboard(app, project, "all_value_kinds")
    app.record_tree.tree.focus_set()
    settle(app.root)
    type_search(app, "level.low")
    app.record_tree.tree.focus_set()
    settle(app.root)
    press(app, "Down")
    assert details_title(app) == "Values.Base"


def test_arrow_keys_still_work_after_a_reload_rebuilds_the_list(app,
                                                                project):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    keyboard(app, project, "all_value_kinds")
    app.show_record("Values.Base")
    app.record_tree.tree.focus_set()
    settle(app.root)
    app.swap_in(ProjectLoader().load(app.project.directory))
    settle(app.root)
    press(app, "Down")
    assert details_title(app) == "Values.Every"


def test_arrow_keys_move_through_the_diagnostics_once_tabbed_into(
        app, project):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    keyboard(app, project, "check_results")
    tree = app.diagnostics.tree
    press(app, "Tab", state=0x1)  # backwards from the top: the last area
    assert app.root.focus_get() is tree
    # Tabbing in selects nothing, so the details don't change. The first
    # arrow key selects the first diagnostic, the focus row, rather than
    # moving past it; the next moves on.
    assert tree.selection() == () and details_title(app) == ""
    rows = tree.get_children("")
    press(app, "Down")
    assert tree.selection() == (rows[0],)
    assert details_title(app) == app.project.diagnostics[0].record
    press(app, "Down")
    assert tree.selection() == (rows[1],)
    press(app, "Up")
    assert tree.selection() == (rows[0],)
    assert app.root.focus_get() is tree


def test_enter_follows_a_link_and_tab_goes_on_in_the_new_record(app,
                                                                project):
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # lobster-trace: TRLC_GUI.Follow_References
    # Activity diagram 5: the details keep the focus. The search that
    # hides the target is cleared, as for a click.
    keyboard(app, project, "all_value_kinds")
    type_search(app, "level.high")
    app.show_record("Values.Every")
    app.details.text.focus_set()
    settle(app.root)
    press(app, "Tab")
    press(app, "Tab")  # [[Values.Other]] in the markup
    press(app, "Return")
    assert details_title(app) == "Values.Other"
    assert app.search.text() == ""
    assert app.record_tree.selected() == "Values.Other"
    assert app.root.focus_get() is app.details.text
    app.show_record("Values.Derived")
    press(app, "Tab")
    assert app.details.current_link == 0


@pytest.mark.parametrize("keysym, state", [("F10", 0), ("f", 0x8)])
def test_f10_and_alt_f_reach_the_file_menu(app, keysym, state):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # Tk's standard menu keys: F10 makes File the active entry of the
    # menu bar, Alt+F, by File's underline, also opens it. From there the
    # arrow keys and Enter choose Open… or Reload.
    app.root.focus_force()
    app.search.entry.focus_force()
    settle(app.root)
    bar = app.root.nametowidget(app.root["menu"])
    assert bar.entrycget(0, "label") == "File"
    assert bar.entrycget(0, "underline") == 0
    entries = [index for index in range(app.file_menu.index("end") + 1)
               if app.file_menu.type(index) == "command"]
    assert [app.file_menu.entrycget(index, "label") for index in entries] == [
        "Open…", "Reload", "Quit"]
    assert [app.file_menu.entrycget(index, "underline")
            for index in entries] == [0, 0, 0]
    press(app, keysym, state)
    clone = app.root.tk.eval("set tk::Priv(window)")
    try:
        assert app.root.tk.call(clone, "index", "active") == 0
        if keysym == "f":
            menu = app.root.tk.eval("set tk::Priv(activeMenu)")
            assert app.root.tk.call(menu, "entrycget", 0, "-label") == (
                "Open…")
            assert app.root.tk.call("winfo", "ismapped", menu)
    finally:
        app.root.tk.call("tk::MenuUnpost", "")
        settle(app.root)


def test_tab_reaches_the_show_error_button_and_space_presses_it(app,
                                                                project):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # The keyboard's way to what a click on the ChecksBanner does.
    keyboard(app, project, "parse_errors")
    button = app.checks_banner.button
    assert app.diagnostics.tree.tk_focusNext() is button
    app.diagnostics.tree.focus_set()
    settle(app.root)
    press(app, "Tab")
    assert app.root.focus_get() is button
    press(app, "space")
    tree = app.diagnostics.tree
    [row] = tree.selection()
    assert app.diagnostics.rows[row] is app.project.checks_skipped_by
    assert app.root.focus_get() is tree


def test_the_file_menu_keeps_the_current_link(app, project):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # The menu takes the focus while it is open and gives it back: the
    # link Tab moved to stays current.
    keyboard(app, project, "all_value_kinds")
    app.show_record("Values.Every")
    app.details.text.focus_set()
    settle(app.root)
    press(app, "Tab")
    press(app, "Tab")
    press(app, "F10")
    app.root.tk.call("tk::MenuUnpost", "")
    settle(app.root)
    assert app.details.current_link == 1
    assert app.root.focus_get() is app.details.text


def test_alt_f_then_o_chooses_a_directory(app, monkeypatch):
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # A function reached from the keyboard alone, through the menu.
    chosen = []
    monkeypatch.setattr(app, "choose_directory", lambda: chosen.append(1))
    app.file_menu.entryconfigure(0, command=app.choose_directory)
    app.root.focus_force()
    app.search.entry.focus_force()
    settle(app.root)
    press(app, "f", 0x8)
    menu = app.root.tk.eval("set tk::Priv(activeMenu)")
    app.root.tk.call("event", "generate", menu, "<KeyPress>", "-keysym", "o")
    settle(app.root)
    app.root.tk.call("tk::MenuUnpost", "")
    settle(app.root)
    assert chosen == [1]


# Where the focus can be when a shortcut is pressed: every area.
AREAS = {
    "search": lambda app: app.search.entry,
    "list": lambda app: app.record_tree.tree,
    "details": lambda app: app.details.text,
    "diagnostics": lambda app: app.diagnostics.tree,
}
CONTROL, LOCK = 0x4, 0x2


def focus_in(app, area):
    """Give area the focus, the window first, as the user's click would."""
    app.root.focus_force()
    settle(app.root)
    widget = AREAS[area](app)
    widget.focus_force()
    settle(app.root)
    assert app.root.focus_get() is widget
    return widget


def letter(app, char, caps):
    """Ctrl+char, with Caps Lock on or off, as X11 sends it."""
    press(app, char.upper() if caps else char,
          CONTROL | (LOCK if caps else 0))


@pytest.mark.parametrize("caps", [False, True])
@pytest.mark.parametrize("area", AREAS)
def test_ctrl_f_focuses_the_search_with_its_text_selected(app, project,
                                                         area, caps):
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.search.set_text("level")
    focus_in(app, area)
    letter(app, "f", caps)
    entry = app.search.entry
    assert app.root.focus_get() is entry
    assert entry.selection_present()
    assert entry.selection_get() == "level"
    # Selected, so typing replaces it.
    press(app, "x")
    assert app.search.text() == "x"


@pytest.mark.parametrize("area", AREAS)
def test_escape_clears_the_search_wherever_the_focus_is(app, project, area):
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    # State diagram 3: Filtering -> NoFilter on Escape.
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    type_search(app, "level.high")
    widget = focus_in(app, area)
    press(app, "Escape")
    assert app.search.text() == ""
    assert len(listed(app)) == 4
    # The focus stays where it was.
    assert app.root.focus_get() is widget


def test_escape_with_no_search_changes_nothing(app, project, monkeypatch):
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.show_record("Values.Every")
    focus_in(app, "list")
    rebuilt = []
    monkeypatch.setattr(app.record_tree, "show",
                        lambda *args: rebuilt.append(args))
    monkeypatch.setattr(app.search, "clear", lambda: rebuilt.append("clear"))
    press(app, "Escape")
    assert rebuilt == []
    assert app.record_tree.selected() == "Values.Every"


def test_escape_closing_the_menu_keeps_the_search(app, project):
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    # The menu's own Escape closes it. A menu's bindtags don't include the
    # window, so this passes by construction today: it guards against
    # Escape ever being bound on "all".
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    type_search(app, "level.high")
    focus_in(app, "list")
    press(app, "F10")
    menu = app.root.tk.eval("set tk::Priv(window)")
    try:
        app.root.tk.call("event", "generate", menu, "<KeyPress>",
                         "-keysym", "Escape")
        settle(app.root)
        assert app.search.text() == "level.high"
    finally:
        app.root.tk.call("tk::MenuUnpost", "")
        settle(app.root)


@pytest.mark.parametrize("caps", [False, True])
@pytest.mark.parametrize("area", AREAS)
def test_ctrl_o_and_f5_work_wherever_the_focus_is(opened, dialog, area,
                                                  caps):
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    loads = []
    real = opened.load
    opened.load = lambda directory: (loads.append(directory),
                                     real(directory))
    focus_in(opened, area)
    letter(opened, "o", caps)
    assert len(dialog.asked) == 1
    press(opened, "F5", LOCK if caps else 0)
    wait_for_load(opened)
    assert loads == [opened.project.directory]


@pytest.mark.parametrize("caps", [False, True])
@pytest.mark.parametrize("area", AREAS)
def test_ctrl_q_closes_the_window(app, project, area, caps):
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    app.swap_in(ProjectLoader().load(project("minimal")))
    widget = focus_in(app, area)
    # Not letter(): it runs the window on afterwards, which is gone.
    widget.event_generate("<KeyPress>", keysym="Q" if caps else "q",
                          state=CONTROL | (LOCK if caps else 0))
    with pytest.raises(tkinter.TclError):
        app.root.winfo_exists()


def test_ctrl_q_closes_the_window_while_a_load_runs(opened, project):
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    # State diagram 1: Ctrl+Q in every state; the load's thread is a
    # daemon, so it doesn't hold the process open.
    loader = scripted(opened, project=opened.project, hold=True)
    directory = opened.project.directory
    opened.load(directory)
    assert loader.event(loader.started, directory).wait(5)
    focus_in(opened, "details").event_generate("<KeyPress>", keysym="q",
                                               state=CONTROL)
    with pytest.raises(tkinter.TclError):
        opened.root.winfo_exists()
    loads = [thread for thread in threading.enumerate()
             if thread.name.startswith("load-") and thread.is_alive()]
    assert loads and all(thread.daemon for thread in loads)
    loader.release()  # so the thread ends with this test


def test_escape_on_the_reload_button_clears_the_search_not_the_banner(
        tk_root, project):
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    # The banner's button is in the tab order too; Escape there clears
    # the search, and the banner, which can't be dismissed, stays.
    app = stale_app(tk_root)
    answer(app, True)
    type_search(app, "x")
    button = app.stale_banner.button
    app.root.focus_force()
    settle(app.root)
    button.focus_force()
    settle(app.root)
    press(app, "Escape")
    assert app.search.text() == ""
    assert banner_shown(app)
    assert app.root.focus_get() is button


def test_file_quit_closes_the_window(app):
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    assert app.file_menu.entrycget("Quit", "accelerator") == "Ctrl+Q"
    app.file_menu.invoke("Quit")
    with pytest.raises(tkinter.TclError):
        app.root.winfo_exists()


def test_closing_the_window_quits_the_same_way(app):
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    # One way out: whatever quit() does, closing the window does too.
    command = app.root.protocol("WM_DELETE_WINDOW")
    assert command
    app.root.tk.call(command)
    with pytest.raises(tkinter.TclError):
        app.root.winfo_exists()


# Zoom_Text: the zoom keys, the View menu, and the window around the text.

SHIFT = 0x1
NUM_LOCK = 0x10
STEPS = TextSize.STEPS


@pytest.fixture
def screen(app, monkeypatch):
    """Set the size Tk says the screen has, at first far larger than any
    text size needs: Xvfb's is 1280 x 1024."""
    def size(width=10_000, height=10_000):
        monkeypatch.setattr(app.root, "winfo_screenwidth", lambda: width)
        monkeypatch.setattr(app.root, "winfo_screenheight", lambda: height)
    size()
    return size


def zoom_to(app, factor):
    """Zoom, a step at a time, until the text is factor times its default
    size, and let the window settle."""
    while app.text_size.factor != factor:
        before = app.text_size.factor
        app.zoom(1 if factor > before else -1)
        assert app.text_size.factor != before, f"stopped at {before}"
    settle(app.root)


def font_sizes(app):
    return {name: tkinter.font.nametofont(name, root=app.root).cget("size")
            for name in tkinter.font.names(root=app.root)}


# Each zoom key as X11 sends it: what to generate, the keysym that must
# arrive, and the factor it gives from 1.25.
ZOOM_KEYS = [
    # + is Shift+= here: without Shift, Tk says "equal" for it.
    ({"keysym": "plus", "state": CONTROL | SHIFT}, "plus", 1.5),
    ({"keysym": "equal", "state": CONTROL}, "equal", 1.5),
    ({"keysym": "KP_Add", "state": CONTROL}, "KP_Add", 1.5),
    ({"keysym": "minus", "state": CONTROL}, "minus", 1.1),
    ({"keysym": "KP_Subtract", "state": CONTROL}, "KP_Subtract", 1.1),
    ({"keysym": "0", "state": CONTROL}, "0", 1),
    # The keypad's 0: one key, whose keysym Num Lock decides.
    ({"keycode": 90, "state": CONTROL | NUM_LOCK}, "KP_0", 1),
    ({"keycode": 90, "state": CONTROL}, "KP_Insert", 1),
]
# Tk 9 names these keys by their characters, where Tk 8.6 has words.
TK9_KEYSYMS = {"plus": "+", "equal": "=", "minus": "-"}


@pytest.mark.parametrize("area", AREAS)
def test_every_zoom_key_zooms_wherever_the_focus_is(app, project, area):
    # lobster-trace: TRLC_GUI.Zoom_Text
    app.swap_in(ProjectLoader().load(project("all_value_kinds")))
    app.search.set_text("level")
    widget = focus_in(app, area)
    arrived = []
    # Ahead of the widget's own tags, to see each key as Tk takes it.
    widget.bindtags(("Spy",) + widget.bindtags())
    widget.bind_class("Spy", "<KeyPress>", lambda event: arrived.append(
        (event.keysym, event.state)))
    for event, keysym, factor in ZOOM_KEYS:
        zoom_to(app, 1.25)
        arrived.clear()
        widget.event_generate("<KeyPress>", **event)
        settle(app.root)
        assert arrived in (
            [(keysym, event["state"])],
            [(TK9_KEYSYMS.get(keysym, keysym), event["state"])])
        assert app.text_size.factor == factor, keysym
        assert app.search.text() == "level", keysym
        assert app.root.focus_get() is widget


def test_every_area_keeps_its_scaled_minimum_at_every_step(app, project,
                                                           screen):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # lobster-trace: TRLC_GUI.One_Window
    app.swap_in(ProjectLoader().load(project("lint_issues")))
    app.stale_banner.show()
    app.checks_banner.show(ChecksStatus.NOT_RUN, None, Path("/p"))
    settle(app.root)
    for factor in STEPS:
        zoom_to(app, factor)
        shrink_to_minimum(app)
        assert_all_three_visible(app)
    # In a window with room to spare, a divider dragged to either end
    # stops at the scaled minimum too.
    for factor in (STEPS[-1], 2):
        zoom_to(app, factor)
        width, height = app.root.minsize()
        app.root.geometry(f"{width + 100}x{height + 100}")
        settle(app.root)
        for paned in (app.columns, app.panes):
            for to in (0, 10_000):
                paned.sashpos(0, to)
                paned.event_generate("<ButtonRelease-1>")
                settle(app.root)
                assert_all_three_visible(app)


@pytest.mark.parametrize("before, after", [(1, 1.1), (2.5, 3)])
def test_a_step_is_offered_only_where_the_window_fits_in_height(
        app, screen, before, after):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # Against the window as it really is at the larger size, both banners
    # and the menu bar included, give or take what the estimate from the
    # smaller one may be off.
    app.stale_banner.show()
    app.checks_banner.show(ChecksStatus.NOT_RUN, None, Path("/p"))
    zoom_to(app, after)
    shrink_to_minimum(app)
    # The copy of the menu bar that Tk shows, above the window's own top.
    bar, = [child for child in app.root.tk.splitlist(
        app.root.tk.call("winfo", "children", app.root))
        if str(child).startswith(".#")]
    menu = app.root.winfo_rooty() - int(
        app.root.tk.call("winfo", "rooty", bar))
    assert menu > 0
    need = app.root.winfo_height() + menu + SCREEN_MARGIN
    zoom_to(app, before)
    screen(height=need - 40)
    app.zoom(1)
    assert app.text_size.factor == before
    screen(height=need + 40)
    app.zoom(1)
    assert app.text_size.factor == after


def test_a_step_is_offered_only_where_the_window_fits_in_width(app, screen):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # At 1.1, two areas of 220 pixels and the divider's 16.
    screen(width=455)
    app.zoom(1)
    assert app.text_size.factor == 1
    screen(width=456)
    app.zoom(1)
    assert app.text_size.factor == 1.1


def zoom_key(app, keysym):
    press(app, keysym, CONTROL | (SHIFT if keysym == "plus" else 0))


def test_a_refused_step_and_both_ends_change_nothing(app, screen,
                                                     monkeypatch):
    # lobster-trace: TRLC_GUI.Zoom_Text
    focus_in(app, "search")
    sets = []
    real_set = app.text_size.set
    monkeypatch.setattr(app.text_size, "set", lambda factor: (
        sets.append(factor), real_set(factor)))

    def unchanged(keysym):
        before = (app.text_size.factor, font_sizes(app), app.root.minsize())
        sets.clear()
        zoom_key(app, keysym)
        assert sets == []
        assert (app.text_size.factor, font_sizes(app),
                app.root.minsize()) == before
        assert app.places is None and app.zoom_job is None

    screen(width=100, height=100)
    unchanged("plus")
    screen()
    zoom_to(app, STEPS[-1])
    unchanged("plus")
    zoom_to(app, STEPS[0])
    unchanged("minus")
    # On a screen that has become too small, the way back still works,
    # also the way up to the default.
    screen(width=100, height=100)
    zoom_key(app, "0")
    assert app.text_size.factor == 1
    screen()
    zoom_to(app, 2)
    screen(width=100, height=100)
    zoom_key(app, "minus")
    assert app.text_size.factor == 1.75
    zoom_key(app, "0")
    assert app.text_size.factor == 1


def test_the_view_menu_zooms_and_disables_what_has_no_step(app, screen):
    # lobster-trace: TRLC_GUI.Zoom_Text
    bar = app.root.nametowidget(app.root["menu"])
    assert bar.entrycget(1, "label") == "View"
    assert bar.entrycget(1, "underline") == 0
    assert app.root.nametowidget(bar.entrycget(1, "menu")) is app.view_menu
    menu = app.view_menu
    entries = range(menu.index("end") + 1)
    assert [(menu.entrycget(index, "label"),
             menu.entrycget(index, "accelerator"),
             menu.entrycget(index, "label")[menu.entrycget(index,
                                                           "underline")])
            for index in entries] == [
        ("Zoom In", "Ctrl++", "I"), ("Zoom Out", "Ctrl+-", "O"),
        ("Default Size", "Ctrl+0", "D")]

    def states():
        return [str(menu.entrycget(index, "state")) for index in entries]

    assert states() == ["normal", "normal", "normal"]
    menu.invoke("Zoom In")
    assert app.text_size.factor == 1.1
    menu.invoke("Zoom Out")
    menu.invoke("Zoom Out")
    assert app.text_size.factor == 0.9
    menu.invoke("Default Size")
    assert app.text_size.factor == 1
    zoom_to(app, STEPS[-1])
    assert states() == ["disabled", "normal", "normal"]
    zoom_to(app, STEPS[0])
    assert states() == ["normal", "disabled", "normal"]
    menu.invoke("Default Size")
    assert states() == ["normal", "normal", "normal"]


def menu_states(app):
    """The states of Zoom In, Zoom Out and Default Size."""
    return [str(app.view_menu.entrycget(label, "state"))
            for label in ("Zoom In", "Zoom Out", "Default Size")]


def test_zoom_in_is_disabled_at_the_screens_limit(app, screen):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # Room for 1.25, two areas of 250 pixels and the divider, but not 1.5.
    screen(width=520)
    app.view_menu.invoke("Zoom In")
    assert menu_states(app) == ["normal", "normal", "normal"]
    app.view_menu.invoke("Zoom In")
    assert app.text_size.factor == 1.25
    assert menu_states(app) == ["disabled", "normal", "normal"]
    focus_in(app, "search")
    zoom_key(app, "minus")
    assert menu_states(app) == ["normal", "normal", "normal"]


@pytest.mark.parametrize("width, height", [(455, 10_000), (10_000, 300)])
def test_zoom_in_starts_disabled_on_a_screen_too_small(tk_root, monkeypatch,
                                                       width, height):
    # lobster-trace: TRLC_GUI.Zoom_Text
    monkeypatch.setattr(tk_root, "winfo_screenwidth", lambda: width)
    monkeypatch.setattr(tk_root, "winfo_screenheight", lambda: height)
    app = App(tk_root, FakeLoader(), FakeWatcher())
    assert menu_states(app) == ["disabled", "normal", "normal"]


def test_alt_v_then_i_zooms_in(app):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    focus_in(app, "search")
    press(app, "v", 0x8)
    menu = app.root.tk.eval("set tk::Priv(activeMenu)")
    app.root.tk.call("event", "generate", menu, "<KeyPress>", "-keysym", "i")
    settle(app.root)
    app.root.tk.call("tk::MenuUnpost", "")
    settle(app.root)
    assert app.text_size.factor == 1.1


def test_a_window_below_the_new_minimum_grows_and_comes_back(app, screen):
    # lobster-trace: TRLC_GUI.Zoom_Text
    def size():
        return app.root.winfo_width(), app.root.winfo_height()

    app.root.geometry("500x450")
    settle(app.root)
    assert size() == (500, 450)
    focus_in(app, "search")
    zoom_to(app, 2)
    assert size() == app.root.minsize() and size()[0] > 500
    assert_all_three_visible(app)
    zoom_key(app, "0")
    assert size() == (500, 450)


def long_project(directory):
    """Write a project at directory with more records and diagnostics than
    any area holds, each record long, its links last: R40 and later fail a
    check each."""
    directory.mkdir()
    (directory / "model.rsl").write_text(
        "package Long\n"
        "type Item {\n"
        "  num  Integer\n"
        "  text String\n"
        "  links Item [0 .. *]\n"
        "}\n"
        "checks Item {\n"
        "  num != 0, warning \"zero\", num\n"
        "}\n")
    text = "\n".join(f"line {number} of a long text" for number in range(40))
    records = ["package Long"]
    for number in range(60):
        links = ", ".join(f"R{other:02}" for other in range(3)
                          if number > 2)
        records.append(f"Item R{number:02} {{\n"
                       f"  num = {int(number < 40)}\n"
                       f"  text = \'\'\'{text}\'\'\'\n"
                       f"  links = [{links}]\n"
                       "}")
    (directory / "records.trlc").write_text("\n".join(records) + "\n")
    return directory


def put_at_bottom(widget, index, root):
    """Scroll widget, a list or the details, so that index is in view with
    as little as can be below it: whatever grows pushes it out. index must
    be further down than the first page."""
    widget.see(index)
    root.update()
    for _ in range(1000):
        if not widget.bbox(index):
            break
        widget.yview_scroll(-1, "units")
        root.update()
    assert not widget.bbox(index), "too near the top"
    widget.yview_scroll(1, "units")
    root.update()
    assert widget.bbox(index)


@pytest.mark.parametrize("window", ["default", "smallest"])
def test_a_held_zoom_key_keeps_the_rows_and_link_in_view(
        app, screen, tmp_path, monkeypatch, window):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # The key repeats before Tk is idle, so finish_zoom() runs only once,
    # after the last step.
    app.swap_in(ProjectLoader().load(long_project(tmp_path / "long")))
    if window == "smallest":
        shrink_to_minimum(app)
    else:
        settle(app.root)
    details = focus_in(app, "details")
    rows = app.diagnostics.tree.get_children("")
    assert len(rows) == 20
    # A diagnostic low in its list, which shows its record.
    tree = app.diagnostics.tree
    row = rows[12]
    put_at_bottom(tree, row, app.root)
    tree.selection_set(row)
    settle(app.root)
    assert app.current == "Long.R52"
    put_at_bottom(app.record_tree.tree, app.current, app.root)
    app.details.next_link(-1)
    link = f"{app.details.links[app.details.current_link][0]}.first"
    put_at_bottom(details, link, app.root)

    finishes = []
    finish_zoom = app.finish_zoom
    monkeypatch.setattr(app, "finish_zoom", lambda: (
        finishes.append(1), finish_zoom()))

    def check(factor):
        assert app.text_size.factor == factor
        assert app.record_tree.tree.bbox("Long.R52"), "record"
        assert tree.bbox(row), "diagnostic"
        assert details.bbox(link), "link"

    for keysym, state, factor in (("plus", CONTROL | SHIFT, STEPS[-1]),
                                  ("minus", CONTROL, 1)):
        for _ in range(STEPS.index(STEPS[-1]) - STEPS.index(1)):
            details.event_generate("<KeyPress>", keysym=keysym, state=state)
        settle(app.root)
        # Once, after the last step, not between the steps.
        assert finishes == [1]
        finishes.clear()
        check(factor)


def scrolled_record(app, tmp_path):
    """app with a record shown, its details scrolled down."""
    app.swap_in(ProjectLoader().load(long_project(tmp_path / "long")))
    app.show_record("Long.R05")
    settle(app.root)
    app.details.text.yview("30.0")
    settle(app.root)
    assert app.details.text.index("@0,0") != "1.0"


def test_a_record_selected_before_finish_zoom_is_left_in_view(app, tmp_path):
    # lobster-trace: TRLC_GUI.Zoom_Text
    scrolled_record(app, tmp_path)
    app.zoom(1)
    app.record_tree.tree.selection_set("Long.R50")
    app.show_record("Long.R50")
    assert app.zoom_job is not None
    settle(app.root)
    assert app.current == "Long.R50"
    assert app.details.text.index("@0,0") == "1.0"
    assert app.record_tree.tree.bbox("Long.R50")


def test_a_link_tabbed_to_before_finish_zoom_is_left_in_view(app, tmp_path):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # lobster-trace: TRLC_GUI.Keyboard_Navigation
    # From the top, where the first link is far below.
    app.swap_in(ProjectLoader().load(long_project(tmp_path / "long")))
    app.show_record("Long.R05")
    settle(app.root)
    app.zoom(1)
    app.details.next_link(1)
    assert app.zoom_job is not None
    settle(app.root)
    tag, _ = app.details.links[app.details.current_link]
    assert app.details.text.bbox(f"{tag}.first")


def test_quitting_before_finish_zoom_leaves_nothing_to_run(app):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # lobster-trace: TRLC_GUI.Standard_Shortcuts
    # Tk would report a job left over as an error on stderr.
    tk_ = app.root.tk
    app.zoom(1)
    app.clamp_when_idle()
    assert app.zoom_job is not None and app.clamp_job is not None
    app.quit()
    assert tk_.splitlist(tk_.call("after", "info")) == ()


def test_finish_zoom_clamps_before_it_restores(app, monkeypatch):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # A divider moved after a row or link was brought into view could push
    # it out again. Xvfb doesn't show that, so the calls are noted.
    calls = []
    monkeypatch.setattr(app, "clamp_panes",
                        lambda event=None: calls.append("clamp"))
    for view in (app.record_tree, app.details, app.diagnostics):
        monkeypatch.setattr(view, "restore",
                            lambda place: calls.append("restore"))
    app.zoom(1)
    assert "restore" not in calls
    # Without the clamps of resizes that zoom() itself got through.
    calls.clear()
    app.root.update_idletasks()
    assert calls == ["clamp", "restore", "restore", "restore"]
    assert app.places is None and app.zoom_job is None


def test_a_reload_and_another_directory_keep_the_text_size(opened, project):
    # lobster-trace: TRLC_GUI.Zoom_Text
    opened.zoom(1)
    opened.zoom(1)
    settle(opened.root)
    sizes = font_sizes(opened)
    for load in (opened.reload,
                 lambda: opened.load(project("lint_issues"))):
        load()
        wait_for_load(opened)
        settle(opened.root)
        assert opened.text_size.factor == 1.25
        assert font_sizes(opened) == sizes
        # The new rows' columns are fitted at this size, not the default.
        for view in (opened.record_tree, opened.diagnostics):
            assert view.factor == 1.25
