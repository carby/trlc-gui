# TRLC GUI component diagrams

These diagrams show how the classes from [`class-diagrams.md`](class-diagrams.md)
are packaged into modules, which interfaces connect them, and which thread
each one runs on. They follow these constraints: `Tkinter_GUI`,
`Use_TRLC_API`, `Minimal_Dependencies`, `Command_Line_Launch` and `Read_Only`.

Mermaid has no component diagram type, so these use flowcharts with UML
conventions:

| Symbol | Meaning |
|---|---|
| box marked `«component»` | a component: a Python module or package |
| circle | an interface that a component provides, joined to it by a solid line |
| dashed arrow to a circle | a component that uses that interface |
| box around a part | a package, or in diagram 2 a thread |

## 1. Components and interfaces

```mermaid
flowchart LR
    user((User))
    cmd[["trlc-gui<br/>console script"]]

    subgraph pkg ["«component» trlc_gui"]
        cli["«component»<br/>cli"]
        ui["«component»<br/>ui"]
        subgraph model ["«component» model"]
            background["«component»<br/>background"]
            loader["«component»<br/>loader"]
            watcher["«component»<br/>watcher"]
            discovery["«component»<br/>discovery"]
            project["«component»<br/>project"]
        end
    end

    trlc["«component»<br/>trlc package"]
    tk["«component»<br/>tkinter / Tk"]
    fs[("project directory")]
    err[/"stderr"/]

    iRun(("App.run"))
    iLoad(("start · poll · busy"))
    iWatch(("watch · changed"))
    iBuild(("ProjectLoader.load"))
    iDisc(("discover_files ·<br/>stamp_files"))
    iSnap(("Project snapshot"))
    iTrlc(("Source_Manager ·<br/>Message_Handler"))
    iTk(("tkinter · ttk"))

    user --> cmd --> cli
    ui --- iRun
    background --- iLoad
    watcher --- iWatch
    loader --- iBuild
    discovery --- iDisc
    project --- iSnap
    trlc --- iTrlc
    tk --- iTk

    cli -.-> iRun
    cli -.-> iTk
    ui -.-> iLoad
    ui -.-> iWatch
    ui -.-> iSnap
    ui -.-> iTk
    background -.-> iBuild
    background -.-> iSnap
    loader -.-> iDisc
    loader -.-> iSnap
    loader -.-> iTrlc
    watcher -.-> iDisc

    discovery -. "walk and stat, read only" .-> fs
    trlc -. "read only" .-> fs
    cli -. "faulthandler, logging" .-> err
    background -. "stack traces, debug log" .-> err
    loader -. "stack traces, debug log" .-> err
```

**What each interface carries**

| Interface | Provided by | Used by | Carries |
|---|---|---|---|
| `App.run` | `ui` | `cli` | The directory to open. `cli` creates the `Tk` root and passes it to `App`, so it can catch `TclError` itself (activity diagram 1). |
| `start · poll · busy` | `background` | `ui` | A directory in, and a `LoadResult` out: a `Project` or an error. Never blocks. |
| `watch · changed` | `watcher` | `ui` | The shown project's directory and stamps in, and `True`, `False` or `None` out. Never blocks. |
| `ProjectLoader.load` | `loader` | `background` | A directory in, and a `Project` out. It blocks, so it only runs on a load thread. |
| `discover_files · stamp_files` | `discovery` | `loader`, `watcher` | The same file rules for both, so the watcher watches what trlc loads (`Discover_Files`). |
| `Project snapshot` | `project` | `ui`, `loader`, `background` | Frozen `Project`, `Record`, `Field`, `FieldValue` and `Diagnostic` objects. No trlc objects. |
| `Source_Manager · Message_Handler` | trlc | `loader` | trlc's Python API (`Use_TRLC_API`). |
| `tkinter · ttk` | the standard library | `ui`, `cli` | The widgets (`Tkinter_GUI`). |

Only two components touch the project directory, and both only read it:
`discovery`, which walks and stats it, and trlc, which reads the files
(`Read_Only`).

## 2. Threads

The same components, grouped by the thread they run on. Only two things
cross between threads, and both are drawn.

```mermaid
flowchart LR
    subgraph main ["Tk main thread"]
        cli["«component»<br/>cli"]
        ui["«component»<br/>ui: App and views"]
        tk["«component»<br/>tkinter / Tk"]
    end

    subgraph load ["Load threads: daemon, one per load"]
        bgrun["«component»<br/>background: run()"]
        loader["«component»<br/>loader"]
        trlc["«component»<br/>trlc package"]
        disc1["«component»<br/>discovery"]
    end

    subgraph watch ["Watcher thread: daemon"]
        wrun["«component»<br/>watcher: run()"]
        disc2["«component»<br/>discovery"]
    end

    queue[/"Queue of LoadResult:<br/>frozen Project or error"/]
    state[/"watcher state, under its lock:<br/>directory, stamps, differs"/]
    gcstate[/"gc state, under CollectorPause's lock:<br/>running loads, frozen, enabled"/]

    cli --> ui
    ui --> tk
    bgrun --> loader
    loader --> trlc
    loader --> disc1
    wrun --> disc2

    bgrun -- "put" --> queue
    queue -- "poll() every 50 ms" --> ui
    ui -- "watch(), changed()" --> state
    wrun -- "differs" --> state
    bgrun -- "enter(), exit()" --> gcstate
```

- **Tk is used only on the main thread,** because it isn't thread-safe. The
  load and watcher threads never import `ui`.
- **trlc is used only on load threads.** Each load creates its own
  `Source_Manager` and `Message_Handler`, so two loads running at once share
  no trlc state (`Latest_Load_Wins`).
