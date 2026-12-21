# TRLC GUI sequence diagrams

These diagrams show the use cases in [`use-cases.md`](use-cases.md) as
interactions over time. Diagrams 1 and 3–7 show what the user sees, so they
draw the GUI as one "TRLC GUI" lifeline. Diagrams 2 and 8 show how loading
works inside, so they use the classes from
[`class-diagrams.md`](class-diagrams.md). Diagram 2 also uses the real API of
the `trlc` package (`Use_TRLC_API`).

[`activity-diagrams.md`](activity-diagrams.md) shows the branches and loops
inside these steps.

Each diagram lists the requirements it covers. Notes in the diagrams mark the
points where a requirement constrains the behaviour. Solid arrows are calls
or output that nothing asked for. Dashed arrows are replies.

## 1. Open project directory

Covers `Default_To_Current_Directory`, `Directory_Argument`,
`Select_Directory` and `Standard_Shortcuts`. All three paths end in a
background load (diagram 8), which runs *Load and check files* (diagram 2).

```mermaid
sequenceDiagram
    actor User
    participant GUI as TRLC GUI

    alt Started with a directory argument
        User->>GUI: trlc-gui DIR
        Note right of GUI: Directory_Argument: a relative DIR<br/>is taken from the current directory
    else Started without an argument
        User->>GUI: trlc-gui
        GUI->>GUI: use the current working directory
        Note right of GUI: Default_To_Current_Directory:<br/>no dialog is shown
    end
    GUI->>GUI: load in the background(dir) [diagram 8]

    opt User picks another directory later
        User->>GUI: Ctrl+O / File › Open…
        GUI->>User: directory chooser
        User->>GUI: choose dir
        Note right of GUI: Select_Directory
        GUI->>GUI: load in the background(dir) [diagram 8]
        Note right of GUI: the file watcher switches<br/>to the new directory when<br/>its project is shown
    end
```

## 2. Load and check files

Covers `Discover_Files`, `Unreadable_Files`, `Use_TRLC_API`,
`Partial_Results`, `Checks_Not_Run`, `Record_Checks_Stopped`, `Read_Only` and
`Contain_TRLC_Failures`. Included by *Open project directory* and *Reload
project*. It runs on the load thread (diagram 8).

**Finding the files.** The GUI finds the files itself with
`discover_files()`, and registers each one with `register_file()`. trlc's own
`register_directory()` gives up on the first file it can't read:
- it asserts that the directory exists;
- it opens each file outside any `try`.

`discover_files()` follows the same rules as trlc's command-line tool:
`os.walk` in sorted order, no symlinked directories, `bazel-*` skipped. The
`FileWatcher` uses the same function, so it watches exactly the files trlc
loads.

**Error recovery.** With error recovery on (the default), trlc carries on
after an error and parses as much as it can. `process()` then returns `None`
at the end. So the GUI ignores the return value and reads the records from
`sm.stab`, which holds everything that was parsed.

**Unexpected failures.** trlc reports its own internal errors through
`Message_Handler.ice_loc()`, which ends in `sys.exit(1)`. It also uses
`assert` statements. The handler overrides `ice_loc()` to raise
`TrlcInternalError` instead. The loader guards each of trlc's calls with
`except (Exception, SystemExit)`, so neither `SystemExit` nor
`AssertionError` can escape. `KeyboardInterrupt` and `GeneratorExit` are
not failures, so they aren't caught. An `AssertionError` while registering
a file counts as "cannot read" only when the file is really gone; any other
is trlc's own, an internal error.

