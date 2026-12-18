"""The project snapshot: plain, frozen Python objects, with no trlc objects.

The loader builds a Project from trlc's results, and everything else reads
it. A reload builds a new Project and never changes the old one, so the UI
thread can read one without locking.

This holds the part of the class diagrams' snapshot that the items so far
need; the checks status and the other queries come with the items that use
them.
"""

import enum
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Mapping


class DiagnosticKind(enum.Enum):
    ERROR = "error"
    WARNING = "warning"
    CHECK_ERROR = "check error"
    CHECK_WARNING = "check warning"
    ISSUE = "issue"
    INTERNAL_ERROR = "internal error"


# How the record list counts each kind (Diagnostic_Counts_In_List). An
# issue, from trlc's linter, counts as a warning.
ERROR_KINDS = frozenset({DiagnosticKind.ERROR, DiagnosticKind.CHECK_ERROR,
                         DiagnosticKind.INTERNAL_ERROR})
WARNING_KINDS = frozenset({DiagnosticKind.WARNING,
                           DiagnosticKind.CHECK_WARNING,
                           DiagnosticKind.ISSUE})


class ChecksStatus(enum.Enum):
    """Whether trlc ran the user-defined checks (Checks_Not_Run)."""
    COMPLETE = "complete"  # every record was checked
    NOT_RUN = "not run"    # no record was checked
    STOPPED = "stopped"    # started, but an internal error ended them


@dataclass(frozen=True)
class Diagnostic:
    file: str
    line: int | None
    kind: DiagnosticKind
    message: str
    explanation: str | None = None
    category: str | None = None
    fatal: bool = False
    record: str | None = None
    traceback: str | None = None

    def shown_file(self, directory):
        """The file as the views show it: relative to the project's
        directory, or in full when it is outside it, or is the directory
        itself, as for an error about the whole project."""
        path = Path(self.file)
        if path == Path(directory):
            return self.file
        try:
            return str(path.relative_to(directory))
        except ValueError:
            return self.file


class FieldValue:
    """A field's value, copied out of trlc (Record_Details)."""


@dataclass(frozen=True)
class TextValue(FieldValue):
    """A number, Boolean, enumeration or plain string, as text."""
    text: str


@dataclass(frozen=True)
class NullValue(FieldValue):
    """An optional field with no value."""


@dataclass(frozen=True)
class ReferenceValue(FieldValue):
    """A reference to a record. resolved is True exactly when the project
    holds a record named target_fqn."""
    target_fqn: str
    resolved: bool = False


@dataclass(frozen=True)
class MarkupValue(FieldValue):
    """A markup string, with every reference in it, in order.

    spans holds, for each reference, the (start, end) of its name in text:
    the nth name written in a [[...]] is the nth reference. It is empty
    when the names can't be matched to the references, so a view shows
    the text with no links rather than with wrong ones."""
    text: str
    references: tuple[ReferenceValue, ...]
    spans: tuple[tuple[int, int], ...] = ()


@dataclass(frozen=True)
class ListValue(FieldValue):
    items: tuple[FieldValue, ...]


@dataclass(frozen=True)
class TupleValue(FieldValue):
    type_name: str
    fields: tuple["Field", ...]


@dataclass(frozen=True)
class Field:
    name: str
    value: FieldValue


@dataclass(frozen=True)
class Record:
    fqn: str
    name: str
    type_name: str
    package: str
    sections: tuple[str, ...]
    file: str
    line: int
    # Every field of the record's type, in declaration order, set or not.
    fields: tuple[Field, ...] = ()
    # A fatal error in this record's checks, such as a failed fatal check
    # or a check that evaluated to null, ended them: any later checks were
    # not run (Record_Checks_Stopped).
    checks_stopped: bool = False


@dataclass(frozen=True)
class SectionNode:
    """A section, with its records and subsections in file order."""
    name: str
    children: tuple["SectionNode | Record", ...]


@dataclass(frozen=True)
class PackageNode:
    """A package, with the records outside any section and its sections,
    in file order."""
    name: str
    children: tuple[SectionNode | Record, ...]


