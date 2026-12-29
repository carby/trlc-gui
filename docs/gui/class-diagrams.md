# TRLC GUI class diagrams

These diagrams design the classes behind the "TRLC GUI" lifeline in
[`sequence-diagrams.md`](sequence-diagrams.md). The control flow inside them
is in [`activity-diagrams.md`](activity-diagrams.md), and `App`'s states are
in [`state-diagrams.md`](state-diagrams.md). The design follows these
constraints: `Use_TRLC_API`, `Tkinter_GUI`, `Minimal_Dependencies` and
`Read_Only`.

Class members are written as Python type annotations, for example
`records: Mapping[str, Record]`. Mermaid's `~` generics and `namespace` blocks
are avoided because they need Mermaid 10.3 or later.

## 1. Layers

The code is split into two layers, and only the UI layer imports Tkinter:

- **Model:** finds the files, loads them with trlc, and turns the result
  into plain, immutable Python objects. It can be tested without a display.
- **UI:** shows those objects with Tkinter, and passes the user's actions to
  one controller, `App`.

No widget sees a trlc object, so only the model layer has to change if trlc's
AST changes. [`component-diagrams.md`](component-diagrams.md) shows how
these layers are split into modules, which thread each runs on, and the
import rules that keep them apart.

```mermaid
flowchart LR
    cli["cli<br/>main()"]
    subgraph ui [UI layer: Tkinter]
        app[App]
        views["RecordTree, DetailsPane,<br/>DiagnosticsPane, SearchBar,<br/>StaleBanner, ChecksBanner,<br/>StatusBar"]
    end
    subgraph model [Model layer: no Tkinter]
        bg[BackgroundLoader]
        loader[ProjectLoader]
        watcher[FileWatcher]
        disc["discovery<br/>discover_files()"]
        project["Project, Record,<br/>Diagnostic, …"]
    end
    trlc[(trlc package)]

    cli --> app
    app --> views
    app --> bg
    app --> watcher
    bg --> loader
    loader --> disc
    watcher --> disc
    views --> project
    loader --> project
    loader --> trlc
```

## 2. Model layer: loading

```mermaid
classDiagram
    direction LR

    class Source_Manager {
        <<trlc>>
        +stab: Symbol_Table
        +register_file(name) bool
        +process() Symbol_Table
        +perform_checks() bool
    }
    class Message_Handler {
        <<trlc>>
        +emit(location, kind, message, fatal, extrainfo, category)
        +ice_loc(location, message)
    }

    class TrackingSourceManager {
        +checks_started: bool
        +checks_finished: bool
        +process_from: int
        +process_to: int
        +perform_checks() bool
    }
    class CollectingMessageHandler {
        +diagnostics: list[Diagnostic]
        +current_record: str | None
        +emit(location, kind, message, fatal, extrainfo, category)
        +ice_loc(location, message)
        +unreadable(path, error)
        +internal_error(error, file, line, what)
    }
    class TrlcInternalError {
        <<exception>>
        +index: int
    }
    Source_Manager <|-- TrackingSourceManager
    Message_Handler <|-- CollectingMessageHandler
    TrackingSourceManager --> CollectingMessageHandler : sets current_record
    CollectingMessageHandler ..> TrlcInternalError : raises

    class discovery {
        <<module>>
        +EXCLUDED_DIRS: Pattern
        +discover_files(directory, on_error) list[Path]
        +stamp_files(paths) dict[Path, tuple[int, int]]
    }

    class ProjectLoader {
        +load(directory) Project
        -build(directory) Project
        -register(sm, mh, paths)
        -run_trlc(sm, mh, directory)
        -snapshot(stab, mh) dict[str, Record]
        -snapshot_record(obj) Record
        -snapshot_value(expression) FieldValue
        -record_ranges(stab, records, mh)
    }
    ProjectLoader ..> discovery : uses
    ProjectLoader ..> TrackingSourceManager : creates
    ProjectLoader ..> CollectingMessageHandler : creates
    ProjectLoader ..> Project : builds
    ProjectLoader ..> ClosingBraces : creates
    ProjectLoader ..> mark_checks_stopped : calls
    ProjectLoader ..> attach : calls

    class ClosingBraces {
        -files: dict[str, list[Token]]
        +closing_line(file, name, line, column) int | None
    }
    class mark_checks_stopped {
        <<function>>
        mark_checks_stopped(diagnostics, records) dict[str, Record]
    }
    class attach {
        <<function>>
        attach(diagnostics, records, ranges) tuple[Diagnostic]
    }

    class BackgroundLoader {
        -loader: ProjectLoader
        -pause: CollectorPause
        -generation: int
        -latest: int
        -results: Queue[LoadResult]
        +__init__(loader, pause)
        +start(directory) int
        +poll() LoadResult | None
        +busy() bool
        -run(directory, generation)
    }
    class LoadResult {
        <<frozen dataclass>>
        +generation: int
        +project: Project | None
        +error: str | None
    }
    class CollectorPause {
        -gc: module
        -lock: Lock
        -count: int
        -was_enabled: bool
        +__init__(collector)
        +enter()
        +exit()
    }
    BackgroundLoader --> ProjectLoader
    BackgroundLoader --> CollectorPause : PAUSE, shared
    BackgroundLoader ..> LoadResult : creates

    class FileWatcher {
        -directory: Path | None
        -stamps: Mapping[Path, tuple[int, int]] | None
        -differs: bool | None
        -watch_count: int
        -interval: float
        -lock: Lock
        -wake: Event
        -scan: Callable
        -clock: Callable
        +__init__(scan, clock)
        +start()
        +watch(directory, stamps)
        +changed() bool | None
        -run()
        -step()
    }
    class scan {
        <<function>>
        scan(directory) dict[Path, tuple[int, int]]
    }
    FileWatcher ..> scan : default
    FileWatcher ..> discovery : uses
```

## 3. Model layer: the project snapshot

```mermaid
classDiagram
    direction LR

    class Project {
        <<frozen dataclass>>
        +directory: Path
        +records: Mapping[str, Record]
        +diagnostics: tuple[Diagnostic]
        +checks: ChecksStatus
        +checks_skipped_by: Diagnostic | None
        +stamps: Mapping[Path, tuple[int, int]]
        -_counts: Mapping[str, tuple[int, int]]
        +tree() tuple[PackageNode]
        +search(text) tuple[Record]
        +unattached() tuple[Diagnostic]
        +counts(fqn) tuple[int, int]
    }
    class Record {
        <<frozen dataclass>>
        +fqn: str
        +name: str
        +type_name: str
        +package: str
        +sections: tuple[str]
        +file: str
        +line: int
        +fields: tuple[Field]
        +checks_stopped: bool
    }
    class Field {
        <<frozen dataclass>>
        +name: str
        +value: FieldValue
    }
    class FieldValue {
        <<abstract>>
    }
    class TextValue {
        +text: str
    }
    class NullValue
    class ReferenceValue {
        +target_fqn: str
        +resolved: bool
    }
    class MarkupValue {
        +text: str
        +references: tuple[ReferenceValue]
        +spans: tuple[tuple[int, int]]
    }
    class ListValue {
        +items: tuple[FieldValue]
    }
    class TupleValue {
        +type_name: str
        +fields: tuple[Field]
    }
    class Diagnostic {
        <<frozen dataclass>>
        +file: str
        +line: int | None
        +kind: DiagnosticKind
        +message: str
        +explanation: str | None
        +category: str | None
        +fatal: bool
        +record: str | None
        +traceback: str | None
    }
    class PackageNode {
        <<frozen dataclass>>
        +name: str
        +children: tuple[SectionNode | Record]
    }
    class SectionNode {
        <<frozen dataclass>>
        +name: str
        +children: tuple[SectionNode | Record]
    }
    class ChecksStatus {
        <<enumeration>>
        COMPLETE
        NOT_RUN
        STOPPED
    }
    class DiagnosticKind {
        <<enumeration>>
        ERROR
        WARNING
        CHECK_ERROR
        CHECK_WARNING
        ISSUE
        INTERNAL_ERROR
    }

    Project "1" *-- "*" Record
    Project "1" *-- "*" Diagnostic
    Record "1" *-- "*" Field
    Field "1" *-- "1" FieldValue
    FieldValue <|-- TextValue
    FieldValue <|-- NullValue
    FieldValue <|-- ReferenceValue
    FieldValue <|-- MarkupValue
    FieldValue <|-- ListValue
    FieldValue <|-- TupleValue
    MarkupValue "1" *-- "*" ReferenceValue
    ListValue "1" *-- "*" FieldValue
    TupleValue "1" *-- "*" Field
    Diagnostic --> DiagnosticKind
    Project --> ChecksStatus
    Project ..> PackageNode : tree()
    PackageNode "1" o-- "*" SectionNode
    PackageNode "1" o-- "*" Record
    SectionNode "1" o-- "*" SectionNode
    SectionNode "1" o-- "*" Record
```

### How the model meets the requirements

**Finding and reading files**
- **`discovery.discover_files()`** walks the directory with `os.walk`, in
  sorted order. It doesn't follow symlinked directories, skips directories
  that match `EXCLUDED_DIRS` (`^bazel-.*$`, as the trlc command-line tool
  does), and returns the `.rsl`, `.trlc` and `.trlc.md` files
  (`Discover_Files`). `ProjectLoader` and `FileWatcher` both use it, so the
  watcher watches exactly the files trlc loads.
  - It raises `OSError` if the root directory can't be read.
  - It calls `on_error(path, error)` for each subdirectory it can't read,
    and keeps walking. Without that callback, `os.walk` skips such a
    directory silently. The loader turns each call into an `ERROR`
    diagnostic, and the watcher ignores them (`Unreadable_Files`).
