"""Load and check a project with trlc's Python API (Use_TRLC_API).

This is the only module that imports trlc. If trlc's API or AST changes,
it's the one module to change, and the rest of the application only ever
sees the Project snapshot.
"""

from pathlib import Path

from trlc.errors import Kind, Message_Handler, TRLC_Error
from trlc.trlc import Source_Manager

from trlc_gui.model.discovery import discover_files, stamp_files
from trlc_gui.model.project import Diagnostic, DiagnosticKind, Project, Record

KINDS = {
    Kind.SYS_ERROR: DiagnosticKind.ERROR,
    Kind.SYS_WARNING: DiagnosticKind.WARNING,
    Kind.SYS_CHECK: DiagnosticKind.ISSUE,
    Kind.USER_ERROR: DiagnosticKind.CHECK_ERROR,
    Kind.USER_WARNING: DiagnosticKind.CHECK_WARNING,
}


class CollectingMessageHandler(Message_Handler):
    """Keeps every message as a Diagnostic instead of printing it."""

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


class ProjectLoader:
    """Builds a Project from a directory. Blocks, so it runs off the UI
    thread."""

    def load(self, directory):
        # Absolute, with symlinks resolved, so the same directory is always
        # the same project however it was named, and file names in
        # diagnostics don't depend on the current directory.
        directory = Path(directory).resolve()
        mh = CollectingMessageHandler()

        def unreadable(path, error):
            # Unreadable_Files: report the path, and load everything else.
            reason = getattr(error, "strerror", None) or "no such file"
            mh.diagnostics.append(Diagnostic(
                file=str(path), line=None, kind=DiagnosticKind.ERROR,
                message=f"cannot read {path}: {reason}"))

        try:
            paths = discover_files(directory, on_error=unreadable)
        except OSError as error:
            # Nothing to load, so trlc doesn't run at all: its checks didn't
            # run either, rather than running on no files.
            unreadable(directory, error)
            return Project(directory=directory, records={},
                           diagnostics=mh.diagnostics, stamps={})
        stamps = stamp_files(paths)

        sm = Source_Manager(mh)
        for path in paths:
            try:
                sm.register_file(str(path))
            except OSError as error:
                # trlc opens the file outside any try.
                unreadable(path, error)
            except AssertionError as error:
                # trlc asserts the file exists; it vanished after discovery.
                # Any other failed assert is trlc's own.
                if path.is_file():
                    raise
                unreadable(path, error)
        # With error recovery on, process() returns None after any error,
        # but sm.stab still holds everything that was parsed.
        sm.process()

        return Project(
            directory=directory,
            records=self.snapshot(sm.stab),
            diagnostics=mh.diagnostics,
            stamps=stamps,
        )

    @staticmethod
    def snapshot(stab):
        records = {}
        for obj in stab.iter_record_objects():
            record = Record(
                fqn=obj.fully_qualified_name(),
                name=obj.name,
                type_name=obj.n_typ.name,
                package=obj.n_package.name,
                sections=tuple(s.name for s in obj.section or ()),
                file=obj.location.file_name,
                line=obj.location.line_no,
            )
            records[record.fqn] = record
        return records
