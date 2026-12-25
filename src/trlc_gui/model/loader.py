"""Load and check a project with trlc's Python API (Use_TRLC_API).

This is the only module that imports trlc. If trlc's API or AST changes,
it's the one module to change, and the rest of the application only ever
sees the Project snapshot.

TrackingSourceManager.perform_checks() is a modified copy of the method of
the same name of Source_Manager, in trlc/trlc.py of TRLC 4.0.0:

    TRLC - Treat Requirements Like Code
    Copyright (C) 2022-2026 Bayerische Motoren Werke Aktiengesellschaft
    (BMW AG)

TRLC is licensed under the GNU General Public License, version 3 or later,
as trlc-gui is (see LICENSE). Modified since 2026-12-15 for trlc-gui: it
notes when the checks start and finish, and which record is being checked.
"""

import logging
import re
import sys
import time
import traceback
from dataclasses import replace
from pathlib import Path

from trlc import ast
from trlc.errors import Kind, Message_Handler, TRLC_Error
from trlc.lexer import TRLC_Lexer
from trlc.trlc import Source_Manager
from trlc.version import BUGS_URL

from trlc_gui.model.discovery import discover_files, stamp_files
from trlc_gui.model.project import (ChecksStatus, Diagnostic,
                                    DiagnosticKind, Field,
                                    ListValue, MarkupValue, NullValue,
                                    Project, Record, ReferenceValue,
                                    TextValue, TupleValue)

# Debug_Option: what each load found, for trlc-gui --debug. Silent unless
# cli turns it on.
log = logging.getLogger(__name__)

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


class TrackingSourceManager(Source_Manager):
    """trlc's Source_Manager, telling whether the checks ran and which
    record each check diagnostic is about (Checks_Not_Run).

    trlc calls perform_checks() only when every earlier phase succeeded,
    so checks_started says whether they ran at all. The loader sets
    process_from and process_to, the diagnostics process() added.
    """

    def __init__(self, mh):
        super().__init__(mh)
        self.checks_started = False
        self.checks_finished = False
        self.process_from = self.process_to = None

    def perform_checks(self):
        """trlc's own loop, copied: a test pins it to the installed trlc
        (CHECKS_LOOP). Sets mh.current_record before each record."""
        self.checks_started = True
        ok = True
        try:
            for package in self.stab.values(ast.Package):
                for obj in package.symbols.values(ast.Record_Object):
                    self.mh.current_record = obj.fully_qualified_name()
                    try:
                        if not obj.perform_checks(self.mh, self.stab):
                            ok = False
                    except TRLC_Error:
                        ok = False
        finally:
            # Also when an internal error ends the loop: later diagnostics
            # belong to no record by trlc's say.
            self.mh.current_record = None
        self.checks_finished = True
        return ok


def checks_status(sm, diagnostics):
    """The checks' status, and the index in diagnostics of the error that
    kept them from running or finishing (activity diagram 2).

    Only what process() reported counts: an error the loader reports
    itself, such as an unreadable file, doesn't stop the checks. NOT_RUN
    names the first error, STOPPED the first internal error. One rare
    miss: a linter error that trlc reports without failing its phase comes
    first, and is named, though a later error blocked the checks.
    """
    if sm.checks_finished:
        return ChecksStatus.COMPLETE, None
    if sm.checks_started:
        # An internal error earlier in process() would have ended it
        # before the checks, so the first one is theirs.
        status, kinds = ChecksStatus.STOPPED, {DiagnosticKind.INTERNAL_ERROR}
    else:
        status = ChecksStatus.NOT_RUN
        kinds = {DiagnosticKind.ERROR, DiagnosticKind.INTERNAL_ERROR}
    cause = next((index for index in range(sm.process_from, sm.process_to)
                  if diagnostics[index].kind in kinds), None)
    return status, cause