- **`discovery.stamp_files()`** returns `(st_mtime_ns, st_size)` for each
  path, and skips files it can't stat. `ProjectLoader.load()` calls it right
  after discovery, before any file is read, and keeps the result as
  `Project.stamps`. So the stamps describe exactly the files the project
  was read from, and any change made while trlc reads them shows up later
  as a difference. A directory that can't be read gets empty stamps.
- **`ProjectLoader.register()`** calls `register_file()` once per path. trlc's
  `register_directory()` asserts that the directory exists and opens files
  outside any `try`, so one unreadable file would stop the whole load.
  - An `OSError`, or an `AssertionError` from a file that vanished after the
    walk, becomes an `ERROR` diagnostic, "cannot read PATH", and the next
    file is registered.
  - A missing project directory becomes one such diagnostic and an empty
    project (`Unreadable_Files`).

**Containing trlc failures**
- **Each of trlc's calls is guarded on its own** with `except (Exception,
  SystemExit)`: `ProjectLoader.register()` guards every `register_file()`,
  and `ProjectLoader.run_trlc()` guards `process()`. So an internal error
  while registering one file loses only that file. That catches
  `SystemExit`, failed asserts and `TrlcInternalError`, but not
  `KeyboardInterrupt` or `GeneratorExit`, which aren't failures. A caught
  exception goes to `CollectingMessageHandler.internal_error()`, which
  makes it an `INTERNAL_ERROR` diagnostic with its `traceback`, also
  printed to stderr (`Contain_TRLC_Failures`). An exception other than
  `TrlcInternalError` has no location, so the diagnostic names the file
  being registered, or the project directory for `process()`, and says
  "internal trlc error: Type: message". One from `ice_loc()` keeps trlc's
  location.
- **`CollectingMessageHandler.ice_loc()`** replaces trlc's version, which
  emits a message and then calls `sys.exit(1)`. Instead it stores a single
  `INTERNAL_ERROR` diagnostic at trlc's location, with trlc's "please report
  this" text as its explanation, and raises `TrlcInternalError`, which
  carries that diagnostic's `index`. `internal_error()` adds the traceback
  to that same diagnostic, so an internal error appears once, not twice.
  `TrlcInternalError` is not a `TRLC_Error`, so trlc's own `except
  TRLC_Error` blocks don't swallow it.

**Collecting diagnostics**
- **`CollectingMessageHandler.emit()`** stores a `Diagnostic` instead of
  printing it. It keeps:
  - trlc's `extrainfo` as `explanation`, `category`, and the `fatal` flag;
  - `current_record` as `record`, when it is set.

  When `fatal` is true, `emit()` still raises `TRLC_Error`. trlc's error
  recovery depends on that, and `Check.perform()` would otherwise hit
  `assert isinstance(result.value, bool)`.
- **Kind mapping.** trlc's `Kind` maps to `DiagnosticKind` like this:
  - `SYS_ERROR` becomes `ERROR`, and `SYS_WARNING` becomes `WARNING`.
  - `SYS_CHECK` becomes `ISSUE`. trlc's linter emits these for problems in
    the `.rsl` model, such as an abstract type with no extensions or
    impossible array bounds. They carry a lint `category`, for example
    `impossible_array_types`, and they don't stop the checks. The GUI labels
    them "issue", like the trlc command-line tool, so they can be told apart
    from the user's own check warnings. In the record list, an issue counts
    as a warning (`Diagnostic_Counts_In_List`).
  - `USER_ERROR` becomes `CHECK_ERROR`, and `USER_WARNING` becomes
    `CHECK_WARNING`.

**Checks phase**
- **`TrackingSourceManager.perform_checks()`** sets `checks_started`, then
  runs the same loop as trlc's own method: every `Record_Object` of every
  `Package` in `stab`. Before each record it sets `mh.current_record`. Two
  things follow:
  - `Project.checks` is exact (`Checks_Not_Run`), because trlc calls
    `perform_checks()` only when every earlier phase succeeded.
    `checks_finished` is set after the loop:
    - `COMPLETE`: the loop finished.
    - `STOPPED`: the loop started, but an internal error ended it early.
      `checks_skipped_by` is that internal error.
    - `NOT_RUN`: the loop never started. `checks_skipped_by` is the first
      error `process()` reported.

    Only what `process()` reported can be the cause, so the loader sets
    `process_from` and `process_to` around it: an error the loader reports
    itself, such as an unreadable file, doesn't stop trlc's checks. An
    internal error earlier in `process()` would have ended it before the
    checks, so for `STOPPED` the first internal error is the checks' own.
    `checks_status()` in the loader module works this out, and the cause
    is taken from the attached diagnostics, so it is one of
    `Project.diagnostics`. A failed `fatal` check raises `TRLC_Error`,
    which the loop catches: it ends that record's checks only.
    `Project.checks` and `checks_skipped_by` have no defaults, so no
    `Project` can claim by default that every check ran.
  - Every diagnostic from the checks phase knows its record. That includes
    errors whose location points into the `.rsl` file, such as
    `null dereference`, division by zero, or a check anchored to a default
    value.

  A fatal diagnostic tagged with a record sets `Record.checks_stopped`
  (`Record_Checks_Stopped`). Every fatal error trlc raises while checking
  a record ends that record's checks, and the loop moves on to the next
  record, so its later checks never run. The requirement names a failed
  `fatal` check and a check that evaluates to null; a null operand,
  division by zero, a bad index and a fatal check on a tuple's components
  end them the same way, so they set it too.
  - `mark_checks_stopped()`, in the loader module, sets it from
    `mh.diagnostics` before `attach()`, while "tagged" still means "tagged
    by the checks loop": `attach()` gives parse diagnostics a record too,
    by line, and a fatal parse error must not mark one.
  - trlc's `ice_loc()` is tagged but not fatal: it ends the whole loop,
    which `Project.checks` reports as `STOPPED`. Any other exception
    reaches `run_trlc()` after the loop has cleared `current_record`, so
    it isn't tagged.
  - `Record` is frozen, so a marked record is a `replace()`d copy.

  The loop is a small copy of trlc code. A unit test pins it to the trlc
  version, so a change in trlc shows up as a failing test.

**Building the snapshot**
- **`attach()`**, in the loader module, attaches the remaining, parse-phase
  diagnostics by file and line, using the ranges from
  `ProjectLoader.record_ranges()`. trlc gives a record only its start
  location, so a record's range is computed:
  - It starts at the record's own line.
  - It ends at its closing brace, found by `ClosingBraces` with trlc's own
    `TRLC_Lexer`, once for each file. The record's name is found by its
    line and column, since the type before it can have the same name; a
    file changed since trlc read it no longer has the name there, and falls
    back as below. trlc drops a field value that fails
    to parse, so the last value it kept can end before the errors inside
    the record.
  - Where the braces can't be matched, and in a `.trlc.md` file, it ends at
    the line of its last field value in the same file, the items of a list
    or tuple included. Values from another file, such as a frozen value in
    the `.rsl` file, are ignored.
  - A record whose lines can't be found is reported as an internal error,
    and has no range.

  A diagnostic in the same file whose line falls in a record's range belongs
  to that record; on a line two ranges share, such as `} Item B {`, to the
  record that starts there. A check-phase diagnostic tagged with a record that isn't in
  `records` stays unattached, so a jump or count never points at a missing
  record. Errors such as "required component missing" point at the
  record's name, so they are inside the range. Anything else stays unattached
  and is listed as "no record" (`Unattached_Diagnostics`), for example a
  parse error in a section header between two records. A record with no
  fields covers only its first line.
- **`ProjectLoader.snapshot()`** copies `sm.stab` into `Record` objects even
  when `process()` returned `None` (`Partial_Results`). Each record is copied
  by `snapshot_record()`, inside its own guard. A record that fails goes to
  `internal_error()` like a trlc failure, so an `ice_loc()` while reading a
  value is reported once. It becomes an `INTERNAL_ERROR` diagnostic at the
  record's location, read so that a broken name or location can't fail the
  guard itself, with its `traceback`, also printed to stderr. The rest of
  the project is still shown. The guard catches `Exception`: reading the
  AST doesn't call `sys.exit()`, since `ice_loc()` raises
  `TrlcInternalError` instead.
- **`snapshot_value()`** covers every kind of trlc value:

  | trlc expression | FieldValue |
  |---|---|
  | `Record_Reference` | `ReferenceValue(target_fqn=package.name + "." + name)`; `resolved` is set afterwards, see below (`Unresolved_References`) |
  | `String_Literal` with `references` (markup strings) | `MarkupValue`, keeping every embedded reference, and in `spans` where each one's name is in the text (see below) |
  | `Array_Aggregate` | `ListValue` |
  | `Tuple_Aggregate` | `TupleValue`, so references inside tuples stay followable |
  | `Null_Literal`, `Implicit_Null`, a missing optional field | `NullValue` |
  | Integer, decimal (a `Fraction`), Boolean, enumeration, plain string, negative numbers (`Unary_Expression`) | `TextValue`, in TRLC's own spelling |

  - **Text in TRLC's spelling.** trlc's `to_string()` writes a decimal as
    a fraction (`0.5` as `1/2`) and a Boolean as Python does (`False`), so
    `literal_text()` writes them itself: decimals exactly, in decimal, with
    at least one digit after the point (`2.0`), and `true` and `false`.
    Integers are in decimal, so `0x1F` shows as `31`: trlc keeps only the
    value. Only enumerations use `to_string()` (`Level.High`). A unary
    expression is its sign (trlc's parser makes only `-` and `+` in a
    value) and its operand.
  - **Fields in declaration order.** `Record.fields` follows the record
    type's components, set or not, inherited ones first; a frozen field
    has its frozen value. An optional tuple part left out is `NullValue`. A tuple's fields follow
    `Tuple_Type.iter_components()`: its `value` dict is in name order.
  - **Where each markup reference's name is.** `markup_spans()` finds
    each name inside the text's `[[...]]` lists as trlc's markup lexer
    reads it: an ASCII identifier, optionally qualified by its package,
    with whitespace around the dot. trlc lists the references in the
    order they are written, so the nth name is the nth reference. The
    names are found in the value, not from trlc's token locations: those
    point into the source literal, which differs from the value by
    escapes and a triple-quoted string's indent. Should the names and the
    references ever differ in number, `spans` is empty, so the string
    shows with no links rather than wrong ones (`Follow_References`).
  - **A markup string is a `MarkupValue`** whether or not it has references
    in it.
  - **Any other expression is a bug.** `snapshot_value()` raises
    `TypeError`, which the record's guard in `snapshot()` reports as an
    internal error, so a newer trlc with a new kind of value leaves out
    that record and loads the rest.

  After the snapshot, a second pass sets `resolved` on every reference: it
  is `True` exactly when `target_fqn` is in `records`. trlc's own `target`
  isn't used. When any `.trlc` file fails to parse, `process()` returns
  before `resolve_record_references()`, so a reference to a record declared
  later has no `target` even though the record exists (found in the first
  architecture review). Looking the name up also covers a record whose own
  snapshot failed: following a link never leads to a missing record, and
  never marks a link to a loaded record as unresolved.

**One directory, one project**
- **`ProjectLoader.load()` resolves the directory first** (`Path.resolve()`).
  `Project.directory`, the file paths and the diagnostics' file names are
  all absolute, so `.` and the same directory picked with Ctrl+O are the
  same project when `App` compares directories (`Fresh_State_On_Open`,
  `Keep_State_On_Reload`). Found in the first architecture review.

**The debug log** (`Debug_Option`)
- **The model logs what each load found** to the `trlc_gui.model.*`
  loggers, at DEBUG level. They print nothing unless `cli` turns them on
  for `--debug`:
  - **`ProjectLoader.load()`** times `build()`, which does the load and
    logs the directory, and each file once discovery has found them, so
    they show even if a later step fails. Then `log_load()` logs each record,
    each diagnostic as `FILE:LINE: kind: message` with the file as the
    views show it, and a summary: the time, the counts and the checks
    status. Without DEBUG on, `log_load()` doesn't run, so a large
    project pays nothing for it.
  - **`BackgroundLoader`** logs each load's start, with its generation
    and directory; its end, with the time including the end-of-load
    collection, which `load()` doesn't time, or its error, so the stack
    trace on stderr can be matched to its `load-N`; each result `poll()`
    drops; and the one it returns, as shown. So `Latest_Load_Wins` can
    be followed, and a slow load timed from start to screen.
  - **A message of several lines**, as an internal error's can be, has
    its further lines indented, so each entry still starts with the
    prefix.
- **Each line is prefixed by `cli`** with `trlc-gui:`, the time and the
  thread, `MainThread` or `load-N`, so overlapping loads can be told
  apart.

**The record list**
- **`Project.tree()`** groups every record by package, then by its
  sections, nested as they are nested in the files (`Record_List`).
  Packages are sorted by name. Inside a package, records and sections come
  in the order they first appear, by file and then line, so the tree reads
  like the files. Files are compared by their path parts, so the files of
  one directory stay together. A section that several files add to is one node; the
  same section name under another parent or package is another node. The
  nodes are frozen like the rest of the snapshot.
- **`RecordTree.show()`** inserts that tree into a `ttk.Treeview`, with
  every package and section open, so every record is in view. `records`,
  the full names the search found, filters it: a package or section left
  with no record is dropped, and `None` lists every record (`Search`).
  A record's
  row has its `fqn` as item id, which `select(fqn)` uses; package and
  section rows get Tk's own ids, which never contain a dot, so they can't
  clash with one.
- **The Problems column** says, in words, how many errors and warnings
  belong to the record, from `Project.counts()`
  (`Diagnostic_Counts_In_List`), then "checks stopped" if its
  `checks_stopped` is set (`Record_Checks_Stopped`): "2 errors,
  1 warning", "1 warning", "1 error, checks stopped". A count of none is
  left out, and a record with no diagnostics shows nothing.
  `problems_text()` builds it.
  - `show()` works out every record's text for the whole project, not
    just what the search lists, and displays the column, through
    `displaycolumns`, only if one of them says something. So the column
    doesn't come and go, or change width, while typing, and a clean
    project keeps the width for the names.
  - `fit()` makes it, and the Type column, as wide as its longest text
    or its heading, plus `CELL_PADDING`, up to `PROBLEMS_MAX_WIDTH` and
    `TYPE_MAX_WIDTH`. Each is measured in the font the theme gives it,
    `style_font()`: the rows' for the texts, the headings' for the
    heading. `CELL_PADDING` is an allowance, since no theme reports its
    cell padding as one number; a test measures every installed theme
    against it, as for `SASH`. The widths are worked out in `show()`, and
    again in `rescale()` when the text size changes, with the caps and
    `NAME_MIN_WIDTH` multiplied by the zoom factor (`Zoom_Text`).
  - The caps keep the names more than `NAME_MIN_WIDTH` at the window's
    first size and the default text size, with the longest texts there
    are; the name column keeps `NAME_MIN_WIDTH` in any list. With larger
    text, as in a narrow list, the longest texts can reach past the list's
    right edge, until the user widens it. What a capped cell crops is still said
    in full: the `DetailsPane` says that the checks stopped, and the
    `DiagnosticsPane` lists every diagnostic the counts come from.

**Immutability**
- **`Project` really is immutable.** Collections are tuples or
  `MappingProxyType`, never `list` or `dict`. `stamps` is computed once by
  the loader, and `_counts` once, by `__post_init__()`, from the
  diagnostics, so the counts can't disagree with them. `_counts` isn't a
  field, so it isn't compared or shown. A reload builds a new `Project`
  and never changes the old one. Records are keyed by fully qualified name, so the UI can find the
  previously selected record in the new project (`Keep_State_On_Reload`).

**Background loading**
- **`BackgroundLoader`** runs every load on a daemon thread
  (`Responsive_While_Loading`):
  - **`BackgroundLoader(loader, pause)`** takes a `ProjectLoader` and a
    `CollectorPause`, or fakes in tests. It makes its own `ProjectLoader`
    when given none, so `cli` needn't import `loader`, and uses the
    process's one `CollectorPause`, `PAUSE`, when given none.
    `ProjectLoader` keeps no state between loads, and trlc none at module
    level, so two loads can run at once.
  - **`start()`** increments `generation`, starts the thread and returns the
    new generation. Only the main thread calls `start()`, `poll()` and
    `busy()`, so `generation` and `latest` need no lock.
  - **`run()`** wraps `pause.enter()` and `ProjectLoader.load()` in `try:
    … except BaseException: … finally: queue.put(…)`, so it always puts
    exactly one `LoadResult`. If the GUI's own loading code fails, it
    prints the stack trace to stderr and sets `error`. `busy()` can never
    stay true forever. In the `finally`, before the `put`, it calls
    `pause.exit()` if `enter()` finished, printing anything that raises:
    the end-of-load collection falls within the load, and collection is
    back on by the time `poll()` returns the result.
  - **`poll()`** never blocks. It drops results from older generations and
    returns only the latest one (`Latest_Load_Wins`). `busy()` is true until
    that result has been returned: `latest`, the generation `poll()`
    returned last, differs from `generation`. A dropped result that comes
    in after the latest one is dropped by the next `poll()`.
  - **No Tkinter.** Latest-wins can be tested without a display. `Project` is
    immutable, so handing it from the load thread to the main thread needs no
    locking. A dropped result is freed once `poll()` takes it from the
    queue; one that comes in after the latest, when polling has stopped,
    waits there until the next load's first `poll()`.
- **`CollectorPause`** pauses Python's cyclic garbage collector while any
  load runs (`Responsive_While_Loading`). trlc leaves its whole parse tree
  as cyclic garbage, about 125,000 objects for 5,000 records, and each
  load set off three full collections, which hold the GIL. On a reload
  they also walked the project on screen: up to 69 ms each, measured on
  2026-12-16.
  - **One for the process.** gc's state is process-wide, so every
    `BackgroundLoader` shares the module's `PAUSE`, and it counts running
    loads in `count`, under `lock`. Only load threads call `enter()` and
    `exit()`: the main thread doesn't see a superseded load end.
  - **`enter()`**, by the first load: note `gc.isenabled()` in
    `was_enabled`, `gc.freeze()` everything already in memory, and
    `gc.disable()`, unfreezing again should that raise. Later loads only
    count.
  - **`exit()`**, by the last load: `gc.collect()`, which walks only what
    the loads made since the freeze, then, even if that raised,
    `gc.unfreeze()` and `gc.enable()` if `was_enabled`. Never a collection
    after `unfreeze()`: that would walk the whole heap.
  - **It owns `gc.freeze()` for the process.** Nothing else may freeze or
    unfreeze, and the watcher thread never touches gc.
  - **Nothing leaks.** A replaced `Project` has no cycles, so refcounting
    frees it at once, frozen or not. Cyclic garbage that is frozen goes
    back to the oldest generation at `unfreeze()`, and the next full
    collection frees it. Memory peaks at one load's garbage, or the sum of
    overlapping loads', until the last one ends.
  - **Finalizers.** The collection runs on the load thread, so a cyclic
    object the main thread dropped during the load is finalized there.
    Automatic collections already ran on whichever thread allocated, so
    this isn't new.
  - **What's left** is that one collection, measured at 54 to 83 ms on
    2026-12-16 (a first load's longest gap was 36 to 47 ms), during which
    the window waits. Breaking trlc's cycles after each load would remove
    it, but would tie the loader to trlc's internals: it is on the
    [trlc wish list](../trlc-upstream-wishlist.md). A newer Python's
    collector is no fix while the GUI supports 3.11.
  - **A later full collection.** After `unfreeze()` the old heap is
    collectable again, so the next automatic full collection walks all of
    it, on whichever thread allocates, usually the main one. None was seen
    in the second after a project was shown (gaps of 11 to 15 ms); one may
    come later, when the user's actions allocate enough.

**Watching files**
- **The watcher compares the disk with the project on screen.** "Stale"
  then means exactly what `Prompt_Reload_On_Change` asks for: the files
  on disk differ from what is shown. Loads that are running, dropped or
  failed don't concern it, because only `App.swap_in()` tells it what to
  compare against.
- **`FileWatcher` scans on its own daemon thread,** so a scan never
  freezes the window, even in `$HOME` (`Responsive_While_Loading`). Its
  public methods are short and take `lock`:
  - **`watch(directory, stamps)`** is called by `App.swap_in()` on the main
    thread, with the new project's directory and stamps. It sets `differs`
    to `None` ("not compared yet"), increments `watch_count`, sets the
    interval back to 1 second, and wakes the thread so it compares at once.
  - **`changed()`** returns `differs`: `None` until the first comparison
    against these stamps, then `True` or `False`. Once it is `True`, it
    stays `True` until the next `watch()`.
- **`run()`** waits on `wake` for `interval`, then calls `step()`. An
  unexpected exception in a step is a bug: `run()` prints its stack trace
  (`Errors_To_Stderr`) and keeps watching, so a stale view never stops
  looking stale. `step()`
  does one pass of activity diagram 6; unit tests call `step()` directly,
  with a fake `scan` and `clock` passed to `__init__` (a fake disk and a
  fake time). `step()` calls `scan()`, which
  stats every file from `discover_files()` outside the lock, and compares
  the result with `stamps`. Any added, deleted or changed file is a
  difference, so a deleted directory counts as one. If a `watch()` came in
  during the scan (`watch_count` changed), the result is thrown away. Once
  `differs` is `True`, the thread stops scanning until the next `watch()`.
  Using `os.scandir` avoids a `watchdog` dependency
  (`Minimal_Dependencies`). Activity diagram 6 shows the whole loop.
- **Scan interval.** If a scan takes longer than 10% of `interval`, for
  example when `trlc-gui` is started in `$HOME`, `interval` doubles, up to
  30 seconds. `watch()` sets it back to 1 second.

## 4. UI layer

```mermaid
classDiagram
    direction LR

    class cli {
        <<module>>
        +main(argv) int
        -parse_args(argv) Namespace
        -enable_crash_trace() bool
        -log_to_stderr()
    }

    class App {
        -root: Tk
        -panes: ttk.PanedWindow
        -columns: ttk.PanedWindow
        -banners, search_area, list_area: ttk.Frame
        -details_area, diagnostics_area: ttk.Frame
        -status_frame: ttk.Frame
        -record_tree: RecordTree
        -details: DetailsPane
        -diagnostics: DiagnosticsPane
        -file_menu: tk.Menu
        -view_menu: tk.Menu
        -status: StatusBar
        -text_size: TextSize
        -zoom_job: str | None
        -places: list | None
        -poll_job: str | None
        -loader: BackgroundLoader
        -watcher: FileWatcher
        -project: Project | None
        -requested: Path | None
        -current: str | None
        -stale: bool
        -checking: bool
        +__init__(root, loader, watcher)
        +update_minsize()
        -clamp_panes()
        +run(directory)
        +load(directory)
        +reload()
        +choose_directory()
        +quit()
        +zoom(step)
        -can_zoom(step) bool
        -finish_zoom()
        -fits_screen(factor) bool
        -poll_files()
        -poll_load()
        -swap_in(project)
        -show_record(fqn, clear_search)
        -clear_record()
        -on_record_selected(fqn: str | None)
        -on_follow(fqn)
        -on_diagnostic_selected(diagnostic)
        -on_search(text)
        -on_escape(event)
    }

    class TextSize {
        +STEPS: tuple[float, ...]$
        +factor: float
        -defaults: dict[str, int]
        +__init__(root)
        +after(step) float
        +set(factor)
    }

    class RecordTree {
        +frame: ttk.Frame
        +tree: ttk.Treeview
        +__init__(parent, on_select)
        +show(project, records)
        +place()
        +rescale(factor)
        +restore(place)
        +select(fqn) bool
        +selected() str | None
    }
    class DetailsPane {
        +frame: ttk.Frame
        -text: tk.Text
        +links: list[tuple[str, str]]
        -current_link: int | None
        +__init__(parent, on_follow)
        +show(record, directory)
        +clear()
        +place()
        +rescale(factor)
        +restore(place)
        +link_at(index) str | None
        -next_link(step)
        -follow_current()
    }
    class DiagnosticsPane {
        +frame: ttk.Frame
        +tree: ttk.Treeview
        -rows: dict[str, Diagnostic]
        -directory: Path | None
        +__init__(parent, on_select)
        +show(diagnostics, directory)
        +place()
        +rescale(factor)
        +restore(place)
        +select(diagnostic)
    }
    class SearchBar {
        +frame: ttk.Frame
        +entry: ttk.Entry
        +__init__(parent, on_change)
        +text() str
        +set_text(text)
        +clear()
        +focus()
    }
    class StaleBanner {
        +frame: ttk.Frame
        +button: ttk.Button
        -label: ttk.Label
        +__init__(parent, on_reload)
        +show()
        +hide()
    }
    class ChecksBanner {
        +frame: ttk.Frame
        +label: ttk.Label
        +__init__(parent, on_click)
        +show(status, cause, directory)
        +hide()
    }
    class StatusBar {
        +frame: ttk.Frame
        -label: ttk.Label
        +__init__(parent)
        +show_loading(directory)
        +show_error(message)
        +clear()
        +text() str
    }

    cli ..> App : creates
    App *-- TextSize
    App *-- RecordTree
    App *-- DetailsPane
    App *-- DiagnosticsPane
    App *-- SearchBar
    App *-- StaleBanner
    App *-- ChecksBanner
    App *-- StatusBar
    App --> BackgroundLoader
    App --> FileWatcher
    App --> Project
```

### How the UI meets the requirements

**Structure**
- **Views only display and report.** Each view wraps one Tk widget, in a
  `frame` that `App` lays out, with a scrollbar where one is needed. It gets
  callbacks such as `on_select`, `on_follow` or `on_reload` when it is
  created, and it never calls another view or the loader. `App` alone decides
  what happens, so the sequence diagrams' "TRLC GUI" lifeline is `App` plus
  its views.
- **One window** (`One_Window`). `App` lays out every view in `root`, and
  the record list, the details and the diagnostics are always on screen
  together:

  | Where | What |
  |---|---|
  | top | `StaleBanner` and `ChecksBanner`, each only while it has something to say |
  | middle, left | `SearchBar` above `RecordTree` |
  | middle, right | `DetailsPane` |
  | below the middle | `DiagnosticsPane` |
  | bottom | `StatusBar` |

  `panes` is a vertical `ttk.PanedWindow`: a horizontal one with the list
  and the details, above the diagnostics. The user can drag the dividers.
  - **Every area keeps a minimum size**: 200 pixels wide for the list and
    for the details, 150 high for the row they share, and 100 high for the
    diagnostics, each multiplied by the zoom factor (`Zoom_Text`).
    `ttk.PanedWindow` has no per-pane minimum, unlike
    `tk.PanedWindow`, and gives space by weight only when growing. So
    `App.clamp_panes()` moves any divider (`sashpos`) that leaves a pane
    below its minimum back to it, with the module function `clamp()`. It
    is bound to `<B1-Motion>` and `<ButtonRelease-1>` on both paned
    windows, so a dragged divider stops at the minimum, and runs once Tk
    is idle after their `<Configure>`: a divider moved during
    `<Configure>` itself is placed, but the panes keep their old sizes and
    overlap. A new resize replaces a clamp still pending. Each divider is
    allowed 16 pixels, since no ttk theme reports its thickness; Tk 8.6
    draws 5 or 6, and 12 in the classic theme, which a test measures.
  - **`root.minsize`** is set by `App.update_minsize()` once the window is
    built: the pane minimums, plus the dividers, the search bar, every
    banner in the `banners` frame whether shown or not, and the status
    bar, each at its requested size. It runs again by itself when the
    search bar's or the status bar's frame changes size; each banner's
    item calls it once its banner is built, and `App.zoom()` calls it
    after a change of text size. So at the smallest size the
    window allows, all three areas still fit, even while both banners
    show.
  - **Layout frames.** `banners`, `search_area`, `details_area`,
    `diagnostics_area` and `status_frame` are the frames each view's
    `frame` is packed into; until a view's item lands, its frame stays
    empty. `list_area` holds the search bar and the `RecordTree`.
    `details_area` and `diagnostics_area` ask for their minimum size, not
    their view's (`pack_propagate(False)`), so the panes share the window
    by weight alone: the diagnostics' Treeview asks for ten rows, which
    would take 50 pixels from the row above. That request only shares out
    the window at the start, so it doesn't follow the zoom.
  - **First size.** `App` asks for 1000 × 700 pixels once; the user and
    the window manager can change it, but not below `root.minsize`.
  - **Tab order** follows the stacking order: creation order, except
    `banners`, which `App` lifts to the end, so it goes `SearchBar`,
    `RecordTree`, `DetailsPane`, `DiagnosticsPane`, then the Reload button
    while the `StaleBanner` shows and the `ChecksBanner`'s Show error
    button while it shows an error (`Keyboard_Navigation`).

  There are no tabs, dialogs or extra windows for any of the three, apart
  from the directory dialog of `Select_Directory`.
- **`cli.main()`**:
  - handles `--help` and `--version` before importing Tkinter, so they work
    without a display (`Command_Line_Options`);
  - turns on `faulthandler` once the arguments are parsed, with
    `enable_crash_trace()`, so a fatal signal prints every thread's
    Python stack to stderr (`Fatal_Crash_Trace`); with no stderr file
    descriptor to write to, it can't, and the GUI starts anyway;
  - with `--debug`, `log_to_stderr()` gives the `trlc_gui` logger a
    stderr handler and DEBUG level (`Debug_Option`), once however often
    it's called. Only that logger, so
    another library's messages can't bury the GUI's; without `--debug`,
    nothing is configured, and the GUI's messages go nowhere;
  - starts `App` with `DIR` or the current directory (`Directory_Argument`,
    `Default_To_Current_Directory`); a relative `DIR` is made absolute
    against the current directory before `Tk()`;
  - before importing Tkinter, calls `clean_environment()`, which takes the
    ways to the current directory out of `PATH`, `HOME` and Tcl's own
    variables, except an absolute `HOME`
    (`No_Code_From_Current_Directory`). It changes `os.environ`, which is
    this process's alone, and is all that Tcl and the programs Tk runs see;
  - gets the `Tk` root from `create_root()`: a `tkinter.Tk` whose
    `readprofile()` does nothing. The subclass is made inside the function,
    since Tkinter is imported late;
  - creates a `BackgroundLoader` and a `FileWatcher`, and passes them and
    the root to `App`. UI tests pass a scripted `ProjectLoader`
    inside a real `BackgroundLoader`, and a fake watcher (see the
    [test plan](../test-plan.md)). If `Tk()` raises
    `TclError`, for example when there's no display, it prints only the
    message and returns 1. If `no_fonts(error)`, which looks for Tk's
    `failed to allocate font` in it, from `Tk()` or from measuring
    `TkDefaultFont` right after it, it prints `missing_fonts()` instead
    (`Missing_Fonts_Hint`);
  - if `import tkinter` raises `ImportError`, prints
    `missing_tkinter(error)` and returns 1 (`Missing_Tkinter_Hint`). That
    function only builds the message, from the error and `this_python()`:
    the Python's version and `sys.base_prefix`, the installation behind the
    tool's own environment;
  - keeps both messages in `cli`, since they are about the installation,
    not the window. Each ends with a pointer to the README's section that
    helps: *Known problems* for the fonts, the install section for Tkinter.
    The section names are constants, so one change points them elsewhere
    once there is a public page. A Tk without Xft gets no message
    (`Run_Without_Xft`);
  - prints these messages, and its other one-line errors, with
    `complain()`, which prints to stderr, or nowhere if stderr is missing
    or can't be written to.

  Activity diagram 1 shows the whole flow.

**Polling**
- **Polling loops reschedule first.** `poll_files()` and `poll_load()` call
  `root.after()` for their next run before doing anything else. If the work
  raises, Tkinter prints the stack trace (`Errors_To_Stderr`) and the loop
  still runs next time.
- **`App.poll_files()`** runs every second, and is the only place that sets
  `stale`. It reads `watcher.changed()`:
  - `True`: set `stale` and show the `StaleBanner`
    (`Prompt_Reload_On_Change`).
  - `False`, the first answer since `swap_in()` (`checking`): clear
    `stale` and hide the banner. A later `False` changes nothing: once
    stale, only a swap leads out (state diagram 2), and the watcher never
    gives one, since `differs` stays `True` until the next `watch()`.
  - `None`: leave both as they are, because the watcher hasn't compared the
    project that was just swapped in yet. So after a reload the banner
    stays until the watcher confirms the files match, and it doesn't flicker
    when a file changed during the load.

**Loading**
- **`App.run(directory)`** starts the watcher's thread and
  `poll_files()`, schedules `load(directory)` with `after_idle`
  and runs the main loop, so the load starts from the main loop, once the
  window is on screen and the loop has answered the window manager.
- **`App.choose_directory()`** asks with `tkinter.filedialog.askdirectory`
  over the window (`parent=root`, `mustexist=True`), starting at the shown
  project's directory, or `requested` before the first project, and loads
  the answer; cancelling (`""`, or `()` from some Tk versions) changes
  nothing (`Select_Directory`). The dialog is the one window besides the
  main one (`One_Window`).
- **The File menu** in the window's menu bar has Open…, which shows Ctrl+O
  as its accelerator, so the user can find how to choose a directory,
  Reload, which shows F5 (`Reload`), and, after a separator, Quit, which
  shows Ctrl+Q (`Standard_Shortcuts`).
  Tk's standard menu keys, `Alt+F` and F10, reach it from the keyboard;
  keyboard-navigation checks them.
- **The View menu**, after it, has Zoom In, Zoom Out and Default Size, which
  show Ctrl++, Ctrl+- and Ctrl+0, so the user can find that the text can
  be zoomed (`Zoom_Text`). They call `App.zoom()`, as the keys do. V, I, O
  and D are underlined, for the keyboard.
- **`App.reload()`** loads `project.directory`, the directory on
  screen, or `requested` before the first project arrives, so F5 retries
  a first load that failed; with neither, it does nothing (`Reload`).
  While a load runs (`loader.busy()`), it restarts that load,
  `requested`, instead: F5 during an Open must not drop the Open. After a
  failed load, nothing runs, so it reloads the directory on screen. F5
  and File › Reload call it, and so does the `StaleBanner`'s button. It
  goes through `load()`, so a reload asked for during a load starts at
  once, as a second Ctrl+O does, and the older result is dropped
  (`Latest_Load_Wins`). `swap_in()` keeps the search and the record shown
  (`Keep_State_On_Reload`).
- **`App.load()` and `App.reload()`** never block:
  1. They set `requested`, call `loader.start(directory)` and show
     `StatusBar.show_loading()`, then schedule `poll_load()` in 50 ms
     unless `poll_job` says it is scheduled already. They don't touch the
     watcher or `stale`: the old view is still on screen, so the banner
     stays as it is. `reload()` picks its directory as above.
  2. `App.poll_load()` runs every 50 ms while `loader.busy()` is true,
     and stops once it isn't. The old project stays on screen and usable
     until then (`Responsive_While_Loading`). The status bar is always
     packed, one line high, so starting or ending a load never moves the
     panes.
  3. When `poll_load()` gets a `LoadResult` with a project, it calls
     `swap_in()`:
     - If the new project has the same directory as the shown one, it reads
       `current` and `SearchBar.text()` now, not when the load started. So
       whatever the user did during the load is kept. Otherwise it clears
       both (`Fresh_State_On_Open`), and also clears `stale` and hides the
       `StaleBanner`, because that was about the old directory.
     - It swaps in the project. Right after setting `project`, before any
       view, it calls `watcher.watch(project.directory, project.stamps)`
       and sets `checking`, so a view that raises can't leave the watcher
       on the old project. The next `poll_files()` that gets an answer
       updates `stale`.
     - It calls `clear_record()`, so nothing of the old project stays
       shown even if a view raises. For another directory it clears the
       search field only now, once `project` is the new one and
       `current` is `None`, so the list is rebuilt once, for the new
       project, with nothing selected. Then it applies the
       search text again and shows the diagnostics and `ChecksBanner`.
       `on_search()` notes what it listed only once `RecordTree.show()`
       returns, so a list that fails to show inside the field's trace,
       where Tk only prints the error, is shown again and raises.
     - Last, for the same directory, it calls `show_record(fqn,
       clear_search=False)` with the `current` it read first. Since
       `current` is now `None`, that shows the new project's record rather
       than returning at once; it clears the details when the record is
       gone. If the search now hides the record, its details stay with no
       row selected (`Keep_State_On_Reload`).
     - Then `StatusBar.clear()`. If `swap_in()` raises, a bug, the status
       bar says the load failed instead, and the exception goes on to
       Tkinter, which prints it (`Errors_To_Stderr`).
  4. When the result has an `error` instead, `App` keeps the old project and
     calls `StatusBar.show_error()`, which says "Loading failed, see the
     terminal" with the error's one line. The watcher keeps watching the shown
     project, so nothing else changes.

  Activity diagram 4 shows these steps.

**References and diagnostics**
- **`DetailsPane`** is a `tk.Text` that the user can't edit: it is
  disabled, which refuses every edit, pastes included, and is enabled only
  while `show()` writes it. Tk leaves a disabled widget out of the tab
  order, so `takefocus` puts it back, and the user can still select and
  copy text (`Keyboard_Navigation`). This replaces key bindings that return
  `"break"`, which would have had to list every editing key and virtual
  event.
  - It shows the record's full name, then its type, name, and file
    (relative to the project's directory) and line, then one line per
    field: name, then value. A list puts each item, and a tuple its type
    and then each field, on lines of their own, indented under the field;
    a line that wraps keeps its indent (`lmargin2`). A null field reads
    `null`, in italics, so it doesn't rely on colour (`Record_Details`).
    A record whose checks stopped has a "Checks: stopped at a fatal error;
    any later checks were not run" line after the file
    (`Record_Checks_Stopped`). "Any later", since the fatal check may have
    been the record's last.
  - The full name is a title, bold and 1.3 times the default size. The
    space below it is one line of the default font (`spacing3` on the
    `title` tag), as high as the blank line before the fields. It is
    spacing, not a blank line, so copied text has no extra line.
  - Each resolved `ReferenceValue`, including those inside `MarkupValue`,
    `ListValue` and `TupleValue`, becomes a text range with a link tag.
    `links` lists them in order, as `(tag, full name)`: every link also
    has the shared `link` tag, which underlines it as well as colouring
    it, so a link doesn't rely on colour.
  - In a `MarkupValue`, each link is the name as written inside its
    `[[...]]`, at the `spans` the loader found; with none, the string has
    no links, and its unresolved references are named after it, as
    " (unresolved: P.A, P.B)" (`Unresolved_References`).
  - A click on a link calls `on_follow(fqn)`: pressed on a link, on the
    `link` tag's `<Button-1>`, and released on the same one, found by
    position with `link_at()`, as Tk doesn't move the `current` mark
    while a button is held. A press with Shift or Control, or a drag that
    selected text, follows nothing, so the user can still select a
    link's text to copy it. The second and third press of a double or
    triple click land on the record the first followed to, so the `link`
    tag binds them to nothing. The Text's own click still runs, so the
    details keep the focus.
  - The mouse pointer is a hand over a link, and the Text's own I-beam
    again when it leaves.
  - Tab and Shift+Tab, bound on the Text widget as Tk's `<<NextWindow>>`
    and `<<PrevWindow>>` (so Shift+Tab sent as `ISO_Left_Tab` counts too),
    call `next_link()` (`Keyboard_Navigation`). That moves
    `current_link`, from none to the first or the last link, and marks it
    with the `current-link` tag: boxed (`relief="solid"`) as well as in
    the inactive selection's colour, so it doesn't rely on colour nor
    look like text selected to copy, raised over the link's own tags and
    scrolled into view. It puts the insert mark there too, invisible in a
    disabled Text, so the arrow keys, Page Up and Page Down, which scroll
    the details, and Shift+arrows, which select, go on from the link
    rather than from the top. Past the last link, or before the first,
    the focus moves to the next or previous widget, as Tab does anywhere
    else. Tabbing into the details, either way, lands on the Text with
    no current link, its focus ring drawn (`highlightthickness=1`, as a
    disabled Text draws no insert cursor); the next Tab or Shift+Tab
    picks the first or the last link, or, with none, leaves at once.
  - Control+Tab and Control+Shift+Tab leave the details at once, past
    every link, as they leave any Text. They match `<<NextWindow>>` and
    `<<PrevWindow>>` too, which win over a binding of their own, so the
    handler reads the Control bit of the event's state.
  - Enter and keypad Enter call `follow_current()`, which follows the
    current link and does nothing without one (`Follow_References`,
    `Standard_Shortcuts`). `show()` resets `current_link`, so after
    Enter the next Tab moves to the first link of the record followed
    to. Moving the focus to another widget resets it too, once Tk is
    idle, so nothing stays highlighted where Enter wouldn't follow it;
    the window losing the focus, or a menu taking it, as F10 and Alt+F
    do, keep it, as the focus comes back to the details.
  - Key events are bound on the widget, not on the tags, so they don't depend
    on how Tk routes key events to tags.
  - An unresolved reference is plain text and isn't in `links`
    (`Unresolved_References`): its name as written, in a dark red
    (`unresolved` tag), then " (unresolved)" in italics
    (`unresolved-mark`), so the mark is in words and doesn't rely on
    colour. In a markup string the mark goes right after the name,
    inside its `[[...]]`, as the name's own mark rather than the list's.
    Copied text includes the mark: the details are a view of the record,
    not its source. The colours assume a light background, as the
    link's blue does.
- **`RecordTree` calls `on_select(fqn)`** when the user selects a record's
  row, and `on_select(None)` for a package or section row, by mouse or by
  the arrow keys. `App.on_record_selected()` then calls `show_record(fqn)`
  or `clear_record()` (`Clear_Details_On_Group`). With no row selected it
  calls nothing: `<<TreeviewSelect>>` is delivered later and can find the
  selection empty, for example when `show()` replaced the rows in between,
  and then the details must stay (`Search`, `Keep_State_On_Reload`).
  Clicking the arrow that opens or closes a group selects its row too, so
  that also clears the details.
- **`App.clear_record()`** sets `current = None` and clears the
  `DetailsPane`. A package or section row, `swap_in()`, and
  `show_record()` for a name the project no longer has all use it.
- **A Treeview always has a focus row** (`Keyboard_Navigation`). ttk
  ignores the arrow keys in a Treeview whose `focus()` is empty, as it is
  when the user tabs into a list nothing was clicked in, or after
  `show()` deleted the row. So `RecordTree` and `DiagnosticsPane` each
  give theirs one at the end of `show()`, the only place rows are
  deleted: the first row, as `show()` leaves none selected. That selects
  nothing, so tabbing in leaves the details as they are; the arrow keys
  then go on from that row. `RecordTree.select()` makes the row it
  selects the focus row too, so after a jump or a link the arrows go on
  from the record shown. In the record list the first row is a package,
  so the first Down reaches the first record; in the diagnostics, the
  first Up or Down with nothing selected selects the focus row, the
  first diagnostic, rather than moving past it.
- **`App.show_record(fqn, clear_search)`** is the one place that selects a
  record. It is used by a record's row selection, `on_follow()`,
  `on_diagnostic_selected()` and `swap_in()`. `current` is the record in the
  `DetailsPane`. A call with `fqn == current` returns at once, which ends the
  `<<TreeviewSelect>>` event that `RecordTree.select()` fires. Following a
  link and jumping to a diagnostic clear the search first when it hides the
  record (`Follow_References`, `Jump_To_Diagnostic`). See activity diagram 5.
  It selects the row when the search lists it. A hidden record with
  `clear_search` clears the search, whose trace lists every record again,
  and then selects it; without, no row is selected. A name the project no
  longer has, the record shown before a reload that deleted it, goes to
  `clear_record()` (diagram 5).
- **`ChecksBanner`**, in `ui/banners.py`, is a `ttk.Label` in a frame
  packed into `banners` only while the checks didn't complete
  (`Checks_Not_Run`). It says "Checks were not run" or "Not all checks
  were run", then "because of this error:" and the cause as the
  diagnostics list it: file relative to the project, line, and message on
  one line, or no location for an error about the whole project. Its
  colours are fixed, a dark text on light yellow, so it stands out in
  every theme. It is built with a line of text, so `update_minsize()`
  counts it before it is first shown, and `width=1`, so a long message is
  cut at the window's edge instead of widening the window. A click calls
  `App.show_checks_cause()`, which selects the cause in the
  `DiagnosticsPane` with `select()`, where the full message and its
  explanation show, and gives that list the focus. So does its Show
  error button, the keyboard's way there (`Keyboard_Navigation`): always
  packed, so `update_minsize()` counts it, and disabled, which also
  leaves it out of the tab order, while the banner names no error.
  `swap_in()` shows or hides the banner.
- **`StaleBanner`**, in `ui/banners.py`, has the same colours: "Files
  changed on disk since this project was loaded." and a Reload button
  that calls `App.reload()` (`Prompt_Reload_On_Change`). There is no close
  button or other way to dismiss it. `show()` packs it first in
  `banners`, before whatever shows there, and `ChecksBanner.show()` packs
  itself last, so the stale banner is always above the checks banner,
  whichever showed first, without either view knowing the other. `App`
  lifts `banners` in the stacking order once the panes are built: Tk's
  Tab follows the stacking order, so the Reload button comes after the
  diagnostics though it is shown above them (`Keyboard_Navigation`).
  Only `poll_files()` and `swap_in()` show or hide it.
- **`Diagnostic.shown_file(directory)`** is the file as the views show it:
  relative to the project, or in full when outside it or the directory
  itself. `DiagnosticsPane` and `ChecksBanner` share it.
- **`SearchBar`** is a labelled `ttk.Entry` at the top of `search_area`,
  first in the tab order. A trace on its `StringVar` calls
  `on_change(text)` on every change, typed, pasted or from `set_text()`,
  so the list follows each keystroke. `App` binds Ctrl+F to `focus()`,
  which also selects the text, so typing replaces it, and Escape to
  `clear()` (`Standard_Shortcuts`).
- **`Project.search(text)`** casefolds the text and each piece of the
  record: its full name, which holds the short one and finds a name pasted
  from a reference or a whole package, and its field values piece by piece, as a reference's
  target, each list item and each tuple part. So a search can't match
  across two items, and "null" doesn't find unset fields. `""` finds every
  record.
- **`App.on_search(text)`** filters the `RecordTree`, and never changes
  `current`. It rebuilds the tree only when the matches change, so typing
  on while the same records match costs only the search. `swap_in()` goes
  through it too, so a new project is listed
  through the search text; Fresh_State_On_Open clears that text for
  another directory. If `current`'s row is still listed, it is selected and scrolled
  into view. Otherwise the `DetailsPane` keeps showing it with no row
  selected (`Search`). State diagram 3 shows the rule.
- **`DiagnosticsPane`** is a `ttk.Treeview` with one row per diagnostic,
  in the order trlc reported them, and the columns kind, file (relative to
  the project's directory), line (empty when there is none), lint category
  and message (`Show_Diagnostics`). The message is last and takes the
  extra width, so the category stays in view. The others are as wide as
  their longest text or heading, with `fit()`, up to 90, 160, 50, 160 and
  150 pixels times the zoom factor, so the message keeps what they don't
  need (`Zoom_Text`). The message column's `minwidth` is what its longest
  message or explanation line takes, each in its own font, plus
  `CELL_PADDING`, and no less than 200 pixels times the factor, with no
  cap. So a horizontal scrollbar reaches the end of every message, and
  every column at the window's smallest size. Tk widens or narrows the
  column with its `minwidth`, and stretches it over a wider list. Another
  directory's diagnostics start at the first column, while a reload stays
  scrolled sideways as it was: `show()` compares the directory with the one
  it last got.
  - The `explanation`, where there is one, is under the message: one child
    row per line, in italics, in the message column, open from the start.
    A Treeview row shows a single line, so a message's lines are joined.
  - It shows headings only, with no tree column, so the explanation rows
    line up under the message rather than indented in a column of their
    own. With no tree column nothing shows that a row is closed, so
    `<<TreeviewClose>>` (Left, or a double-click) opens it again.
  - An explanation row can be selected too, so `Jump_To_Diagnostic` maps a
    selected row to its parent diagnostic: `rows` maps each diagnostic's
    row id to its `Diagnostic`, and `on_select(diagnostic)` is called for
    either row.
  - An internal error's `traceback` isn't shown: it is on stderr
    (`Errors_To_Stderr`), and the explanation says where to report it.
  - The record column shows the record a diagnostic belongs to, or "no
    record" (`Unattached_Diagnostics`).
- **`App.on_diagnostic_selected()`** calls
  `show_record(diagnostic.record, clear_search=True)` when the diagnostic
  belongs to a record (`Jump_To_Diagnostic`), and does nothing for one
  that belongs to none. The focus stays in the diagnostics.

**Text size**
- **`TextSize`**, in `ui/text_size.py`, holds the one text size of the
  window (`Zoom_Text`). Its `factor` is 1 at the start and always one of
  `STEPS`: 80, 90, 100, 110, 125, 150, 175, 200, 250 and 300 percent. It
  isn't kept between runs, but a reload or another directory keeps it.
  - `after(step)` is the factor one step larger (1) or smaller (-1), the
    same one at either end, or 1 for step 0. It changes nothing.
  - `set(factor)` gives each of Tk's own named fonts, those whose names
    start with `Tk` (`TkDefaultFont`, `TkHeadingFont`, `TkMenuFont` and the
    rest), its default size, read once at the start, times the factor.
    Always from the default, never from the size before, so rounding
    doesn't add up and 1 restores it exactly. It sets only sizes, so the
    family stays fontconfig's (`Smooth_Fonts`). Every widget, ttk style
    and menu that draws in a named font follows by itself, and so does the
    directory dialog.
  - It also sets the `Treeview` style's `rowheight`, from the start and at
    every step, to the default font's line height plus 3 pixels. ttk
    doesn't make it follow the font: Tk 8.6 has 20 pixels whatever the
    font, and Tk 9 works it out only once, at the start. With DejaVu
    Sans 10 at 96 dpi, 17 pixels high, the rows keep the 20 they had.
- **`fit()` and `style_font()`** are functions in `ui/text_size.py` too,
  since both lists fit their columns to their texts. `RecordTree` had
  them to itself before. `CELL_PADDING` moves with them.
- **`place()`, `rescale(factor)` and `restore(place)`** on `RecordTree`,
  `DetailsPane` and `DiagnosticsPane` keep a view whole through a zoom.
  `place()`, before the fonts change, says what is in view, which can't be
  told afterwards. `rescale()` redoes what the view derived from the fonts
  or gave in pixels. `restore()`, once the window has its new layout,
  brings back into view what `place()` said. The search bar, the banners
  and the status bar have nothing of the kind, so they have none of them.
  - `RecordTree` fits its columns again, to the texts it noted in
    `show()`, without rebuilding the rows.
  - `DiagnosticsPane` does the same, measures the message column's texts
    again, each distinct one once, and gives its italic font, for the
    explanations, its new size.
  - Both lists scroll the selected row back into view if it was in view
    and is still the selected one: Tk keeps the first row in place, so
    larger rows push it out.
  - `DetailsPane` gives its copies of the default font, for bold, italics
    and the title, their new sizes, and measures the indents (`lmargin2`)
    and the space below the title (`spacing3`) again. The text isn't
    written again, so the current link and a selection stay. `restore()`
    puts the line that was at the top back there, to within a line, as Tk
    alone would drift, as far as to the record's start. Then the current
    link is scrolled into view if it was
    in view, or if Tab has moved to it since `place()`
    (`Keyboard_Navigation`). If another record is shown since, `restore()`
    does nothing: `place()` notes `links`, a new list for each record.
- **`App.zoom(step)`** is the one way the size changes:
  1. It does nothing unless `can_zoom(step)`: `after(step)` must be another
     factor than the present one, and a larger one must pass
     `fits_screen()`.
  2. It cancels a `finish_zoom()` still pending, and asks each view for its
     `place()`, unless `places` still holds those from before an earlier
     zoom. While a key is held, `finish_zoom()` doesn't run between the
     steps, and a view asked again would say what the step before pushed
     out of view.
  3. It calls `text_size.set()`, then each view's `rescale()`.
  4. It calls `update_minsize()`. Tk itself grows a window that is below
     the new minimum, and gives it back the size the user chose once the
     minimum allows it. A tiling window manager may ignore the minimum,
     as it may today.
  5. It schedules `finish_zoom()`, noted in `zoom_job`, for once Tk is
     idle, and updates the View menu.
- **`App.finish_zoom()`** runs `clamp_panes()`, so each area gets its new
  minimum. Last, once that layout is done, it calls each view's `restore()`
  and forgets the places. Any earlier, the new row height or a moved
  divider would push the row or link out of view again.
- **Zoom In and Zoom Out** in the View menu are disabled while `can_zoom()`
  says there is no such step: at the ends of `STEPS`, and, for Zoom In, at
  the screen's limit. This is set when the window is built, once the bars
  whose heights it takes exist, and after each zoom.
- **`App.fits_screen(factor)`** is true if the window at its smallest
  would fit on the screen at that factor, so the sizes offered are those at
  which all three areas can be seen whole. It adds up the pane minimums
  times the factor, and the menu bar, search bar, both banners and status
  bar at their present heights, scaled by the change. `root.minsize`
  leaves out the menu bar, but the screen has to hold it. `SCREEN_MARGIN`,
  64 pixels of the height, is kept free for the window's title bar and the
  desktop's panel, which Tk can't tell the size of. With DejaVu Sans 10 at
  96 dpi, that gives up to 175 percent on 1366 × 768, 250 on 1920 × 1080,
  and 300 on 2560 × 1440. Smaller sizes and the default are never refused.

**Shortcuts and errors**
- **`App` binds the shortcuts on `root`** (`Standard_Shortcuts`): `<F5>`,
  `<Control-o>`, `<Control-f>`, `<Escape>` and `<Control-q>`, so they work
  wherever the focus is in the window, as no widget's own binding for
  those keys returns `"break"`. Ctrl+O comes with `Select_Directory`, F5
  with `Reload`, the rest with `Standard_Shortcuts`. The letter shortcuts
  are also bound in upper case (`<Control-O>`, `<Control-F>`,
  `<Control-Q>`), so they work with Caps Lock on, and with Shift. Enter
  is the
  `DetailsPane`'s, bound on its Text, since it follows the current link
  there and means nothing elsewhere.
  - **The zoom keys** (`Zoom_Text`) are bound on `root` too: Control with
    `plus`, `equal` or `KP_Add` for larger, `minus` or `KP_Subtract` for
    smaller, and `0`, `KP_0` or `KP_Insert` for the default. `KP_Insert` is
    what the keypad's 0 sends with Num Lock off. No widget's class binds
    any of these with Control, so typing in the search field isn't
    disturbed.
  - **`App.on_escape()`** clears the search, and the focus stays where it
    was. With no search text it changes nothing, so the list isn't
    rebuilt. Escape that closes a posted menu doesn't clear it: a menu
    is a toplevel of its own, whose bindtags don't include the window,
    so the window's binding never sees that key. The `StaleBanner` has
    no close button and Escape doesn't dismiss it.
  - **`App.quit()`**, Ctrl+Q or File › Quit, destroys `root`, which ends
    the main loop (activity diagram 1). Closing the window calls it too
    (`WM_DELETE_WINDOW`), so there is one way out. It first cancels a
    pending `finish_zoom()` or `clamp_panes()`, which Tk would otherwise
    report as errors. A load or a scan still running is on a daemon
    thread, which ends with the process, and `cli.main()` returns 0.
- **No exception hook is installed.** By default, Tkinter's
  `report_callback_exception` prints the stack trace to stderr and keeps the
  event loop running. That is exactly `Errors_To_Stderr`, so `App` doesn't
  override it.

## Mapping to the sequence diagrams

| Sequence diagram | Classes involved |
|---|---|
| 1. Open project directory | `cli`, `App.run`, `App.choose_directory` |
| 2. Load and check files | `ProjectLoader`, `discovery`, `TrackingSourceManager`, `CollectingMessageHandler`, `TrlcInternalError`, `Project` |
| 3. Reload and prompt | `App.poll_files`, `FileWatcher`, `Project.stamps`, `StaleBanner`, `App.reload`, `App.swap_in` |
| 4. Browse, details, follow | `RecordTree`, `DetailsPane`, `ReferenceValue`, `MarkupValue`, `App.on_follow` |
| 5. Search | `SearchBar`, `Project.search`, `RecordTree` |
| 6. Diagnostics | `DiagnosticsPane`, `Project.unattached`, `ChecksBanner`, `App.on_diagnostic_selected` |
| 7. Errors in the GUI | `cli.main`, Tkinter's default `report_callback_exception` |
| 8. Load in the background | `BackgroundLoader`, `LoadResult`, `App.poll_load`, `StatusBar` |

## Requirements to classes

| Requirement | Class or member |
|---|---|
| `Select_Directory` | `App.choose_directory` (`tkinter.filedialog.askdirectory`) |
| `Directory_Argument`, `Default_To_Current_Directory` | `cli.main` |
| `Discover_Files` | `discovery.discover_files`, `ProjectLoader.register` |
| `Unreadable_Files` | `discovery.discover_files`, `ProjectLoader.register` |
| `Reload` | `App.reload` |
| `Responsive_While_Loading` | `BackgroundLoader`, `CollectorPause`, `FileWatcher.run`, `App.poll_load`, `StatusBar` |
| `Latest_Load_Wins` | `BackgroundLoader.start`, `BackgroundLoader.poll` |
| `Prompt_Reload_On_Change` | `FileWatcher`, `discovery.stamp_files`, `Project.stamps`, `App.poll_files`, `StaleBanner` |
| `Keep_State_On_Reload` | `App.swap_in`, `App.show_record`, `App.on_search`, `RecordTree.select` |
| `Fresh_State_On_Open` | `App.swap_in`, `ProjectLoader.load` |
| `Record_List` | `Project.tree`, `RecordTree` |
| `Record_Details` | `Record`, `Field`, `FieldValue`, `DetailsPane` |
| `Clear_Details_On_Group` | `RecordTree` (`on_select(None)`), `App.on_record_selected`, `App.clear_record` |
| `One_Window` | `App.panes`, the layout in `App.__init__`, `App.clamp_panes`, `root.minsize` |
| `Zoom_Text` | `TextSize`, `App.zoom`, `App.fits_screen`, the views' `place`, `rescale` and `restore`, `fit`, the View menu |
| `Follow_References` | `ReferenceValue`, `MarkupValue`, `DetailsPane`, `App.on_follow`, `App.show_record` |
| `Unresolved_References` | `ReferenceValue.resolved`, `DetailsPane` |
| `Search` | `SearchBar`, `Project.search` (case-insensitive) |
| `Show_Diagnostics` | `CollectingMessageHandler`, `Diagnostic`, `DiagnosticsPane` |
| `Diagnostic_Counts_In_List` | `Project.counts`, `ERROR_KINDS`, `WARNING_KINDS`, `RecordTree` (the Problems column), `problems_text`, `fit`, `style_font` |
| `Unattached_Diagnostics` | `attach`, `ProjectLoader.record_ranges`, `ClosingBraces`, `Project.unattached`, `DiagnosticsPane` |
| `Checks_Not_Run` | `TrackingSourceManager`, `Project.checks`, `ChecksStatus`, `ChecksBanner` |
| `Record_Checks_Stopped` | `TrackingSourceManager`, `CollectingMessageHandler.current_record`, `mark_checks_stopped`, `Record.checks_stopped`, `RecordTree` (the Problems column), `DetailsPane` |
| `Jump_To_Diagnostic` | `App.on_diagnostic_selected`, `App.show_record` |
| `Partial_Results` | `ProjectLoader.snapshot`, `ProjectLoader.snapshot_record` |
| `Keyboard_Navigation`, `Standard_Shortcuts` | Key bindings on `App.root` and `DetailsPane`. ttk widgets give Tab and the arrow keys, once `RecordTree` and `DiagnosticsPane` give their Treeview a focus row; the `ChecksBanner`'s Show error button. |
| `Contain_TRLC_Failures` | `ProjectLoader.register`, `ProjectLoader.run_trlc`, `CollectingMessageHandler.ice_loc`, `CollectingMessageHandler.internal_error`, `TrlcInternalError` |
| `Errors_To_Stderr` | Tkinter's default `report_callback_exception`, which `App` keeps, `cli.main` (catches nothing unexpected), `BackgroundLoader.run` |
| `Fatal_Crash_Trace`, `Debug_Option`, `Command_Line_Options` | `cli.main` |
| `Command_Line_Launch` | `[project.scripts] trlc-gui = "trlc_gui.cli:main"` |
| `Use_TRLC_API` | `TrackingSourceManager`, `CollectingMessageHandler` |
| `Read_Only` | No class opens a project file for writing, and trlc only reads. |
| `No_Code_From_Current_Directory` | `cli.main`, `cli.clean_environment`, `cli.create_root` |
| `Missing_Tkinter_Hint` | `cli.main`, `cli.missing_tkinter`, `cli.this_python`, `cli.complain` |
| `Missing_Fonts_Hint` | `cli.main`, `cli.no_fonts`, `cli.missing_fonts`, `cli.complain` |
| `Smooth_Fonts` | Tk's own named fonts in every view: fontconfig's sans-serif, on a Tk with Xft |
| `Run_Without_Xft` | The same views with Tk's X core fonts. Nothing asks which Tk it is. |
| `Tkinter_GUI`, `Minimal_Dependencies`, `Python_Project`, `Python_With_Tk` | The whole design: Tkinter and the standard library only. |
| `Supported_Platforms` | The whole design: POSIX paths, `os.scandir`, `faulthandler` on Linux. |

## Decided

- **Zooming changes Tk's named fonts, in fixed steps** (`Zoom_Text`), so
  everything that draws in them follows, menus and ttk styles included,
  and only what was derived from them is redone. The steps are uneven, as
  in browsers, since one point at a time takes many presses. Rejected:
  Tk's `tk scaling`, which only affects sizes set after it; and
  a font of our own on every widget, which would have to be given to each
  new widget and wouldn't reach the menus' or a theme's own fonts.
- **The pane minimums grow with the text, and a step that wouldn't fit the
  screen isn't offered** (`Zoom_Text`, `One_Window`). With fixed
  minimums, a 200-pixel list at 300 percent shows a few letters of each
  name. Rejected: one fixed largest size, either too small for a large
  screen or too large for a small one. With several monitors, Tk reports
  them as one screen, so a step can be offered that doesn't fit one of
  them; Ctrl+Minus undoes it.
- **The diagnostics' columns fit their texts** (`Zoom_Text`,
  `Show_Diagnostics`). They had fixed widths, 610 pixels together, which
  at 150 percent left the message about 70 of the first window's 1000, and
  nothing from 175. Fitted, they leave it 314 to 461 at 150 percent in
  the test projects, and more than before at 100. The largest sizes still
  need the scrollbar or a wider window: in `check_results`, whose longest
  message is 369 pixels at 100 percent, that one is cut from about 125
  percent, and at 250 no message shows without scrolling. The message
  column is as wide as its longest text, so the scrollbar reaches all of
  it. A width the user dragged is fitted again at the next zoom or load,
  as in the record list. Rejected: multiplying the fixed widths. Found in
  the architecture review of zoom-text.
- **Counts in words, a count of none left out** (`Diagnostic_Counts_In_List`):
  "2 errors, 1 warning", "1 warning". A count that isn't there is none,
  and leaving it out keeps the column narrow in a list that is
  200 pixels at its smallest. The requirement says so since 2026-12-17,
  amended after the architecture review of diagnostic-counts-in-list. Rejected: "1 error, 0 warnings", twice as
  wide for no more information; letters such as "2 E 1 W", which need a
  legend; and colour or icons, which rely on colour or on the font.
- **The list's columns fit their text, up to a cap**
  (`Diagnostic_Counts_In_List`): the Type column was a fixed 120 pixels
  and the counts can run to "2 errors, 1 warning, checks stopped", about
  210, which left the names nothing at the window's first size. Fitting
  both to the project's texts, with caps, keeps the names more than
  `NAME_MIN_WIDTH` there. Rejected: a shorter "stopped", which is less
  clear and still leaves the counts unbounded. Found in the architecture
  review of diagnostic-counts-in-list.
- **A record whose checks stopped says so in words** (`Record_Checks_Stopped`):
  "checks stopped" in the record list's Problems column, which
  `Diagnostic_Counts_In_List` shares, and a line in the details. The
  column shows only while some record has something to say in it.
  Rejected: a Checks column of its own, which with the fixed Type column
  left the names no room at the list's 200-pixel minimum, and would have
  needed a fourth column for the counts; a colour or an icon, which rely
  on colour or on the font; and a suffix on the record's name, which
  would show a name that isn't in the files. Found in the architecture
  review of record-checks-stopped.
- **One window, with paned windows** (`One_Window`). The record list, the
  details and the diagnostics share the main window, all visible at once,
  in `ttk.PanedWindow`s the user can resize, each pane kept above a minimum
  size by `clamp_panes()`. Rejected: a notebook of tabs, or a separate
  diagnostics window, which show one view at a time; and `tk.PanedWindow`,
  which has per-pane minimums but isn't a themed widget (`Tkinter_GUI`).
- **Loading runs on a background thread** (`Responsive_While_Loading`,
  `Latest_Load_Wins`). During a load, the old project stays on screen and
  usable. Asking to load again starts a new load right away, and the older
  result is discarded. See sequence diagram 8.
- **The GUI finds the files itself** instead of calling trlc's
  `register_directory()`, so one unreadable file can't stop a load
  (`Unreadable_Files`). The same function feeds the `FileWatcher`.
- **Check-phase diagnostics are tagged with their record** while the checks
  run, instead of being matched by line number afterwards.
- **Parse-phase diagnostics are matched by range,** from a record's first line
  to its closing brace. A diagnostic outside every range stays unattached
  rather than being blamed on a nearby record. The first design ended at the
  last field value, but trlc drops a value that fails to parse, so 4 of the
  5 errors in `parse_errors` inside a record were unattached. The braces
  are found by running trlc's public lexer again, not by hooking its parser,
  so no trlc code is copied. "Until the next record starts" stays rejected:
  it blames the wrong record.
- **File scans run on the watcher's own thread, and compare the disk with
  the project on screen.** The load thread stamps the files right after
  discovery, before reading them, and the stamps travel inside `Project`.
  The UI never waits for a scan, no change made during a load is missed,
  and a failed or dropped load needs no special handling. The rejected
  alternative reset the watcher at the start of each load, which needed
  generation numbers in the watcher, a callback from the load thread, and
  a special case for failed loads that could still miss a change.
- **trlc's linter issues (`SYS_CHECK`) are their own kind, `ISSUE`,** shown as
  "issue" with their lint category, and counted as warnings.
