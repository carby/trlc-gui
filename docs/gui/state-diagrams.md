# TRLC GUI state diagrams

These diagrams show the states of `App`, the controller in
[`class-diagrams.md`](class-diagrams.md). They describe what the user can
see at any moment. Activity diagrams 4 and 5 in
[`activity-diagrams.md`](activity-diagrams.md) show the code that moves
between these states.

`App`'s state is split into independent parts, drawn as separate regions
or diagrams:

| Part | States | Held in |
|---|---|---|
| Load | Idle, Loading, Load failed | `loader.busy()`, `StatusBar` |
| Content | No project, Project shown | `App.project` |
| Staleness | Not watching, Checking, Fresh, Stale | `App.stale`, `StaleBanner`, `watcher.changed()` |
| Selection and search | No record selected, Selected, Hidden; No filter, Filtering | `App.current`, `RecordTree`, `SearchBar` |
| Text size | One of `TextSize.STEPS`, 100 percent at the start; not drawn, since nothing but the zoom keys and the View menu changes it (`Zoom_Text`) | `TextSize.factor` |

All of them change only on the Tk main thread, through events and timers. A
change made by another thread reaches them only through `poll_load()` and
`poll_files()`.

## 1. Overview

Covers `Default_To_Current_Directory`, `Directory_Argument`,
`Responsive_While_Loading`, `Standard_Shortcuts` and `One_Window`.

```mermaid
stateDiagram-v2
    state "Load failed" as LoadFailed
    state "No project" as NoProject
    state "Project shown" as ProjectShown

    [*] --> Running : App.run(directory) starts the first load

    state Running {
        state Load {
            [*] --> Loading
            Loading --> Idle : project arrives
            Loading --> LoadFailed : error arrives
            Idle --> Loading : load(dir)
            LoadFailed --> Loading : load(dir)
            Loading --> Loading : load(dir), the older result will be dropped
        }
        --
        state Content {
            [*] --> NoProject
            NoProject --> ProjectShown : swap_in(project)
            ProjectShown --> ProjectShown : swap_in(project)
        }
    }

    Running --> [*] : Ctrl+Q, or the window is closed
```

- **`load(dir)`** is startup, Ctrl+O, F5, File › Reload or the Reload
  button.
- **The two regions are linked through `swap_in()`.** The project arrives in
  *Load*, and is shown in *Content*. They aren't otherwise tied: a project
  stays shown during *Loading* and *Load failed* (`Responsive_While_Loading`).
- **Every state shows the same window** (`One_Window`). The record list, the
  details and the diagnostics are on screen in every state of both regions;
  the states change what they hold, never which of them are shown.
- **No project.** Before the first project arrives, the window shows an empty
  record list, empty details and no diagnostics, and "Loading…" in the
  status bar. If that first load fails,
  the list stays empty and the status bar shows the error. F5 then retries
  the requested directory.
- **"Loading failed, see the terminal"** stays in the status bar until the
  next load starts. A project never goes back to *No project*: there's no
  "close project" action.
- **Ctrl+Q works in every state,** including while a load or a scan runs,
  because their threads are daemons.

## 2. Staleness

Covers `Prompt_Reload_On_Change`, `Reload` and `Fresh_State_On_Open`. This
region exists inside *Project shown*. The Reload banner is visible in the
states marked "banner shown".

```mermaid
stateDiagram-v2
    state "Not watching: no project yet" as NotWatching
    state "Checking, banner hidden" as CheckingFresh
    state "Fresh, banner hidden" as Fresh
    state "Stale, banner shown" as Stale
    state "Checking, banner shown" as CheckingStale

    [*] --> NotWatching

    NotWatching --> CheckingFresh : first swap_in, watch()

    CheckingFresh --> Fresh : changed() is False
    CheckingFresh --> Stale : changed() is True

    Fresh --> Stale : changed() is True
    Fresh --> CheckingFresh : swap_in, watch()

    Stale --> CheckingStale : swap_in of the same directory, watch()
    Stale --> CheckingFresh : swap_in of another directory, watch()

    CheckingStale --> Fresh : changed() is False
    CheckingStale --> Stale : changed() is True
```

- **Checking** means the watcher hasn't compared the new project's stamps
  yet, so `changed()` returns `None`. The banner keeps the visibility it
  had. So it doesn't flicker when a file changed during the load.
- **Stale has no way out except a swap.** The watcher's `differs` stays true
  until the next `watch()`, and the banner can't be dismissed
  (`Prompt_Reload_On_Change`). A failed load doesn't swap, so it leaves the
  banner as it is.
- **Another directory hides the banner at once.** The banner was about the
  old directory's files, and nothing has been compared in the new one yet.
  That matches `Fresh_State_On_Open`. Reloading the same directory keeps the
  banner until the files are confirmed to match.
