"""App: the one main window (One_Window), and the record list in it
(Record_List). Test plan, section 4.3. Needs a display: see tk_root."""

import tkinter
import tkinter.ttk as ttk

import pytest

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.ui.app import (MIN_DETAILS_WIDTH, MIN_DIAGNOSTICS_HEIGHT,
                             MIN_LIST_WIDTH, MIN_ROW_HEIGHT, App, clamp)


class FakeLoader:
    """Stands in for BackgroundLoader (test plan, decision 6)."""


class FakeWatcher:
    """Stands in for FileWatcher (test plan, decision 6)."""


def settle(root):
    # Geometry changes, <Configure> and the idle clamp each take a pass.
    for _ in range(5):
        root.update()


@pytest.fixture
def app(tk_root):
    app = App(tk_root, FakeLoader(), FakeWatcher())
    settle(tk_root)
    return app


def assert_all_three_visible(app):
    """The record list, details and diagnostics areas are all shown in the
    one window, each at least its minimum size, laid out as designed."""
    root = app.root
    areas = {"list": app.list_area, "details": app.details_area,
             "diagnostics": app.diagnostics_area}
    for name, area in areas.items():
        assert area.winfo_ismapped(), name
        assert area.winfo_toplevel() is root, name
    assert app.list_area.winfo_width() >= MIN_LIST_WIDTH
    assert app.details_area.winfo_width() >= MIN_DETAILS_WIDTH
    assert app.record_tree.frame.winfo_height() >= MIN_ROW_HEIGHT
    assert app.details_area.winfo_height() >= MIN_ROW_HEIGHT
    assert app.diagnostics_area.winfo_height() >= MIN_DIAGNOSTICS_HEIGHT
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


def test_all_three_fit_at_the_smallest_size_with_both_banners(app):
    # lobster-trace: TRLC_GUI.One_Window
    # Stand-ins for StaleBanner and ChecksBanner, which their items build.
    for _ in range(2):
        ttk.Frame(app.banners, height=40).pack(fill="x")
    app.update_minsize()
    shrink_to_minimum(app)
    assert_all_three_visible(app)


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
