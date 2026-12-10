# TRLC GUI sequence diagrams

These diagrams show the use cases in [`use-cases.md`](use-cases.md) as
interactions over time. The GUI is still drawn as one lifeline, because its
internal structure has not been designed yet. The `trlc` lifeline uses the
real API of the `trlc` package (`Use_TRLC_API`):

- `Source_Manager` finds, parses and checks the files.
- `Message_Handler` receives every diagnostic through `emit()`. The GUI
  passes in a subclass that collects diagnostics instead of printing them.

Each diagram lists the requirements it covers. Notes in the diagrams mark the
points where a requirement constrains the behaviour.

## 1. Open project directory

Covers `Default_To_Current_Directory`, `Directory_Argument` and
`Select_Directory`. All three paths end in *Load and check files*
(diagram 2).

```mermaid
sequenceDiagram
    actor User
    participant GUI as TRLC GUI
    participant FS as File system

    alt Started with a directory argument
        User->>GUI: trlc-gui DIR
        Note right of GUI: Directory_Argument
    else Started without an argument
        User->>GUI: trlc-gui
        GUI->>FS: get current working directory
        FS-->>GUI: cwd
        Note right of GUI: Default_To_Current_Directory:<br/>no dialog is shown
    end
    GUI->>GUI: Load and check files(dir) [diagram 2]
    GUI->>FS: start watching dir for .rsl/.trlc changes

    opt User picks another directory later
        User->>GUI: Ctrl+O / File › Open…
        GUI-->>User: directory chooser
        User->>GUI: choose dir
        Note right of GUI: Select_Directory
        GUI->>GUI: Load and check files(dir) [diagram 2]
        GUI->>FS: watch new dir instead of the old one
    end
```

## 2. Load and check files

Covers `Discover_Files`, `Use_TRLC_API`, `Partial_Results`, `Checks_Not_Run`,
`Record_Checks_Stopped` and `Read_Only`. Included by *Open project directory*
and *Reload project*.

`Source_Manager.process()` returns `None` as soon as any error occurs, so the
GUI must not depend on its return value. It reads the records from
`sm.stab`, which holds everything that was parsed before the error.

```mermaid
sequenceDiagram
    participant GUI as TRLC GUI
    participant MH as Collecting<br/>Message_Handler
    participant SM as trlc<br/>Source_Manager
    participant FS as File system

    GUI->>MH: create (empty diagnostic list)
    GUI->>SM: Source_Manager(mh)
    GUI->>SM: register_directory(dir)
    SM->>FS: walk dir recursively
    FS-->>SM: .rsl and .trlc paths
    Note over SM,FS: Discover_Files: any depth, any layout<br/>Read_Only: files are only read

    GUI->>SM: process()
    loop each parse or check message
        SM->>MH: emit(location, kind, message)
        MH->>MH: store Diagnostic(file, line, kind, message)
        opt fatal error
            MH--)SM: raise TRLC_Error
            Note over SM: trlc recovers and goes on<br/>where it can
        end
    end
    SM-->>GUI: symbol table, or None if there were errors

    GUI->>SM: read sm.stab
    SM-->>GUI: packages, sections, records parsed so far
    Note right of GUI: Partial_Results: show what exists,<br/>never crash on errors

    GUI->>MH: get diagnostics
    MH-->>GUI: diagnostics
    GUI->>GUI: attach each diagnostic to the record whose<br/>location contains it, or mark it as unattached

    alt errors before the checks phase
        GUI->>GUI: show banner "Checks were not run"<br/>naming the first such error
        Note right of GUI: Checks_Not_Run
    else checks ran
        GUI->>GUI: mark records where a fatal check failed<br/>or a check evaluated to null
        Note right of GUI: Record_Checks_Stopped
    end
    GUI->>GUI: refresh record list and diagnostics view
```

## 3. Reload project and prompt to reload on change

Covers `Reload` and `Prompt_Reload_On_Change`. A change on disk starts the
prompt. The GUI never reloads on its own.

The prompt is a reload button that stays visible while the view is stale. It
has no way to be dismissed, so the user always knows that the view is out of
date. Reloading is the only thing that removes the button.