- `App.stale` is true exactly in the two states that show the banner.
- `App.checking` is true exactly in the two Checking states.
  `poll_files()` clears it on the first answer that isn't `None`, and only
  that answer may hide the banner: a `False` in *Stale* changes nothing,
  as there is no such transition.

## 3. Selection and search

Covers `Record_Details`, `Clear_Details_On_Group`, `Search`,
`Follow_References`, `Jump_To_Diagnostic`, `Keep_State_On_Reload` and
`Fresh_State_On_Open`.
These regions also exist inside *Project shown*.

```mermaid
stateDiagram-v2
    state "No record selected: details empty" as NoSelection
    state "Selected: row selected, details shown" as Selected
    state "Hidden: details shown, no row selected" as Hidden
    state "No filter: every record listed" as NoFilter
    state "Filtering: matching records listed" as Filtering

    [*] --> ProjectShown
    state ProjectShown {
        state Selection {
            [*] --> NoSelection
            NoSelection --> Selected : select a record's row, follow a link, jump to a diagnostic
            Selected --> Selected : select a record's row, follow a link, jump to a diagnostic
            Selected --> Hidden : the search, or a reload, hides the record
            Hidden --> Selected : the search shows the record again
            Hidden --> Selected : select a record's row, follow a link, jump to a diagnostic
            Selected --> NoSelection : reload without the record, or another directory
            Hidden --> NoSelection : reload without the record, or another directory
            Selected --> NoSelection : select a package or section row
            Hidden --> NoSelection : select a package or section row
        }
        --
        state Search {
            [*] --> NoFilter
            NoFilter --> Filtering : type in the search field
            Filtering --> Filtering : edit the text
            Filtering --> NoFilter : Escape, or the text is erased
            Filtering --> NoFilter : follow a link or jump to a record that the search hides
            Filtering --> NoFilter : another directory
        }
    }
```

- **The details always show `current`.** The search only decides whether
  `current`'s row is visible. If it is, the row is selected. If not, the
  details stay, with no row selected. This is the same rule whether the
  search text changes or a reload changes the record. It extends the
  decision for reloads in `Keep_State_On_Reload` to typing in the search
  field, which no requirement covered.
- **Hidden → Selected when the search shows the record again.** That
  includes Escape. The row is selected and scrolled into view, so clearing
  the search brings you back to where you were.
- **Selecting a package or section row** clears the details
  (`Clear_Details_On_Group`), so they never look as if they belonged to
  that row. There is then no `current`, so neither a search nor a reload
  brings the old record back, not even one the search was hiding. The row
  itself isn't remembered: when the list is rebuilt, no row is selected.
- **Following a link or jumping to a diagnostic** clears the search first,
  if the search hides the target (`Follow_References`, `Jump_To_Diagnostic`).
  That's why those events move both regions at once.
- **A reload keeps both regions** (`Keep_State_On_Reload`). Another
  directory resets both (`Fresh_State_On_Open`).
- **Unresolved references can't be followed,** so they cause no
  transitions (`Unresolved_References`).

## Traceability

| Diagram | Requirements |
|---|---|
| 1. Overview | `Default_To_Current_Directory`, `Directory_Argument`, `Responsive_While_Loading`, `Latest_Load_Wins`, `Standard_Shortcuts`, `One_Window` |
| 2. Staleness | `Prompt_Reload_On_Change`, `Reload`, `Fresh_State_On_Open` |
| 3. Selection and search | `Record_Details`, `Clear_Details_On_Group`, `Search`, `Follow_References`, `Jump_To_Diagnostic`, `Keep_State_On_Reload`, `Fresh_State_On_Open`, `Unresolved_References` |

## Decisions made while drawing

| Question | Decision | Where |
|---|---|---|
| Typing a search that hides the selected record? | The details stay, with no row selected, as after a reload. | `Search` |
| The search shows the hidden record again, for example on Escape? | Its row is selected again and scrolled into view. | Diagram 3 |
| Selecting a package or section row while the search hides the record shown? | The details are cleared, as for a record that is listed. The user has moved on from it, and erasing the search doesn't bring it back. | `Clear_Details_On_Group` |
| Keep a package or section row selected when the list is rebuilt? | No. `Keep_State_On_Reload` keeps only records, and the details are empty either way. | Diagram 3 |
| Opening another directory while the Reload banner shows? | The banner is hidden when the new project is shown. It was about the old directory. | Diagram 2 |
| How long does "Loading failed" stay in the status bar? | Until the next load starts. | Diagram 1 |
| What does the window show before the first project arrives? | The same window as always: an empty record list, empty details, no diagnostics, and "Loading…". If that load fails, the error. F5 retries. | Diagram 1 |
