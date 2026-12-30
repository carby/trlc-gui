"""scripts/version_rules.py, which decides which part of the version a change
raises (Semantic_Version, Version_Override). A mistake in it could release a
removed feature as a fix, or let anyone's text ask for a part.
"""

import sys
from pathlib import Path

import pytest
from trlc.errors import Message_Handler
from trlc.trlc import Source_Manager

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import version_rules  # noqa: E402
from version_rules import Unclear, WrongLine  # noqa: E402


def gui(*names):
    return "package TRLC_GUI\n" + "".join(
        f'\n  Requirement {name} {{\n    description = "x"\n  }}\n'
        for name in names)


def side(there, waiting=(), process=()):
    """gui.trlc and the open items: one for each requirement that waits."""
    items = [f"# Item\n\nImplement and verify `TRLC_GUI.{name}`.\n"
             for name in waiting]
    items += [f"Implement and verify `TRLC_GUI_Process.{name}`.\n"
              for name in process]
    return gui(*there), items


NOTHING = "no product requirement implemented or removed"
EARLY = ", before 1.0.0"


def change(name, before, after, early, late=None):
    """A row: the part and the reason before 1.0.0, and after it."""
    return pytest.param(before, after, early, late or early, id=name)


CHANGES = [
    change("only a fix", side("A"), side("A"), ("patch", NOTHING)),
    change("implemented", side("A"), side("AB"),
           ("minor", "implements `B`")),
    change("removed", side("AB"), side("A"),
           ("minor", f"removes `B`{EARLY}"), ("major", "removes `B`")),
    change("reworded", (gui("A"), []),
           (gui("A").replace('"x"', '"y"'), []), ("patch", NOTHING)),
    change("only filed", side("A"), side("AB", waiting="B"),
           ("patch", NOTHING)),
    change("an item closed", side("AB", waiting="B"), side("AB"),
           ("minor", "implements `B`")),
    change("a process requirement", side("A"), side("A", process="P"),
           ("patch", NOTHING)),
    # The same name as a product requirement's.
    change("a process item of that name", side("AB", process="B"),
           side("AB"), ("patch", NOTHING)),
    change("several at once", side("ABC", waiting="C"), side("ACD"),
           ("minor", f"removes `B`{EARLY}; implements `C`, `D`"),
           ("major", "removes `B`; implements `C`, `D`")),
    change("named again", side("AB"), side("AB", waiting="B"),
           ("patch", NOTHING)),
    change("renamed", side("AB"), side("AC"),
           ("minor", f"removes `B`{EARLY}; implements `C`"),
           ("major", "removes `B`; implements `C`")),
    change("gone and filed", side("AB"), side("A", waiting="B"),
           ("minor", f"removes `B`{EARLY}"), ("major", "removes `B`")),
    change("five named", side(""), side("ABCDE"),
           ("minor", "implements `A`, `B`, `C`, `D`, `E`")),
    change("more than five", side(["R1", "R2", "R3", "R4", "R5", "R6"]),
           side(["N1", "N2", "N3", "N4", "N5", "N6", "N7", "N8"]),
           ("minor", "removes `R1`, `R2`, `R3`, `R4`, `R5` and 1 more"
            f"{EARLY}; implements `N1`, `N2`, `N3`, `N4`, `N5` and 3 more"),
           ("major", "removes `R1`, `R2`, `R3`, `R4`, `R5` and 1 more; "
            "implements `N1`, `N2`, `N3`, `N4`, `N5` and 3 more")),
]


@pytest.mark.parametrize("before, after, early, late", CHANGES)
def test_the_part_that_a_change_raises(before, after, early, late):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    assert version_rules.calculate(before, after, stable=False) == early
    assert version_rules.calculate(before, after, stable=True) == late


@pytest.mark.parametrize("before, after, words", [
    (side("AB", waiting="B"), side("A"), "removes `B`, which an open item"),
    (side("AB", waiting="B"), side("A", waiting="B"), "removes `B`"),
    (side("AB", waiting="B"), side("AC"), "removes `B`"),
    (side("A"), (None, []), "no requirements/gui.trlc"),
])
def test_what_cannot_be_calculated(before, after, words):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    for stable in (False, True):
        with pytest.raises(Unclear, match=words) as raised:
            version_rules.calculate(before, after, stable)
        assert not isinstance(raised.value, WrongLine)


@pytest.mark.parametrize("text, names", [
    ("  Requirement A {", {"A"}),
    ("TRLC_GUI.Requirement A {", {"A"}),
    ("Requirement A\n{", {"A"}),
    ("// Requirement A {", set()),
    ("/* out\n  Requirement A {\n  }\n*/\nRequirement B {", {"B"}),
    ('x = """\n  Requirement A {\n"""\nRequirement B {', {"B"}),
    ("x = '''\n  Requirement A {\n'''", set()),
    # Not at the start of a line.
    ('section "x" { Requirement A {\n} Requirement B {', {"A", "B"}),
    ("Other.Requirement A {", set()),
    # A comment that only looks like the start of another.
    ("// /*\nRequirement A {", {"A"}),
    # What only looks like a comment, in a text.
    ('x = "/*"\nRequirement A {\ny = "a \\" // */"', {"A"}),
])
def test_only_real_requirements_count(text, names):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    assert version_rules.requirements(text) == names