```mermaid
sequenceDiagram
    actor User
    participant GUI as TRLC GUI
    participant FS as File system

    FS--)GUI: .rsl/.trlc file added, changed or deleted
    GUI->>GUI: mark the view stale
    GUI-->>User: show "Files changed on disk" with a Reload button
    Note right of GUI: Prompt_Reload_On_Change:<br/>the view stays unchanged until the user reloads

    loop while the view is stale
        opt more changes on disk
            FS--)GUI: file added, changed or deleted
            Note right of GUI: already stale:<br/>the button stays, no new prompt
        end
        User->>GUI: browse, search, review diagnostics
        Note over User,GUI: the button stays visible,<br/>with no way to dismiss it
    end

    User->>GUI: Reload button, or F5
    Note right of GUI: Reload

    GUI->>GUI: remember the selected record and search text
    GUI->>GUI: Load and check files(dir) [diagram 2]
    GUI->>GUI: restore the selection if the record still exists
    GUI->>GUI: clear the stale mark
    GUI-->>User: hide the Reload button
```

## 4. Browse records, view details and follow a reference

Covers `Record_List`, `Diagnostic_Counts_In_List`, `Record_Details`,
`Follow_References` and `Keyboard_Navigation`.

```mermaid
sequenceDiagram
    actor User
    participant GUI as TRLC GUI

    GUI-->>User: record tree: package › section › record,<br/>with error/warning counts per record
    Note right of GUI: Record_List, Diagnostic_Counts_In_List

    User->>GUI: select record (click or arrow keys)
    GUI-->>User: type, name, file:line, every field value,<br/>references shown as links
    Note right of GUI: Record_Details

    opt Follow a reference
        User->>GUI: click reference, or Enter on it
        alt referenced record was loaded
            GUI->>GUI: select referenced record in the list
            GUI-->>User: details of the referenced record
            Note right of GUI: Follow_References
        else reference could not be resolved
            GUI-->>User: reference shown as unresolved,<br/>nothing is selected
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
    GUI-->>User: focus search field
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

Covers `Show_Diagnostics`, `Unattached_Diagnostics`, `Checks_Not_Run` and
`Jump_To_Diagnostic`.

```mermaid
sequenceDiagram
    actor User
    participant GUI as TRLC GUI

    User->>GUI: open diagnostics view
    GUI-->>User: every error and warning: file, line, message
    Note right of GUI: Show_Diagnostics
    GUI-->>User: diagnostics with no record marked "no record"
    Note right of GUI: Unattached_Diagnostics
    opt checks were skipped
        GUI-->>User: "Checks were not run" and the error that caused it
        Note right of GUI: Checks_Not_Run
    end

    User->>GUI: select a diagnostic
    alt diagnostic belongs to a record
        GUI->>GUI: clear the search if it hides the record
        GUI->>GUI: select the record in the list
        GUI-->>User: details of that record
        Note right of GUI: Jump_To_Diagnostic
    else unattached diagnostic
        GUI-->>User: file and line only, selection unchanged
    end
```

## Traceability

| Diagram | Requirements |
|---|---|
| 1. Open project directory | `Select_Directory`, `Directory_Argument`, `Default_To_Current_Directory`, `Standard_Shortcuts` |
| 2. Load and check files | `Discover_Files`, `Use_TRLC_API`, `Partial_Results`, `Checks_Not_Run`, `Record_Checks_Stopped`, `Read_Only` |
| 3. Reload and prompt | `Reload`, `Prompt_Reload_On_Change`, `Standard_Shortcuts` |
| 4. Browse, details, follow | `Record_List`, `Diagnostic_Counts_In_List`, `Record_Details`, `Follow_References`, `Keyboard_Navigation`, `Standard_Shortcuts` |
| 5. Search | `Search`, `Standard_Shortcuts` |
| 6. Diagnostics | `Show_Diagnostics`, `Unattached_Diagnostics`, `Checks_Not_Run`, `Jump_To_Diagnostic` |

## Open questions found while drawing

These behaviours are in the diagrams but are not yet stated by any
requirement:

1. **Selection after reload** (diagram 3): the diagram keeps the selected
   record and search text across a reload. No requirement says so.
2. **Unresolved references** (diagram 4): how a reference to a record that
   failed to load is displayed.
3. **Jump while filtered** (diagram 6): the diagram clears the search when it
   hides the target record. The alternative is to leave the search and not
   jump.
4. **Markdown files**: `register_directory` also registers TRLC Markdown
   files, but `Discover_Files` only names `.rsl` and `.trlc`. Decide whether
   to include them or exclude them.
