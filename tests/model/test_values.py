"""Field values in the snapshot: one test per row of the class diagrams'
snapshot_value() table, from the all_value_kinds project (Record_Details;
test plan, section 4.2)."""

from fractions import Fraction

import pytest

from trlc_gui.model.loader import ProjectLoader, decimal_text, markup_spans
from trlc_gui.model.project import (Field, ListValue, MarkupValue, NullValue,
                                    ReferenceValue, TextValue, TupleValue)


@pytest.fixture
def every(project):
    """Values.Every's fields by name: a field of every kind."""
    loaded = ProjectLoader().load(project("all_value_kinds"))
    assert loaded.diagnostics == ()
    return dict((field.name, field.value)
                for field in loaded.records["Values.Every"].fields)


def ref(name):
    return ReferenceValue("Values." + name, resolved=True)


def test_every_field_is_listed_in_declaration_order(every):
    # lobster-trace: TRLC_GUI.Record_Details
    assert list(every) == ["text", "count", "ratio", "flag", "level", "plain",
                           "links", "names", "link", "version", "parent",
                           "gone"]


def test_a_reference_names_its_target_with_its_package(every):
    # lobster-trace: TRLC_GUI.Record_Details
    # Written as "parent = Base", without the package.
    assert every["parent"] == ref("Base")


def test_a_markup_string_keeps_every_reference_in_it(every):
    # lobster-trace: TRLC_GUI.Record_Details
    # Other is declared after Every, with and without its package.
    assert every["text"] == MarkupValue(
        "Builds on [[Base]] and [[Values.Other]].",
        (ref("Base"), ref("Other")), ((12, 16), (25, 37)))


def test_a_markup_string_without_references_is_still_markup(project):
    # lobster-trace: TRLC_GUI.Record_Details
    loaded = ProjectLoader().load(project("all_value_kinds"))
    assert loaded.records["Values.Other"].fields[0].value == MarkupValue(
        "Declared after Every.\nOn two lines.", ())


def test_an_array_keeps_its_items(every):
    # lobster-trace: TRLC_GUI.Record_Details
    assert every["links"] == ListValue((ref("Base"), ref("Other")))
    assert every["names"] == ListValue((TextValue("a"), TextValue("b")))


def test_a_tuple_keeps_its_fields_in_declaration_order(every):
    # lobster-trace: TRLC_GUI.Record_Details
    # With references in it, so they stay followable; and the separator
    # form, 1@2.
    assert every["link"] == TupleValue("Link", (
        Field("target", ref("Base")), Field("note", TextValue("why"))))
    assert every["version"] == TupleValue("Version", (
        Field("major", TextValue("1")), Field("minor", TextValue("2"))))


def test_an_optional_field_left_out_is_null(every):
    # lobster-trace: TRLC_GUI.Record_Details
    assert every["gone"] == NullValue()


@pytest.mark.parametrize("record, field, text", [
    ("Every", "count", "-3"), ("Base", "count", "0"),
    ("Every", "ratio", "-1.25"), ("Base", "ratio", "0.5"),
    ("Other", "ratio", "2.0"),
    ("Every", "flag", "false"), ("Base", "flag", "true"),
    ("Every", "level", "Level.High"),
    ("Every", "plain", "plain text"),
])
def test_other_values_are_shown_as_the_source_writes_them(
        project, record, field, text):
    # lobster-trace: TRLC_GUI.Record_Details
    # Not trlc's to_string(), which writes 0.5 as 1/2 and false as False.
    loaded = ProjectLoader().load(project("all_value_kinds"))
    fields = dict((f.name, f.value)
                  for f in loaded.records["Values." + record].fields)
    assert fields[field] == TextValue(text)


def test_references_to_a_record_left_out_are_unresolved(project,
                                                        monkeypatch):
    # lobster-trace: TRLC_GUI.Record_Details
    # Base fails to snapshot, so it isn't in the project: the references to
    # it, wherever they are, aren't either. Those to Other still are.
    snapshot_record = ProjectLoader.snapshot_record

    def failing_for_base(obj):
        if obj.name == "Base":
            raise RuntimeError("cannot copy Base")
        return snapshot_record(obj)

    monkeypatch.setattr(ProjectLoader, "snapshot_record",
                        staticmethod(failing_for_base))
    loaded = ProjectLoader().load(project("all_value_kinds"))
    assert "Values.Base" not in loaded.records
    fields = dict((f.name, f.value)
                  for f in loaded.records["Values.Every"].fields)
    base = ReferenceValue("Values.Base", resolved=False)
    assert fields["parent"] == base
    assert fields["text"].references == (base, ref("Other"))
    assert fields["links"].items == (base, ref("Other"))
    assert fields["link"].fields[0].value == base


def test_a_value_of_an_unknown_kind_is_a_bug(project):
    # lobster-trace: TRLC_GUI.Contain_TRLC_Failures
    # A newer trlc with a new kind of value: snapshot() reports the record
    # as an internal error and loads the rest.
    with pytest.raises(TypeError, match="unexpected field value object"):
        ProjectLoader.snapshot_value(object())