def test_the_requirements_are_those_that_trlc_reads():
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    manager = Source_Manager(Message_Handler())
    manager.register_directory(str(ROOT / "requirements"))
    symbols = manager.process()
    names = {record.name for record in symbols.iter_record_objects()
             if record.location.file_name.endswith("gui.trlc")}
    text = (ROOT / "requirements/gui.trlc").read_text(encoding="utf-8")
    assert names and version_rules.requirements(text) == names


@pytest.mark.parametrize("text, part", [
    ("Title\n\nBecause.", None),
    ("Title\n\nRelease: major", "major"),
    ("Title\n\nRelease: minor", "minor"),
    ("Title\n\nBecause.\n\nRelease: patch\nPull-request: #5", "patch"),
    ("Release: minor\n\nBecause.", "minor"),
    ("T\n\nRelease: minor  \t", "minor"),
    ("T\n\nRelease: minor\nRelease: minor", "minor"),
    ("T\r\n\r\nRelease: minor\r\nmore", "minor"),
    ("T\rRelease: minor\rmore", "minor"),
    ("T\u2028Release: minor\u2028more", "minor"),
    ("T\n\nRelease notes: x\n> Release: major", None),
    ("T\n\nThe Release: major line", None),
])
def test_the_release_line_that_is_asked_for(text, part):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    assert version_rules.asked_for(text) == part


@pytest.mark.parametrize("line, quoted", [
    # A command to GitHub's runner, also one that a backtick would hide. With
    # an id of its own, since the runner would act on it in the test's name.
    pytest.param("Release: ##[error]x", "Release: ## [error]x", id="command"),
    ("Release: ##`[error]x", "Release: ## [error]x"),
    ("release: minor", "release: minor"),
    ("Release: Minor", "Release: Minor"),
    ("RELEASE: minor", "RELEASE: minor"),
    ("  Release: minor", "  Release: minor"),
    ("Release: minor, please", "Release: minor, please"),
    ("Release: none", "Release: none"),
    ("Release:", "Release:"),
    ("Release:minor", "Release:minor"),
    ("Release : minor", "Release : minor"),
    ("Release: `x`", "Release: x"),
    ("Release: " + "x" * 200, "Release: " + "x" * 71),
])
def test_a_line_that_is_not_valid_is_quoted(line, quoted):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    for text in (line, f"T\n\nRelease: patch\n{line}\nmore"):
        with pytest.raises(WrongLine) as raised:
            version_rules.asked_for(text)
        assert str(raised.value).startswith(f"`{quoted}` isn't a valid")


def test_two_lines_that_differ():
    # lobster-trace: TRLC_GUI_Process.Version_Override
    with pytest.raises(WrongLine, match="`Release: minor` and `Release: maj"):
        version_rules.asked_for("Release: minor\n\nRelease: major")


@pytest.mark.parametrize("tags, stable", [
    ([], False),
    (["v0.9.0"], False),
    (["v1.0.0"], True),
    (["v10.0.0"], True),
    (["v0.1.0", "v2.3.4"], True),
    (["v1.0"], False),
    (["v1.0.0-rc1"], False),
    (["v1.0.0\n"], False),
    (["v01.0.0"], False),
    (["v1.00.0"], False),
    (["x1.0.0"], False),
    (["v\u0661.0.0"], False),
])
def test_whether_a_stable_release_is_out(tags, stable):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    assert version_rules.is_stable(tags) is stable


@pytest.mark.parametrize("tags, newest", [
    ([], None),
    (["v0.1.0"], "v0.1.0"),
    (["v0.9.0", "v0.10.0", "v0.2.0"], "v0.10.0"),
    (["v0.1.9", "v0.1.10"], "v0.1.10"),
    (["v9.0.0", "v10.0.0"], "v10.0.0"),
    (["v0.10.0", "v1.0.0"], "v1.0.0"),
    (["v0.1.0", "v1", "v1.0", "v1.0.0-rc1", "vtest", "1.0.0", "v01.0.0",
      "v1.00.0", "v1.0.00", "v1.0.0.0", "v1.0.0\n", "v\u0661.0.0"],
     "v0.1.0"),
    (["v1", "vtest"], None),
])
def test_the_newest_release(tags, newest):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    assert version_rules.newest(tags) == newest


@pytest.mark.parametrize("tag, parts, version", [
    (None, [], "0.1.0"),
    (None, ["major"], "0.1.0"),
    ("v0.1.0", [None], "0.1.1"),
    ("v0.1.0", ["patch"], "0.1.1"),
    ("v0.1.0", [], "0.1.1"),
    ("v0.1.9", [None], "0.1.10"),
    ("v0.1.2", ["minor"], "0.2.0"),
    ("v0.1.2", [None, "minor", "patch"], "0.2.0"),
    ("v0.1.2", ["major"], "1.0.0"),
    ("v1.2.3", ["minor", "major", None], "2.0.0"),
    ("v1.2.3", ["minor", "minor"], "1.3.0"),
    ("v9.9.9", ["minor"], "9.10.0"),
])
def test_the_next_version(tag, parts, version):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    messages = [f"T\n\nRelease: {part}" if part else "T\n\nBecause."
                for part in parts]
    assert version_rules.next_version(tag, messages) == version


def test_the_next_version_leaves_a_wrong_line_to_the_caller():
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    with pytest.raises(WrongLine):
        version_rules.next_version("v0.1.0", ["Release: none"])
