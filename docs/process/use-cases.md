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
check (`Run_CI_Locally`), and the two workflows on GitHub that call it. The
**Developer** pushes, and the **Owner** starts the merge gate.

```mermaid
flowchart LR
    dev((Developer))
    owner((Owner))

    subgraph pipeline [Check pipeline]
        direction TB
        local([Run checks locally])
        propose([Squash, check and push a branch])
        push([Have a pushed commit checked])
        gate([Pass the merge gate])
        suite([Run the check suite])
        reqs([Check the requirements])
        roadmap([Check the roadmap])
        ptests([Run the process tests])
        tests([Run the application's tests])
        cov([Measure the code coverage])
        trace([Build the traceability report])
    end

    dev --- local
    dev --- propose
    dev --- push
    owner --- gate

    local -. "«include»" .-> suite
    propose -. "«include»" .-> suite
    push -. "«include»" .-> suite
    gate -. "«include»" .-> suite
    suite -. "«include»" .-> reqs
    suite -. "«include»" .-> roadmap
    suite -. "«include»" .-> ptests
    suite -. "«include»" .-> tests
    suite -. "«include»" .-> cov
    suite -. "«include»" .-> trace
```

- **Run the check suite** is the one command. All four ways to run it
  include it, which is what keeps them from drifting apart
  (`Run_CI_Locally`).
