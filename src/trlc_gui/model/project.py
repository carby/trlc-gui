"""The project snapshot: plain, frozen Python objects, with no trlc objects.

The loader builds a Project from trlc's results, and everything else reads
it. A reload builds a new Project and never changes the old one, so the UI
thread can read one without locking.

This holds the part of the class diagrams' snapshot that loading needs so
far; the field values, the checks status and the queries come with the
items that use them.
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