```mermaid
sequenceDiagram
    participant PL as ProjectLoader
    participant D as discover_files()
    participant MH as CollectingMessageHandler
    participant SM as TrackingSourceManager
    participant FS as File system

    PL->>MH: create, to collect every diagnostic,<br/>the loader's own included
    PL->>D: discover_files(dir)
    D->>FS: os.walk, sorted, skip bazel-*
    alt directory missing or unreadable
        D-->>PL: OSError
        PL->>PL: ERROR diagnostic naming the directory,<br/>empty project, checks NOT_RUN
        Note right of PL: Unreadable_Files. trlc never runs:<br/>the load ends here
    else
        D-->>PL: .rsl, .trlc and .trlc.md paths
        Note over D,FS: Discover_Files. Read_Only: files are only read
        opt a subdirectory can't be read
            D->>PL: on_error(path, error), the walk goes on
            PL->>PL: ERROR diagnostic "cannot read PATH"
            Note right of PL: Unreadable_Files
        end
        PL->>FS: stat each path
        PL->>PL: keep the stamps for Project.stamps,<br/>taken before any file is read
    end

    PL->>SM: TrackingSourceManager(mh)

    loop each path
        critical register_file() is guarded by except (Exception, SystemExit)
            PL->>SM: register_file(path)
            SM->>FS: read file
        option file vanished or can't be read
            SM-->>PL: OSError, or AssertionError<br/>and the file is gone
            PL->>PL: ERROR diagnostic "cannot read PATH"
            Note right of PL: Unreadable_Files
        option trlc internal error
            SM->>MH: ice_loc(location, message)
            MH->>MH: store INTERNAL_ERROR Diagnostic
            MH-->>PL: raise TrlcInternalError
            PL->>MH: internal_error(error, path)
            MH->>MH: add the stack trace to that diagnostic,<br/>print it to stderr
            Note right of PL: Contain_TRLC_Failures
        option any other exception
            SM-->>PL: exception
            PL->>MH: internal_error(error, path)
            MH->>MH: INTERNAL_ERROR diagnostic with the stack trace,<br/>print it to stderr
            Note right of PL: Contain_TRLC_Failures
        end
        Note right of PL: whichever, go on with the next file
    end

    critical process() is guarded by except (Exception, SystemExit)
        PL->>SM: process()
        loop each parse message
            SM->>MH: emit(location, kind, message, fatal, extrainfo, category)
            MH->>MH: store Diagnostic
            Note over SM,MH: if fatal, emit() still raises TRLC_Error,<br/>and trlc recovers where it can
        end

        opt every earlier phase succeeded
            SM->>SM: perform_checks(): checks_started = True
            loop each record
                SM->>MH: current_record = record's full name
                SM->>SM: record.perform_checks(mh, stab)
                SM->>MH: emit(...) for each failed check
                MH->>MH: store Diagnostic tagged with current_record
            end
            SM->>SM: checks_finished = True
            Note over SM,MH: Record_Checks_Stopped: a fatal diagnostic<br/>tagged with a record stops its checks
        end
        SM-->>PL: symbol table, or None if there were errors
    option trlc internal error
        SM->>MH: ice_loc(location, message)
        MH->>MH: store INTERNAL_ERROR Diagnostic
        MH-->>PL: raise TrlcInternalError
        PL->>MH: internal_error(error, directory)
        MH->>MH: add the stack trace to that diagnostic,<br/>print it to stderr
        Note right of PL: Contain_TRLC_Failures
    option any other exception, e.g. AssertionError
        SM-->>PL: exception
        PL->>MH: internal_error(error, directory)
        MH->>MH: INTERNAL_ERROR diagnostic with the stack trace,<br/>print it to stderr
        Note right of PL: Contain_TRLC_Failures
    end

    PL->>SM: read sm.stab
    SM-->>PL: packages, sections, records parsed so far
    loop each record
        PL->>PL: snapshot into a Record, guarded:<br/>a failure becomes an INTERNAL_ERROR<br/>diagnostic with the stack trace, printed<br/>to stderr, and skips only that record
    end
    Note right of PL: Partial_Results

    PL->>PL: mark references to records that weren't<br/>snapshotted as unresolved
    PL->>PL: mark each snapshotted record that has a fatal<br/>diagnostic tagged by the checks loop: checks_stopped
    Note right of PL: Record_Checks_Stopped
    PL->>PL: attach diagnostics: tagged ones to their record if it was snapshotted,<br/>parse-phase ones by file and line, from the<br/>record's first line to its closing brace,<br/>the rest stay unattached
    PL->>PL: checks = COMPLETE if checks_finished,<br/>STOPPED if only checks_started,<br/>NOT_RUN otherwise, with checks_skipped_by
    Note right of PL: Checks_Not_Run
```

## 3. Reload project and prompt to reload on change

