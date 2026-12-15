"""Project.search(): name and field values, ignoring case (Search; test
plan, section 4.1)."""

import pytest

from trlc_gui.model.loader import ProjectLoader


@pytest.fixture
def values(project):
    return ProjectLoader().load(project("all_value_kinds"))


def found(project, text):
    return {record.name for record in project.search(text)}


@pytest.mark.parametrize("text, expected", [
    ("Derived", {"Derived"}),                # the name
    ("every", {"Every", "Other"}),           # a name, and a text
    ("the BASE record", {"Base"}),           # a string, ignoring case
    ("[[base]]", {"Every"}),                 # markup, as written
    ("-1.25", {"Every"}),                    # a number
    ("FALSE", {"Every"}),                    # a Boolean
    ("level.high", {"Every"}),               # an enumeration
    ("values.other", {"Every", "Other", "Derived"}),  # a full name
    ("values.every", {"Every"}),             # pasted from a reference
    ("VALUES", {"Base", "Every", "Other", "Derived"}),  # a package
    ("why", {"Every"}),                      # a tuple's part
    ("a tuple", {"Derived"}),                # a tuple inside a list
    ("on two lines", {"Other"}),             # a text's second line
    ("every. on", set()),                    # a line break isn't a space
    ("nothing like it", set()),
])
def test_finds_records_by_name_and_every_value_kind(values, text, expected):
    # lobster-trace: TRLC_GUI.Search
    assert found(values, text) == expected


def test_an_empty_search_finds_every_record(values):
    # lobster-trace: TRLC_GUI.Search
    assert values.search("") == tuple(values.records.values())


def test_null_is_not_text_and_items_are_searched_apart(values):
    # lobster-trace: TRLC_GUI.Search
    # Every has no unset field that prints "null"; Base has several.
    assert found(values, "null") == set()
    # names = ["a", "b"]: "a" and "b" are separate pieces.
    assert "Every" not in found(values, "ab")


def test_ignores_case_beyond_ascii(tmp_path):
    # lobster-trace: TRLC_GUI.Search
    # casefold(), not lower(): "STRASSE" finds "Straße".
    from trlc_gui.model.project import (ChecksStatus, Field, Project,
                                        Record, TextValue)
    record = Record("P.R", "R", "T", "P", (), "a.trlc", 1,
                    (Field("text", TextValue("Straße")),))
    project = Project(tmp_path, {"P.R": record}, (), {},
                      ChecksStatus.COMPLETE, None)
    assert project.search("STRASSE") == (record,)
