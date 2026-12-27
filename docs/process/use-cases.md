# Development process use cases

Derived from the requirements in
[`requirements/process.trlc`](../../requirements/process.trlc), the package
`TRLC_GUI_Process`. These are about how trlc-gui is built, verified,
installed and documented, not about what the application does. The
application's own use cases are in [`../gui/use-cases.md`](../gui/use-cases.md).

The diagrams use the same conventions as `../gui/use-cases.md`: Mermaid has no use
case diagram type, so these are flowcharts in which circles are actors,
rounded boxes are use cases, the box is the system boundary, and dashed
arrows are `«include»` / `«extend»` relations.

## 1. Check pipeline

The system is the **check pipeline**: the single command that runs every
check (`Run_CI_Locally`), and the git hooks that call it. Both live in the
repository. The Developer is the only actor: the gate runs because the
developer merges into master, not on its own.

For now there is no CI service: clones share the project through a remote
repository, on GitHub, which protects master (section 3) but runs no checks
itself, so git hooks in each clone run the merge gate. A hosted merge gate and delivery come later. They would
call the same command, so the use cases inside the boundary stay the same.

```mermaid
flowchart LR
    dev((Developer))

    subgraph pipeline [Check pipeline]
        direction TB
        local([Run checks locally])
        merge([Merge a branch into master])
        update([Update master from the remote])
        gate([Pass the merge gate])
        each([Check one commit])
        suite([Run the check suite])
        reqs([Check the requirements])
        roadmap([Check the roadmap])
        ptests([Run the process tests])
        tests([Run the application's tests])
        cov([Measure the code coverage])
        trace([Build the traceability report])
        takeover([Take over an earlier test result])
        results([Review a commit's results])
    end

    dev --- local
    dev --- merge
    dev --- update
    dev --- results

    local -. "«include»" .-> suite
    merge -. "«include»" .-> gate
    gate -. "«include»" .-> each
    each -. "«include»" .-> suite
    suite -. "«include»" .-> reqs
    suite -. "«include»" .-> roadmap
    suite -. "«include»" .-> ptests
    suite -. "«include»" .-> tests
    suite -. "«include»" .-> cov
    suite -. "«include»" .-> trace
    takeover -. "«extend»" .-> each
```

- **Run the check suite** is the one command. *Run checks locally* and
  *Check one commit* both include it, which is what keeps the local and CI
  checks from drifting apart (`Run_CI_Locally`).
- **Merge a branch into master** is the only way a new change reaches
  master. A commit made directly on master is refused (`Merge_Gate`). A
  branch based on an older master is rebased onto master first, with
  `scripts/merge` (`Rebase_Before_Merge`). While master can be
  updated from the remote, the merge is refused until it is
  (`Update_From_Remote`).
- **Update master from the remote** brings in what other clones merged and
  pushed, with `git pull --ff-only` (`Update_From_Remote`). It doesn't
  include *Pass the merge gate*: the remote's master is trusted, as long as
  it advanced only by merges, so nothing is run again.
- **Pass the merge gate** runs *Check one commit* for every commit the merge
  brings onto master, and for the merge result. The merge only completes if
  all of them passed (`Merge_Gate`, `Test_Every_Master_Commit`).
- **Take over an earlier test result** extends *Check one commit* for each
  of the two groups of tests that already passed on a commit that differs
  only in paths the group doesn't read (`Skip_Unaffected_Tests`,
  `Skip_Tests_By_Group`). For a change in `src`, it replaces *Run the
  process tests*; for one in `scripts`, *Run the application's tests* and
  *Measure the code coverage*; for one in `docs`, all three. The other
  checks still run. It never applies to *Run checks locally*.
- **Review a commit's results** is how the developer sees which commit
  passed or failed, for example before closing a roadmap item on a green
  run. Each result is recorded against its commit as a git note, so
  `git log --notes=ci` shows it.
- **Measure the code coverage** reports the branch coverage of trlc_gui
  by the application's tests, and fails below 98% (`Code_Coverage`).
- The suite fails if any of its six parts fails (`Continuous_Integration`).

The hosted merge gate that is to replace the git hooks is designed in
[`merge-gate.md`](merge-gate.md).

## 2. Getting started

The system is the **repository as a new person finds it**: `README.md`
and the uv build of the clone. There are two actors. A **User** wants to
run trlc-gui. A **Developer** wants to work on it, and is also a user:
everything a user can do, a developer can do too.

