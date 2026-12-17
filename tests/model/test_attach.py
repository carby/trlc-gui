"""Attaching diagnostics to records (Unattached_Diagnostics; activity
diagram 3; test plan, section 4.2): by trlc's tag, or by the lines from a
record's first line to its closing brace."""

from pathlib import Path

import pytest

from trlc_gui.model.loader import (ClosingBraces, ProjectLoader, attach,
                                   matching_brace)
from trlc_gui.model.project import Diagnostic, DiagnosticKind

MODEL = """package P

tuple Pair {
  low Integer
  high Integer
}

type Item {
  value optional Integer
  items optional Integer [0 .. *]
  pair  optional Pair
}
"""


def attached(project):
    return [(d.line, d.record) for d in project.diagnostics]


def test_errors_inside_a_records_braces_belong_to_it(project):
    # lobster-trace: TRLC_GUI.Unattached_Diagnostics
    # parse_errors: trlc drops a value that fails to parse, so the record
    # runs to its closing brace, not to its last value.
    loaded = ProjectLoader().load(project("parse_errors"))
    assert attached(loaded) == [
        (9, "Broken.Bad"),       # the line after the first: a bad value
        (12, "Broken.Missing"),  # the first line, of a record with no fields
        (15, None),              # a section header between records
        (20, "Broken.Wide"),     # a value on the line after its name
        (25, "Broken.After"),    # the line after the last value
        (30, "Broken.Brace"),    # the closing brace, just above Last
    ]
    assert [d.line for d in loaded.unattached()] == [15]


def test_check_results_belong_to_their_record_and_lint_in_rsl_to_none(
        project):
    # lobster-trace: TRLC_GUI.Unattached_Diagnostics
    checks = ProjectLoader().load(project("check_results"))
    assert attached(checks) == [(12, "Checked.Large"),
                                (8, "Checked.Negative"),
                                (19, "Checked.Unbounded"),
                                (28, "Checked.Unflagged"),
                                (16, "Checked.Unlucky")]
    lint = ProjectLoader().load(project("lint_issues"))
    assert lint.unattached() == lint.diagnostics


def diagnostic(line, file="/p/a.trlc", record=None):
    return Diagnostic(file, line, DiagnosticKind.ERROR, "m", record=record)


RANGES = {"P.A": ("/p/a.trlc", 3, 6), "P.B": ("/p/a.trlc", 8, 8),
          "P.C": ("/p/a.trlc", 12, 14), "P.Before": ("/p/a.trlc", 10, 12)}
RECORDS = dict.fromkeys(RANGES)


@pytest.mark.parametrize("given, expected", [
    # Tagged by trlc while checking: kept if the record is shown.
    (diagnostic(1, record="P.B"), "P.B"),
    (diagnostic(4, record="P.Gone"), None),
    # Untagged: by line, in the same file, first and last lines included.
    (diagnostic(None), None),
    (diagnostic(2), None), (diagnostic(3), "P.A"), (diagnostic(6), "P.A"),
    (diagnostic(7), None),  # the blank line after A's closing brace
    (diagnostic(8), "P.B"), (diagnostic(9), None),
    # "} Item C {": the record that starts on the line.
    (diagnostic(12), "P.C"), (diagnostic(11), "P.Before"),
    (diagnostic(4, file="/p/b.trlc"), None),
])
def test_the_decision_table(given, expected):
    # lobster-trace: TRLC_GUI.Unattached_Diagnostics
    assert attach([given], RECORDS, RANGES)[0].record == expected


@pytest.fixture
def ranges(tmp_path, monkeypatch):
    """ranges(files): load a project of model.rsl and these files, and
    return the record ranges ProjectLoader found, by record."""
    found = {}
    record_ranges = ProjectLoader.record_ranges

    def keep(stab, records, mh):
        found.update(record_ranges(stab, records, mh))
        return found

    monkeypatch.setattr(ProjectLoader, "record_ranges", staticmethod(keep))

    def load(files, model=MODEL):
        for name, text in {"model.rsl": model, **files}.items():
            (tmp_path / name).write_text(text)
        found.clear()
        loaded = ProjectLoader().load(tmp_path)
        return {fqn: (Path(file).name, first, last)
                for fqn, (file, first, last) in found.items()}, loaded
    return load


def test_a_record_runs_to_its_closing_brace(ranges):
    # lobster-trace: TRLC_GUI.Unattached_Diagnostics
    # Nested braces don't end it early, a brace in a string is text, and
    # a record is found by its name on its own line: "value" is a field
    # name in A before it is the name of the last record.
    found, loaded = ranges({"a.trlc": (
        "package P\n\nItem A {\n  value = 1\n\n}\n"
        "section \"S { }\" {\n  Item B { }\n}\n"
        "Item value {\n\n}\n")})
    assert loaded.diagnostics == ()
    assert found == {"P.A": ("a.trlc", 3, 6), "P.B": ("a.trlc", 8, 8),
                     "P.value": ("a.trlc", 10, 12)}


