# TRLC GUI activity diagrams

These diagrams show the control flow inside the classes from
[`class-diagrams.md`](class-diagrams.md): the branches, loops and error paths
that the [sequence diagrams](sequence-diagrams.md) only touch on. Each one
lists the requirements it covers.

Mermaid has no activity diagram type, so these use flowcharts with UML
conventions:

| Symbol | Meaning |
|---|---|
| filled circle | start |
| circle in a circle | end of the activity |
| rounded box | action |
| diamond with a question | decision, with guards such as `[yes]` on the arrows |
| empty diamond | merge |
| box around a part | partition: a thread, a method, or a guarded region |

## 1. Startup and shutdown

Covers `Command_Line_Options`, `Fatal_Crash_Trace`, `Debug_Option`,
`Directory_Argument`, `Default_To_Current_Directory`, `Standard_Shortcuts`,
`One_Window`, `Missing_Tkinter_Hint`, `Missing_Fonts_Hint` and
`No_Code_From_Current_Directory`. This is `cli.main()` and `App.run()`.

```mermaid
flowchart TD
    start((" ")):::initial --> parse("parse the arguments")
    parse --> which{" "}
    which -->|"[--help]"| help("print the usage")
    which -->|"[--version]"| version("print the versions of<br/>trlc-gui and trlc")
    which -->|"[invalid arguments]"| usage("argparse prints the usage<br/>and the error")
    which -->|"[otherwise]"| fh("faulthandler.enable()")
    help --> exit0("return 0")
    version --> exit0
    usage --> exit2("return 2")
    exit0 --> done0(((" "))):::final
    exit2 --> done2(((" "))):::final

    fh --> debug{"--debug?"}
    debug -->|"[yes]"| log("log at DEBUG level to stderr")
    debug -->|"[no]"| m1{" "}
    log --> m1
    m1 --> arg{"DIR given?"}
    arg -->|"[yes]"| fromArg("directory = DIR, a relative one<br/>taken from the current directory")
    arg -->|"[no]"| fromCwd("directory = current directory")
    fromArg --> m2{" "}
    fromCwd --> m2

    m2 --> clean("clean_environment(): leave Tcl and Tk<br/>no way to the current directory")
    clean --> imp("import tkinter")
    imp --> impok{"imported?"}
    impok -->|"[no: ImportError]"| notk("print missing_tkinter() to stderr:<br/>the reason, the Python it runs on<br/>and what to install")
    notk --> m4{" "}
    m4 --> exit1("return 1")
    impok -->|"[yes]"| tk("create_root(): create Tk(),<br/>reading no profile files")
    tk --> measure("measure Tk's default font")
    measure --> tkok{"did both succeed?"}
    tkok -->|"[no: TclError]"| nofont{"no_fonts(error)?"}
    nofont -->|"[yes]"| fonthint("print missing_fonts() to stderr:<br/>no font was found, and<br/>what to install")
    fonthint --> m4
    nofont -->|"[no: such as<br/>no display]"| nodisplay("print the error to stderr,<br/>without a stack trace")
    nodisplay --> m4
    exit1 --> done1(((" "))):::final
    tkok -->|"[yes]"| build("build the one window: list and<br/>details side by side, diagnostics below;<br/>set its minimum size,<br/>bind the shortcuts")
    build --> watch("start the watcher thread [diagram 6]<br/>and poll_files() [diagram 4]")
    watch --> load("schedule load(directory) [diagram 4]<br/>for when the main loop is idle")
    load --> mainloop("Tk main loop:<br/>handle events and timers")
    mainloop -->|"Ctrl+Q or the window is closed"| destroy("root.destroy()")
    destroy --> exitq("return 0: daemon threads<br/>end with the process")
    exitq --> doneq(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- `--help` and `--version` return before Tkinter is imported, so they work
  without a display (`Command_Line_Options`).
- **The current directory** is read before `Tk()` when there's no `DIR`
  or `DIR` is relative; a relative `DIR` is taken from it
  (`Directory_Argument`). If it was deleted since the user changed into
  it, `main()` prints that it no longer exists and returns 1, before any
  window opens (`Default_To_Current_Directory`). An absolute `DIR` doesn't
  need it. An empty `DIR` is an invalid argument, not the current
  directory.
- **No code from the current directory** (`No_Code_From_Current_Directory`).
  The user may have started trlc-gui inside a repository they don't trust.
  Two steps close the ways in which Tkinter, Tcl and Tk would run what is in
  it, found with harmless planted files on Tk 8.6 and 9.0:
  - `clean_environment()`, before `import tkinter`, changes this process's
    own environment. A path is *unsafe* if it is empty, relative, or the
    current directory by `os.path.samefile(path, ".")`, which also sees
    through symlinks; one that can't be examined isn't.

    | Variable | Dropped | Why |
    |---|---|---|
    | `PATH` | each unsafe entry; if none is left, it becomes `os.defpath`, since an empty `PATH` means the current directory. An unset one stays unset | Tk 9 runs `ps`, `grep`, `xrdb` and others by name to find the screen's scaling |
    | `HOME` | if empty or relative. An absolute one stays, even if it is the current directory | Tk reads `$HOME/.Xdefaults`, where some options hold Tcl code |
    | `TCL_LIBRARY`, `TK_LIBRARY` | if unsafe; `TCL_LIBRARY` also if its parent is, since Tcl tries the directories beside it too | Tcl and Tk run their startup scripts from there. Other values stay: an installation may need them |
    | `TCLLIBPATH`, `TCL*_TM_PATH` | always | They name places for Tcl packages, and trlc-gui uses none but Tk |
  - `create_root()` makes a `Tk` that skips Tkinter's `readprofile()`. That
    would run `.Tk.py`, `.trlc-gui.py` and their `.tcl` counterparts from
    `HOME`, or from the current directory if `HOME` is unset. trlc-gui has
    no use for them, so it doesn't read them from a normal `HOME` either.

  Out of reach is what happens before `main()`: another launcher, such as
  `uv run` or `python -m`, and variables that Python or the dynamic loader
  reads first, such as `PYTHONPATH`, `PYTHONPYCACHEPREFIX` and an empty
  entry in `LD_LIBRARY_PATH`. With `.` in `PATH`, the shell may even start
  a planted `trlc-gui` in place of the installed one.

  Accepted, though in reach:
  - An absolute `HOME` that is the current directory stays, also through a
    symlink, so Tk still reads the `.Xdefaults` there. Users do start
    trlc-gui in their own home directory, and their settings are in it. The
    requirement excepts it.
  - An absolute path to a directory *below* the current one, such as its
    `bin`, stays in `PATH`, `HOME`, `TCL_LIBRARY` and `TK_LIBRARY`: the user
    chose it.
  - Dropping a relative `HOME` also loses an `.Xauthority` there, so the
    window may not open. That is rare, and Tk's error is clear.

  The README warns about the launchers and the variables.
- **The load starts from the main loop**, once it is idle, so the window
  is on screen first.
- **No Tkinter** (`Missing_Tkinter_Hint`). `import tkinter` raises
  `ImportError` on a Debian or Ubuntu Python without python3-tk, and also
  when Tkinter is there but its libtk isn't. `main()` prints
  `missing_tkinter()`'s message and returns 1, with no stack trace. The
  message names both cures, since it can't tell for certain whose Python
  it runs on: the distribution's package for the distribution's Python,
  and for any other a reinstall on a Python that has Tkinter, such as uv's. Only this import is
  caught, so an `ImportError` in trlc-gui's own modules still shows its
  trace (`Errors_To_Stderr`).
- **Smooth text is left to Tk** (`Smooth_Fonts`). With Xft, Tk's own
  default fonts are fontconfig's sans-serif, so the views set no font
  family. A Tk without Xft draws the same text jagged, by itself
  (`Run_Without_Xft`), in the X server's own fonts and sizes, so zooming may move in larger steps or,
  on a server with only its built-in fonts, not at all. `main()` neither
  asks nor says anything: the README tells how to get smooth text, before
  the install.
- **No fonts** (`Missing_Fonts_Hint`). On a machine without any usable font,
  a Tk with Xft raises a `TclError` with `failed to allocate font` in it,
  but not always in the same place: Tk 9 inside `Tk()`, while it sets up
  its theme, with a dozen lines of Tcl's trace, and Tk 8.6 only when a font
  is first measured, which would be in a view, as a stack trace. So
  `main()` measures `TkDefaultFont` right after `Tk()`, in the same `try`.
  `no_fonts()` looks for those words, since Tk gives no error code for it,
  and `main()` prints `missing_fonts()`'s message instead of Tcl's. Should
  a later Tk word it differently, the user gets the error as Tcl gave it,
  as for any other `TclError`. fontconfig itself may print a line of its
  own before. Found in the architecture review, for Tk 8.6.
- **No display.** `Tk()` raises `TclError` when there's no display to open,
  for example over SSH without X forwarding. That isn't a bug, so `main()`
  prints just the message and returns 1 instead of showing a stack trace.
- An unexpected exception before the main loop starts is a bug. Python
  prints its stack trace and the process ends with status 1
  (`Errors_To_Stderr`). Once the main loop runs, Tkinter prints the trace and
  carries on (sequence diagram 7).
- **`--debug`** sends the GUI's own DEBUG log to stderr from here on: what
  each load found and how long it took (`Debug_Option`).
- A fatal signal can end the process at any point after
  `faulthandler.enable()`. faulthandler then prints the stack trace of every
  thread (`Fatal_Crash_Trace`).
- **One window.** The record list, the details and the diagnostics are laid
  out once, here, and stay on screen together for the whole run
  (`One_Window`). No later step opens another window for them.
- The first load starts right away. There's no dialog, even when `DIR` is
  missing. A missing directory loads as an empty project with an error
  diagnostic (diagram 2).

## 2. Load and check files

Covers `Discover_Files`, `Unreadable_Files`, `Use_TRLC_API`,
`Partial_Results`, `Checks_Not_Run`, `Contain_TRLC_Failures` and
`Prompt_Reload_On_Change`. This is `ProjectLoader.load()`, which runs on the
load thread. Sequence diagram 2 shows the same steps as calls into trlc.

```mermaid
flowchart TD
    start((" ")):::initial --> mh("create CollectingMessageHandler,<br/>which also collects the loader's<br/>own diagnostics")
    mh --> disc("discover_files(directory)")
    disc --> rootok{"directory readable?"}
    rootok -->|"[no]"| rooterr("ERROR diagnostic<br/>naming the directory,<br/>empty stamps")
    rootok -->|"[yes]"| paths("the .rsl, .trlc and .trlc.md paths;<br/>an ERROR diagnostic for each<br/>unreadable subdirectory")
    paths --> stamp("stat each path:<br/>the stamps for Project.stamps")
    stamp --> create("create TrackingSourceManager(mh)")
    create --> reg

    reg("register_file(next path),<br/>guarded by except<br/>(Exception, SystemExit)") --> regok{"outcome?"}
    regok -->|"[read]"| m1{" "}
    regok -->|"[OSError, or<br/>AssertionError and<br/>the file is gone]"| regerr("ERROR diagnostic<br/>cannot read PATH")
    regok -->|"[any other exception]"| regint("INTERNAL_ERROR diagnostic<br/>with the stack trace,<br/>printed to stderr")
    regerr --> m1
    regint --> m1
    m1 --> more{"more paths?"}
    more -->|"[yes]"| reg
    more -->|"[no]"| process

    subgraph guard ["process(), guarded by except (Exception, SystemExit)"]
        process("parse and resolve,<br/>collecting diagnostics") --> phases{"every phase<br/>succeeded?"}
        phases -->|"[yes]"| checks("perform_checks():<br/>checks_started = True,<br/>check each record with<br/>current_record set")
        checks --> finished("checks_finished = True")
        phases -->|"[no]"| m2{" "}
        finished --> m2
    end

    guard -->|"[exception: TrlcInternalError,<br/>SystemExit, AssertionError, …]"| internal("INTERNAL_ERROR diagnostic<br/>with the stack trace,<br/>printed to stderr")
    internal --> m3{" "}
    m2 --> m3

    m3 --> snap("next record in sm.stab")
    snap --> snapok{"snapshot<br/>succeeded?"}
    snapok -->|"[no]"| snaperr("INTERNAL_ERROR diagnostic<br/>with the stack trace,<br/>printed to stderr;<br/>skip the record")
    snapok -->|"[yes]"| keep("keep the Record")
    snaperr --> m4{" "}
    keep --> m4
    m4 --> morerec{"more records?"}
    morerec -->|"[yes]"| snap
    morerec -->|"[no]"| unres("mark references to records that<br/>weren't snapshotted as unresolved")
    unres --> attach("attach the diagnostics [diagram 3]")

    attach --> status{"checks?"}
    status -->|"[checks_finished]"| complete("checks = COMPLETE")
    status -->|"[started, not finished]"| stopped("checks = STOPPED,<br/>checks_skipped_by =<br/>the internal error")
    status -->|"[never started]"| notrun("checks = NOT_RUN,<br/>checks_skipped_by =<br/>the first error process() reported")
    rooterr --> notrun
    complete --> m5{" "}
    stopped --> m5
    notrun --> m5
    m5 --> project("build the frozen Project")
    project --> done(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **One guard per trlc call.** Each `register_file()` is guarded on its
  own, and so is `process()`. An internal error while registering one file
  loses only that file: the rest are registered and processed
  (`Unreadable_Files`, `Partial_Results`). One guard around all of it, as
  first drawn, would have skipped every later file and `process()` itself
  (found in the first architecture review).
- **Unreadable subdirectories.** `discover_files()` checks the root directory
  first, and raises `OSError` if that can't be read. It walks with an
  `onerror` callback. Without one, `os.walk` skips an unreadable subdirectory
  silently. With one that raises, the walk would stop and lose every other
  file. Instead, the callback reports the subdirectory, the walk goes on, and
  the loader turns each report into an error diagnostic (`Unreadable_Files`).
- **The stamps** are taken after discovery and before any file is read, and
  travel inside the `Project`. Once the project is shown, the watcher
  compares the disk with them, so a change made while trlc read the files
  still shows up (diagram 6).
- **Checks that stop halfway.** trlc runs the checks only when every earlier
  phase succeeded. But an internal error inside one record's checks also
  skips every record after it. The three outcomes are kept apart:
  - `COMPLETE`: every record was checked.
  - `NOT_RUN`: no record was checked. The ChecksBanner says "Checks were not
    run" and names `checks_skipped_by` (`Checks_Not_Run`).
  - `STOPPED`: the checks started but didn't finish. The banner says "Not all
    checks were run" and names the internal error.

  When no project directory can be read, trlc never runs, so the result is
  `NOT_RUN`, and the cause is the directory error.
- **Which references are resolved.** A second pass sets `resolved` on every
  reference: true exactly when its target's name is in the project. trlc's
  own resolution isn't used, because trlc skips it when any file fails to
  parse, leaving a reference to a later record without a target. A record
  whose snapshot failed isn't in the project either, so a link to it is
  unresolved too, and following a link never leads nowhere
  (`Unresolved_References`).
- `BackgroundLoader.run()` wraps all of this. If the GUI's own code fails, it
  prints the stack trace and the `LoadResult` carries the error instead of a
  project (sequence diagram 8).

## 3. Attach a diagnostic

Covers `Unattached_Diagnostics`, `Diagnostic_Counts_In_List`,
`Record_Checks_Stopped` and `Jump_To_Diagnostic`. This is
`mark_checks_stopped()`, the fatal branch, then `attach()`, the rest, in
the loader module. Each runs once for each diagnostic, after the
snapshot. The counts come last, in `Project.__post_init__()`, from the
diagnostics `attach()` gave records.

```mermaid
flowchart TD
    start((" ")):::initial --> next("next diagnostic")
    next --> tagged{"tagged with a record<br/>while the checks ran?"}
    tagged -->|"[yes]"| exists{"that record is<br/>in the project?"}
    exists -->|"[yes]"| fatal{"fatal?"}
    fatal -->|"[yes]"| stop("record.checks_stopped = True<br/>(mark_checks_stopped(), before attach())")
    fatal -->|"[no]"| m1{" "}
    stop --> m1
    exists -->|"[no: its snapshot failed]"| unattached("unattached:<br/>listed as no record")
    tagged -->|"[no]"| hasline{"has a line?"}
    hasline -->|"[no]"| unattached
    hasline -->|"[yes]"| range{"inside the range of a record<br/>in the same file?"}
    range -->|"[yes]"| m1
    range -->|"[no]"| unattached

    m1 --> belongs("belongs to that record")
    belongs --> count("add it to the record's counts<br/>(Project.__post_init__(), after attach()):<br/>ERROR, CHECK_ERROR, INTERNAL_ERROR are errors;<br/>WARNING, CHECK_WARNING, ISSUE are warnings")
    count --> m2{" "}
    unattached --> m2
    m2 --> more{"more diagnostics?"}
    more -->|"[yes]"| next
    more -->|"[no]"| done(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- A record's range runs from its first line to its closing brace, or to
  the line of its last field value in the same file where the braces can't
  be matched. See "Building the snapshot" in `class-diagrams.md`.
- **A diagnostic is attached only to a record that is in the project.** So
  `Jump_To_Diagnostic` and the counts never point at a record that isn't
  shown. A check diagnostic whose record failed to snapshot is listed as
  "no record". Its message and location still show where it came from.
- Only check-phase diagnostics are tagged, so only they can set
  `checks_stopped`. `mark_checks_stopped()` does that step for every
  diagnostic before `attach()` runs, from the diagnostics as trlc tagged
  them: after `attach()`, a parse diagnostic has a record too, by its
  line. A fatal parse error doesn't stop any record's checks. It stops
  all of them, and that shows up as `NOT_RUN`.

## 4. Load, swap and poll on the main thread

Covers `Responsive_While_Loading`, `Latest_Load_Wins`, `Reload`,
`Keep_State_On_Reload`, `Fresh_State_On_Open` and `Prompt_Reload_On_Change`.
These are `App.load()`, `App.poll_load()` with `swap_in()`, and
`App.poll_files()`. All three run on the Tk main thread, one at a time,
started by events and `root.after()` timers.

```mermaid
flowchart TD
    subgraph load ["load(directory): startup, Ctrl+O, F5, File › Reload, Reload button"]
        a0((" ")):::initial --> a1("requested = directory")
        a1 --> a2("loader.start(directory):<br/>start the load thread [diagram 2]")
        a2 --> a3("StatusBar: Loading…")
        a3 --> a4{"poll_load()<br/>scheduled?"}
        a4 -->|"[no]"| a5("schedule poll_load()<br/>in 50 ms")
        a4 -->|"[yes]"| a6{" "}
        a5 --> a6
        a6 --> a7(((" "))):::final
    end

    subgraph pollload ["poll_load(): every 50 ms while a load runs"]
        b0((" ")):::initial --> b1{"loader.busy()?"}
        b1 -->|"[no]"| bend(((" "))):::final
        b1 -->|"[yes]"| b2("schedule the next<br/>poll_load() first")
        b2 --> b3("result = loader.poll()")
        b3 --> b4{"result?"}
        b4 -->|"[None]"| bend
        b4 -->|"[error]"| b5("keep the shown project,<br/>StatusBar: Loading failed,<br/>see the terminal")
        b5 --> bend
        b4 -->|"[project]"| same{"same directory as<br/>the shown project?"}
        same -->|"[yes]"| keepstate("read now: fqn = current record,<br/>text = SearchBar.text()")
        same -->|"[no, or nothing shown]"| fresh("fqn = None,<br/>stale = False, StaleBanner.hide()")
        keepstate --> m1{" "}
        fresh --> m1
        m1 --> setp("project = the new project;<br/>watcher.watch(project.directory,<br/>project.stamps), checking = True [diagram 6]")
        setp --> reset("clear_record():<br/>current = None,<br/>DetailsPane.clear()")
        reset --> swap("SearchBar.clear() if another directory;<br/>show its tree filtered by text,<br/>its diagnostics and the ChecksBanner")
        swap --> hasfqn{"fqn set?"}
        hasfqn -->|"[yes]"| restore("show_record(fqn,<br/>clear_search=False) [diagram 5]")
        hasfqn -->|"[no]"| m2{" "}
        restore --> m2
        m2 --> sclear("StatusBar.clear()")
        sclear --> bend
        swap -->|"[raises: a bug]"| bug("StatusBar: Loading failed;<br/>Tkinter prints the exception")
        bug --> bend
    end

    subgraph pollfiles ["poll_files(): every second"]
        c0((" ")):::initial --> c1("schedule the next<br/>poll_files() first")
        c1 --> c2{"watcher.changed()?"}
        c2 -->|"[True]"| c3("stale = True,<br/>StaleBanner.show()")
        c2 -->|"[False, first answer<br/>since swap_in]"| c6("stale = False,<br/>StaleBanner.hide()")
        c2 -->|"[False, later]"| c4
        c2 -->|"[None: not compared yet]"| c4{" "}
        c3 --> c4
        c6 --> c4
        c4 --> c5(((" "))):::final
    end

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **What reload loads.** F5, File › Reload and the Reload button call
  `load(project.directory)`, the directory on screen. Before the first project
  arrives, and while a load runs, they call `load(requested)` instead: F5
  during an Open restarts the Open rather than dropping it
  (`Latest_Load_Wins`).
- **If showing a project raises,** a bug, the status bar says the load
  failed, and Tkinter prints the exception (`Errors_To_Stderr`).
- **Only `swap_in()` tells the watcher what to compare against.** Starting,
  dropping or failing a load never touches it, so the watcher always compares
  the disk with the project on screen.
- **Only `poll_files()` sets `stale`.** Right after `watch()`, `changed()` is
  `None` until the watcher has compared the new stamps, and the banner stays
  as it was. So after a reload the banner goes away once the files are
  confirmed to match, and it doesn't flicker off and on when a file changed
  during the load.
- **State is read when the result arrives,** not when the load starts. So
  browsing during the load is kept (`Keep_State_On_Reload`). `current` is the
  record in the DetailsPane. That can differ from the tree's selection when
  the search hides it (diagram 5).
- **`current` is reset before the views,** with the details cleared. So
  `show_record(fqn)` shows the new project's `Record` rather than returning
  at its first check, and a view that raises leaves no old record shown
  that `current` doesn't name (state diagram 3).
- **Another directory starts fresh** (`Fresh_State_On_Open`). The first load
  counts as another directory. The Reload banner is hidden too, because it
  was about the old directory's files (state diagram 2). The search field
  is cleared only once `project` is the new one, so the list it rebuilds
  is the new project's, never the old one's once more.
- **A failed load changes nothing but the status bar.** The old view is
  still on screen, and the watcher still compares against it, so the banner
  stays right.
- `poll_files()` only reads a flag. All scanning happens on the watcher
  thread, so a large directory never freezes the window.

## 5. Show a record

Covers `Record_Details`, `Follow_References`, `Jump_To_Diagnostic`,
`Keep_State_On_Reload` and `Keyboard_Navigation`. This is
`App.show_record(fqn, clear_search)`. Every way of selecting a record ends
here. Selecting a package or section row doesn't: it calls
`App.clear_record()` (`Clear_Details_On_Group`, state diagram 3).

| Started by | `clear_search` |
|---|---|
| Selecting a record's row in the RecordTree | `False` (the row is visible anyway) |
| Following a reference | `True` |
| Selecting a diagnostic that belongs to a record | `True` |
| Restoring the selection after a reload | `False` |

```mermaid
flowchart TD
    start((" ")):::initial --> same{"fqn == current, and its row<br/>selected or not clear_search?"}
    same -->|"[yes]"| done(((" "))):::final
    same -->|"[no]"| look{"fqn in the project?"}
    look -->|"[no: deleted since the reload]"| gone("clear_record():<br/>current = None,<br/>DetailsPane.clear()")
    gone --> done
    look -->|"[yes]"| hidden{"the search<br/>hides it?"}
    hidden -->|"[no]"| select("RecordTree.select(fqn):<br/>open its package and section,<br/>scroll it into view")
    hidden -->|"[yes]"| how{"clear_search?"}
    how -->|"[yes]"| clearsearch("SearchBar.clear(),<br/>show the full tree")
    clearsearch --> select
    how -->|"[no]"| unselect("no row selected<br/>in the RecordTree")
    select --> m1{" "}
    unselect --> m1
    m1 --> isnew{"fqn == current?"}
    isnew -->|"[yes: only the search was cleared]"| done
    isnew -->|"[no]"| details("DetailsPane.show(record, directory):<br/>reset the current link")
    details --> cur("current = fqn")
    cur --> done

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **Selection events.** `RecordTree.select()` fires `<<TreeviewSelect>>`,
  which calls `show_record()` again. The first check ends that call: by
  then `fqn` is `current` and its row is selected, so the selection is
  never handled twice.
- **A jump to the record shown,** while the search hides it, still clears
  the search and selects its row (`Jump_To_Diagnostic`, state diagram 3),
  which is why the first check isn't just `fqn == current`. The details
  aren't shown again.
- **Unreachable branches.** Following a reference and jumping to a diagnostic
  never reach "not in the project". Unresolved references aren't links, and
  references to records that failed to snapshot are marked unresolved
  (diagram 2). Diagnostics are only attached to records in the project
  (diagram 3).
- **A record the search hides** after a reload stays in the DetailsPane with
  no row selected (`Keep_State_On_Reload`). Selecting another
  record's row, or following a link, moves on from it as usual, and
  selecting a package or section row clears it.
- **Focus stays where it was.** After Enter on a link, the DetailsPane keeps
  the focus, so the next Tab moves to the first link of the new record
  (`Keyboard_Navigation`). After a jump from a diagnostic, the
  DiagnosticsPane keeps it, so the arrow keys move through the diagnostics
  while the details beside them follow (`One_Window`).

## 6. Watch the files

Covers `Prompt_Reload_On_Change`, `Discover_Files` and
`Responsive_While_Loading`. `FileWatcher` runs its own daemon thread. The
main thread only calls its two short methods, `watch()` and `changed()`, each
under the watcher's lock. It compares the disk with the stamps of the project
on screen.

```mermaid
flowchart TD
    subgraph watchm ["watch(directory, stamps): main thread, from swap_in()"]
        r0((" ")):::initial --> r1("directory, stamps = the arguments;<br/>differs = None;<br/>watch_count += 1;<br/>interval = 1 s")
        r1 --> r2("wake the watcher thread")
        r2 --> r3(((" "))):::final
    end

    subgraph run ["run(): watcher thread"]
        t0((" ")):::initial --> t1("wait for interval,<br/>or until woken")
        t1 --> t2{"state?"}
        t2 -->|"[no stamps yet: no project shown]"| t1
        t2 -->|"[differs is True]"| t1
        t2 -->|"[otherwise]"| t4("scan(directory):<br/>discover_files(), stat each file,<br/>skip what can't be read")
        t4 --> t5{"watch() called<br/>while scanning?"}
        t5 -->|"[yes]"| t1
        t5 -->|"[no]"| t6{"files added, removed,<br/>or (mtime, size) changed?"}
        t6 -->|"[yes]"| t7("differs = True")
        t6 -->|"[no]"| t10("differs = False")
        t7 --> m1{" "}
        t10 --> m1
        m1 --> t8{"scan took more than<br/>10% of interval?"}
        t8 -->|"[yes]"| t9("interval = min(2 × interval, 30 s)")
        t8 -->|"[no]"| m2{" "}
        t9 --> m2
        m2 --> t1
    end

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **`changed()`** returns `differs`: `None` until the first comparison
  after a `watch()`, then `True` or `False`. Once it is `True`, it stays
  `True` until the next `watch()`, and the thread stops scanning. There's
  nothing more to find out until the user reloads.
- **A missing directory** scans as no files. If it disappears, every file in
  the stamps is gone, and that counts as a difference. If the project was
  loaded from a missing directory, its stamps are empty, so the directory
  appearing with requirement files counts too.
- **`watch()` while scanning.** A scan holds no lock while it reads the
  disk. If `watch()` is called meanwhile, `watch_count` changes, and the
  scan's result is thrown away, because it belongs to the old project.
- **An unexpected error in a scan** is a bug: `run()` prints its stack
  trace and keeps watching (`Errors_To_Stderr`).
- **`watch()` restores the 1-second interval,** so opening a small project
  after a huge one doesn't keep the slow interval.
- `scan()` and the loader's stamps both use `discover_files()`, so the
  watcher watches exactly the files trlc loads (`Discover_Files`). For the
  watcher, unreadable subdirectories are skipped without a diagnostic. The
  loader already reports them.

## Traceability

| Diagram | Requirements |
|---|---|
| 1. Startup and shutdown | `Command_Line_Options`, `Fatal_Crash_Trace`, `Debug_Option`, `Directory_Argument`, `Default_To_Current_Directory`, `Standard_Shortcuts`, `Errors_To_Stderr`, `One_Window`, `Missing_Tkinter_Hint`, `Missing_Fonts_Hint` |
| 2. Load and check files | `Discover_Files`, `Unreadable_Files`, `Use_TRLC_API`, `Partial_Results`, `Checks_Not_Run`, `Contain_TRLC_Failures`, `Unresolved_References`, `Prompt_Reload_On_Change` |
| 3. Attach a diagnostic | `Unattached_Diagnostics`, `Diagnostic_Counts_In_List`, `Record_Checks_Stopped`, `Jump_To_Diagnostic` |
| 4. Load, swap and poll | `Responsive_While_Loading`, `Latest_Load_Wins`, `Reload`, `Keep_State_On_Reload`, `Fresh_State_On_Open`, `Prompt_Reload_On_Change` |
| 5. Show a record | `Record_Details`, `Follow_References`, `Jump_To_Diagnostic`, `Keep_State_On_Reload`, `Keyboard_Navigation` |
| 6. Watch the files | `Prompt_Reload_On_Change`, `Discover_Files`, `Responsive_While_Loading` |

## Decisions made while drawing

| Question | Decision | Where |
|---|---|---|
| Follow a reference to a record that the search hides? | Clear the search first, as for a diagnostic. | `Follow_References` |
| Keep the search and selection when opening another directory? | No. Both are cleared. `Keep_State_On_Reload` applies only to the same directory. | `Fresh_State_On_Open` |
| After a reload, the selected record exists but the search now hides it? | Keep showing its details, with no row selected. | `Keep_State_On_Reload` |
| An unreadable subdirectory? | An error diagnostic, and the walk goes on. `os.walk` would otherwise skip it silently, or stop the whole walk. | `Unreadable_Files`, diagram 2 |
| A diagnostic tagged with a record that failed to snapshot? | Unattached, so no jump or count points at a missing record. | Diagram 3 |
| A reference to a record that failed to snapshot? | Marked unresolved. | Diagram 2 |
| An internal error halfway through the checks? | `checks = STOPPED`, and the banner says not all checks were run. | Diagram 2 |
| File scans freeze the window in big directories? | Scans run on the watcher's own thread. | Diagram 6 |
| What does the watcher compare against? | The stamps of the project on screen, taken by the load thread before it reads the files, and handed over in `swap_in()`. Loads that are running, dropped or failed don't affect it. Resetting at the start of each load was tried first, but it needed generation numbers in the watcher, a callback from the load thread, and a special case for failed loads that could still miss a change. | Diagrams 4 and 6 |
| The scan interval never shrinks again? | `watch()` restores 1 second. | Diagram 6 |
| No display? | Print the error and exit with status 1, without a stack trace. | Diagram 1 |