trlc-gui will be published on PyPI (`roadmap/decisions.md`, 2026-12-18),
once a hosted CI can publish it. Until then a clone is the only way
to get it, so installing means building and installing from a clone. A
use case for installing from PyPI comes with the `packaging-requirements`
roadmap item. Starting trlc-gui on a directory, once it is installed, is
the application's *Open project directory* in `../gui/use-cases.md`.

```mermaid
flowchart LR
    user((User))
    dev((Developer))

    subgraph repo [Repository: README.md and the uv build]
        direction TB
        learn([Learn what trlc-gui is and why it uses Tkinter])
        install([Install trlc-gui from a clone])
        build([Build the wheel and sdist])
        uvpy([Install on uv's own Python])
        own([Install on the system's Python])
        update([Update or uninstall trlc-gui])
        fix([Fix a known installation problem])
        setup([Set up a clone for development])
        hooks([Turn on the merge gate])
        local([Run checks locally: diagram 1])
    end

    user --- learn
    user --- install
    user --- update
    dev --- setup

    install -. "«include»" .-> build
    install -. "«include»" .-> uvpy
    own -. "«extend»" .-> install
    fix -. "«extend»" .-> install
    setup -. "«include»" .-> hooks
    setup -. "«include»" .-> local
```

- **Learn what trlc-gui is and why it uses Tkinter** is the README's
  opening, and its section after the install steps. It explains the
  choice: trlc's command line has no stable output another program could
  read records from (`--debug-api-dump` is a debug aid, with no stability
  promise, no source locations and no diagnostics), so the GUI uses
  trlc's Python package, and Tkinter keeps trlc the only dependency
  (`Getting_Started_Guide`, `Use_TRLC_API`, `Tkinter_GUI`).
- **Install trlc-gui from a clone** is one `uv tool install` of the clone
  that names uv's Python 3.13 (`Local_Build_And_Install`). It includes
  *Install on uv's own Python*, which brings Tkinter and a Tk that smooths
  text, so the user needs no system package for either (`Python_With_Tk`);
  uv tool install ignores the project's own choice of Python. The README
  gives the command as it is run (`Getting_Started_Guide`).
- **Install on the system's Python** extends it, for a user who prefers
  the `python3` they have: of a version in range, and with Tkinter
  (`Python_With_Tk`).
- **Build the wheel and sdist** is one `uv build`, the same distributions
  PyPI will later get (`Local_Build_And_Install`).
- **Update or uninstall trlc-gui**: after `git pull --ff-only`, `uv tool
  upgrade --reinstall trlc-gui` installs the clone's new code, every time;
  `uv tool uninstall trlc-gui` removes it (`Local_Build_And_Install`).
- **Fix a known installation problem** extends the install when it, or a
  start after it, goes wrong in a known way: a free-threaded default
  Python that trlc's cvc5 dependency has no wheels for fails the install;
  missing fonts, a `trlc-gui` not on the PATH, no display, or a missing
  Tkinter on the system's Python fails the first start; an
  older Python of uv's draws jagged text; and a distribution upgrade breaks
  a tool installed on its Python. The README gives what the user sees and
  the command that fixes it (`Getting_Started_Guide`), and trlc-gui itself
  says so for the fonts and the Tkinter package (`Missing_Fonts_Hint`,
  `Missing_Tkinter_Hint`).
- **Set up a clone for development** follows the README's developer part:
  the tools to install, `scripts/setup-hooks` to turn on the merge gate,
  and `scripts/check` to run every check (`Developer_Guide`). Without the
  hooks, a commit on master isn't refused, so *Turn on the merge gate* is
  the step that matters most.

## 3. GitHub repository

The system is the **project's repository on GitHub**, `carby/trlc-gui`, with
its settings. The **Owner** is the one account with the admin role. A
**Contributor** is anyone else, with or without write access.

```mermaid
flowchart LR
    contrib((Contributor))
    owner((Owner))

    subgraph github [GitHub repository]
        direction TB
        propose([Propose a change in a pull request])
        take([Take in a pull request])
        push([Push a gated master])
        protect([Refuse other changes to master])
        report([Report a vulnerability in private])
        apply([Apply the repository settings])
        drift([Check the settings for differences])
    end

    contrib --- propose
    contrib --- report
    contrib --- protect
    owner --- take
    owner --- push
    owner --- apply
    owner --- drift

    take -. "«include»" .-> push
    apply -. "«include»" .-> drift
```

- **Propose a change in a pull request** is the only way for a contributor
  to get a change into master (`Protected_Remote_Master`).