- **Squash, check and push a branch** is `scripts/squash-and-push`
  ([diagram](merge-gate.md#7-squash-check-and-push-a-branch)). It makes one commit on the
  newest master, runs the suite on that commit, and pushes it only if
  everything passes (`Squash_Before_Push`).
- **Have a pushed commit checked** happens on each push to a branch, for its
  newest commit (`Check_Pipeline`). A branch is squashed into one commit
  before it is pushed, so that is the only one.
- **Pass the merge gate** is the only way a change reaches master
  (`Hosted_Merge_Gate`). [`merge-gate.md`](merge-gate.md) shows how.
- **Measure the code coverage** reports the branch coverage of trlc_gui
  by the application's tests, and fails below 98% (`Code_Coverage`).
- The suite fails if any of its six parts fails (`Continuous_Integration`).
  For a change on its way to master it leaves out the tests that the change
  can't affect (`Skip_Unaffected_Tests`).

## 2. Getting started

The system is the **repository as a new person finds it**: `README.md`
and the uv build of the clone. There are two actors. A **User** wants to
run trlc-gui. A **Developer** wants to work on it, and is also a user:
everything a user can do, a developer can do too.

trlc-gui is published on PyPI (`roadmap/decisions.md`, 2026-12-18) by the
delivery pipeline ([`delivery.md`](delivery.md)). Users install it from there,
and only developers from a clone. Starting trlc-gui on a directory, once it is
installed, is the application's *Open project directory* in
`../gui/use-cases.md`.

```mermaid
flowchart LR
    user((User))
    dev((Developer))

    subgraph repo [Repository: README.md and the uv build]
        direction TB
        learn([Learn what trlc-gui is and why it uses Tkinter])
        pypi([Install trlc-gui from PyPI])
        install([Install trlc-gui from a clone])
        build([Build the wheel and sdist])
        uvpy([Install on uv's own Python])
        own([Install on the system's Python])
        update([Update or uninstall trlc-gui])
        fix([Fix a known installation problem])
        setup([Set up a clone for development])
        local([Run checks locally: diagram 1])
    end

    user --- learn
    user --- pypi
    dev --- install
    user --- update
    dev --- setup

    install -. "«include»" .-> build
    install -. "«include»" .-> uvpy
    own -. "«extend»" .-> install
    fix -. "«extend»" .-> install
    fix -. "«extend»" .-> pypi
    setup -. "«include»" .-> local
```

- **Learn what trlc-gui is and why it uses Tkinter** is the README's
  opening, and its section after the install steps. It explains the
  choice: trlc's command line doesn't give all the data that the GUI shows
  (`--debug-api-dump` is a debug aid, without source locations and
  diagnostics), so the GUI uses trlc's Python package, and
  Tkinter keeps trlc the only dependency. It also says that the GUI aims to
  use only trlc's API, and what it still needs trlc's internals for
  (`Getting_Started_Guide`, `Use_TRLC_API`, `Tkinter_GUI`).
- **Install trlc-gui from PyPI** is one command, into a virtual environment
  the user has, with pip or uv, or on the system's Python, with uv tool
  install. The user brings the Python, with Tkinter, and no command names its
  version (`Install_From_PyPI`, `Python_With_Tk`). The same tool updates and
  uninstalls it ([diagram 7](activity-diagrams.md#7-install-trlc-gui-from-pypi)).
- **Install trlc-gui from a clone** is one `uv tool install` of the clone
  that names uv's Python 3.13 (`Local_Build_And_Install`). It includes
  *Install on uv's own Python*, which brings Tkinter and a Tk that smooths
  text, so the user needs no system package for either;
  uv tool install ignores the project's own choice of Python. The README
  gives the command as it is run, for developers (`Developer_Guide`).
- **Install on the system's Python** extends it, for a user who prefers
  the `python3` they have: of a version in range, and with Tkinter
  (`Python_With_Tk`).
- **Build the wheel and sdist** is one `uv build`, the same distributions
  PyPI gets (`Local_Build_And_Install`), with what PyPI's page shows
  (`Package_Contents`).
- **Update or uninstall trlc-gui**, installed from a clone (from PyPI, see
  diagram 7): after `git pull --ff-only`, `uv tool
  upgrade --reinstall trlc-gui` installs the clone's new code, every time;
  `uv tool uninstall trlc-gui` removes it (`Local_Build_And_Install`).
- **Fix a known installation problem** extends the install when it, or a
  start after it, goes wrong in a known way: a free-threaded default
  Python that trlc's cvc5 dependency has no wheels for fails the install;
  missing fonts, a `trlc-gui` not on the PATH, no display, or a missing
  Tkinter on the system's Python fails the first start; an
  older Python of uv's draws jagged text; and a distribution upgrade breaks
  a tool installed on its Python. The README gives what the user sees and
  the command that fixes it (`Known_Problems`), and trlc-gui itself
  says so for the fonts and the Tkinter package (`Missing_Fonts_Hint`,
  `Missing_Tkinter_Hint`).
- **Set up a clone for development** follows the README's developer part:
  the tools to install, and `scripts/check` to run every check
  (`Developer_Guide`).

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
        protect([Refuse other changes to master])
        report([Report a vulnerability in private])
        apply([Apply the repository settings])
        drift([Check the settings for differences])
    end

    contrib --- propose
    contrib --- report
    contrib --- protect
    owner --- take
    owner --- apply
    owner --- drift

    apply -. "«include»" .-> drift
```

- **Propose a change in a pull request** is how every change gets to master,
  the owner's too, whose agents do it (`Hosted_Merge_Gate`).
- **Take in a pull request** is the owner's part (`Owner_Starts_Gate`):
  1. Read the change on GitHub, first looking that it is one commit. For
     someone else's, approve that commit there: the gate refuses one that
     isn't approved, and an approval doesn't outlast a squash.
  2. Run `scripts/merge <number>`, which starts the gate for that commit
     and says how it went.

  The contributor's code runs on GitHub, where it finds no login that can
  change anything (`Gate_Isolation`), and not on the owner's machine.
- **Refuse other changes to master** is what everyone meets who pushes to
  master, forces it, deletes it, or uses GitHub's merge button, the owner
  included (`Only_Gate_Changes_Master`).
- **Apply the repository settings** is `scripts/setup-github`, and **Check
  the settings for differences** is the same command with `--check`
  ([diagram 6](activity-diagrams.md#6-apply-the-github-settings)).
- **Report a vulnerability in private** uses GitHub's own form, which the
  settings turn on.

## Traceability

| Use case | Requirements |
|---|---|
| Run checks locally | `Run_CI_Locally` |
| Squash, check and push a branch | `Squash_Before_Push` |
| Have a pushed commit checked | `Check_Pipeline` |
| Pass the merge gate | `Hosted_Merge_Gate`, `One_Merge_At_A_Time`, `Up_To_Date_Branch`, `Single_Commit_Branch`, `Linear_Master`, `Gate_Isolation` |
| Run the check suite | `Continuous_Integration`, `Run_CI_Locally`, `Skip_Unaffected_Tests` |
| Check the requirements | `Continuous_Integration` |
| Check the roadmap | `Continuous_Integration` |
| Run the process tests | `Continuous_Integration` |
| Run the application's tests | `Continuous_Integration` |
| Build the traceability report | `Requirements_Traceability` |
| Measure the code coverage | `Code_Coverage` |
| Learn what trlc-gui is and why it uses Tkinter | `Getting_Started_Guide` |
| Install trlc-gui from PyPI | `Install_From_PyPI`, `Working_Instructions`, `Python_With_Tk`, `Command_Line_Launch` |
| Install trlc-gui from a clone | `Local_Build_And_Install`, `Developer_Guide`, `Command_Line_Launch` |
| Build the wheel and sdist | `Local_Build_And_Install`, `Package_Contents`, `License` |
| Install on uv's own Python | `Local_Build_And_Install`, `Python_With_Tk` |
| Install on the system's Python | `Local_Build_And_Install`, `Python_With_Tk` |
| Update or uninstall trlc-gui | `Local_Build_And_Install`, `Developer_Guide` |
| Fix a known installation problem | `Known_Problems`, `Missing_Fonts_Hint`, `Missing_Tkinter_Hint` |
| Set up a clone for development | `Developer_Guide` |
| Propose a change in a pull request | `Hosted_Merge_Gate`, `Linear_Master` |
| Take in a pull request | `Owner_Starts_Gate` |
| Refuse other changes to master | `Only_Gate_Changes_Master` |
| Apply the repository settings | `Repository_Settings` |
| Check the settings for differences | `Repository_Settings` |
| Report a vulnerability in private | `Vulnerability_Handling` |

How the suite is run, and where, is in section 7 of the
[test plan](../test-plan.md).
[`activity-diagrams.md`](activity-diagrams.md) shows the
control flow of a CI run.