class ProjectLoader:
    """Builds a Project from a directory. Blocks, so it runs off the UI
    thread."""

    def load(self, directory):
        start = time.perf_counter()
        project = self.build(directory)
        if log.isEnabledFor(logging.DEBUG):
            log_load(project, time.perf_counter() - start)
        return project

    def build(self, directory):
        # Absolute, with symlinks resolved, so the same directory is always
        # the same project however it was named, and file names in
        # diagnostics don't depend on the current directory.
        directory = Path(directory).resolve()
        log.debug("loading %s", directory)
        mh = CollectingMessageHandler()

        try:
            paths = discover_files(directory, on_error=mh.unreadable)
        except OSError as error:
            # Nothing to load, so trlc doesn't run at all: its checks didn't
            # run either, rather than running on no files.
            mh.unreadable(directory, error)
            return Project(directory=directory, records={},
                           diagnostics=mh.diagnostics, stamps={},
                           checks=ChecksStatus.NOT_RUN,
                           checks_skipped_by=mh.diagnostics[0])
        log.debug("found %d files", len(paths))
        for path in paths:
            log.debug("file %s", path)
        stamps = stamp_files(paths)

        sm = TrackingSourceManager(mh)
        self.register(sm, mh, paths)
        sm.process_from = len(mh.diagnostics)
        self.run_trlc(sm, mh, directory)
        sm.process_to = len(mh.diagnostics)

        # Before building the Project: the snapshot adds to the diagnostics.
        records = self.snapshot(sm.stab, mh)
        ranges = self.record_ranges(sm.stab, records, mh)
        records = mark_checks_stopped(mh.diagnostics, records)
        diagnostics = attach(mh.diagnostics, records, ranges)
        checks, cause = checks_status(sm, diagnostics)
        return Project(
            directory=directory,
            records=records,
            diagnostics=diagnostics,
            stamps=stamps,
            checks=checks,
            checks_skipped_by=None if cause is None else diagnostics[cause],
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
        # trlc's own targets aren't used: when a file fails to parse,
        # process() stops before resolving references, and a record that
        # failed above must not be a link (class diagrams, snapshot_value).
        return {fqn: replace(record, fields=resolve_fields(record.fields,
                                                           records))
                for fqn, record in records.items()}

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
            fields=tuple(Field(name, ProjectLoader.snapshot_value(value))
                         for name, value in obj.field.items()),
        )

    @staticmethod
    def record_ranges(stab, records, mh):
        """Each shown record's file and lines: from its first line to its
        closing brace, or, where the braces can't be matched, to its last
        field value in the same file (class diagrams, attach()).

        A record whose lines can't be read has no range, so diagnostics
        are only attached to it when trlc tagged them; the failure is
        reported like a failed snapshot.
        """
        braces = ClosingBraces()
        ranges = {}
        for obj in stab.iter_record_objects():
            try:
                fqn = obj.fully_qualified_name()
            except Exception:
                continue  # its snapshot failed, and was reported, already
            if fqn not in records:
                continue
            try:
                file, first = obj.location.file_name, obj.location.line_no
                last = (braces.closing_line(file, obj.name, first,
                                            obj.location.col_no)
                        or last_value_line(obj, file, first))
                ranges[fqn] = (file, first, last)
            except Exception as error:
                location = getattr(obj, "location", None)
                mh.internal_error(
                    error,
                    file=getattr(location, "file_name", None) or "",
                    line=getattr(location, "line_no", None),
                    what=f"cannot find the lines of record "
                         f"{getattr(obj, 'name', None) or '?'}")
        return ranges

    @staticmethod
    def snapshot_value(expression):
        """Copy one field value (class diagrams, the snapshot_value()
        table). Anything else is a bug, which snapshot() reports as an
        internal error for this record."""
        if isinstance(expression, ast.Record_Reference):
            return ReferenceValue(reference_fqn(expression))
        if (isinstance(expression, ast.String_Literal)
                and expression.has_references):
            references = tuple(ReferenceValue(reference_fqn(reference))
                               for reference in expression.references)
            return MarkupValue(expression.value, references,
                               markup_spans(expression.value,
                                            len(references)))
        if isinstance(expression, ast.Array_Aggregate):
            return ListValue(tuple(ProjectLoader.snapshot_value(item)
                                   for item in expression.value))
        if isinstance(expression, ast.Tuple_Aggregate):
            # value is keyed in name order; the type has declaration order.
            return TupleValue(expression.typ.name, tuple(
                Field(component.name, ProjectLoader.snapshot_value(
                    expression.value[component.name]))
                for component in expression.typ.iter_components()))
        if isinstance(expression, (ast.Null_Literal, ast.Implicit_Null)):
            return NullValue()
        return TextValue(literal_text(expression))