- **Take in a pull request** is the owner's part. GitHub runs no checks
  yet, and its merge button would skip the gate, so nobody uses it:
  1. Fetch it to a local branch: `git fetch github +pull/<n>/head:pr-<n>`,
     where `github` is the remote for this repository. That leaves the
     working tree alone, and works for a fork too. The `+` lets it replace
     an earlier fetch if the contributor has rewritten the branch.
  2. Read every commit that was fetched, with
     `git log -p -m --reverse master..pr-<n>`, before running anything,
     and again after each fetch. Without `-m`, git shows no changes for a
     merge commit, which can hold some of its own. The gate runs the contributor's code on the owner's machine, with the
     owner's files and logins. Reading them on GitHub isn't enough: the
     contributor may push again before the fetch.
  3. On master, run `scripts/merge pr-<n>`.
  4. Push master to GitHub. GitHub then marks the pull request as merged,
     unless the branch was rebased or the contributor has pushed to it
     since. Then close it by hand, with a link to the merge.
- **Push a gated master** is that push. Only the owner can make it. The
  owner's master has to track the one on GitHub: `Update_From_Remote` looks
  only at the remote that master tracks, so with another one it doesn't
  notice a change on GitHub, and the two masters drift apart.
- **Refuse other changes to master** is what a contributor meets who pushes
  to master, forces it, deletes it, or merges a pull request that has no
  approving review. One gap is left: a contributor with write access can
  merge an approved pull request on GitHub, without the gate. Nobody but
  the owner has write access today, and a hosted gate closes it later.
- **Apply the repository settings** is `scripts/setup-github`, and **Check
  the settings for differences** is the same command with `--check`
  ([diagram 6](activity-diagrams.md#6-apply-the-github-settings)).
- **Report a vulnerability in private** uses GitHub's own form, which the
  settings turn on.

## Traceability

| Use case | Requirements |
|---|---|
| Run checks locally | `Run_CI_Locally` |
| Merge a branch into master | `Merge_Gate`, `Rebase_Before_Merge`, `Update_From_Remote` |
| Update master from the remote | `Update_From_Remote`, `Merge_Gate` |
| Pass the merge gate | `Merge_Gate`, `Continuous_Integration`, `Test_Every_Master_Commit` |
| Check one commit | `Test_Every_Master_Commit` |
| Take over an earlier test result | `Skip_Unaffected_Tests`, `Skip_Tests_By_Group`, `Test_Every_Master_Commit` |
| Run the check suite | `Continuous_Integration`, `Run_CI_Locally` |
| Check the requirements | `Continuous_Integration` |
| Check the roadmap | `Continuous_Integration` |
| Run the process tests | `Continuous_Integration`, `Test_Every_Master_Commit` |
| Run the application's tests | `Continuous_Integration`, `Test_Every_Master_Commit` |
| Build the traceability report | `Requirements_Traceability` |
| Review a commit's results | `Test_Every_Master_Commit` |
| Measure the code coverage | `Code_Coverage` |
| Learn what trlc-gui is and why it uses Tkinter | `Getting_Started_Guide` |
| Install trlc-gui from a clone | `Local_Build_And_Install`, `Getting_Started_Guide`, `Command_Line_Launch` |
| Build the wheel and sdist | `Local_Build_And_Install`, `License` |
| Install on uv's own Python | `Local_Build_And_Install`, `Python_With_Tk` |
| Install on the system's Python | `Local_Build_And_Install`, `Python_With_Tk` |
| Update or uninstall trlc-gui | `Local_Build_And_Install`, `Getting_Started_Guide` |
| Fix a known installation problem | `Getting_Started_Guide`, `Missing_Fonts_Hint`, `Missing_Tkinter_Hint` |
| Set up a clone for development | `Developer_Guide` |
| Turn on the merge gate | `Developer_Guide`, `Merge_Gate` |
| Propose a change in a pull request | `Protected_Remote_Master`, `Merge_Gate` |
| Take in a pull request | `Merge_Gate`, `Rebase_Before_Merge` |
| Push a gated master | `Protected_Remote_Master`, `Merge_Gate` |
| Refuse other changes to master | `Protected_Remote_Master` |
| Apply the repository settings | `Repository_Settings` |
| Check the settings for differences | `Repository_Settings` |
| Report a vulnerability in private | `Repository_Settings` |

How the suite is run, and where, is in section 7 of the
[test plan](../test-plan.md).
[`activity-diagrams.md`](activity-diagrams.md) shows the
control flow of a CI run.