Covers `Reload`, `Prompt_Reload_On_Change` and `Keep_State_On_Reload`. The
watcher's own thread checks the files, every second by default. The GUI reads
its result every second. It never reloads on its own.

The prompt is a Reload button that stays visible while the view is stale.
There is no way to dismiss it. Only a reload whose files didn't change while
it ran removes the button.

```mermaid
sequenceDiagram
    actor User
    participant GUI as TRLC GUI
    participant W as FileWatcher

    loop every second
        GUI->>W: changed()
        W-->>GUI: do the files differ from the shown project's stamps?
    end
    Note over GUI,W: the watcher thread does the scanning [activity diagram 6].<br/>Once a difference is seen, changed() stays<br/>true until the next watch()

    GUI->>User: show "Files changed on disk" with a Reload button
    Note right of GUI: Prompt_Reload_On_Change:<br/>the view stays unchanged<br/>until the user reloads

    loop while the view is stale
        User->>GUI: browse, search, review diagnostics
        Note over User,GUI: the button stays visible,<br/>with no way to dismiss it
    end

    User->>GUI: Reload button, F5 or File › Reload
    Note right of GUI: Reload
    GUI->>GUI: load in the background(dir) [diagram 8]
    Note over User,GUI: the old project stays usable,<br/>the user can keep browsing

    GUI->>GUI: new project arrives: read the current<br/>selection and search text now
    GUI->>W: watch(dir, new project's stamps), before any view
    GUI->>GUI: swap in the new project, apply the search text,<br/>select the same full name if it still exists
    Note right of GUI: Keep_State_On_Reload: if the search<br/>now hides that record, its details<br/>stay with no row selected

    Note over GUI,W: changed() is None until the watcher<br/>has compared, and the button stays as it is
    GUI->>W: changed(), every second
    alt a file changed during or after the load
        W-->>GUI: true
        Note right of GUI: the view is stale again,<br/>the button stays
    else the files match the new project
        W-->>GUI: false
        GUI->>User: hide the Reload button
    end
    Note over GUI,W: a failed or discarded load never calls watch(),<br/>so the stale state is left as it was
```

## 4. Browse records, view details and follow a reference

Covers `Record_List`, `Diagnostic_Counts_In_List`, `Record_Details`,
`Clear_Details_On_Group`, `Follow_References`, `Unresolved_References`,
`Keyboard_Navigation`, `Standard_Shortcuts` and `One_Window`.

```mermaid
sequenceDiagram
    actor User
    participant GUI as TRLC GUI

    GUI->>User: record tree: package › section › record,<br/>with error/warning counts per record
    Note right of GUI: Record_List, Diagnostic_Counts_In_List
    Note over User,GUI: One_Window: the list, the details and the<br/>diagnostics are on screen together throughout

    User->>GUI: select record (click or arrow keys)
    GUI-->>User: type, name, file:line, every field value,<br/>references shown as links
    Note right of GUI: Record_Details

    opt Select a package or section row
        User->>GUI: select the row (click or arrow keys)
        GUI-->>User: empty details
        Note right of GUI: Clear_Details_On_Group
    end

    opt Follow a reference
        alt with the mouse
            User->>GUI: click a link
        else with the keyboard
            User->>GUI: Tab into the details pane
            User->>GUI: Tab / Shift+Tab to move between links
            User->>GUI: Enter on the current link
        end
        alt referenced record was loaded
            opt the search hides the record
                GUI->>GUI: clear the search
            end
            GUI->>GUI: select referenced record in the list
            GUI-->>User: details of the referenced record
            Note right of GUI: Follow_References
        else reference could not be resolved
            GUI-->>User: referenced name marked as unresolved,<br/>cannot be followed, selection unchanged
            Note right of GUI: Unresolved_References
        end
    end
```

## 5. Search records

Covers `Search` and `Standard_Shortcuts`.

```mermaid
sequenceDiagram
    actor User
    participant GUI as TRLC GUI

    User->>GUI: Ctrl+F
    GUI-->>User: focus search field, its text selected
    loop each keystroke
        User->>GUI: type text
        GUI->>GUI: keep records whose name or any<br/>field value contains the text
        GUI-->>User: filtered record list
    end
    Note right of GUI: Search

    User->>GUI: Escape
    GUI-->>User: search cleared, full record list
```