def test_without_braces_a_record_ends_at_its_last_value(ranges,
                                                         monkeypatch):
    # lobster-trace: TRLC_GUI.Unattached_Diagnostics
    # As in a .trlc.md file; a list or a tuple spread over lines ends at
    # its last item.
    monkeypatch.setattr(ClosingBraces, "closing_line",
                        lambda self, file, name, line, column: None)
    found, _ = ranges({"a.trlc": (
        "package P\n\nItem A {\n  value = 1\n  items = [1,\n"
        "    2,\n    3]\n\n}\n\nItem B {\n}\n"
        "Item C {\n  pair = (1,\n    2)\n\n}\n")})
    assert found == {"P.A": ("a.trlc", 3, 7), "P.B": ("a.trlc", 11, 11),
                     "P.C": ("a.trlc", 13, 15)}


def test_a_value_from_the_rsl_file_does_not_count(ranges, monkeypatch):
    # lobster-trace: TRLC_GUI.Unattached_Diagnostics
    # A frozen value is written in the .rsl file, on a line of its own.
    monkeypatch.setattr(ClosingBraces, "closing_line",
                        lambda self, file, name, line, column: None)
    model = MODEL + "\ntype Fixed extends Item {\n  freeze value = 7\n}\n"
    # The freeze is on line 9 of the model, A on line 3 of its file.
    found, loaded = ranges({"a.trlc": "package P\n\nFixed A {\n}\n"},
                           model=model)
    assert loaded.diagnostics == ()
    assert found == {"P.A": ("a.trlc", 3, 3)}


def test_a_markdown_file_ends_records_at_their_last_value(ranges):
    # lobster-trace: TRLC_GUI.Unattached_Diagnostics
    # The lexer would read Markdown as TRLC: it isn't asked to.
    found, loaded = ranges({"a.trlc.md": (
        "# P\n\n## A\n\n| Property | Value |\n|---|---|\n"
        "| type | Item |\n| value | 1 |\n\n\n")})
    assert loaded.diagnostics == ()
    assert found == {"P.A": ("a.trlc.md", 3, 8)}


def test_braces_that_never_close_fall_back(tmp_path):
    # lobster-trace: TRLC_GUI.Unattached_Diagnostics
    # Also: a lexer error stops the tokens, those before it still count;
    # an unreadable file has none.
    file = tmp_path / "a.trlc"
    file.write_text("package P\nItem A {\n  value = 1\nItem B { }\n"
                    "Item C { ` }\n")
    braces = ClosingBraces()
    assert braces.closing_line(str(file), "A", 2, 6) is None
    assert braces.closing_line(str(file), "B", 4, 6) == 4
    assert braces.closing_line(str(file), "C", 5, 6) is None
    assert braces.closing_line(str(file), "Z", 9, 6) is None
    # Edited since trlc read it: the name isn't where trlc saw it.
    assert braces.closing_line(str(file), "B", 4, 7) is None
    assert ClosingBraces().closing_line(str(tmp_path / "gone.trlc"),
                                        "A", 1, 6) is None
    assert matching_brace([], 0) is None


def test_a_record_whose_lines_cannot_be_found_is_reported(project,
                                                         monkeypatch):
    # lobster-trace: TRLC_GUI.Contain_TRLC_Failures
    # A bug in the GUI or in trlc's lexer: an internal error, and the
    # record is still shown, with nothing attached to it by line; the
    # check diagnostics keep the record trlc tagged them with.
    def failing(self, file, name, line, column):
        raise RuntimeError(f"cannot lex {name}")

    monkeypatch.setattr(ClosingBraces, "closing_line", failing)
    loaded = ProjectLoader().load(project("check_results"))
    internal = [d for d in loaded.diagnostics
                if d.kind is DiagnosticKind.INTERNAL_ERROR]
    assert len(internal) == len(loaded.records) == 7
    assert internal[0].message.startswith("cannot find the lines of record")
    assert all(d.record is None for d in internal)
    assert [d.record for d in loaded.diagnostics
            if d.kind is not DiagnosticKind.INTERNAL_ERROR] == [
        "Checked.Large", "Checked.Negative", "Checked.Unbounded",
        "Checked.Unflagged", "Checked.Unlucky"]


def test_a_record_named_like_its_type_runs_to_its_brace(ranges):
    # lobster-trace: TRLC_GUI.Unattached_Diagnostics
    # "P.Item Item {", in another package: the type's name comes first
    # on the line, the record's after it.
    found, loaded = ranges({"q.trlc": (
        "package Q\nimport P\n\nP.Item Item {\n  value = 1\n\n}\n")})
    assert loaded.diagnostics == ()
    assert found == {"Q.Item": ("q.trlc", 4, 7)}


def test_a_failing_lexer_is_tried_once_per_file(project, monkeypatch):
    # lobster-trace: TRLC_GUI.Contain_TRLC_Failures
    calls = []

    def failing(file):
        calls.append(file)
        raise AssertionError("trlc's own assert")

    monkeypatch.setattr(ClosingBraces, "tokens", staticmethod(failing))
    loaded = ProjectLoader().load(project("check_results"))
    assert len(calls) == len(set(calls))
    internal = [d for d in loaded.diagnostics
                if d.kind is DiagnosticKind.INTERNAL_ERROR]
    assert len(internal) == 1