def log_load(project, seconds):
    """Log what a load found (Debug_Option): its records, each diagnostic
    with its location and kind, and how long it took. The files were
    logged as they were found, so they show even if the load fails."""
    for fqn in project.records:
        log.debug("record %s", fqn)
    for diagnostic in project.diagnostics:
        location = diagnostic.shown_file(project.directory)
        if diagnostic.line is not None:
            location += f":{diagnostic.line}"
        # One entry per diagnostic: a message's further lines, as an
        # internal error's can have, are indented under it.
        log.debug("%s: %s: %s", location, diagnostic.kind.value,
                  diagnostic.message.replace("\n", "\n    "))
    log.debug("loaded %s in %.3f s: %d records, %d diagnostics,"
              " checks %s", project.directory, seconds,
              len(project.records), len(project.diagnostics),
              project.checks.value)


def reference_fqn(reference):
    """trlc fills in the package even where the source leaves it out."""
    return reference.package.name + "." + reference.name


def literal_text(expression):
    """A number, Boolean, enumeration or plain string as the source would
    write it. trlc's to_string() writes decimals as fractions and Booleans
    in Python's spelling, so only enumerations use it."""
    if isinstance(expression, ast.Unary_Expression):
        signs = {ast.Unary_Operator.MINUS: "-", ast.Unary_Operator.PLUS: "+"}
        return signs[expression.operator] + literal_text(expression.n_operand)
    if isinstance(expression, ast.Boolean_Literal):
        return "true" if expression.value else "false"
    if isinstance(expression, ast.Decimal_Literal):
        return decimal_text(expression.value)
    if isinstance(expression, ast.Enumeration_Literal):
        return expression.to_string()
    if isinstance(expression, (ast.Integer_Literal, ast.String_Literal)):
        return str(expression.value)
    raise TypeError(f"unexpected field value {type(expression).__name__}")


# A markup string's reference lists, and each name in one, as trlc's
# Markup_Lexer reads them: an ASCII identifier, optionally qualified by its
# package, with whitespace (str.isspace(), as trlc skips it) around the dot.
REFLIST = re.compile(r"\[\[(.*?)\]\]", re.DOTALL)
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\s*\.\s*[A-Za-z][A-Za-z0-9_]*)?")


def markup_spans(text, count):
    """The (start, end) in a markup string's text of each name in its
    [[...]] lists, in order, as trlc lists their references. trlc's
    Record_Reference locations point into the source literal, which
    differs from text by escapes and a triple-quoted string's indent, so
    the names are found in text itself. Should they not number count,
    which a string trlc accepted can't give, there are none: no link
    beats a wrong one."""
    spans = tuple((reflist.start(1) + name.start(),
                   reflist.start(1) + name.end())
                  for reflist in REFLIST.finditer(text)
                  for name in NAME.finditer(reflist.group(1)))
    return spans if len(spans) == count else ()


