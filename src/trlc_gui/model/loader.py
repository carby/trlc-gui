"""Load and check a project with trlc's Python API (Use_TRLC_API).

This is the only module that imports trlc. If trlc's API or AST changes,
it's the one module to change, and the rest of the application only ever
sees the Project snapshot.
"""

import sys
import traceback
from dataclasses import replace
from pathlib import Path

from trlc.errors import Kind, Message_Handler, TRLC_Error
from trlc.trlc import Source_Manager
from trlc.version import BUGS_URL

from trlc_gui.model.discovery import discover_files, stamp_files
from trlc_gui.model.project import Diagnostic, DiagnosticKind, Project, Record

KINDS = {
    Kind.SYS_ERROR: DiagnosticKind.ERROR,
    Kind.SYS_WARNING: DiagnosticKind.WARNING,
    Kind.SYS_CHECK: DiagnosticKind.ISSUE,
    Kind.USER_ERROR: DiagnosticKind.CHECK_ERROR,
    Kind.USER_WARNING: DiagnosticKind.CHECK_WARNING,
}


class TrlcInternalError(Exception):
    """Raised by CollectingMessageHandler.ice_loc() in place of trlc's
    sys.exit(1). Not a TRLC_Error, so trlc's own error recovery doesn't
    catch it. index is where ice_loc() stored its diagnostic."""

    def __init__(self, index, message):
        super().__init__(message)
        self.index = index


class CollectingMessageHandler(Message_Handler):
    """Keeps every message as a Diagnostic instead of printing it, and the
    loader's own diagnostics too."""

    def __init__(self):
        super().__init__()
        self.diagnostics = []
        self.current_record = None

    def emit(self, location, kind, message, fatal=True, extrainfo=None,
             category=None):
        self.diagnostics.append(Diagnostic(
            file=location.file_name,
            line=location.line_no,
            kind=KINDS[kind],
            message=message,
            explanation=extrainfo,
            category=category,
            fatal=fatal,
            record=self.current_record,
        ))
        # trlc's error recovery relies on a fatal message raising.
        if fatal:
            raise TRLC_Error(location, kind, message)

    def ice_loc(self, location, message):
        # trlc's version emits the message and calls sys.exit(1), which
        # would end the GUI (Contain_TRLC_Failures). It also counts the
        # error in self.errors, which only trlc's command-line summary
        # reads; emit() above doesn't count either. Not fatal: what an
        # internal error stops is the checks' status (checks-not-run).
        self.diagnostics.append(Diagnostic(
            file=location.file_name,
            line=location.line_no,
            kind=DiagnosticKind.INTERNAL_ERROR,
            message=message,
            explanation=f"please report this to {BUGS_URL}",
            record=self.current_record,
        ))
        raise TrlcInternalError(len(self.diagnostics) - 1, message)

    def unreadable(self, path, error):
        # Unreadable_Files: report the path, and load everything else.
        reason = getattr(error, "strerror", None) or "no such file"
        self.diagnostics.append(Diagnostic(
            file=str(path), line=None, kind=DiagnosticKind.ERROR,
            message=f"cannot read {path}: {reason}"))

    def internal_error(self, error, file, line=None,
                       what="internal trlc error"):
        """Report an unexpected exception as an INTERNAL_ERROR at file and
        line, saying "WHAT: Type: message", with its stack trace, also
        printed to standard error (Contain_TRLC_Failures)."""
        trace = "".join(traceback.format_exception(error))
        sys.stderr.write(trace)
        if isinstance(error, TrlcInternalError):
            # ice_loc() already stored it, at trlc's own location: add the
            # stack trace to that diagnostic, so it appears once, not twice.
            stored = self.diagnostics[error.index]
            self.diagnostics[error.index] = replace(stored, traceback=trace)
            return
        self.diagnostics.append(Diagnostic(
            file=str(file), line=line, kind=DiagnosticKind.INTERNAL_ERROR,
            message=f"{what}: {type(error).__name__}: {error}",
            traceback=trace,
        ))


class ProjectLoader:
    """Builds a Project from a directory. Blocks, so it runs off the UI
    thread."""

    def load(self, directory):
        # Absolute, with symlinks resolved, so the same directory is always
        # the same project however it was named, and file names in
        # diagnostics don't depend on the current directory.
        directory = Path(directory).resolve()
        mh = CollectingMessageHandler()

        try:
            paths = discover_files(directory, on_error=mh.unreadable)
        except OSError as error:
            # Nothing to load, so trlc doesn't run at all: its checks didn't
            # run either, rather than running on no files.
            mh.unreadable(directory, error)
            return Project(directory=directory, records={},
                           diagnostics=mh.diagnostics, stamps={})
        stamps = stamp_files(paths)

        sm = Source_Manager(mh)
        self.register(sm, mh, paths)
        self.run_trlc(sm, mh, directory)

        # Before building the Project: the snapshot adds to the diagnostics.
        records = self.snapshot(sm.stab, mh)
        return Project(
            directory=directory,
            records=records,
            diagnostics=mh.diagnostics,
            stamps=stamps,
        )

    @staticmethod
    def register(sm, mh, paths):
        """Register each file in its own guard, so a file that fails is
        the only one lost."""
        for path in paths:
            try:
                sm.register_file(str(path))
            except OSError as error:
                # trlc opens the file outside any try.
                mh.unreadable(path, error)
            except AssertionError as error:
                # trlc asserts the file exists; it vanished after discovery.
                # Any other failed assert is trlc's own.
                if path.is_file():
                    mh.internal_error(error, path)
                else:
                    mh.unreadable(path, error)
            except (Exception, SystemExit) as error:
                # TrlcInternalError from ice_loc() included. Not
                # KeyboardInterrupt or GeneratorExit: those aren't failures.
                mh.internal_error(error, path)

    @staticmethod
    def run_trlc(sm, mh, directory):
        """Parse and check, guarded: whatever was parsed before a failure
        stays in sm.stab for the snapshot."""
        try:
            # With error recovery on, process() returns None after any
            # error, but sm.stab still holds everything that was parsed.
            sm.process()
        except (Exception, SystemExit) as error:
            mh.internal_error(error, directory)

    def snapshot(self, stab, mh):
        """Copy every record trlc parsed, even when process() returned None
        (Partial_Results).

        Each record is copied in its own guard: a record that fails becomes
        an INTERNAL_ERROR diagnostic, with its stack trace also printed to
        standard error, and only that record is left out.
        """
        records = {}
        for obj in stab.iter_record_objects():
            try:
                record = self.snapshot_record(obj)
            except Exception as error:
                # The GUI's own code, or trlc's AST not being what it
                # expects, or trlc's ice_loc() while evaluating: a bug, so
                # it is reported, but the rest still loads. The broken part
                # may be the name or the location, so reading them here
                # mustn't fail too.
                location = getattr(obj, "location", None)
                name = getattr(obj, "name", None) or "?"
                mh.internal_error(
                    error,
                    file=getattr(location, "file_name", None) or "",
                    line=getattr(location, "line_no", None),
                    what=f"cannot show record {name}")
                continue
            records[record.fqn] = record
        return records

    @staticmethod
    def snapshot_record(obj):
        return Record(
            fqn=obj.fully_qualified_name(),
            name=obj.name,
            type_name=obj.n_typ.name,
            package=obj.n_package.name,
            sections=tuple(s.name for s in obj.section or ()),
            file=obj.location.file_name,
            line=obj.location.line_no,
        )