class _Group:
    """A package or section while tree() builds it."""

    def __init__(self, name):
        self.name = name
        self.children = []
        self.sections = {}

    def section(self, name):
        if name not in self.sections:
            self.sections[name] = _Group(name)
            self.children.append(self.sections[name])
        return self.sections[name]

    def freeze(self, node_type):
        return node_type(self.name, tuple(
            child.freeze(SectionNode) if isinstance(child, _Group) else child
            for child in self.children))


@dataclass(frozen=True)
class Project:
    directory: Path
    records: Mapping[str, Record]
    diagnostics: tuple[Diagnostic, ...]
    stamps: Mapping[Path, tuple[int, int]]
    # Required, so no Project can claim by default that every check ran.
    checks: ChecksStatus
    # The error that kept the checks from running or finishing: one of
    # diagnostics, or None when they completed.
    checks_skipped_by: Diagnostic | None

    def __post_init__(self):
        # Freeze the collections too, whatever the caller passed.
        object.__setattr__(self, "records",
                           MappingProxyType(dict(self.records)))
        object.__setattr__(self, "diagnostics", tuple(self.diagnostics))
        object.__setattr__(self, "stamps", MappingProxyType(dict(self.stamps)))
        # Once, from the diagnostics, so the counts can't disagree with
        # them. Not a field: it is derived, and isn't compared or shown.
        counts = {}
        for diagnostic in self.diagnostics:
            if diagnostic.record is None:
                continue
            errors, warnings = counts.get(diagnostic.record, (0, 0))
            if diagnostic.kind in ERROR_KINDS:
                errors += 1
            elif diagnostic.kind in WARNING_KINDS:
                warnings += 1
            counts[diagnostic.record] = (errors, warnings)
        object.__setattr__(self, "_counts", MappingProxyType(counts))

    def counts(self, fqn):
        """(errors, warnings): how many of the diagnostics belong to the
        record named fqn (Diagnostic_Counts_In_List); (0, 0) for one with
        none. Errors are ERROR, CHECK_ERROR and INTERNAL_ERROR; warnings
        are WARNING, CHECK_WARNING and ISSUE."""
        return self._counts.get(fqn, (0, 0))

    def unattached(self):
        """The diagnostics that belong to no record, in trlc's order
        (Unattached_Diagnostics)."""
        return tuple(d for d in self.diagnostics if d.record is None)

    def search(self, text):
        """The records whose full name or any field value contains text,
        ignoring case (Search); every record for "".

        Each piece of a value is searched on its own: a reference by its
        target's full name, a list or tuple by each item, so a search
        can't match across two items. A null value has no text, so "null"
        doesn't find unset fields.
        """
        needle = text.casefold()
        return tuple(record for record in self.records.values()
                     if any(needle in found.casefold()
                            for found in record_texts(record)))

    def tree(self):
        """Every record, grouped by package and then by section, nested as
        the sections are (Record_List).

        Packages are sorted by name. Within one, records and sections come
        in the order they first appear, by file and line, so the tree reads
        like the files. A section that several files contribute to is one
        node.
        """
        packages = {}
        # By path parts, so a directory's files stay together: "a/x"
        # before "a-b/x", which plain string order would reverse.
        for record in sorted(self.records.values(),
                             key=lambda r: (Path(r.file).parts, r.line)):
            group = packages.setdefault(record.package,
                                        _Group(record.package))
            for name in record.sections:
                group = group.section(name)
            group.children.append(record)
        return tuple(packages[name].freeze(PackageNode)
                     for name in sorted(packages))


def record_texts(record):
    """The texts Project.search() looks in: the record's full name, then
    its field values. The full name holds the short one, and finds the
    record from a name pasted from a reference, or a whole package."""
    yield record.fqn
    for field in record.fields:
        yield from value_texts(field.value)


def value_texts(value):
    if isinstance(value, (TextValue, MarkupValue)):
        yield value.text
    elif isinstance(value, ReferenceValue):
        yield value.target_fqn
    elif isinstance(value, ListValue):
        for item in value.items:
            yield from value_texts(item)
    elif isinstance(value, TupleValue):
        for field in value.fields:
            yield from value_texts(field.value)
    # A NullValue has no text.
