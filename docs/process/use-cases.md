# Development process use cases

Derived from the requirements in
[`requirements/process.trlc`](../../requirements/process.trlc). These are about
how trlc-gui is built and verified, not about what the application does. The
application's own use cases are in [`../gui/use-cases.md`](../gui/use-cases.md).

The diagram uses the same conventions as `../gui/use-cases.md`: Mermaid has no use
case diagram type, so this is a flowchart in which circles are actors,
rounded boxes are use cases, the box is the system boundary, and dashed
arrows are `«include»` relations.

The system is the **check pipeline**: the single command that runs every
check (`Run_CI_Locally`), and the git hooks that call it. Both live in the
repository. The Developer is the only actor: the gate runs because the
developer merges into master, not on its own.

For now the project lives only on this computer, with no remote and no CI
service, so git hooks run the merge gate. A hosted merge gate and delivery
come later. They would call the same command, so the use cases inside the
boundary stay the same.

```mermaid
flowchart LR
    dev((Developer))

    subgraph pipeline [Check pipeline]
        direction TB
        local([Run checks locally])
        merge([Merge a branch into master])
        gate([Pass the merge gate])
        each([Check one commit])
        suite([Run the check suite])
        reqs([Check the requirements])
        roadmap([Check the roadmap])
        tests([Run the full test suite])
        trace([Build the traceability report])
        results([Review a commit's results])
    end

    dev --- local
    dev --- merge
    dev --- results

    local -. "«include»" .-> suite
    merge -. "«include»" .-> gate
    gate -. "«include»" .-> each
    each -. "«include»" .-> suite
    suite -. "«include»" .-> reqs
    suite -. "«include»" .-> roadmap
    suite -. "«include»" .-> tests
    suite -. "«include»" .-> trace
```

- **Run the check suite** is the one command. *Run checks locally* and
  *Check one commit* both include it, which is what keeps the local and CI
  checks from drifting apart (`Run_CI_Locally`).
- **Merge a branch into master** is the only way a change reaches master. A
  commit made directly on master is refused (`Merge_Gate`). A branch based
  on an older master is rebased onto master first, with `scripts/merge`
  (`Rebase_Before_Merge`).
- **Pass the merge gate** runs *Check one commit* for every commit the merge
  brings onto master, and for the merge result. The merge only completes if
  all of them passed (`Merge_Gate`, `Test_Every_Master_Commit`).
- **Review a commit's results** is how the developer sees which commit
  passed or failed, for example before closing a roadmap item on a green
  run. Each result is recorded against its commit as a git note, so
  `git log --notes=ci` shows it.
- The suite fails if any of its four parts fails (`Continuous_Integration`).

## Traceability

| Use case | Requirements |
|---|---|
| Run checks locally | `Run_CI_Locally` |
| Merge a branch into master | `Merge_Gate`, `Rebase_Before_Merge` |
| Pass the merge gate | `Merge_Gate`, `Continuous_Integration`, `Test_Every_Master_Commit` |
| Check one commit | `Test_Every_Master_Commit` |
| Run the check suite | `Continuous_Integration`, `Run_CI_Locally` |
| Check the requirements | `Continuous_Integration` |
| Check the roadmap | `Continuous_Integration` |
| Run the full test suite | `Continuous_Integration`, `Test_Every_Master_Commit` |
| Build the traceability report | `Requirements_Traceability` |
| Review a commit's results | `Test_Every_Master_Commit` |

How the suite is run, and where, is in section 7 of the
[test plan](../test-plan.md).
[`activity-diagrams.md`](activity-diagrams.md) shows the
control flow of a CI run.
