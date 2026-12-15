"""The project snapshot: plain, frozen Python objects, with no trlc objects.

The loader builds a Project from trlc's results, and everything else reads
it. A reload builds a new Project and never changes the old one, so the UI
thread can read one without locking.

This holds the part of the class diagrams' snapshot that the items so far
need; the field values, the checks status and the other queries come with
the items that use them.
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


@dataclass(frozen=True)
class Record:
    fqn: str
    name: str
    type_name: str
    package: str
    sections: tuple[str, ...]
    file: str
    line: int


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

    def __post_init__(self):
        # Freeze the collections too, whatever the caller passed.
        object.__setattr__(self, "records",
                           MappingProxyType(dict(self.records)))
        object.__setattr__(self, "diagnostics", tuple(self.diagnostics))
        object.__setattr__(self, "stamps", MappingProxyType(dict(self.stamps)))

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