## 6. Review diagnostics and jump to the record

Covers `Show_Diagnostics`, `Unattached_Diagnostics`, `Checks_Not_Run`,
`Jump_To_Diagnostic` and `One_Window`.

```mermaid
sequenceDiagram
    actor User
    participant GUI as TRLC GUI

    Note over User,GUI: One_Window: the diagnostics are always shown,<br/>below the record list and the details
    GUI-->>User: every error, warning and lint issue: file, line,<br/>message, lint category, and trlc's explanation
    Note right of GUI: Show_Diagnostics
    GUI-->>User: diagnostics with no record marked "no record"
    Note right of GUI: Unattached_Diagnostics
    opt checks were skipped
        GUI-->>User: "Checks were not run" and the error that caused it
        Note right of GUI: Checks_Not_Run
    end

    User->>GUI: select a diagnostic
    alt diagnostic belongs to a record
        opt the search hides the record
            GUI->>GUI: clear the search
        end
        GUI->>GUI: select the record in the list
        GUI-->>User: details of that record, beside<br/>the diagnostic, which stays in view
        Note right of GUI: Jump_To_Diagnostic
    else unattached diagnostic
        GUI-->>User: file and line only, selection unchanged
    end
```

## 7. Errors in the GUI itself

Covers `Errors_To_Stderr`, `Fatal_Crash_Trace` and `Debug_Option`. Failures
inside trlc never get here: diagram 2 contains them.

Everything goes to stderr. That's the terminal the user started `trlc-gui`
from, or the systemd journal when a desktop session started it. Python already
prints the stack trace of an uncaught exception, so the only setup is turning
on `faulthandler`, for crashes in native code that Python never sees.

```mermaid
sequenceDiagram
    actor User
    participant GUI as TRLC GUI
    participant Err as stderr

    User->>GUI: trlc-gui [--debug] [DIR]
    GUI->>GUI: faulthandler.enable()
    opt --debug
        GUI->>Err: detailed log messages from now on
        Note right of GUI: Debug_Option
    end

    alt unexpected exception while handling an event
        GUI->>Err: stack trace
        Note right of GUI: Errors_To_Stderr: the GUI keeps running.<br/>Polling callbacks reschedule themselves<br/>before doing any work, so they keep running too
    else fatal signal, such as a segmentation fault
        GUI->>Err: faulthandler prints the stack trace of every thread
        Note right of GUI: Fatal_Crash_Trace:<br/>the process ends
    end
```

## 8. Load in the background

Covers `Responsive_While_Loading`, `Latest_Load_Wins` and `Errors_To_Stderr`.
Every load runs this way: at startup, on Ctrl+O, and on reload.

How it works:
- **Thread safety.** Tk is not thread-safe, so the load thread never touches
  a widget. `BackgroundLoader` passes results through a `queue.Queue`, and
  `App` polls it with `root.after()`.
- **Latest wins.** Each load gets a generation number, and results from older
  generations are dropped. That's how a newer request wins, since a Python
  thread can't be cancelled.
- **The watcher isn't involved.** It keeps comparing against the project on
  screen until `swap_in()` gives it the new project's stamps (diagram 3).
- **Quitting.** The thread is a daemon thread, so Ctrl+Q exits even while a
  load is running.
- **Superseded loads.** An older load keeps running until it finishes, and it
  competes with the newest one for the CPU. That's accepted, because loads
  start only when the user asks for one, and they rarely pile up.
- **Garbage collection is paused while any load runs.** trlc's parse tree
  is cyclic garbage, and the collector's full passes held the GIL long
  enough to keep events waiting, worst on a reload. The first load to start
  freezes what is in memory and turns collection off; the last one to end,
  superseded or not, collects its garbage once and turns collection back
  on (`CollectorPause`, class diagrams).

