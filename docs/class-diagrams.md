# TRLC GUI class diagrams

These diagrams design the classes behind the "TRLC GUI" lifeline in
[`sequence-diagrams.md`](sequence-diagrams.md). The design follows these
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
AST changes.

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
        +perform_checks() bool
    }
    class CollectingMessageHandler {
        +diagnostics: list[Diagnostic]
        +current_record: str | None
        +emit(location, kind, message, fatal, extrainfo, category)
        +ice_loc(location, message)
    }
    class TrlcInternalError {
        <<exception>>
    }
    Source_Manager <|-- TrackingSourceManager
    Message_Handler <|-- CollectingMessageHandler
    TrackingSourceManager --> CollectingMessageHandler : sets current_record
    CollectingMessageHandler ..> TrlcInternalError : raises

    class discovery {
        <<module>>
        +EXCLUDED_DIRS: Pattern
        +discover_files(directory) list[Path]
    }

    class ProjectLoader {
        +load(directory) Project
        -register(sm, paths)
        -run_trlc(sm)
        -snapshot(stab) dict[str, Record]
        -snapshot_value(expression) FieldValue
        -attach(diagnostics, records)
    }
    ProjectLoader ..> discovery : uses
    ProjectLoader ..> TrackingSourceManager : creates
    ProjectLoader ..> CollectingMessageHandler : creates
    ProjectLoader ..> Project : builds

    class BackgroundLoader {
        -loader: ProjectLoader
        -generation: int
        -results: Queue[LoadResult]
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
    BackgroundLoader --> ProjectLoader
    BackgroundLoader ..> LoadResult : creates

    class FileWatcher {
        -directory: Path
        -snapshot: dict[Path, tuple[int, int]]
        -changed_since_reset: bool
        -interval_ms: int
        +reset(directory)
        +poll() bool
        +changed() bool
    }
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
        +checks_run: bool
        +checks_skipped_by: Diagnostic | None
        -counts_by_record: Mapping[str, tuple[int, int]]
        +tree() tuple[PackageNode]
        +search(text) tuple[Record]
        +diagnostics_for(fqn) tuple[Diagnostic]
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
```

### How the model meets the requirements

**Finding and reading files**
- **`discovery.discover_files()`** walks the directory with `os.walk`, in
  sorted order. It doesn't follow symlinked directories, skips directories
  that match `EXCLUDED_DIRS` (`^bazel-.*$`, as the trlc command-line tool
  does), and returns the `.rsl`, `.trlc` and `.trlc.md` files
  (`Discover_Files`). `ProjectLoader` and `FileWatcher` both use it, so the
  watcher watches exactly the files trlc loads.
- **`ProjectLoader.register()`** calls `register_file()` once per path. trlc's
  `register_directory()` asserts that the directory exists and opens files
  outside any `try`, so one unreadable file would stop the whole load.
  - An `OSError`, or an `AssertionError` from a file that vanished after the
    walk, becomes an `ERROR` diagnostic, "cannot read PATH", and the next
    file is registered.
  - A missing project directory becomes one such diagnostic and an empty
    project (`Unreadable_Files`).

**Containing trlc failures**
- **`ProjectLoader.run_trlc()`** guards all of trlc's work, registering and
  `process()` alike, with `except BaseException`. That catches `SystemExit`
  and failed asserts. It runs on the load thread, which never receives
  `KeyboardInterrupt`. A caught exception becomes an `INTERNAL_ERROR`
  diagnostic with its `traceback`, also printed to stderr
  (`Contain_TRLC_Failures`).
- **`CollectingMessageHandler.ice_loc()`** replaces trlc's version, which
  emits a message and then calls `sys.exit(1)`. Instead it stores a single
  `INTERNAL_ERROR` diagnostic and raises `TrlcInternalError`. `run_trlc()`
  adds the traceback to that same diagnostic, so an internal error appears
  once, not twice. `TrlcInternalError` is not a `TRLC_Error`, so trlc's own
  `except TRLC_Error` blocks don't swallow it.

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
  - `checks_run` is exact (`Checks_Not_Run`), because trlc calls
    `perform_checks()` only when every earlier phase succeeded.
    `checks_skipped_by` is the first error collected before that.
  - Every diagnostic from the checks phase knows its record. That includes
    errors whose location points into the `.rsl` file, such as
    `null dereference`, division by zero, or a check anchored to a default
    value.

  A fatal diagnostic tagged with a record sets `Record.checks_stopped`. That
  covers a failed `fatal` check and a check that evaluates to null
  (`Record_Checks_Stopped`).

  The loop is a small copy of trlc code. A unit test pins it to the trlc
  version, so a change in trlc shows up as a failing test.

**Building the snapshot**
- **`ProjectLoader.attach()`** attaches the remaining, parse-phase
  diagnostics by file and line. trlc gives a record only its start location,
  so a record's range is computed:
  - It starts at the record's own line.
  - It ends at the line of its last field value in the same file. Field
    values whose location is in another file, such as defaults from the
    `.rsl` file, are ignored.

  A diagnostic in the same file whose line falls in a record's range belongs
  to that record. Errors such as "required component missing" point at the
  record's name, so they are inside the range. Anything else stays unattached
  and is listed as "no record" (`Unattached_Diagnostics`), for example a
  parse error in a section header between two records. A record with no
  fields covers only its first line.
- **`ProjectLoader.snapshot()`** copies `sm.stab` into `Record` objects even
  when `process()` returned `None` (`Partial_Results`). Each record is copied
  inside its own guard. A record that fails becomes an `INTERNAL_ERROR`
  diagnostic, and the rest of the project is still shown.
- **`snapshot_value()`** covers every kind of trlc value:

  | trlc expression | FieldValue |
  |---|---|
  | `Record_Reference` with a `target` | `ReferenceValue(resolved=True)` |
  | `Record_Reference` without a `target` | `ReferenceValue(resolved=False)` (`Unresolved_References`) |
  | `String_Literal` with `references` (markup strings) | `MarkupValue`, keeping every embedded reference |
  | `Array_Aggregate` | `ListValue` |
  | `Tuple_Aggregate` | `TupleValue`, so references inside tuples stay followable |
  | `Null_Literal`, `Implicit_Null`, a missing optional field | `NullValue` |
  | Integer, decimal (a `Fraction`), Boolean, enumeration, negative numbers (`Unary_Expression`) | `TextValue(expression.to_string())` |

**Immutability**
- **`Project` really is immutable.** Collections are tuples or
  `MappingProxyType`, never `list` or `dict`. `counts_by_record` is computed
  once by the loader. A reload builds a new `Project` and never changes the
  old one. Records are keyed by fully qualified name, so the UI can find the
  previously selected record in the new project (`Keep_State_On_Reload`).

**Background loading**
- **`BackgroundLoader`** runs every load on a daemon thread
  (`Responsive_While_Loading`):
  - **`start()`** increments `generation`, starts the thread and returns the
    new generation.
  - **`run()`** wraps `ProjectLoader.load()` in `try: … except
    BaseException: … finally: queue.put(…)`, so it always puts exactly one
    `LoadResult`. If the GUI's own loading code fails, it prints the stack
    trace to stderr and sets `error`. `busy()` can never stay true forever.
  - **`poll()`** never blocks. It drops results from older generations and
    returns only the latest one (`Latest_Load_Wins`). `busy()` is true until
    that result has been returned.
  - **No Tkinter.** Latest-wins can be tested without a display. `Project` is
    immutable, so handing it from the load thread to the main thread needs no
    locking. A dropped result is freed as soon as `poll()` lets go of it.

**Watching files**
- **`FileWatcher.reset(directory)`** switches to `directory` and takes a new
  snapshot. It also sets `changed_since_reset` to false. `App` calls it when
  a load starts.
- **`FileWatcher.poll()`** runs `discover_files()` again. It compares
  `(st_mtime_ns, st_size)` for each file with the snapshot, and returns true
  when a file was added, changed or deleted. A missing directory counts as a
  change. Once a change is seen, `changed_since_reset` stays true until the
  next `reset()`, and `changed()` reports it. So a change during a load
  can't be used up by an earlier poll. Using `os.scandir` avoids a
  `watchdog` dependency (`Minimal_Dependencies`).
- **Scan interval.** If a scan takes longer than 10% of `interval_ms`, for
  example when `trlc-gui` is started in `$HOME`, `interval_ms` doubles, up to
  30 seconds.

## 4. UI layer

```mermaid
classDiagram
    direction LR

    class cli {
        <<module>>
        +main(argv) int
        -parse_args(argv) Namespace
    }

    class App {
        -root: Tk
        -loader: BackgroundLoader
        -watcher: FileWatcher
        -project: Project | None
        -stale: bool
        +run(directory)
        +load(directory)
        +reload()
        +choose_directory()
        -poll_files()
        -poll_load()
        -swap_in(project)
        -on_record_selected(fqn)
        -on_follow(fqn)
        -on_diagnostic_selected(diagnostic)
        -on_search(text)
    }

    class RecordTree {
        -tree: ttk.Treeview
        +show(project, records)
        +select(fqn) bool
        +selected() str | None
    }
    class DetailsPane {
        -text: tk.Text
        -links: list[tuple[str, str]]
        -current_link: int | None
        +show(record)
        +clear()
        -next_link(step)
        -follow_current()
    }
    class DiagnosticsPane {
        -tree: ttk.Treeview
        +show(diagnostics)
    }
    class SearchBar {
        -entry: ttk.Entry
        +text() str
        +set_text(text)
        +clear()
        +focus()
    }
    class StaleBanner {
        -frame: ttk.Frame
        +show()
        +hide()
    }
    class ChecksBanner {
        -frame: ttk.Frame
        +show(cause)
        +hide()
    }
    class StatusBar {
        -frame: ttk.Frame
        +show_loading(directory)
        +show_error(message)
        +clear()
    }

    cli ..> App : creates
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
- **Views only display and report.** Each view wraps one Tk widget. It gets
  callbacks such as `on_select`, `on_follow` or `on_reload` when it is
  created, and it never calls another view or the loader. `App` alone decides
  what happens, so the sequence diagrams' "TRLC GUI" lifeline is `App` plus
  its views.
- **`cli.main()`**:
  - handles `--help` and `--version` before importing Tkinter, so they work
    without a display (`Command_Line_Options`);
  - turns on `faulthandler` (`Fatal_Crash_Trace`) and configures `logging`
    for `--debug` (`Debug_Option`);
  - starts `App` with `DIR` or the current directory (`Directory_Argument`,
    `Default_To_Current_Directory`).

**Polling**
- **Polling loops reschedule first.** `poll_files()` and `poll_load()` call
  `root.after()` for their next run before doing anything else. If the work
  raises, Tkinter prints the stack trace (`Errors_To_Stderr`) and the loop
  still runs next time.
- **`App.poll_files()`** runs every `watcher.interval_ms`. When
  `watcher.poll()` returns true, it sets `stale` and shows the `StaleBanner`
  (`Prompt_Reload_On_Change`).

**Loading**
- **`App.load()` and `App.reload()`** never block:
  1. They call `watcher.reset(directory)` and `loader.start(directory)`, and
     show `StatusBar.show_loading()`. They don't touch `stale`: the old view
     is still on screen, so the banner stays as it is.
  2. `App.poll_load()` runs every 50 ms while `loader.busy()` is true. The
     old project stays on screen and usable until then
     (`Responsive_While_Loading`).
  3. When `poll_load()` gets a `LoadResult` with a project, it calls
     `swap_in()`:
     - It reads `RecordTree.selected()` and `SearchBar.text()` now, not when
       the load started. So whatever the user did during the load is kept.
     - It swaps in the project and applies the search text again.
     - It calls `RecordTree.select(fqn)`, which returns false when the record
       is gone (`Keep_State_On_Reload`).
     - It sets `stale = watcher.changed()`, and hides the `StaleBanner` only
       if that is false.
  4. When the result has an `error` instead, `App` keeps the old project and
     calls `StatusBar.show_error()`. `stale` is left as it was.

**References and diagnostics**
- **`DetailsPane`** is a `tk.Text` that the user can't edit: key bindings that
  would change the text return `"break"`. The pane still takes focus, so it
  can be used with the keyboard (`Keyboard_Navigation`).
  - Each resolved `ReferenceValue`, including those inside `MarkupValue`,
    `ListValue` and `TupleValue`, becomes a text range with a link tag.
    `links` lists them in order.
  - A click on a link follows it.
  - Tab and Shift+Tab, bound on the Text widget, call `next_link()`. That
    moves `current_link` and highlights it. Past the last link, Tab moves the
    focus to the next widget.
  - Enter calls `follow_current()` (`Follow_References`,
    `Standard_Shortcuts`).
  - Key events are bound on the widget, not on the tags, so they don't depend
    on how Tk routes key events to tags.
  - An unresolved reference is plain text, marked "unresolved", and isn't in
    `links` (`Unresolved_References`).
- **`DiagnosticsPane`** shows the `explanation` under a diagnostic's message
  when there is one (`Show_Diagnostics`).
- **`App.on_diagnostic_selected()`** clears the `SearchBar` if the search
  hides the diagnostic's record, then selects the record
  (`Jump_To_Diagnostic`).

**Shortcuts and errors**
- **`App` binds the shortcuts on `root`** (`Standard_Shortcuts`): `<F5>`,
  `<Control-o>`, `<Control-f>`, `<Escape>` and `<Control-q>`. The letter
  shortcuts are also bound in upper case (`<Control-O>`, `<Control-F>`,
  `<Control-Q>`), so they work with Caps Lock on.
- **No exception hook is installed.** By default, Tkinter's
  `report_callback_exception` prints the stack trace to stderr and keeps the
  event loop running. That is exactly `Errors_To_Stderr`, so `App` doesn't
  override it.

## Mapping to the sequence diagrams

| Sequence diagram | Classes involved |
|---|---|
| 1. Open project directory | `cli`, `App.run`, `App.choose_directory`, `FileWatcher.reset` |
| 2. Load and check files | `ProjectLoader`, `discovery`, `TrackingSourceManager`, `CollectingMessageHandler`, `TrlcInternalError`, `Project` |
| 3. Reload and prompt | `App.poll_files`, `FileWatcher`, `StaleBanner`, `App.reload`, `App.swap_in` |
| 4. Browse, details, follow | `RecordTree`, `DetailsPane`, `ReferenceValue`, `MarkupValue`, `App.on_follow` |
| 5. Search | `SearchBar`, `Project.search`, `RecordTree` |
| 6. Diagnostics | `DiagnosticsPane`, `Project.unattached`, `ChecksBanner`, `App.on_diagnostic_selected` |
| 7. Errors in the GUI | `cli.main`, Tkinter's default `report_callback_exception` |
| 8. Load in the background | `BackgroundLoader`, `LoadResult`, `FileWatcher.reset`, `App.poll_load`, `StatusBar` |

## Requirements to classes

| Requirement | Class or member |
|---|---|
| `Select_Directory` | `App.choose_directory` (`tkinter.filedialog.askdirectory`) |
| `Directory_Argument`, `Default_To_Current_Directory` | `cli.main` |
| `Discover_Files` | `discovery.discover_files`, `ProjectLoader.register` |
| `Unreadable_Files` | `ProjectLoader.register` |
| `Reload` | `App.reload` |
| `Responsive_While_Loading` | `BackgroundLoader`, `App.poll_load`, `StatusBar` |
| `Latest_Load_Wins` | `BackgroundLoader.start`, `BackgroundLoader.poll` |
| `Prompt_Reload_On_Change` | `FileWatcher`, `App.poll_files`, `StaleBanner` |
| `Keep_State_On_Reload` | `App.swap_in`, `RecordTree.select` |
| `Record_List` | `Project.tree`, `RecordTree` |
| `Record_Details` | `Record`, `Field`, `FieldValue`, `DetailsPane` |
| `Follow_References` | `ReferenceValue`, `MarkupValue`, `DetailsPane`, `App.on_follow` |
| `Unresolved_References` | `ReferenceValue.resolved`, `DetailsPane` |
| `Search` | `SearchBar`, `Project.search` |
| `Show_Diagnostics` | `CollectingMessageHandler`, `Diagnostic`, `DiagnosticsPane` |
| `Diagnostic_Counts_In_List` | `Project.counts`, `RecordTree` |
| `Unattached_Diagnostics` | `ProjectLoader.attach`, `Project.unattached` |
| `Checks_Not_Run` | `TrackingSourceManager`, `Project.checks_run`, `ChecksBanner` |
| `Record_Checks_Stopped` | `TrackingSourceManager`, `CollectingMessageHandler.current_record`, `Record.checks_stopped`, `RecordTree` |
| `Jump_To_Diagnostic` | `App.on_diagnostic_selected` |
| `Partial_Results` | `ProjectLoader.snapshot` |
| `Keyboard_Navigation`, `Standard_Shortcuts` | Key bindings on `App.root` and `DetailsPane`. ttk widgets give Tab and arrow-key focus. |
| `Contain_TRLC_Failures` | `ProjectLoader.run_trlc`, `CollectingMessageHandler.ice_loc`, `TrlcInternalError` |
| `Errors_To_Stderr` | Tkinter's default `report_callback_exception`, `BackgroundLoader.run` |
| `Fatal_Crash_Trace`, `Debug_Option`, `Command_Line_Options` | `cli.main` |
| `Command_Line_Launch` | `[project.scripts] trlc-gui = "trlc_gui.cli:main"` |
| `Use_TRLC_API` | `TrackingSourceManager`, `CollectingMessageHandler` |
| `Read_Only` | No class opens a project file for writing, and trlc only reads. |
| `Tkinter_GUI`, `Minimal_Dependencies`, `Python_Project`, `Python_With_Tk` | The whole design: Tkinter and the standard library only. |

## Decided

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
  to the line of its last field value. A diagnostic outside every range stays
  unattached rather than being blamed on a nearby record. The rejected
  alternatives were "until the next record starts", which blames the wrong
  record, and hooking trlc's parser to find the closing brace, which would
  copy too much trlc code.
- **trlc's linter issues (`SYS_CHECK`) are their own kind, `ISSUE`,** shown as
  "issue" with their lint category, and counted as warnings.
