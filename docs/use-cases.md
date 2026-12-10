# TRLC GUI use cases

Derived from the requirements in [`requirements/gui.trlc`](../requirements/gui.trlc).
Mermaid has no dedicated use case diagram type, so this uses a flowchart with
UML conventions: circles are actors, rounded boxes are use cases, the box is
the system boundary, and dashed arrows are `«include»` / `«extend»` relations.

```mermaid
flowchart LR
    user((User))
    disk((File system))
    trlc((trlc library))

    subgraph gui [TRLC GUI]
        direction TB
        open([Open project directory])
        reload([Reload project])
        prompt([Prompt to reload on change])
        load([Load and check files])
        browse([Browse records])
        details([View record details])
        follow([Follow reference])
        search([Search records])
        diags([Review diagnostics])
        jump([Jump to record from diagnostic])
    end

    user --- open
    user --- reload
    user --- browse
    user --- details
    user --- search
    user --- diags
    disk --- prompt

    open -. "«include»" .-> load
    reload -. "«include»" .-> load
    load --- trlc
    prompt -. "«extend»" .-> reload
    follow -. "«extend»" .-> details
    search -. "«extend»" .-> browse
    jump -. "«extend»" .-> diags
```

## Traceability

| Use case | Requirements |
|---|---|
| Open project directory | `Select_Directory`, `Directory_Argument`, `Default_To_Current_Directory` |
| Load and check files | `Discover_Files`, `Use_TRLC_API`, `Partial_Results` |
| Reload project | `Reload`, `Keep_State_On_Reload` |
| Prompt to reload on change | `Prompt_Reload_On_Change` |
| Browse records | `Record_List`, `Diagnostic_Counts_In_List`, `Record_Checks_Stopped` |
| View record details | `Record_Details` |
| Follow reference | `Follow_References`, `Unresolved_References` |
| Search records | `Search` |
| Review diagnostics | `Show_Diagnostics`, `Unattached_Diagnostics`, `Partial_Results`, `Checks_Not_Run` |
| Jump to record from diagnostic | `Jump_To_Diagnostic` |

These requirements apply to every use case rather than to one, so they are not
drawn in the diagram:

- **Keyboard use:** `Keyboard_Navigation`, `Standard_Shortcuts` (every use case
  can be started from the keyboard, for example F5 for *Reload project*).
- **Constraints:** `Read_Only`, `Python_Project`, `Minimal_Dependencies`,
  `Tkinter_GUI`, `Python_With_Tk`, `Command_Line_Launch`.
- **Command line:** `Command_Line_Options` (`--help` and `--version` exit before
  any use case starts).
- **Error handling:** `Contain_TRLC_Failures`, `Errors_To_Stderr`,
  `Fatal_Crash_Trace`, `Debug_Option`. Errors can happen
  during any use case. See diagrams 2 and 7 in
  [`sequence-diagrams.md`](sequence-diagrams.md).

See [`sequence-diagrams.md`](sequence-diagrams.md) for how these use cases play
out over time.