```mermaid
sequenceDiagram
    actor User
    participant App as App<br/>(Tk main thread)
    participant BL as BackgroundLoader
    participant T as Load thread

    User->>App: startup, Ctrl+O, F5, File › Reload or Reload button
    App->>BL: start(dir)
    BL->>T: start daemon thread(dir, generation + 1)
    BL-->>App: generation
    App->>User: show "Loading…", the old project stays usable
    Note right of App: Responsive_While_Loading

    opt the user asks again before the load finishes
        User->>App: F5, File › Reload or Ctrl+O
        App->>BL: start(dir)
        BL->>T: start another thread(dir, generation + 1)
        BL-->>App: generation
        Note right of BL: Latest_Load_Wins:<br/>the older thread keeps running,<br/>its result will be dropped
    end

    T->>T: PAUSE.enter(): the first running load<br/>freezes the heap and turns gc off
    T->>T: ProjectLoader.load(dir) [diagram 2]
    T->>T: PAUSE.exit(): the last running load<br/>collects, unfreezes, turns gc back on
    Note over T: run() catches BaseException and<br/>always puts a LoadResult, with the<br/>project or the error (Errors_To_Stderr)
    T->>BL: queue.put(LoadResult(generation, project or error))

    loop every 50 ms while busy()
        App->>BL: poll()
        BL->>BL: drop results of older generations
        BL-->>App: None, or the latest LoadResult
    end

    alt LoadResult has an error
        App->>User: keep the old project,<br/>show "Loading failed, see the terminal"
    else LoadResult has a project
        App->>App: swap in the new project [diagram 3]
        App->>User: hide "Loading…"
    end
```

## Traceability

| Diagram | Requirements |
|---|---|
| 1. Open project directory | `Select_Directory`, `Directory_Argument`, `Default_To_Current_Directory`, `Standard_Shortcuts` |
| 2. Load and check files | `Discover_Files`, `Unreadable_Files`, `Use_TRLC_API`, `Partial_Results`, `Checks_Not_Run`, `Record_Checks_Stopped`, `Read_Only`, `Contain_TRLC_Failures` |
| 3. Reload and prompt | `Reload`, `Prompt_Reload_On_Change`, `Keep_State_On_Reload` |
| 4. Browse, details, follow | `Record_List`, `Diagnostic_Counts_In_List`, `Record_Details`, `Clear_Details_On_Group`, `Follow_References`, `Unresolved_References`, `Keyboard_Navigation`, `Standard_Shortcuts`, `One_Window` |
| 5. Search | `Search`, `Standard_Shortcuts` |
| 6. Diagnostics | `Show_Diagnostics`, `Unattached_Diagnostics`, `Checks_Not_Run`, `Jump_To_Diagnostic`, `One_Window` |
| 7. Errors in the GUI | `Errors_To_Stderr`, `Fatal_Crash_Trace`, `Debug_Option` |
| 8. Load in the background | `Responsive_While_Loading`, `Latest_Load_Wins`, `Errors_To_Stderr` |

## Decisions made while drawing

Drawing the diagrams needed some behaviour that no requirement stated yet.
Each such gap has been resolved by a requirement:

| Question | Decision | Requirement |
|---|---|---|
| Keep the selection and search after a reload? | Keep both. They are read when the new project arrives, not when the load starts, so browsing during the load isn't undone. The selection is kept only if a record with the same fully qualified name still exists. | `Keep_State_On_Reload` |
| What if the user declines the reload prompt? | The user can't decline it. The Reload button stays visible until a reload finishes with no change during it. | `Prompt_Reload_On_Change` |
| How is an unresolved reference shown? | As the referenced name, marked as unresolved, and it can't be followed. | `Unresolved_References` |
| Jump to a record that the search hides? | Clear the search, then select the record. | `Jump_To_Diagnostic` |
| Load TRLC Markdown files? | Yes. Load `.trlc.md` files like the trlc command-line tool does, and skip `bazel-*` directories like it does. | `Discover_Files` |
| What if a file or the directory can't be read? | Report an error diagnostic naming the path, and load everything else. | `Unreadable_Files` |
| Are the record list, the details and the diagnostics on screen together, or does the user open each in turn, as diagram 6 first drew it? | Together, in one main window, all visible at the same time. Found after record-list, on 2026-12-15. | `One_Window` |

The activity diagrams settled more of these. See their own
[decisions table](activity-diagrams.md#decisions-made-while-drawing).
