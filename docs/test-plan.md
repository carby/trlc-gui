# TRLC GUI test plan

This plan says what to test, how, at which level, and when testing is done.
Its structure is borrowed from ISO/IEC/IEEE 29119-3, and the test design
techniques are the ones in the ISTQB Foundation syllabus. Most test
conditions come straight from the design: each diagram type in `docs/gui/`
feeds one technique.

Status: **accepted**. The [decisions](#9-decisions) at the end were settled
on 2026-12-11.

## 1. Scope

**In scope**
- Every requirement in [`requirements/`](../requirements/): the product
  requirements in `gui.trlc`, package `TRLC_GUI`, and the development
  process requirements in `process.trlc`, package `TRLC_GUI_Process`.
- The design decisions in the diagram documents, where they go beyond a
  requirement, such as the record range rule or the watcher's states.
- How trlc-gui uses trlc: the copied checks loop, catching `ice_loc`, and
  the snapshot of every kind of value.

**Out of scope**
- trlc itself. Its parser and checks are tested upstream. Tests here only
  check that the GUI passes on what trlc reports.
- Tkinter and Tk themselves.
- Platforms other than Linux and WSL (`Supported_Platforms`).

## 2. Test levels

| Level | What | Display | Tools |
|---|---|---|---|
| **Static** | Import rules, no write-mode file access, packaging metadata | No | pytest with `ast` |
| **Unit** | `project`, `discovery`, `watcher`, `background`, each alone | No | pytest |
| **Integration** | `loader` against the real trlc package, with the projects in `tests/projects/` | No | pytest |
| **UI** | `App` and the views, with a real `BackgroundLoader` around a scripted stand-in for `ProjectLoader`, and a fake watcher | Yes | pytest, a real `Tk` root, `event_generate()` |
| **System** | The installed `trlc-gui` command, run as a subprocess | Yes, except for `--help`, `--version` and the no-display case | pytest, `subprocess` |
| **Manual** | Short checklists for what automation can't judge well: the real directory dialog, keyboard-only use, how it looks | Yes | this document |

The pyramid: many unit and integration tests, fewer UI tests, a handful of
system tests and manual checks. The import rules keep the whole model
testable without a display, so most tests run anywhere.

**Testability decisions**
- `App` gets its `BackgroundLoader` and `FileWatcher` through its
  constructor. UI tests pass a fake watcher, and a real
  `BackgroundLoader` around a scripted `ProjectLoader` that holds each
  load until the test releases it. So they run the real thread, queue
  and `poll_load()` path, and still choose what a load returns and which
  load ends first; `wait_for_load()` runs Tk until a result is shown.
  Changed in responsive-while-loading: fakes that returned results on
  demand would have left that path untested.
- UI and system tests need a display. Run by hand with plain `pytest` on a
  machine without one, they are skipped. `scripts/check` always runs them
  under Xvfb (`xvfb-run`), so the CI run never skips them for lack of
  one (section 7).
  It uses Xvfb even where there is a display: on the developer's own
  desktop, their clicks and typing take the keyboard focus from the test
  windows and fail the tests that check it (flaky-gui-tests). A UI test
  also doesn't assume the width of a font: the font fontconfig gives for
  sans-serif differs from machine to machine, so a test that needs text to
  fit a fixed width sets its font in pixels.
  Inside the CI run the display skip turns into a failure instead: LOBSTER
  reads only the trace tags, so a skipped UI test would still count as
  covering its requirement. `scripts/check` exports `TRLC_GUI_CI=1` for
  this. UI tests get their `Tk` root from the `tk_root` fixture in
  `tests/conftest.py`, which skips without a display, or fails when
  `TRLC_GUI_CI=1`.
- Time-dependent code takes its clock and its sleep as parameters with
  defaults: the watcher's interval and backoff, and the 50 ms polling. So
  tests don't sleep.

## 3. Test design techniques

Where each technique applies, and what it is fed from.

| Technique | Applied to | Source |
|---|---|---|
| **Requirements-based testing** | Every requirement has at least one test, or another verification method (section 5) | `gui.trlc`, `process.trlc` |
| **Equivalence partitioning** | One test per kind of input that's handled the same way | Class diagrams: the `snapshot_value()` table, `DiagnosticKind` mapping |
| **Boundary value analysis** | The edges of every range and limit | Record ranges, scan interval, backoff cap |
| **Decision tables** | Rules that combine several conditions | Activity diagram 3 (`attach()`), activity diagram 2 (`ChecksStatus`) |
| **State transition testing** | Every transition, plus events that must not change the state | State diagrams 1–3 |
| **Branch coverage** | Every outcome of every decision | Activity diagrams 1–6, checked with coverage.py |
| **Use case and scenario testing** | End-to-end flows | Use cases, sequence diagrams 1, 3–6 |
| **Error guessing and fault injection** | Failures nobody specified | The trlc failure modes and file system errors in section 4.4 |
| **Non-functional testing** (ISO/IEC 25010) | Performance, responsiveness, usability, installability | Section 4.6 |

**Positive and negative tests** run through all of these: every technique
gives valid inputs, and invalid or failing inputs. The error tests in
section 4.4 are the negative tests made systematic.

## 4. Test conditions

What to test, per part. Each line becomes one or more test cases.

### 4.1 Model: unit tests

**`discovery`** (equivalence partitioning, boundaries, fault injection)
- Finds `.rsl`, `.trlc` and `.trlc.md` files at any depth. Ignores other
  files, such as `.md`, `.trlc.bak` and `trlc` with no dot.
- Skips `bazel-*` directories at any depth. Doesn't follow symlinked
  directories. Returns paths in sorted order.
- Root directory missing, a file instead of a directory, or unreadable:
  `OSError`.
- An unreadable subdirectory calls `on_error` once, and the walk returns
  the other files.
- `stamp_files()` skips a file deleted after discovery.

**`project`** (equivalence partitioning)
- `tree()` groups by package and section. `search()` matches the name and
  every field value kind, ignoring case (`Search`).
- `counts()` counts the right kinds as errors and as warnings, one test
  per kind, adds them up per record, counts nothing for a record with
  none, an unattached diagnostic or an unknown name, and is part of the
  immutable `Project`. From `check_results` and `parse_errors`, the
  counts follow the tagged and the attached-by-line diagnostics.
- Everything is immutable: assigning to a field or changing a collection
  raises.

**`watcher`** (state transitions, boundaries)
- Every transition of state diagram 2, driven through `watch()` and a fake
  disk.
- A file added, deleted, changed in size, or changed in mtime with the same
  size: each is a difference. A file whose stamps are the same is not.
- A scan that overlaps `watch()` is thrown away.
- Backoff: a scan of exactly 10% of the interval doesn't double it, and
  just over does. The interval stops at 30 s. `watch()` resets it to 1 s.
- Once `differs` is true, no more scans run.
- A missing directory scans as no files: one that disappears is a
  difference, and so is one that appears with files after a load from a
  missing directory. `scan()` sees exactly the loader's stamps for an
  unchanged project.
- The real thread, on a copied project: `watch()` wakes it at once, an
  added file is seen within seconds, and the watcher changes nothing on
  disk (`Read_Only`).

**`background`** (state transitions)
- One `LoadResult` per load, always, including when `ProjectLoader.load()`
  raises (`Errors_To_Stderr`).
- Three loads started in a row: `poll()` returns only the third result,
  whatever order they finish in (`Latest_Load_Wins`).
- `busy()` turns false only after the latest result was returned.
- A load runs on a daemon thread, `start()` returns while it runs, and a
  second `start()` runs its load at once, beside the first
  (`Latest_Load_Wins`). `poll()` never blocks.
- A `BaseException` in the load still gives a result, with the stack
  trace on stderr.
- `CollectorPause`, with a fake gc module: one load freezes and turns
  collection off before loading, and collects, unfreezes and turns it back
  on after, in that order, before its result is put. Overlapping loads,
  whichever ends first, freeze once and resume once, when the last ends. A
  failed load or a failed collection still resumes, and still gives a
  result, with the trace on stderr. A failed `enter()` gives a result and
  no `exit()`, and the next load pauses normally; one that fails after
  freezing unfreezes. Collection that was off before stays off. The other
  `background` tests pause a fake gc, so they never touch the real one.
- With the real gc: after a load, no trlc `Token` is left, nothing is
  frozen, and collection is on.
- After the whole run, once every load thread has ended, collection is on
  and nothing is frozen (the `collection_resumed` fixture in
  `tests/conftest.py`).

### 4.2 Loader: integration tests with trlc

**Snapshot** (equivalence partitioning): one test per row of the
`snapshot_value()` table, from the `all_value_kinds` project. References
inside markup, lists and tuples are kept and resolved.

**Attaching diagnostics** (decision table from activity diagram 3)

| Tagged | Record in project | Has line | In a range | Expected |
|---|---|---|---|---|
| yes | yes | – | – | belongs to the record; fatal sets `checks_stopped` (`Record_Checks_Stopped`) |
| yes | no | – | – | unattached |
| no | – | no | – | unattached |
| no | – | yes | yes | belongs to the record |
| no | – | yes | no | unattached |

**Checks stopped** (`Record_Checks_Stopped`, `mark_checks_stopped()`):
from `check_results`, the failed fatal check, the check that evaluates to
null and the check with a null operand mark their records, and the later
failing checks on those records are not reported; failed checks that
aren't fatal mark nothing. From `parse_errors`, fatal parse errors
attached by line mark nothing. A decision table of made-up diagnostics:
tagged and fatal (a check error or a null), tagged and not fatal, a tagged
internal error, untagged, and tagged with a record that isn't in the
project; a marked record keeps everything else. The record list's
Problems column says "checks stopped" for exactly those records, filtered
or not, and shows only for a project with such a record; the names keep a
minimum width; the details say it too.

**Record ranges** (boundary values): a parse diagnostic on the record's
first line, a line after its last kept value, the closing brace, the blank
line after it, and a section header between records, from `parse_errors`
and made-up `Diagnostic`s in the `attach()` tests. Nested braces and a brace
in a string. A record named like its type. A line two records share
(`} Item B {`). Without matching braces (and in a `.trlc.md` file): a record
with no fields, a list over several lines, and a value from the `.rsl` file,
which must not extend the range. A record whose lines can't be found.

**Checks status** (decision table): `COMPLETE`, `NOT_RUN` caused by a model
error, a requirement file error and an unresolved reference, `STOPPED` by
an internal error inside one record's checks, and `NOT_RUN` for a missing
directory. Each one names the right `checks_skipped_by`: not the loader's
own error for an unreadable file, not an internal error from before the
checks, and not a check error from before the one that stopped them. A
failed `fatal` check ends only its own record's checks: `COMPLETE`.

**Kind mapping** (equivalence partitioning): each trlc `Kind` maps to the
right `DiagnosticKind`, keeps its lint category and explanation, and is
counted correctly.

**Pin to trlc**: the copied `perform_checks()` loop matches the installed
trlc version. If trlc changes, this test fails first. The closing-brace
tests pin the use of trlc's lexer the same way: they assert lines that only
the brace matching gives.

### 4.3 UI: tests with a scripted loader and a fake watcher

The loader is a real `BackgroundLoader` around a scripted stand-in for
`ProjectLoader`, which can hold each load until the test releases it, so
a test sees the window mid-load and picks which load ends first. Tests
wait for a load with `wait_for_load()`, which runs Tk until the result
is shown.

**State transitions**: every transition in state diagrams 1–3, plus these
events that must change nothing:
- `changed()` returns `False` while stale. This can't happen, but the UI
  must not hide the banner from it.
- A result from a dropped load.
- Escape with an empty search.
- Selecting the row that's already selected.

**Scenarios** from the sequence diagrams:
- **Checks not run:** the `ChecksBanner` shows above the panes for
  `model_error`, naming its error, and hides for a project whose checks
  ran. All three areas still fit at the smallest size while it shows.
- **Counts in the list** (`Diagnostic_Counts_In_List`): the Problems
  column says "1 error", "1 warning", "2 errors, 1 warning" and
  "2 warnings", with "checks stopped" after the counts of a stopped
  record, and nothing for a record with none. It shows only for a project
  with something to say, and fits its longest text and its heading, in
  the theme's fonts, narrowing again for the next project and keeping its
  width while the search filters. Long texts are capped, and the Type
  column fits its types. Every installed theme's padding fits in
  `CELL_PADDING`. At `DEFAULT_SIZE`, with the longest texts in both
  columns, the names keep more than `NAME_MIN_WIDTH`. The columns fill
  the list, no more and no less, after a load, for the next project and
  as the window is resized; in a list too narrow for them the names keep
  `NAME_MIN_WIDTH`, and growing it fills it again.
- **Counts per kind** (`project`): every kind is an error or a warning,
  never both, so none goes uncounted; `_counts` isn't a field.
- **Search:** typing filters the list, and erasing shows it all. The
  selected record, once hidden, stays in the details with no row selected,
  and is selected again when the search lists it. The search bar is first
  in the tab order.
- **Select a group row** (`Clear_Details_On_Group`): a package or section
  row is reported as no record, and no selected row, as after a rebuild,
  isn't reported. Selecting one clears the details, by mouse on its text
  or its arrow and by the arrow keys, and the same record can be shown
  again, also by a jump to its diagnostic. A record the search hides is
  dropped too, and neither a search nor a reload brings it back.
- **Loading** (`Responsive_While_Loading`): while a load runs, the status
  bar says what is loading and the shown project stays listed, with
  search and selection working; then the new project replaces it and the
  status bar is cleared. A failed load keeps the shown project and says
  "Loading failed, see the terminal". Before the first project, the
  window is empty and says it is loading. Ctrl+O during a load opens the
  dialog, and the directory chosen is shown even when the older load ends
  last (`Latest_Load_Wins`).
- **Open:** the first load from an argument and from the current directory.
  Ctrl+O with the dialog faked.
- **Reload:** after the files are edited, F5 and File › Reload show
  them as they are now: records added and removed, and new diagnostics.
  It loads the directory on screen, not one whose load failed since;
  before the first project, it retries the directory asked for; with
  nothing asked for, it does nothing; and during a load it starts at
  once (`Latest_Load_Wins`). The project is edited in a copy the
  test makes itself, not the `project` fixture, which fails a test that
  changes its copy; the copy is checked for `Read_Only` from after the
  edit to the end of the test.
- **Prompt to reload** (`Prompt_Reload_On_Change`): `swap_in()` has the
  watcher compare the new project; `run()` starts the watcher and polls
  it every second. The banner follows state diagram 2, driven through a
  fake watcher's answers: shown on `True`, hidden by the first `False`
  after a swap and by no later one, kept while a reload of the same
  directory is checked, hidden at once for another directory, and left
  as it was by a failed load. Nothing reloads while it shows; its only
  button reloads, and clicking it or Escape leaves it. It is above the
  `ChecksBanner` whichever showed first, and its button comes after the
  diagnostics in the tab order. One test runs the real watcher and
  loader on an edited copy: the banner appears, and a reload clears it.
- **Keep state on reload** (`Keep_State_On_Reload`): a reload keeps the
  search and selection, read when the result arrives rather than when
  the load started, and shows the record once, from the new project. A
  deleted record clears the details, hidden by the search or not. A
  record the search now hides stays in the details; a hidden one the
  reload lists again is selected. Nothing selected stays so. A view that
  raises during the swap leaves no record shown. Another directory with
  the same record names starts with nothing selected.
- **Fresh state on open** (`Fresh_State_On_Open`): opening another
  directory with Ctrl+O lists the new project whole, with no search text
  and nothing selected. The old project keeps both while the new one
  loads, and text typed meanwhile is cleared when it arrives. The first
  project starts fresh too. The same directory under another name (`./`,
  a symlink) keeps the text, and a failed load keeps both. Clearing lists
  only the new project, never the old one again.
- **Follow a link:** by click and by Tab, Shift+Tab and Enter. A target the
  search hides clears the search. An unresolved reference isn't a link,
  and shows " (unresolved)" after its name, in markup inside its
  `[[...]]`; a reload that makes it resolve, or not, redraws it.
- **Jump to a diagnostic:** clears the search if needed. An unattached
  diagnostic leaves the selection alone.
- **Keyboard** (`Keyboard_Navigation`), with real key events after the
  window gets the focus: Tab goes search field, record list, details, each
  link in turn, diagnostics, and Shift+Tab back, including Shift+Tab sent
  as `ISO_Left_Tab`; with no links the next Tab leaves the details at
  once, and Control+Tab and Control+Shift+Tab always do. The current link
  is boxed, raised over the link's colours and scrolled into view, with
  the insert mark on it, so Down keeps it in view; Page Down scrolls.
  Showing another record, or another widget taking the focus, forgets
  it; the File menu taking the focus doesn't. The arrow keys move
  through the record list and the diagnostics as soon as they are tabbed
  into, from the record shown after a jump, and after a rebuild, with or
  without a record shown; tabbing in selects nothing, and the first
  arrow key in the diagnostics selects the first one. Enter and keypad
  Enter follow the current link, keep the focus in the details, and the
  next Tab is on the new record's first link; with no current link Enter
  does nothing. Tab reaches the `ChecksBanner`'s Show error button after
  the diagnostics, and Space on it selects the error; it is disabled
  while no error is named. F10 and Alt+F reach the File menu, whose
  entries all have an underlined letter, and Alt+F then O chooses a
  directory.
- **Shortcuts** (`Standard_Shortcuts`): Ctrl+O, F5, Ctrl+F, Escape and
  Ctrl+Q each with the focus in the search field, the record list, the
  details and the diagnostics, and the letters also with Caps Lock on.
  Ctrl+F selects the search text; Escape clears it and leaves the focus
  where it was, changes nothing with no text, and doesn't clear it when
  it closes the File menu, and with the focus on the Reload button it
  clears the search and the banner stays. Ctrl+Q, File › Quit and closing
  the window all quit the same way; in a fresh process, Ctrl+Q ends the
  real main loop and the program returns 0 while a load that never
  finishes and the watcher still run. Enter follows the current link (see
  Keyboard).
- **One window** (`One_Window`): after `root.update()`, the record list,
  details and diagnostics areas each have `winfo_ismapped()` true, a size
  of at least their pane minimum, and `root` as `winfo_toplevel()`; and
  `root.winfo_children()` holds no `Toplevel`. Checked at the default size,
  at the window's minimum size with both banners shown, and in the states
  of state diagrams 1 to 3. Dragging a divider (`sashpos`) to 0 is clamped
  back to the pane's minimum. At every zoom step the minimums are times the
  factor (see Zoom).
- **Zoom** (`Zoom_Text`):
  - *Size:* each step up and down, both ends, and the default from anywhere;
    each size is taken from the default, so back at 100 percent every font
    is exactly as before; rows stay at least as high as a line of text.
  - *Lists:* the columns hold their texts up to their caps times the factor,
    also for a project shown while zoomed, and are as before back at 100
    percent. That includes the diagnostics' columns, which fit their texts
    too (`Show_Diagnostics`), and the font of the explanation rows. The
    message column holds its longest message or explanation line, which
    scrolling right reaches, and fills the list when everything fits. A
    selected row in view stays in view; one scrolled away isn't pulled
    back, nor is one no longer selected.
  - *Details:* fonts, indents and the space below the title follow, with the
    text, the selection and the current link kept; the line at the top stays
    there to within a line; a current link in view stays in view, and one out
    of view isn't pulled back. After another record is shown, the old place is
    dropped; a link Tab moved to since is shown.
  - *Keys:* each of Ctrl with plus, =, keypad plus, minus, keypad minus, 0
    and the keypad's 0 with Num Lock on and off, as X11 sends it, with the
    focus in each area, leaving the search text alone. A held key, repeated
    before Tk is idle, up to the largest step and back, keeps the selected
    rows and the current link in view, in the first window and the smallest,
    bringing them back once, after the last step.
  - *Window:* every area keeps its minimum times the factor at every step,
    in the smallest window with both banners and with a divider dragged to
    either end; a window below the new minimum grows, and comes back with
    Ctrl+0; dividers are clamped before rows and links are brought back. A
    record selected, or a link tabbed to, before that stays in view. Quitting
    before it leaves nothing for Tk to run.
  - *Screen:* a step is refused where the smallest window would not fit, in
    height against the measured window and menu bar with the margin kept
    free, and in width to the pixel; a refused step and both ends change
    nothing; the way down and back to the default works on a screen that
    became too small.
  - *View menu:* its labels, accelerators and underlines, Zoom In and Zoom
    Out disabled at the ends, Zoom In also at the screen's limit, from the
    start too, and Alt+V then I.
  - A reload and another directory keep the size.

### 4.4 Errors: fault injection

| Fault | How it's injected | Expected |
|---|---|---|
| trlc calls `ice_loc()` | patch a trlc function to call it | one `INTERNAL_ERROR` with a stack trace, partial project, stack trace on stderr |
| trlc raises `AssertionError` or `SystemExit` | patch | as above, and the process keeps running |
| An exception during one record's checks | patch | `checks = STOPPED`, the records before it keep their diagnostics |
| A record's snapshot fails | patch `snapshot_record()` for one record | that record is missing, an `INTERNAL_ERROR`, references to it unresolved |
| A file is unreadable, or vanishes after discovery | `chmod 000`, or delete it in a patched `register_file()` | "cannot read PATH", everything else loaded |
| A subdirectory is unreadable | `chmod 000` | one error diagnostic, the rest loaded |
| The project directory is missing | a path that doesn't exist | empty project, one error, `NOT_RUN` |
| The GUI's own load code raises | patch `ProjectLoader.load()` | "Loading failed", old project kept, stack trace on stderr |
| An exception in an event handler | each kind of callback raises: an event binding, a key binding, a menu command, a variable trace and a timer; and File › Open… in a real `trlc-gui` subprocess | stack trace on stderr, the GUI keeps running (polling goes on, once the polling items land) |
| An exception before the main loop | `App()` raises in a `trlc-gui` subprocess | stack trace on stderr, exit status 1 |
| A fatal signal | a `trlc-gui` subprocess that sends itself `SIGSEGV` while a load and the watcher run | ended by the signal; faulthandler prints the stack of each of the three threads. faulthandler is off for `--version` and on once the arguments are parsed; with no usable stderr, `enable_crash_trace()` reports it can't, without raising. No core dump |
| No display | a subprocess with `DISPLAY` unset | message on stderr without a stack trace, exit status 1 |

Two faults of the installation have a message of their own, tested in
`tests/test_cli.py`:

| Fault | How it's injected | Expected |
|---|---|---|
| Tkinter can't be imported (`Missing_Tkinter_Hint`) | `sys.modules["tkinter"] = None`, an `ImportError` naming a missing libtk, and a real process where the import fails | the reason, the Python's version and place, `python3-tk`, for any other Python a reinstall on one that has Tkinter, such as uv's, and the README's section on stderr, no stack trace, exit status 1; `--help` and `--version` still work. An `ImportError` in trlc-gui's own modules isn't caught (`Errors_To_Stderr`) |
| The machine has no fonts (`Missing_Fonts_Hint`) | a `TclError` with Tk's `failed to allocate font`, from `Tk()` as with Tk 9, and from measuring a font as with Tk 8.6; and a real process with Xvfb and a `FONTCONFIG_FILE` that names no font directory, which meets the one or the other by the Python it runs on | `fontconfig` and the README's section on stderr, without Tcl's trace, exit status 1; any other `TclError` is still printed as it is |
| Standard error is missing or can't be written | stderr `None`, or one whose write and flush raise `OSError` | an error that is printed doesn't go to stdout or raise; the exit status is still 1 |

Permission tests are skipped when running as root, where `chmod 000`
doesn't stop reading.

### 4.5 System tests

- `trlc-gui --help` and `--version` print and exit 0, without a display and
  without importing tkinter or trlc (`Command_Line_Options`): checked
  in-process and in a fresh interpreter, and for the installed command in
  the installability bullet below. `--version` shows both versions, one per line, checked against
  `pyproject.toml` and trlc's own `TRLC_VERSION`.
- An invalid argument exits with status 2.
- `cli.main()` with no argument, run in-process in a project directory
  with the main loop replaced, lists exactly that project's records and
  asks for no directory (`Default_To_Current_Directory`): the system-level
  check for that requirement, until a test runs the installed command
  against a display. A deleted current directory exits with status 1
  before any window opens.
- `cli.main()` with `DIR`, run the same way from another project, lists
  exactly `DIR`'s records and asks for no directory, and a relative `DIR` is
  taken from the current directory, made absolute before the window
  opens (`Directory_Argument`). These drive the real `App`, so they
  cover the UI level too, as does `App.run()`'s own test. A missing `DIR`
  opens the window with no records and one error diagnostic naming it. An
  absolute `DIR` loads even from a deleted current directory; a relative
  one exits with status 1 there. Two directories, or an empty one, are
  an invalid argument.
- `--debug` logs the files, records, load time and each diagnostic, with
  its location and kind, to the real command's stderr, each line with the
  time and thread; without it, stderr stays empty (`Debug_Option`). At
  the model level, the loader logs the same for a missing directory, and
  nothing below DEBUG, and a message of several lines as one entry;
  the background logs each start, end or failure with its time, each
  dropped load and the one shown.
- **Nothing planted runs** (`No_Code_From_Current_Directory`). At unit
  level, `clean_environment()` by a decision table: each variable unset,
  empty, relative, the current directory by its path or a symlink, missing
  and safe; and `create_root()` reads no profile file. At system level, the
  real `main()` starts in a directory of harmless planted files, each of
  which would log its name: profile files, `.Xdefaults`, programs, Tcl
  scripts and Python modules. Nothing is logged in a normal environment, or
  with `HOME` unset, empty and relative while `PATH` and Tcl's variables
  lead there. Controls without the fix, one variable each, do log what was
  planted, so the test can't pass because nothing would have run. Programs
  run on Tk 9 only, and a desktop's X resources replace `.Xdefaults`, so
  that control needs Xvfb.
- **Installability** (`Command_Line_Launch`): build the wheel, from a copy
  of what the build needs, install it
  with `uv tool install` into a temporary tool directory, and run
  `trlc-gui` by name from another directory, with only that tool
  directory and the system's directories on the `PATH`: `--help` prints
  the usage, `--version` prints the installed versions of trlc-gui and
  trlc, and with no display it says so and exits 1. The tool's own
  Python imports the whole application. Dependencies are held to
  `uv.lock`'s versions (`uv export` as constraints); a tool install
  resolves from the index, so it can need the network when uv's cache
  lacks the index pages, which `uv sync` alone doesn't fill. The
  interpreter is the one running the tests: uv's default can be a
  free-threaded build, for which trlc's `cvc5` has no wheels. The same
  wheel is also installed into a virtual environment (`uv venv` and
  `uv pip install`, which give what pip does, without python3-venv):
  `trlc-gui --help`, run by its path, prints the usage, and with no
  display it says so and exits 1. The wheel's metadata asks for
  `>=3.11` and depends on trlc alone (`Python_Project`,
  `Minimal_Dependencies`): what ties the project to uv's own
  Python isn't in the package, so the way to PyPI stays open.
- **Install from a clone** (`Local_Build_And_Install`, process activity
  diagram 3), in `tests/system/test_local_install.py`: `git clone` the
  committed HEAD into a stand-in for the repository the user pulls
  from, which puts it on a branch, as the merge gate's commit is on
  none, and clone that. `uv build` of the clone gives exactly a wheel
  and an sdist, each with every module in `src/` and the wheel with no
  tests and the `trlc-gui` entry point. `uv tool install
  --managed-python --python 3.13 <clone>`, with nothing in the environment steering uv
  or git (an active virtual environment, `UV_PYTHON`, constraints, the
  resolution strategy, the user's git configuration and the like; the
  user's uv configuration file and index are trusted), installs into a
  temporary tool directory on uv's Python 3.13: the tool's
  version, base prefix and Tcl library are those that Python
  reports. When `scripts/check --python` names another Python, the test
  installs on that one instead, by its path; the alternative install is
  tested so, with `/usr/bin/python3`. Its receipt names
  only the clone, with no constraints, trlc is within `pyproject.toml`'s
  range, and `trlc-gui --help` runs by name. A change pulled into the
  clone, twice, is installed each time by `uv tool upgrade --reinstall
  trlc-gui`, the command the README gives, on the same Python
  still (without `--reinstall`, the second is missed);
  `uv tool uninstall trlc-gui` leaves no command and no tool. It resolves
  from the index, so it needs the network unless uv's cache has the index
  pages. A failed step names itself, its stderr and the uv version: the
  test is written against uv 0.14.
- **The package** (`Package_Contents`), in the same file, on the wheel and
  the sdist that `uv build` makes there: the wheel has the clone's modules,
  byte for byte, its metadata and `LICENSE`, and nothing else; the wheel that
  `uv build` makes from the sdist is the same as one built straight from the
  source; and the metadata of both has the description, `README.md`, the
  links, Linux and each supported Python version.
- **Install from PyPI** (`Install_From_PyPI`, process activity diagram 7), in
  `tests/system/test_pypi_install.py`: two wheels in a directory stand in for
  PyPI, given in `UV_FIND_LINKS` and `PIP_FIND_LINKS`. pip and `uv pip`, in an
  active virtual environment, and `uv tool` on the system's Python, install
  the first, update to the second and uninstall it, with the commands of the
  diagram as they are. After each, `trlc-gui --version`, run by name, says
  which one it is, and the Python is still the one under test, which stands in
  for the system's. The wheels' versions are higher than any release and new
  for each run, so neither PyPI's nor uv's cached copy is taken for them. It
  needs the network, for the dependencies and pip.

### 4.6 Non-functional tests

| Characteristic (ISO/IEC 25010) | Test |
|---|---|
| Performance | Load time of a generated project with 5,000 records, printed by each test run so trends show, with the time to show it. No pass/fail limit until one is decided. |
| Responsiveness (`Responsive_While_Loading`) | During that load, measure the longest gap between Tk timer ticks on the main thread, every 10 ms, until the project starts being shown. It must stay under 100 ms. The first load is followed by at least one reload of the same directory, and up to three loads in all; one under the limit passes, since the test machine's own load adds to every gap, and a window that is truly slow fails all three. The collection at the end of each load counts. A fast first load passes on its own, so this test doesn't guard the reload's gain: the `CollectorPause` unit tests do. The longest gap in the second after showing is printed too, not held to the limit, for a full collection the pause may leave to later. Showing it, `swap_in()` filling the list on the main thread, is printed with the load time, not held to the limit. |
| Robustness (`Read_Only`) | Every integration test project is checksummed before and after the test, including mtimes. Nothing may change. |
| Usability (`Keyboard_Navigation`) | Manual checklist: do every use case with the keyboard only. |
| Usability (`Smooth_Fonts`, `Zoom_Text`) | `tests/ui/test_fonts.py`: Tk's font system is Xft, and every font in use, in widgets, ttk styles, headings, tags, menu entries and Tk's named fonts (all but `TkFixedFont`), has the family fontconfig gives for sans-serif, also when another is preferred. Smoothing can't be read from Tk, so the manual checklist looks: the text is smooth and in the desktop's font, on X11 and under WSLg, at every zoom step. At 200 percent every font is larger and still that family. |
| Installability | The system tests above. |

### 4.7 Manual checklist

Run before a release, on a real display:
1. Open a directory with the real dialog, once with Ctrl+O and once with
   File › Open…, and cancel it once (`Select_Directory`).
2. Do every use case without touching the mouse (`Keyboard_Navigation`):
   open a directory with Ctrl+O and with Alt+F then O, and reload
   with F5 and from the menu; Tab to the search field and type; Tab to
   the list and walk it with the arrow keys, Left and Right closing and
   opening a package; Tab into the details, Tab and Shift+Tab between
   the links, which show a box, and Enter on one; scroll a long record
   with Page Down and the arrow keys, and leave it with Control+Tab;
   Tab to the diagnostics and walk them, the details following; with the
   "Files changed on disk" banner shown, Tab past the diagnostics to its
   Reload button and press Space, and with the checks banner shown, to
   its Show error button. The focus is always visible, and Tab never
   gets stuck.
3. Edit a requirement in an editor while the GUI is open: within a few
   seconds the "Files changed on disk" banner appears, above the checks
   banner if that shows too, and nothing reloads by itself. There is no
   way to close it: clicking it or pressing Escape leaves it. Add a
   `.trlc` file, then delete one: each shows it too. Its Reload button,
   F5 and File › Reload each reload, and the banner goes away once the
   reload is in (`Prompt_Reload_On_Change`).
4. Start `trlc-gui` from a desktop launcher, and check that errors reach the
   journal (`Errors_To_Stderr`). The app has no way to cause one:
   `kill -SEGV` it once it runs, and look for "Fatal Python error:
   Segmentation fault" and every thread's Python stack
   (`Fatal_Crash_Trace`).
5. Look at the window at small and large sizes, and in a dark theme: the
   record list, the details and the diagnostics are all readable together
   (`One_Window`).
6. Compare the window's text, and the directory dialog's, with gitk's,
   or another application's that uses fontconfig, on plain Linux under
   X11 and under WSLg: it is anti-aliased and in the same font
   (`Smooth_Fonts`). A screenshot, enlarged, shows grey edges around the
   letters. Press Ctrl+Plus and Ctrl+Minus, with the
   main keys and the keypad, to the largest and smallest sizes, then
   Ctrl+0: every pane grows and shrinks together, stays readable, and
   the default size comes back (`Zoom_Text`). Do this in a floating, a
   maximized and a tiled window. Holding the key keeps the selected rows
   and the current link in view. The smallest window at the largest size
   offered fits beside the desktop's panel, and the directory dialog's
   text follows the size.
7. Run trlc-gui on a Tk without Xft, such as uv's CPython 3.13.15 from
   uv 0.13.7 (not 3.13.5, which on some machines aborts at any text
   label): open a project,
   select a record, follow a link and zoom. All of it works, with jagged
   text, and standard error stays empty (`Run_Without_Xft`). No automated
   test does this, since `scripts/check` refuses such a Tk.

## 5. Requirements traceability

Every requirement gets a verification method. The classic set is Test (T),
Inspection (I), Analysis (A) and Demonstration (D, a manual check).

| Requirement | Method | Level |
|---|---|---|
| `Select_Directory` | T, D | UI (dialog faked), manual |
| `Directory_Argument`, `Default_To_Current_Directory` | T | System, UI |
| `Discover_Files` | T | Unit |
| `Unreadable_Files` | T | Unit, integration |
| `Reload`, `Keep_State_On_Reload`, `Fresh_State_On_Open` | T | UI |
| `Prompt_Reload_On_Change` | T, D | Unit (watcher), UI, manual |
| `Responsive_While_Loading` | T | Non-functional |
| `Latest_Load_Wins` | T | Unit |
| `Record_List`, `Record_Details`, `Search` | T | Unit (`project`), UI |
| `Clear_Details_On_Group` | T | UI |
| `One_Window` | T, D | UI, manual |
| `Follow_References`, `Unresolved_References` | T | Integration, UI |
| `Show_Diagnostics`, `Diagnostic_Counts_In_List`, `Unattached_Diagnostics` | T | Integration, UI |
| `Checks_Not_Run`, `Record_Checks_Stopped` | T | Integration |
| `Partial_Results` | T | Integration, UI (`tests/ui/test_record_tree.py`: the list has every record of a project with errors) |
| `Jump_To_Diagnostic` | T | UI |
| `Contain_TRLC_Failures`, `Errors_To_Stderr`, `Fatal_Crash_Trace` | T | Fault injection |
| `Debug_Option`, `Command_Line_Options` | T | System |
| `Keyboard_Navigation` | T, D | UI, manual |
| `Standard_Shortcuts` | T | UI |
| `Smooth_Fonts` | T, D | UI (`tests/ui/test_fonts.py`: the Xft font system, and every font in use), manual on X11 and under WSLg |
| `Run_Without_Xft` | D | Manual only (section 4.7, item 7) |
| `Missing_Tkinter_Hint`, `Missing_Fonts_Hint` | T | Unit and system (`tests/test_cli.py`, section 4.4), including that a normal start prints nothing to stderr |
| `Zoom_Text` | T, D | UI (`tests/ui/test_text_size.py`, `test_record_tree.py`, `test_diagnostics_pane.py`, `test_details_pane.py`, `test_app.py` and `test_fonts.py`), manual |
| `Read_Only` | T, A | Non-functional, static (no write-mode `open`) |
| `No_Code_From_Current_Directory` | T, I | System (security): with harmless programs and scripts planted in the current directory, none of them runs, whether `HOME` is a directory elsewhere, unset, empty or relative, and with `PATH`, `TCL_LIBRARY`, `TK_LIBRARY` and `TCLLIBPATH` leading there. Unit (`tests/test_cli.py`): each way in which they can lead there: empty, relative, absolute and through a symlink; an absolute `HOME` stays, as the requirement excepts it. Review: `README.md` warns about the launchers and the variables that the application can't make safe |
| `Use_TRLC_API`, `Tkinter_GUI` | A | Static (import rules) |
| `Minimal_Dependencies` | T, A | System (`tests/system/test_install.py`): the wheel's `Requires-Dist` is only `trlc` |
| `Python_Project`, `Python_With_Tk` | I, T | Review of `pyproject.toml` and `.python-version`. `tests/process/test_project.py` repeats what a machine can check: `requires-python` is `>=3.11` and the running version within 3.11 to 3.14, `uv.lock` and the `uv_build` backend, `.python-version` naming 3.13 with `python-preference = "only-managed"` and a `required-version` of uv 0.14.0 or newer, and the tests running on that Python, or on the one `scripts/check --python` names. `tests/ui/test_fonts.py` checks that its Tk has Xft, `tests/process/test_check_script.py` that `scripts/check` refuses a machine without a usable one, the system tests that the wheel asks for `>=3.11` and the install uses uv's 3.13, or the one named. Before a release or a change to the install, `scripts/check --python /usr/bin/python3` tests the distribution's |
| `Supported_Platforms` | T, I | All automated tests run on Linux and under WSL |
| `Command_Line_Launch` | T | System (installability): installed as a uv tool, `trlc-gui` runs by name from another directory; installed into a virtual environment, it runs by name while that is active |
| `Local_Build_And_Install` | T | System (section 4.5, install from a clone): `uv build` of a clone gives a wheel and an sdist with every module; `uv tool install --managed-python --python 3.13 <clone>` (no `uv.lock` constraints, so it needs the network) gives a `trlc-gui` that runs by name, on that Python and its Tcl/Tk (or those of the Python `scripts/check --python` names), with trlc within `pyproject.toml`'s range; after each of two `git pull`s, `uv tool upgrade --reinstall trlc-gui` installs the change, on the same Python; `uv tool uninstall trlc-gui` removes it |
| `Package_Contents` | T, I, D | System, on the wheel and the sdist built from a clone: the wheel has the modules in `src/`, its metadata and `LICENSE`, and nothing else; a wheel built from the sdist has the same files; the metadata of both has each field that the requirement lists, with `README.md` as the long description. Process: `README.md` has no relative link. Review: the links lead where they say. After a release, its page on PyPI is seen to show the README |
| `Install_From_PyPI` | T, D | System, with the built wheel in place of PyPI: pip and `uv pip` install it into an existing virtual environment, and `uv tool install` on the system's Python; each is updated to a newer version and uninstalled, with the commands of process activity diagram 7, which are also those of `README.md`; none of them names a Python version. After a release, each command is seen to work from PyPI as written, in a container |
| `License` | T, I | System (`tests/system/test_local_install.py`): the wheel and the sdist built from a clone have `LICENSE` and name GPL-3.0-or-later in their metadata. Review: `LICENSE` is the FSF's text, unmodified; `README.md` names the license and the copyright holder; copied code, today only the checks loop in `loader.py`, has its notice |
| `Continuous_Integration` | T, I, D | Unit (`tests/process/test_check_script.py`, with stand-ins for the script's tools): a decision table in which each step, and each type of tests alone, fails and gives its own result, while the others finish and are shown; the types' outputs whole and in order, whichever ends first; every directory of `tests/` in one type, a new one too. Review of `scripts/check` and the workflows; a change that breaks each check in turn is seen to fail the CI run, and so is a broken test of each type |
| `Run_CI_Locally` | I, D, T | Review that the workflows only call the command; run by hand, it runs every automated test, UI and system tests included (under Xvfb), and, with the same tests skipped, gives the same result as the CI run of the same commit. `tests/process/test_check_script.py` runs the committed script with stand-ins for its tools: what it needs from the machine, its platform line, the variables it unsets, and each step's result; that the responsiveness test runs alone and first, and the types of tests at the same time, each under an `xvfb-run` of its own; and that a run stopped by a signal, at either point, shows the unfinished output and leaves no process or file, also when a test ignores the signal |
| `Skip_Unaffected_Tests` | T, D | Unit (`tests/process/test_check_script.py`, the committed script with stand-ins for its tools, in small real git repositories): a decision table of which groups are skipped for each path on the two lists, each exception, files on neither list, and a mix; each way in which a file can differ, not committed and new ones included; master's `scripts/check` over a commit that changes it. Fault injection: each git command failing alone, a commit that isn't there, no git, a folder inside another repository and wrong use, each of which runs nothing and exits 2. Without `--since` everything runs. Unit (`test_workflows.py`, `test_squash_and_push.py`): each caller names master's tip. Demonstration: in a throwaway clone, a change to `docs/` alone is seen to skip both groups, and one to `src/` to run the application's tests |
| `Repository_Settings` | T, D | Unit (`tests/process/test_setup_github.py`, with a stand-in `gh`, section 6): a decision table of the exit codes, applying twice, and fault injection. With everything matching, nothing is written. Each setting that differs alone is named by `--check`, which writes nothing, and is set by a plain run with exactly the expected request, after which a second run writes nothing. From GitHub's defaults, a plain run makes everything match but the keys made by hand, the merge methods first. Another ruleset is left alone. `gh` missing, not logged in, not admin, a bad option or a failed read exits 2 with nothing written; a failed write, also the first, exits 1, names the request and stops; no network isn't read as a setting that is off; a write that doesn't stick exits 1 and names what is left. Demonstration: the script is applied to `carby/trlc-gui`, after which `--check` finds no difference |
| `Pull_Request_Settings` | T | Unit (`tests/process/test_setup_github.py`): each named and set as `Repository_Settings` says, alone: each merge method, automatic merges, the offer to update a branch, and the deletion of a merged branch |
| `Protected_Keys` | T | Unit (`tests/process/test_setup_github.py`): each named and set as `Repository_Settings` says, for the environment `gate`: missing, open to every branch, to a tag or to another branch; for `testpypi` and `pypi`: each missing, or open to every branch, set alone, with the others left as they are. Reported and never changed: the key of the gate missing, or also in the repository itself; `RELEASE_KEY` missing or also elsewhere; no deploy key, two, or one that can only read |
| `Protected_Releases` | T | Unit (`tests/process/test_setup_github.py`): each named and set as `Repository_Settings` says, for the ruleset `versions`: missing, only evaluated, not on every version, with another exception than the deploy key, and with a rule missing; immutable releases, for both ways in which GitHub says that they are off |
| `Restricted_Workflows` | T | Unit (`tests/process/test_setup_github.py`): each named and set as `Repository_Settings` says, alone: the token's permissions, approvals by workflows, actions by commit hash, and workflows from forks. The Actions settings that the script doesn't own are sent back as read |
| `Vulnerability_Handling` | T | Unit (`tests/process/test_setup_github.py`): each named and set as `Repository_Settings` says, alone: alerts, security updates, private reports, secret scanning and its push protection. Security updates that GitHub turned on with the alerts are left alone |
| `Issues_Only` | T | Unit (`tests/process/test_setup_github.py`): each named and set as `Repository_Settings` says, alone: issues, the wiki and projects |
| `Check_Pipeline` | T, D | Unit (`tests/process/test_workflows.py`): the triggers, and that both pipelines run `scripts/check` through one workflow. In a trial repository: A push whose newest commit fails a check is seen to be marked as failed, and one that passes as passed |
| `Hosted_Merge_Gate` | T, I, D | Unit (`tests/process/test_hosted_gate.py`, with a stand-in `gh`): what the gate says and does for each result of each job, a merge request without an answer, a wrong commit on master, and each read failing. Unit (`test_workflows.py`): the order and conditions of the jobs. In a trial repository: a pull request that passes is seen to give master one commit with the tree that was checked; one that fails, to leave master as it was, say why and leave no branch; an attempt after a cancelled run and after one that took too long, to work |
| `One_Merge_At_A_Time` | T, D | Unit (`test_hosted_gate.py`): earlier and later runs, queued, stopped and completed, of another branch and another person, more than a page of them, and re-runs. In a trial repository: A second attempt during a run is seen to be refused, with the notice on its pull request |
| `Up_To_Date_Branch` | T, D | Unit (`test_hosted_gate.py`): a branch that contains master's tip and one that doesn't, and a master that moves during the run. In a trial repository: one that is behind is seen to be refused before any check runs |
| `Single_Commit_Branch` | T, D | Unit (`test_hosted_gate.py`): none, one, two and more commits than GitHub lists on top of master; and several on a branch that is behind, without a description, or with and without the owner's approval. In a trial repository: a pull request of two commits is seen to be refused before any check runs |
| `Squash_Before_Push` | T, D | Unit (`tests/process/test_squash_and_push.py`, on real git repositories in a temporary folder, with a stand-in `scripts/check`): what is pushed is one commit on master's tip with the branch's changes and the message, and the one that was checked; a failed check, a conflict, uncommitted files, a message the gate would refuse, and a master or branch that moves during the checks push nothing; the working branch, its files and the lists of branches, tags and worktrees are as before, whatever happened, also when it is interrupted or terminated, which ends the checks too; a commit on GitHub that is someone else's stays, and one of the command's own is replaced, also if it was killed right after the push; a decision table of where the message comes from, with the branch renamed, rebased, and deleted and made again; `--no-push`, then a push with nothing changed, or with the branch, master or the message changed; and fault injection with `GIT_DIR` set, hooks, `push.followTags`, hidden untracked files, and a remote with another address to push to. The command is seen to push its own pull request |
| `Linear_Master` | T, D | Unit (`test_hosted_gate.py`): the commit message from a title and a description with quotes, commands and line endings of every kind, an empty description refused, and one edited during the run not used. Unit (`test_github_api.py`): the pull request's number is the last line, beside other trailers. The commit on master is seen to have one parent, that message and the pull request's author |
| `Owner_Starts_Gate` | T, I | Unit (`test_hosted_gate.py`): a decision table of who starts the gate, who opened the pull request, and who pushed its newest commit, whether the owner approved that one, an older one or none, and whether another commit came after the start. Unit (`test_merge.py`, with a stand-in `gh`): `scripts/merge` starts the gate for the newest commit, once, and tells a merge, a refusal, a failure and an unknown outcome apart, whatever others write on the pull request. That others are refused can be seen only with a second account |
| `Gate_Isolation` | T, I, D | Unit (`test_workflows.py`): each job's permissions, who gets the App's key, no cache, actions pinned, nothing from a pull request inside a command; (`test_hosted_gate.py`): only the merge request has the App's token. In a trial repository: a pull request that changes the gate or `scripts/check` is seen to be judged by master's, and one whose tests look for a login that can change the repository to find none |
| `Only_Gate_Changes_Master` | T, D | Unit (`tests/process/test_setup_github.py`): named and set as `Repository_Settings` says, for the default branch and for the ruleset `master`: missing, disabled, with the owner or another as an exception, or the App missing, on no branch or another one, with an exclude pattern, and with an extra rule or one missing. On GitHub: `scripts/setup-github --check` finds no difference; a direct push, a force push and GitHub's merge button are seen to be refused for the owner, and the way to suspend the rule in `README.md` and `scripts/setup-github` after it to work |
| `Code_Coverage` | T, I, D | Unit (`tests/process/test_check_script.py`): only the application's types run under coverage, and the coverage step fails if the file of any of them is missing or can't be read, the latter with the real coverage.py, and never reports an earlier run's. Review of `scripts/check` and the coverage settings; code added without a test is seen to fail the CI run |
| `Requirements_Traceability` | T, I, D | Review of the LOBSTER configuration; removing a requirement's only test is seen to fail the CI run. `tests/process/test_traceability.py` runs the script's search for pending requirements on a stand-in roadmap: a name from each of the two packages in open items is found, and two in one item; a name an item only mentions, an archived item, a name without a package and names from other packages are ignored. On stand-in reports, a test, a justification or an open item is enough; none of them, or both a test and a justification, fails |
| `Getting_Started_Guide` | T, I | `tests/process/test_readme.py`: the commands of `Install_From_PyPI`, and no others, in the part on installing; no distribution named outside *Known problems* and *For developers*. Review of `README.md` against the requirement |
| `Known_Problems` | I, D | Review of `README.md` against the problems that are known. Each that a container can reproduce is reproduced and its fix run: a missing python3-tk on `python:3.13`'s `/usr/bin/python3`, which is Debian's; a missing libtk and missing fonts in `python:3.13-slim` |
| `Working_Instructions` | T, D | System (`tests/system/test_pypi_install.py`): the README's commands to install, update and uninstall are run as written, with a built wheel in place of PyPI, and trlc-gui starts by name. Demonstration: in fresh containers of `python:3.11` to `python:3.14`, with only the prerequisites the README names, and Xvfb with a screenshot, each install and start command is run as written and the installed `trlc-gui` is seen to open a project. The install on the system's Python is also run with a Python of uv's there, and stays on the system's. The fixes of the known problems are run as `Known_Problems` says |
| `Developer_Guide` | T, I, D | `tests/process/test_readme.py`: the commands of `Local_Build_And_Install`, uv's Python brought up to date first. Review of `README.md` against the requirement; on a fresh clone of master, following it is seen to give a passing `scripts/check` |
| `Delivery_Pipeline` | T, I, D | Process (`tests/process/test_workflows.py`): the workflow starts by itself on a push to master, and on nothing else but by hand for a trial; only the two jobs that upload can log in, each only from its environment, and their steps are exactly those that fetch the built files and upload them; the key for version tags is given to one step, only the job that makes the GitHub release can write, and each job waits for the one before. Unit (`test_hosted_gate.py`): a title or a description that would make GitHub skip the workflow is refused. Review: each service that it delivers to has a requirement, and no delivery waits for one that it doesn't depend on. On GitHub: a merge through the gate is seen to start it, and a delivery that failed is seen to be completed by a run after it |
| `Release_On_Package_Change` | T, D | Unit (`tests/process/test_release.py`, on real git repositories with a stand-in `gh`): a release or none, for a change in `src/`, in `LICENSE`, in each part of the project's metadata, in the build system, and in what makes none: the development dependencies, tool settings, `uv.lock`, `README.md`, documents and tests; with no release before; a version without a GitHub release, completed or overtaken by a change; tags that don't count; and a failed read, which is never "nothing to release". Pushing the tag, with a stand-in `ssh`: a tag that is there already, on this commit or another, a higher one, a wrong version or commit, a push that is refused, and the key in no output and no file left behind. Unit (`test_workflows.py`): no GitHub release unless the upload succeeded. On GitHub and PyPI: a release is seen to have the same files in both, and a merge that changes only documentation to make none |
| `Semantic_Version` | T, D | Unit (`test_version_rules.py`): a decision table of what a change does (only a fix, a product requirement implemented, removed, renamed, reworded or only filed, one that an open item names again or that is gone while one names it, a process requirement added, several of these at once), before 1.0.0 and after it, and which tags count as 1.0.0 or later. Unit (`test_hosted_gate.py`): the gate says the part and records it in the commit on master, and admits nothing if it can't read what it needs. Unit (`test_version_rules.py`, `test_release.py`): the next version from one change, from several that differ, with no release before, and with an invalid line on master. On GitHub: a release is seen to have the version that the gate showed |
| `Version_Override` | T, D | Unit (`test_version_rules.py`): what is a line, with every kind of line ending; one that isn't valid, and two that differ. Unit (`test_hosted_gate.py`): each of the three lines against a calculated part, raising and lowering it; a decision table of who opened the pull request, who pushed its newest commit and whether that commit asks too, for each part asked for; and what the gate shows, calculated and asked for. Unit (`test_merge.py`): `scripts/merge` shows it. Unit (`test_setup_github.py`): only a deploy key can make a version's tag, and there is one. That others are refused a major version can be seen only with a second account |

**Tracing with LOBSTER.** BMW's LOBSTER tools check this table
automatically, in `scripts/traceability.py`:
- `lobster-trlc` reads the requirements, configured in `lobster/trlc.yaml`:
  every record of type `TRLC_GUI.Requirement`, whatever its own package.
- Each test names what it verifies in a comment inside the test function,
  `# lobster-trace: TRLC_GUI.Search`, or
  `TRLC_GUI_Process.Run_CI_Locally` for a process requirement.
  `lobster-python --activity` collects them. A comment above the `def`
  isn't picked up.
- `lobster-report` links the two, as `lobster/report.yaml` says. The report
  is written to `build/lobster/`, with `report.html` to read in a browser.

A requirement verified by inspection, analysis or demonstration, with no
test, says why in its `verified_without_test` field in TRLC, and the report
counts it as justified. A requirement has either tests or that field, never
both. A test that verifies no requirement, such as a smoke test, says why with
`# lobster-exclude:`; that comment excuses the test, not a requirement. A requirement whose roadmap item is still open is pending:
the report doesn't fail for it until the item closes. LOBSTER is
AGPL-licensed. That's fine for a dev tool that is never shipped with
trlc-gui.

## 6. Test data

Small projects under `tests/projects/`, each made to trigger one situation.
Tests copy them to a temporary directory before using them, which is also
how `Read_Only` is checked.

| Project | Contains |
|---|---|
| `minimal` | One `.rsl`, one `.trlc`, two records, one reference |
| `all_value_kinds` | Every kind of field value: markup with references (to a record declared later, with and without its package) and without, a multi-line string, arrays of references and of strings, an empty array, tuples with references and with a separator, one with its optional part left out, an array of a union of a record and a tuple, inherited and frozen fields, null, negative and decimal numbers, Booleans, enumerations |
| `layout` | Nested directories, a `bazel-out` directory, a symlinked directory, unrelated files, a `.trlc.md` file |
| `parse_errors` | An error in a section header between records; errors on a record's first line (a record with no fields), on its last field value's line, one line past it, and on a closing brace directly above the next record; and a reference to a record declared later in the file, which trlc leaves without a target after a parse error |
| `unresolved` | References to records that don't exist, in a markup string, a field, a list and a tuple, each next to one that resolves |
| `markup_links` | Markup strings as trlc gives their values: a triple-quoted one on two lines, one with an escaped quote, several names in one `[[...]]`, two lists on one line, a name with its package and one with spaces around the dot |
| `sections` | Two packages, records inside and outside sections, a nested section, and a section that two files add to |
| `model_error` | An error in the `.rsl`, so the checks don't run |
| `check_results` | A failing warning, error and fatal check, a check that evaluates to null and one with a null operand, each of the last three followed by a check that would fail if it ran |
| `lint_issues` | `.rsl` problems that trlc's linter reports as issues |
| `empty` | No requirement files at all: only a `notes.md`, which git needs to keep the directory, and which also shows that other files are ignored |

Generated at test time, not stored: unreadable files and directories, the
missing directory, and the 5,000-record performance project.

`scripts/setup-github`, `scripts/hosted-gate` and `scripts/merge` are tested against stand-ins for
`gh`, each on a `PATH` of its own with a home of its own, so that no test can
reach the real login or the network. They keep a repository's state, answer
as GitHub does, refuse what it refuses, record every request, and fail when
told to. What GitHub really answers is seen in the trial repository.

## 7. Tools and environment

- **pytest** runs every level. **coverage.py** measures branch coverage of
  `src/trlc_gui`.
- **Xvfb** gives the UI and system tests in the CI run a display of their
  own, whether or not the machine has one.
- **LOBSTER** (`bmw-lobster-tool-trlc`, `bmw-lobster-tool-python`) for the
  traceability report that `Requirements_Traceability` requires.
- **PyYAML** reads the GitHub workflows for the process tests that hold them
  to the design.
- All of them are dev-only, in a uv dependency group, so they never become
  runtime dependencies (`Minimal_Dependencies`):

```toml
[dependency-groups]
dev = [
    "bmw-lobster-core",
    "bmw-lobster-tool-python",
    "bmw-lobster-tool-trlc",
    "coverage",
    "pytest",
    "pyyaml",
]
```

`uv run pytest` installs and uses the group by default.

**`gh`**, GitHub's CLI, is what `scripts/setup-github`, `scripts/merge` and
`scripts/hosted-gate` call. The owner runs the first two by hand, and the merge gate
runs the third. `scripts/check` runs none of them, and their tests need no
`gh` (section 6).

**Continuous integration** is required by `Continuous_Integration` in
[`requirements/process.trlc`](../requirements/process.trlc). It runs on
GitHub, in two workflows with the same checks: the check pipeline, on each
push to a branch, and the merge gate, which is the only way to master.
[`process/merge-gate.md`](process/merge-gate.md) describes both.
- `scripts/check` is the one command (`Run_CI_Locally`). Run it by hand from
  anywhere in the repository. It exits 2, before any step, if the machine
  lacks uv, `xvfb-run`, `fc-match`, the pinned roadmap CLI, or a Python to
  test, of 3.11 to 3.14, whose Tkinter has a Tk built with Xft, and says
  which. It does so too if `--since` is given and the comparison fails. That Python is the one `.python-version` names, or the one
  `--python` names, by version or path; `tests/process/test_check_script.py` runs it on stand-in machines that
  lack them. It first unsets what would put the tests on another Python or
  on other code: `UV_PYTHON`, `UV_PYTHON_PREFERENCE`,
  `UV_MANAGED_PYTHON`, `UV_NO_MANAGED_PYTHON`,
  `UV_PROJECT_ENVIRONMENT`, `UV_NO_CONFIG`, `UV_NO_SYNC`, `UV_PROJECT`,
  `UV_WORKING_DIR`, `PYTHONHOME` and `PYTHONPATH`; `UV_NO_DEV`,
  `UV_NO_DEFAULT_GROUPS` and `UV_NO_GROUP`, which would leave pytest out;
  `PYTEST_ADDOPTS` and `COVERAGE_RCFILE`, which could shrink the run; and
  `COVERAGE_FILE`, which could put the coverage elsewhere.
- The result of a run is on GitHub: on the commit for the check pipeline, and
  as a comment on the pull request for the merge gate. GitHub deletes the
  logs after a time, but keeps the comments.
- **The CI run tests one platform**, GitHub's Ubuntu 24.04 with uv's Python.
  Debian and WSL (`Supported_Platforms`) are tested when someone runs
  `scripts/check` there, and the first lines it prints say which platform it
  was: the kernel, the distribution, whether it is WSL, and the versions of
  uv and Python.

The control flow is in
[`process/activity-diagrams.md`](process/activity-diagrams.md).

Each CI run checks one exact commit, and runs the steps below. It gives
`scripts/check` master's tip as `--since`, so step 3 leaves out a group of
tests that nothing in the change can affect, and with the application's tests
step 4 (`Skip_Unaffected_Tests`). A run by hand without the option leaves out
none. The rule is in
[`process/activity-diagrams.md`](process/activity-diagrams.md#2-run-the-check-suite).
1. `trlc` on `requirements/`, so the requirements themselves stay valid.
2. `roadmap check`, at the version `roadmap/roadmap.toml` pins.
3. The tests, in two groups: the process tests and the application's. The
   responsiveness test (section 4.6) runs first, alone and without coverage:
   it measures time, and coverage.py slows a load about sixfold, so under it
   the 100 ms limit measured the tracer rather than the window. Then the
   types run at the same time, one for each directory: process, model, UI and
   system tests, and one for all other tests. Each runs with
   `pytest` under an `xvfb-run` of its own, so no UI or system test is skipped
   for lack of a display, and none shares the developer's desktop or another
   type's display.
4. `coverage report`, which fails the run below 98% branch coverage of
   `trlc_gui` (`Code_Coverage`). It puts together what the application's
   types of tests covered, which step 3 runs under `coverage run`, and fails
   if the coverage of any of them is missing.
5. The LOBSTER report, which fails the run for a requirement with no test,
   no `verified_without_test` justification and no open roadmap item, for one
   with both a test and a justification, and for a test that traces to no
   requirement (`Requirements_Traceability`).

No test may change a file of the checkout. Nothing enforces that.

What the gate can't stop is in
[`process/merge-gate.md`](process/merge-gate.md#4-who-can-do-what).

The tests run `scripts/check` with stand-ins for its tools. Inspection and
demonstration show that it also works with the real ones (section 5).

## 8. Entry and exit criteria

**Entry**: a component's tests are written with the component, not after
it. The test data project a test needs exists first.

**Exit**, before a release:
1. All automated tests pass, in the CI run, and with `scripts/check` by hand
   on Debian and under WSL, with a display and
   without one.
2. The LOBSTER report shows every requirement traced to a test, or
   justified as inspection, analysis or demonstration, and none pending.
3. Every transition in the state diagrams and every decision outcome in the
   activity diagrams has a test.
4. Branch coverage of `trlc_gui` is at least 98%, as every CI run checks
   (`Code_Coverage`). An uncovered branch is either tested or excluded with
   a `# pragma: no cover` comment saying why. The threshold was first left
   out, because a number invites tests written to reach it; the
   requirement sets it, so coverage can't slip unnoticed as the
   application grows.
5. The manual checklist has been run.

## 9. Decisions

| # | Question | Decision | Where |
|---|---|---|---|
| 1 | Test framework? | pytest, with coverage.py, as dev-only dependencies. | Section 7 |
| 2 | Use LOBSTER for traceability? | Yes, after a short trial to confirm that `lobster-python --activity` picks up pytest-style test functions. Its docs name unittest, but it selects tests by function name. Trial done 2026-12-14: it picks them up, with the tag inside the function body. | Section 5 |
| 3 | Record each requirement's verification method in TRLC, as a field in `model.rsl`? | Partly, since LOBSTER was set up: `verified_without_test` records why a requirement has no test and how it is verified instead, and the report counts it as justified. The method of a tested requirement stays in the table in section 5. | Section 5 |
| 4 | What does "stay responsive" mean in numbers? | User input is handled within 100 ms during a load. | `Responsive_While_Loading` |
| 5 | Which platforms? | Linux, including WSL. | New `Supported_Platforms` |
| 6 | Does `App` get its loader and watcher through its constructor, for fakes in tests? | Yes. It changes no behaviour. | Class diagrams, UI layer |
| 7 | Is search case-sensitive? | No, it ignores case. | `Search` |