def decimal_text(fraction):
    """A decimal literal's Fraction, exactly, in decimal, with at least one
    digit after the point, so it reads as a decimal: 5/4 is 1.25, 2 is 2.0.
    A literal written in decimal always has a denominator of 2s and 5s."""
    twos = fives = 0
    rest = fraction.denominator
    while rest % 2 == 0:
        rest, twos = rest // 2, twos + 1
    while rest % 5 == 0:
        rest, fives = rest // 5, fives + 1
    if rest != 1:
        raise ValueError(f"{fraction} has no exact decimal")
    places = max(twos, fives, 1)
    digits = str(abs(fraction.numerator) * 10 ** places
                 // fraction.denominator).rjust(places + 1, "0")
    whole, point = digits[:-places], digits[-places:].rstrip("0") or "0"
    return ("-" if fraction < 0 else "") + whole + "." + point


def resolve_fields(fields, records):
    return tuple(replace(field, value=resolve(field.value, records))
                 for field in fields)


def resolve(value, records):
    """value with every reference in it marked resolved exactly when
    records holds its target."""
    if isinstance(value, ReferenceValue):
        return replace(value, resolved=value.target_fqn in records)
    if isinstance(value, MarkupValue):
        return replace(value, references=tuple(
            resolve(reference, records) for reference in value.references))
    if isinstance(value, ListValue):
        return replace(value, items=tuple(resolve(item, records)
                                          for item in value.items))
    if isinstance(value, TupleValue):
        return replace(value, fields=resolve_fields(value.fields, records))
    return value


class ClosingBraces:
    """Finds the line of a record's closing brace with trlc's own lexer.

    trlc keeps only a record's first line, and drops a field value that
    fails to parse, so the last value it kept can end before the errors
    inside the record. Each file is read and lexed once. A .trlc.md file
    is skipped: its TRLC is inside Markdown, which the lexer can't read.
    """

    def __init__(self):
        self.files = {}

    def closing_line(self, file, name, line, column):
        """The line of the brace closing the record whose name is at line
        and column, or None if the braces can't be matched.

        The name is found by its position, not just its text: the type
        before it can have the same name. A file changed since trlc read
        it no longer has the name there, so it falls back too.
        """
        if file not in self.files:
            # Before lexing: a lexer that fails is tried once per file.
            self.files[file] = []
            self.files[file] = self.tokens(file)
        tokens = self.files[file]
        for index, token in enumerate(tokens):
            if (token.kind, token.value, token.location.line_no,
                    token.location.col_no) == ("IDENTIFIER", name, line,
                                               column):
                return matching_brace(tokens, index + 1)
        return None

    @staticmethod
    def tokens(file):
        if not file.endswith(".trlc"):
            return []
        try:
            with open(file, encoding="utf-8") as stream:
                content = stream.read()
        except (OSError, UnicodeDecodeError):
            return []
        # The diagnostics of lexing again were collected already, once:
        # this handler's are thrown away.
        lexer = TRLC_Lexer(CollectingMessageHandler(), file, content)
        tokens = []
        try:
            while (token := lexer.token()) is not None:
                tokens.append(token)
        except TRLC_Error:
            pass  # a lexer error: the tokens before it still count
        return tokens


def matching_brace(tokens, start):
    """The line of the brace closing the one at tokens[start], or None."""
    if start >= len(tokens) or tokens[start].kind != "C_BRA":
        return None
    depth = 0
    for token in tokens[start:]:
        if token.kind == "C_BRA":
            depth += 1
        elif token.kind == "C_KET":
            depth -= 1
            if depth == 0:
                return token.location.line_no
    return None


def last_value_line(obj, file, first):
    """The line of the record's last field value in its own file: a value
    from the .rsl file, such as a frozen one, doesn't count."""
    last = first
    for value in obj.field.values():
        for expression in expressions(value):
            location = expression.location
            if location.file_name == file:
                last = max(last, location.line_no)
    return last


def expressions(value):
    """value and every expression inside it, so a list spread over several
    lines ends at its last item."""
    yield value
    if isinstance(value, ast.Array_Aggregate):
        for item in value.value:
            yield from expressions(item)
    elif isinstance(value, ast.Tuple_Aggregate):
        for item in value.value.values():
            yield from expressions(item)


def mark_checks_stopped(diagnostics, records):
    """records, with checks_stopped set on each record whose checks a
    fatal error ended (Record_Checks_Stopped, activity diagram 3).

    Only a diagnostic trlc tagged with a record while checking counts.
    Every fatal error trlc raises there ends that record's checks, and
    trlc's loop moves on to the next record: a failed fatal check, a check
    that evaluates to null or has a null operand, a division by zero, a
    bad index, and so on. A fatal parse error is never tagged; it stops
    every record's checks, which Project.checks says. trlc's ice_loc() is
    tagged but not fatal: it ends the whole loop, which Project.checks
    says too, and any other exception is reported once the loop has
    cleared current_record, so it isn't tagged.
    """
    stopped = {diagnostic.record for diagnostic in diagnostics
               if diagnostic.fatal and diagnostic.record in records}
    return {fqn: replace(record, checks_stopped=True) if fqn in stopped
            else record
            for fqn, record in records.items()}


def attach(diagnostics, records, ranges):
    """Each diagnostic with the record it belongs to, or None (activity
    diagram 3, Unattached_Diagnostics).

    One that trlc tagged with a record while checking keeps it if that
    record is in the project. Any other belongs to the record whose lines
    hold it, in the same file; where two records share a line, the one
    that starts on it. The rest belong to no record, such as an
    error between records or in a .rsl file.
    """
    by_file = {}
    for fqn, (file, first, last) in ranges.items():
        by_file.setdefault(file, []).append((first, last, fqn))
    attached = []
    for diagnostic in diagnostics:
        if diagnostic.record is not None:
            record = diagnostic.record if diagnostic.record in records \
                else None
        else:
            # On a line like "} Item B {", the record that starts there.
            holding = [(first, fqn)
                       for first, last, fqn in by_file.get(diagnostic.file, ())
                       if diagnostic.line is not None
                       and first <= diagnostic.line <= last]
            record = max(holding)[1] if holding else None
        attached.append(replace(diagnostic, record=record))
    return tuple(attached)
