"""Project.tree(): every record, grouped by package and section
(Record_List; test plan, section 4.1)."""

import dataclasses
from pathlib import Path

import pytest

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import (ChecksStatus, PackageNode, Project,
                                    Record, SectionNode)


def record(fqn, file, line, *sections):
    package, name = fqn.split(".")
    return Record(fqn, name, "Item", package, sections, file, line)


def project_of(*records):
    return Project(directory=Path("/p"), records={r.fqn: r for r in records},
                   diagnostics=(), stamps={},
                   checks=ChecksStatus.COMPLETE, checks_skipped_by=None)


def outline(nodes):
    """The tree as nested tuples of names, records by their fqn."""
    return [child.fqn if isinstance(child, Record)
            else (child.name, outline(child.children)) for child in nodes]


def test_groups_by_package_then_nested_sections():
    # lobster-trace: TRLC_GUI.Record_List
    # B's file comes first, but packages are sorted by name.
    tree = project_of(
        record("B.Top", "0", 1),
        record("A.Outer", "a", 1, "S"),
        record("A.Inner", "a", 5, "S", "T"),
        record("A.Free", "a", 9),
    ).tree()
    assert outline(tree) == [
        ("A", [("S", ["A.Outer", ("T", ["A.Inner"])]), "A.Free"]),
        ("B", ["B.Top"]),
    ]
    assert [type(node) for node in tree] == [PackageNode, PackageNode]
    assert type(tree[0].children[0]) is SectionNode


def test_follows_file_and_line_not_the_order_records_were_loaded():
    # lobster-trace: TRLC_GUI.Record_List
    tree = project_of(
        record("A.Third", "b", 1),
        record("A.Second", "a", 20),
        record("A.First", "a", 3),
    ).tree()
    assert outline(tree) == [("A", ["A.First", "A.Second", "A.Third"])]


def test_files_are_ordered_by_directory():
    # lobster-trace: TRLC_GUI.Record_List
    tree = project_of(
        record("A.Dashed", "/p/a-b/x.trlc", 1),
        record("A.Nested", "/p/a/x.trlc", 1),
        record("A.Top", "/p/a.trlc", 1),
    ).tree()
    assert outline(tree) == [("A", ["A.Nested", "A.Dashed", "A.Top"])]


def test_a_section_from_several_files_is_one_node():
    # lobster-trace: TRLC_GUI.Record_List
    tree = project_of(
        record("A.One", "a", 1, "S"),
        record("A.Between", "a", 5),
        record("A.Two", "b", 1, "S"),
    ).tree()
    assert outline(tree) == [("A", [("S", ["A.One", "A.Two"]), "A.Between"])]


def test_same_section_name_in_two_places_stays_apart():
    # lobster-trace: TRLC_GUI.Record_List
    # Grouping goes by the whole path of sections, and by package.
    tree = project_of(
        record("A.Top", "a", 1, "S"),
        record("A.Nested", "a", 5, "T", "S"),
        record("B.Other", "b", 1, "S"),
    ).tree()
    assert outline(tree) == [
        ("A", [("S", ["A.Top"]), ("T", [("S", ["A.Nested"])])]),
        ("B", [("S", ["B.Other"])]),
    ]


def test_no_records_no_packages():
    # lobster-trace: TRLC_GUI.Record_List
    assert project_of().tree() == ()


def test_the_tree_is_immutable():
    # lobster-trace: TRLC_GUI.Record_List
    [package] = project_of(record("A.One", "a", 1, "S")).tree()
    with pytest.raises(dataclasses.FrozenInstanceError):
        package.name = "B"
    assert isinstance(package.children, tuple)
    assert isinstance(package.children[0].children, tuple)


def flatten(nodes):
    for child in nodes:
        if isinstance(child, Record):
            yield child
        else:
            yield from flatten(child.children)


@pytest.mark.parametrize("name", ["sections", "layout", "parse_errors",
                                  "lint_issues"])
def test_every_loaded_record_is_in_the_tree_once(project, name):
    # lobster-trace: TRLC_GUI.Record_List
    # Records parsed with errors included (Partial_Results).
    loaded = ProjectLoader().load(project(name))
    shown = list(flatten(loaded.tree()))
    assert len(shown) == len(set(r.fqn for r in shown))
    assert sorted(shown, key=lambda r: r.fqn) == sorted(
        loaded.records.values(), key=lambda r: r.fqn)
    assert shown


def test_the_sections_project_reads_like_its_files(project):
    # lobster-trace: TRLC_GUI.Record_List
    loaded = ProjectLoader().load(project("sections"))
    assert outline(loaded.tree()) == [
        ("Docs", ["Docs.Intro",
                  ("Design", ["Docs.Layers", ("UI", ["Docs.Views"]),
                              "Docs.Threads", "Docs.Later"]),
                  ("Testing", ["Docs.Plan"])]),
        ("Notes", ["Notes.Remember"]),
    ]


def test_a_project_with_no_requirement_files(project):
    # lobster-trace: TRLC_GUI.Record_List
    loaded = ProjectLoader().load(project("empty"))
    assert loaded.records == {}
    assert loaded.diagnostics == ()
    assert loaded.tree() == ()