- **Only immutable data crosses the queue.** A `Project` is frozen, so the
  main thread can read it without locking (`Responsive_While_Loading`).
- **Two pieces of shared mutable state, each under its own lock.** The
  watcher's lock is held only for short reads and writes, never during a
  scan (activity diagram 6). Python's garbage collector is process-wide:
  only load threads pause and resume it, through `CollectorPause`, which
  counts the running loads (class diagrams, "Background loading").
- **Both background threads are daemons,** so Ctrl+Q exits even while a load
  or a scan is running.

## 3. Modules and import rules

| Component | Module | Contains | May import |
|---|---|---|---|
| `cli` | `src/trlc_gui/cli.py` | `main()`, `parse_args()`, `enable_crash_trace()`, `log_to_stderr()`, `clean_environment()`, `create_root()`, `complain()`, `this_python()`, `missing_tkinter()`, `no_fonts()`, `missing_fonts()` | standard library; `ui`, `background` and `watcher` only after `--help` and `--version` are handled |
| `ui` | `src/trlc_gui/ui/app.py`, `record_tree.py`, `details_pane.py`, `diagnostics_pane.py`, `search_bar.py`, `banners.py`, `text_size.py` | `App`; `RecordTree`; `DetailsPane`; `DiagnosticsPane`; `SearchBar`; `StaleBanner`, `ChecksBanner`, `StatusBar`; `TextSize`, `fit()`, `style_font()` | `tkinter`, `model.project`, `model.background`, `model.watcher` |
| `background` | `src/trlc_gui/model/background.py` | `BackgroundLoader`, `LoadResult`, `CollectorPause` | standard library, `model.loader`, `model.project` |
| `loader` | `src/trlc_gui/model/loader.py` | `ProjectLoader`, `TrackingSourceManager`, `CollectingMessageHandler`, `TrlcInternalError`, `log_load()` | standard library, **`trlc`**, `model.discovery`, `model.project` |
| `watcher` | `src/trlc_gui/model/watcher.py` | `FileWatcher` | standard library, `model.discovery` |
| `discovery` | `src/trlc_gui/model/discovery.py` | `discover_files()`, `stamp_files()` | standard library |
| `project` | `src/trlc_gui/model/project.py` | `Project`, `Record`, `Field`, the `FieldValue` classes, `Diagnostic`, `DiagnosticKind`, `ChecksStatus` | standard library |

**Rules**
- **Only `model.loader` imports trlc.** If trlc's API or AST changes, that's
  the one module to change. A unit test pins `TrackingSourceManager`'s copied
  check loop to the trlc version (see class diagrams, "Checks phase").
- **Nothing in `model` imports tkinter,** so the whole model can be tested
  without a display.
- **`ui` never imports trlc.** Widgets only ever see `Project` objects.
- **`cli` imports `ui` late.** `--help` and `--version` work without a
  display, and they start quickly (`Command_Line_Options`). `--version` reads
  both versions with `importlib.metadata.version()`, so it doesn't import
  trlc either.
- **Checked by a test.** A unit test parses each module with `ast` and fails
  on an import that breaks these rules. That needs no extra tool, such as
  import-linter (`Minimal_Dependencies`).
- **Packaging.** `pyproject.toml` declares `[project.scripts] trlc-gui =
  "trlc_gui.cli:main"` and a build backend (`Command_Line_Launch`). The only
  runtime dependency is `trlc` (`Minimal_Dependencies`). See
  [`package-diagrams.md`](package-diagrams.md) for the source tree and the
  packaging details.

## Traceability

| Requirement | Where it shows |
|---|---|
| `Tkinter_GUI` | `ui` uses tkinter and ttk, and only on the main thread. It takes every widget ttk has from ttk; only widgets ttk lacks, such as `tk.Text`, come from tkinter |
| `One_Window` | `ui`: `App` lays out every view's frame in the one `Tk` root; no view opens a window of its own |
| `Use_TRLC_API` | `loader` is the only user of trlc's API |
| `Minimal_Dependencies` | Only trlc and the standard library are imported; the import rules are checked with `ast` |
| `Command_Line_Launch` | The `trlc-gui` console script calls `cli.main` |
| `Command_Line_Options` | `cli` imports `ui` late, and reads the versions from package metadata |
| `Read_Only` | Only `discovery` and trlc touch the project directory, and both only read |
| `No_Code_From_Current_Directory` | `cli` cleans the environment before Tkinter is imported, and creates a `Tk` that reads no profile files |
| `Responsive_While_Loading` | Loads and scans run on their own threads; only frozen data and a small locked state cross over; the garbage collector is paused during loads |
| `Latest_Load_Wins` | Each load thread has its own trlc objects |
| `Discover_Files` | `loader` and `watcher` share `discovery` |
| `Errors_To_Stderr`, `Fatal_Crash_Trace`, `Debug_Option` | `cli` sets up faulthandler, and logging for `--debug`, which `loader` and `background` log to; Tkinter's default `report_callback_exception` prints errors in callbacks; `background` prints load failures; `loader` prints its internal errors |

## Decisions made while drawing

| Question | Decision |
|---|---|
| How are the classes split into modules? | One module per model component, and one per view in `ui`, as in the table above. |
| Which modules may import trlc? | Only `model.loader`. |
| How are the import rules enforced? | A unit test that parses imports with `ast`. No import-linter, to keep dependencies minimal. |
| Where does `--version` get trlc's version? | `importlib.metadata.version("trlc")`, without importing trlc. |
| Who creates the Tk root? | `cli`, in `create_root()`, so it can catch `TclError` when there's no display, and then hand the root to `App.run`. |
