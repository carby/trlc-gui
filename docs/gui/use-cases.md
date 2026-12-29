# TRLC GUI use cases

Derived from the requirements in [`requirements/gui.trlc`](../../requirements/gui.trlc).
Mermaid has no dedicated use case diagram type, so this uses a flowchart with
UML conventions: circles are actors, rounded boxes are use cases, the box is
the system boundary, and dashed arrows are `«include»` / `«extend»` relations.

The User is the only actor. The trlc package is not drawn as an actor,
because it runs inside the application (`Use_TRLC_API`). The file system is
not drawn either: it doesn't start anything. The GUI notices changes itself
by checking the files regularly.

```mermaid
flowchart LR
    user((User))

    subgraph gui [TRLC GUI]
        direction TB
        open([Open project directory])
        reload([Reload project])
        prompt([See that files changed on disk])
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
    user --- prompt
    user --- browse
    user --- details
    user --- search
    user --- diags

    open -. "«include»" .-> load
    reload -. "«include»" .-> load
    follow -. "«extend»" .-> details
    search -. "«extend»" .-> browse
    jump -. "«extend»" .-> diags
```

*See that files changed on disk* is the Reload button that stays visible
while the view is stale. The user starts *Reload project* from it, with
F5, or from File › Reload.

*Browse records*, *View record details* and *Review diagnostics* happen in
one window, all on screen at once (`One_Window`), so the user can do them
side by side rather than one after another.

## Traceability

| Use case | Requirements |
|---|---|
| Open project directory | `Select_Directory`, `Directory_Argument`, `Default_To_Current_Directory`, `Fresh_State_On_Open` |
| Load and check files | `Discover_Files`, `Unreadable_Files`, `Use_TRLC_API`, `Partial_Results`, `Responsive_While_Loading`, `Latest_Load_Wins` |
| Reload project | `Reload`, `Keep_State_On_Reload` |
| See that files changed on disk | `Prompt_Reload_On_Change` |
| Browse records | `Record_List`, `Diagnostic_Counts_In_List`, `Record_Checks_Stopped`, `One_Window` |
| View record details | `Record_Details`, `Clear_Details_On_Group`, `One_Window` |
| Follow reference | `Follow_References`, `Unresolved_References` |
| Search records | `Search` |
| Review diagnostics | `Show_Diagnostics`, `Unattached_Diagnostics`, `Partial_Results`, `Checks_Not_Run`, `One_Window` |
| Jump to record from diagnostic | `Jump_To_Diagnostic` |

These requirements apply to every use case rather than to one, so they are not
drawn in the diagram:

- **Keyboard use:** `Keyboard_Navigation`, `Standard_Shortcuts` (every use case
  can be started from the keyboard, for example F5 for *Reload project*).
- **Constraints:** `Read_Only`, `No_Code_From_Current_Directory`,
  `Python_Project`, `Minimal_Dependencies`, `Tkinter_GUI`, `Python_With_Tk`,
  `Command_Line_Launch`, `Supported_Platforms`.
- **Text:** `Smooth_Fonts`, `Run_Without_Xft`, and `Zoom_Text`, which changes
  the size of all text at any moment.
- **Installation:** `Missing_Tkinter_Hint` and `Missing_Fonts_Hint` print what
  the Python or the machine it runs on lacks, instead of opening a window.
- **Command line:** `Command_Line_Options` (`--help` and `--version` exit before
  any use case starts).
- **Error handling:** `Contain_TRLC_Failures`, `Errors_To_Stderr`,
  `Fatal_Crash_Trace`, `Debug_Option`. Errors can happen
  during any use case. See diagrams 2 and 7 in
  [`sequence-diagrams.md`](sequence-diagrams.md).

See [`sequence-diagrams.md`](sequence-diagrams.md) for how these use cases play
out over time. [`activity-diagrams.md`](activity-diagrams.md) shows
the control flow inside them, and
[`component-diagrams.md`](component-diagrams.md) and
[`package-diagrams.md`](package-diagrams.md) how the code is split up.
[`state-diagrams.md`](state-diagrams.md) shows what the user can see at any
moment, and [`../test-plan.md`](../test-plan.md) how all of it is tested.
How the project itself is built and checked is in
[`../process/use-cases.md`](../process/use-cases.md).