def test_inherited_frozen_union_and_short_tuple_values(project):
    # lobster-trace: TRLC_GUI.Record_Details
    # Special extends Item, freezes count, and adds a union of a record and
    # a tuple; Derived writes its Version without the optional minor part.
    loaded = ProjectLoader().load(project("all_value_kinds"))
    derived = loaded.records["Values.Derived"]
    fields = dict((f.name, f.value) for f in derived.fields)
    assert list(fields)[:2] == ["text", "count"]
    assert list(fields)[-1] == "kinds"
    assert fields["count"] == TextValue("7")
    assert fields["version"] == TupleValue("Version", (
        Field("major", TextValue("3")), Field("minor", NullValue())))
    assert fields["kinds"] == ListValue((ref("Base"), TupleValue("Link", (
        Field("target", ref("Other")), Field("note", TextValue("a tuple"))))))


@pytest.mark.parametrize("fraction, text", [
    (Fraction(5, 4), "1.25"), (Fraction(2), "2.0"), (Fraction(0), "0.0"),
    (Fraction(1, 1000), "0.001"), (Fraction(-3, 40), "-0.075"),
    # Exact however long: more digits than any decimal context's default.
    (Fraction(10 ** 1200 + 1, 10 ** 1200), "1." + "0" * 1199 + "1"),
])
def test_decimals_are_written_exactly(fraction, text):
    # lobster-trace: TRLC_GUI.Record_Details
    assert decimal_text(fraction) == text


def test_a_fraction_with_no_decimal_is_a_bug():
    # lobster-trace: TRLC_GUI.Record_Details
    # A decimal literal never is one; reported like any unknown value.
    with pytest.raises(ValueError, match="1/3 has no exact decimal"):
        decimal_text(Fraction(1, 3))


def test_each_markup_reference_has_the_span_of_its_name(project):
    # lobster-trace: TRLC_GUI.Follow_References
    # As trlc gives them: a triple-quoted string dedented, an escaped
    # quote unescaped, several names in one list, two lists on a line,
    # and spaces around a package's dot.
    loaded = ProjectLoader().load(project("markup_links"))
    named = {}
    for name in ("Marked.Links", "Marked.Quoted"):
        value = loaded.records[name].fields[0].value
        named[name] = [(value.text[start:end], reference.target_fqn)
                       for (start, end), reference
                       in zip(value.spans, value.references, strict=True)]
    assert named == {
        "Marked.Links": [("A", "Marked.A"), ("Marked . B", "Marked.B"),
                         ("A", "Marked.A"), ("B", "Marked.B"),
                         ("Links", "Marked.Links"),
                         ("Marked.A", "Marked.A")],
        "Marked.Quoted": [("A", "Marked.A"), ("B", "Marked.B")],
    }


@pytest.mark.parametrize("text, names", [
    ("[[A]]", ["A"]),
    ("See [[A, P.B]] and [[ C ]].", ["A", "P.B", "C"]),
    ("[[P . B]]", ["P . B"]),
    ("[[P\u00a0.\u00a0B]]", ["P\u00a0.\u00a0B"]),
    ("[[A,\nB]]", ["A", "B"]),
    ("no lists [here] ]] [", []),
])
def test_markup_names_are_found_as_trlc_reads_them(text, names):
    # lobster-trace: TRLC_GUI.Follow_References
    spans = markup_spans(text, len(names))
    assert [text[start:end] for start, end in spans] == names


def test_markup_names_that_do_not_match_the_references_have_no_spans():
    # lobster-trace: TRLC_GUI.Follow_References
    # Better no link than one to the wrong record.
    assert markup_spans("[[A]] and [[B]]", 1) == ()
    assert markup_spans("[[A]]", 2) == ()


def test_references_to_records_that_do_not_exist_are_unresolved(project):
    # lobster-trace: TRLC_GUI.Unresolved_References
    loaded = ProjectLoader().load(project("unresolved"))
    fields = dict((f.name, f.value)
                  for f in loaded.records["Gaps.Pointer"].fields)
    missing = ReferenceValue("Gaps.Missing", resolved=False)
    known = ReferenceValue("Gaps.Known", resolved=True)
    assert fields["text"].references == (missing, known)
    assert fields["parent"] == missing
    assert fields["links"].items == (
        known, ReferenceValue("Gaps.Absent", resolved=False))
    assert fields["link"].fields[0].value == ReferenceValue(
        "Gaps.Gone", resolved=False)


def test_a_reference_to_a_record_later_in_a_broken_file_resolves(project):
    # lobster-trace: TRLC_GUI.Unresolved_References
    # trlc skips resolving references once a file fails to parse; the
    # record is in the project, so the reference resolves all the same.
    loaded = ProjectLoader().load(project("parse_errors"))
    assert loaded.diagnostics
    later = dict((f.name, f.value)
                 for f in loaded.records["Broken.Good"].fields)["later"]
    assert later == ReferenceValue("Broken.Last", resolved=True)
