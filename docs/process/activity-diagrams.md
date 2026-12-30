# Development process activity diagrams

These diagrams show the control flow of the use cases in
[`use-cases.md`](use-cases.md): what the one check command does, how a new
user installs trlc-gui and a new developer sets up a clone, following
`README.md`, and how the GitHub repository gets its settings. They cover the requirements in
[`requirements/process.trlc`](../../requirements/process.trlc), the package
`TRLC_GUI_Process`. The application's own activity diagrams are in
[`../gui/activity-diagrams.md`](../gui/activity-diagrams.md).

How a change gets from a branch to master is in
[`merge-gate.md`](merge-gate.md). Until 2026-12-27 it was in diagrams 1 and
5 here, of a merge gate made of git hooks in each clone. The others keep
their numbers, which the code and the requirements refer to.

The notation is the same as in `../gui/activity-diagrams.md`:

| Symbol | Meaning |
|---|---|
| filled circle | start |
| circle in a circle | end of the activity |
| rounded box | action |
| diamond with a question | decision, with guards such as `[yes]` on the arrows |
| empty diamond | merge |
| box around a part | partition: a guarded region |

## 2. Run the check suite

Covers `Continuous_Integration`, `Run_CI_Locally`, `Requirements_Traceability`,
`Code_Coverage`, `Skip_Unaffected_Tests` and `Python_With_Tk`. This is the one command. The check
pipeline and the merge gate run it on GitHub ([`merge-gate.md`](merge-gate.md)),
and a developer runs it by hand in their own working tree.

```mermaid
flowchart TD
    start((" ")):::initial --> since{"--since given?"}
    since -->|"[no]"| all("no group is unaffected")
    since -->|"[yes]"| diff{"list the files that differ from<br/>the commit it names, and work out<br/>which groups they can't affect: failed?"}
    diff -->|"[yes]"| exit2
    all --> plat
    diff -->|"[no]"| plat("unset what steers uv or Python<br/>elsewhere; print the platform: kernel,<br/>distribution, WSL or not,<br/>and the Python and uv versions")
    plat --> env{"does this machine have uv, xvfb-run,<br/>fc-match, the pinned roadmap CLI, and the<br/>Python to test, of 3.11 to 3.14,<br/>with a Tk that smooths text?"}
    env -->|"[no]"| exit2("exit 2: nothing checked")
    exit2 --> d2(((" "))):::final
    env -->|"[yes]"| s1("trlc on requirements/")
    s1 --> s2("roadmap check, at the version<br/>roadmap.toml pins")
    s2 --> timeq{"application's tests<br/>unaffected?"}
    timeq -->|"[no]"| timing("run the responsiveness test, alone,<br/>and print its output")
    timeq -->|"[yes]"| fork
    timing --> fork["start, at the same time"]:::bar
    fork -->|"[process tests affected]"| proc("process tests")
    fork -->|"[application's tests affected]"| model("model tests,<br/>under coverage")
    fork -->|"[application's tests affected]"| ui("UI tests,<br/>under coverage")
    fork -->|"[application's tests affected]"| system("system tests,<br/>under coverage")
    fork -->|"[application's tests affected]"| rest("other tests,<br/>under coverage")
    fork -->|"[both unaffected]"| join
    proc --> join["wait for all that were started"]:::bar
    model --> join
    ui --> join
    system --> join
    rest --> join
    join --> out("print the output of each,<br/>one after the other")
    out --> covq{"application's tests<br/>unaffected?"}
    covq -->|"[no]"| cov("put the coverage of the four together<br/>and report it: branch coverage<br/>of trlc_gui, fails below 98%")
    covq -->|"[yes]"| s4
    cov --> s4("build the LOBSTER report,<br/>which fails for a requirement<br/>with no test, no justification<br/>and no open roadmap item, or<br/>with both a test and a justification")
    s4 --> sum("print each step's result:<br/>pass, fail or skipped")
    sum --> ok{"did any step fail?"}
    ok -->|"[no]"| exit0("exit 0")
    ok -->|"[yes]"| exit1("exit 1")
    exit0 --> d0(((" "))):::final
    exit1 --> d1(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
    classDef bar fill:#ddd,stroke:#000,color:#000
```

- **Every step runs, even after one fails.** The result then lists every
  problem in the commit at once. The command still fails if any step failed
  (`Continuous_Integration`).
- **The tests run in two groups.** The process tests, in `tests/process/`,
  run none of the application's code, so they run without coverage. The
  application's tests are all the others.
- **The types of tests run at the same time.** A type is a directory:

  | Type | Tests | Group |
  |---|---|---|
  | process | `tests/process/` | the process tests |
  | model | `tests/model/` | the application's |
  | ui | `tests/ui/`, but for the responsiveness test | the application's |
  | system | `tests/system/` | the application's |
  | other | everything else in `tests/`, a new directory too, so that none is left out | the application's |

  - **Every type is run in the same way**, by one function of the script that
    gets the type's name and its tests. A new type is one more line. Only the
    types of a group that isn't skipped are started.
  - **No type depends on another**, or on the order they end in. The coverage
    is the only step that needs what they leave, so it waits for them.
  - **The responsiveness test runs before them, alone**, without coverage. It
    measures time, so nothing may run beside it, and in a trial it could fail
    just after the others, on a machine that they had kept busy.
  - **Each type has an Xvfb of its own.** In a shared one, the windows of
    different types would take the focus from each other. `xvfb-run -a` tries
    the next display number if another has just taken the one it found.
  - **Each type's output is kept, and printed whole when all are done**, in the
    order above. Mixed together, no failure could be read. As each type ends, a
    line says so, with its result, so a long run shows that it moves.
  - **All of them always finish, and any that fails fails its group.** The
    results stay one line for each group, and the output says which type it
    was. The responsiveness test counts among the application's tests.
  - **The coverage is put together from the four types that measure it.** Each
    writes a file of its own, in a new temporary directory, since git would see
    it in the checkout. The name is given to coverage.py as an option, which
    the programs that a test starts don't inherit. The coverage step fails if
    any of the files is missing or can't be read, and never reports the rest
    alone or what an earlier run left: coverage.py only warns of a file that it
    can't read. The result is in `.coverage`, for use by hand.
  - **A run that is stopped stops what it started**, by Ctrl-C or a signal, and
    leaves no test, Xvfb or temporary file. It first prints what each
    unfinished or failed type has written, which names the test that hangs when
    GitHub's time limit ends a run, since pytest names each test as it starts
    it (`-v`). The workflow replaces its shell with the script (`exec`), so
    that the signal reaches it. Each type runs in a session of its own
    (`setsid`), and its process group is ended as a whole: ending only
    `xvfb-run` leaves its Xvfb and the tests running, and a shell's background
    jobs ignore Ctrl-C. A program that a test starts in a group of its own is
    left to that test. `xvfb-run` doesn't tidy up when it is ended, so its
    files go in the script's own temporary directory (`-f`).
    `scripts/squash-and-push` kills the script 5 s after asking it to stop, so
    all of this has to be done before then. The responsiveness test runs in the
    same way, or it couldn't be stopped until it was done.
  - The other steps aren't tests, and still run one at a time. A signal that
    only the script gets, not its whole process group, waits for the one
    running.
- **`scripts/check --since <commit>` skips a group that can't tell anything
  new** (`Skip_Unaffected_Tests`): one that none of the files that differ from
  that commit can affect. The caller gives master's tip, which has passed the
  gate. By the requirement's rule, these files are known to be unable to affect a
  group:

  | The process tests | The application's tests |
  |---|---|
  | `docs/`, `lobster/`, `CLAUDE.md` | `docs/`, `lobster/`, `CLAUDE.md` |
  | `roadmap/`, but for `roadmap/roadmap.toml` | `roadmap/` |
  | `src/` | `requirements/` |
  | `tests/model/`, `tests/ui/`, `tests/system/`, `tests/projects/`, `tests/test_*.py` | `tests/process/` |
  | | `scripts/`, but for `check` and `squash-and-push` |
  | | `.github/`, but for `check-commit.yml`, `check.yml` and `gate.yml` in `workflows/` |

  - **Any other file makes both groups run**, a new top-level one too. Among
    them are `pyproject.toml`, `uv.lock` and `tests/conftest.py`, which both
    groups use; `README.md`, which goes into the package that the system tests
    build; and the exceptions among the scripts and workflows, which decide how
    and on which machine the tests run. A process test reads `requirements/`.
  - **The two contents are compared, not the histories**, so it doesn't matter
    how many commits a branch has or whether it is behind: a file that differs
    counts. A renamed file counts under both names.
  - **Two lists are put together**: what differs between that commit and
    `HEAD`, and what in the working tree isn't committed, new files that git
    doesn't ignore included. The working tree alone isn't enough: the merge gate
    puts master's `scripts/check` over the commit's, so a change to that file
    would go unseen. Found in the design review. A file that git ignores, or is
    told to overlook, as with `skip-worktree`, isn't seen. That matters only to a
    run by hand: the others check a new clone.
  - **The coverage goes with the application's tests**, which it measures. The
    other steps always run: they take seconds, and read what a skip leaves out.
  - **A skip is seen**: the step's result is `skipped`, not `pass`, and the
    last line names the groups.
  - **The comparison comes first**, before the script runs anything that the
    commit can choose, such as the Python that `.python-version` names.
  - **If it fails**, as for a commit that isn't there or an empty name, the
    script says so, exits 2 and has checked nothing.
  - **It is an option**, as `--python` is, so nothing left in a shell can skip
    tests, and a run by hand without it runs everything. The two can't be given
    together: another Python can break any test.
  - **A new test that reads a file on its group's list** makes that list wrong.
    The review of the test has to see it; no check does.
  - **What a skip can't see** is a change outside the repository, such as a new
    image of GitHub's machines. The next change that runs the group finds it.
- **The platform line says where a result comes from**: the kernel, the
  distribution, WSL or not, and the versions of uv and Python. It is in the
  log of every run (`Supported_Platforms`).
- **A machine that can't run the checks isn't a failing commit.** If a
  tool the steps need is missing, the command exits 2 before any step. The
  font tests
  need fontconfig's `fc-match`, so it is one of the tools. So is the
  Python to test: one that is absent, of a version `Python_Project` leaves
  out, free-threaded, without Tkinter, or whose Tk is built without Xft
  counts as a missing tool. Xft is asked for because uv has builds of one
  and the same version with it and without (seen with 3.12.16 and 3.13.18),
  so an old one left on a machine would fail the font tests of any commit.
  - The script asks Tk itself, under `xvfb-run`, since Tk 8.6 only answers
    with a display. Any answer but `xft` counts as no Xft, and so does no
    answer from a Tk built without the command that asks. If the question
    fails, for lack of a display or of any font, it prints that error
    instead, and without `xvfb-run` it doesn't ask: advice to replace a
    good Python would mislead.
  - A uv that the project's `required-version` refuses, once there is one,
    is a missing tool too. The script finds out with a harmless uv command
    in the project, `uv python dir`, since with a path to test nothing else
    asks uv before the steps, and every step would fail. It finds a broken
    uv.toml too.
- **The tests run on the Python that `.python-version` names**
  (`Python_With_Tk`), unless the option below names another. The script
  reads the file of the commit it checks, and takes it as it takes the
  option: a path is an interpreter, and anything else a version of one of
  uv's own builds. The file must hold one line and nothing else, no comment
  or second version, which uv would accept; otherwise the script says so
  and exits 2. So the merge gate, which runs master's script on the commit
  of a pull request, follows one that changes the file.
- **Nothing in the shell steers the run.**
  scripts/check first unsets what would steer uv or Python elsewhere:
  `UV_PYTHON`, `UV_PYTHON_PREFERENCE`, `UV_MANAGED_PYTHON`,
  `UV_NO_MANAGED_PYTHON`, `UV_PROJECT_ENVIRONMENT`, `UV_NO_CONFIG`,
  `UV_NO_SYNC`, `UV_PROJECT`, `UV_WORKING_DIR`,
  `UV_NO_DEV`, `UV_NO_DEFAULT_GROUPS`, `UV_NO_GROUP`, `PYTHONHOME`,
  `PYTHONPATH`, `PYTEST_ADDOPTS`, `COVERAGE_RCFILE` and `COVERAGE_FILE`. With one of them the tests could run on another Python or
  other code than the commit's, or fail and blame the commit.
- **`scripts/check --python <python>` runs the checks on another Python**
  (`Python_Project`). With a `/` in it, it is the path of an interpreter,
  such as a hosted runner's, relative to where the command is run.
  Otherwise it is a version, such as `3.12`, and names a build of uv's own
  that is already downloaded.
  - `uv python find --system --managed-python <version>` finds that build.
    Without `--system`, uv returns the active virtual environment or
    `.venv` if its version fits, whatever Python it was made on. Found in
    the architecture review.
  - It is an option, not an environment variable, so nothing left in a
    shell can change it. The workflows never give it: the merge gate always
    tests on the default. An unknown option, or none after `--python`,
    exits 2, so a typo can't test the default unnoticed.
  - With the option, the script passes the interpreter's path to uv as
    `UV_PYTHON`, and keeps the environment in `build/`, one per version, so
    the developer's `.venv` stays on the default. It also sets
    `UV_PYTHON_PREFERENCE` to `managed`: with the project's `only-managed`,
    uv makes the environment again in every step for an interpreter that
    isn't its own, such as `/usr/bin/python3`. Without the option, none
    of them is set: uv follows `.python-version`, as in any clone.
  - With or without it, the script exports the path as `TRLC_GUI_PYTHON`,
    over any stray value, and a test fails if it runs on another Python. A
    test run by hand, without the script, holds the run to
    `.python-version`: the tests turn a version there into a path with the
    same `uv python find` as the script.
  - `UV_PYTHON` is set in the steps only with the option. The install test
    goes by that: without it, it runs the README's install command as
    given, and with it, the same command on the interpreter named.
  - The platform line gives the path too with the option, since two builds
    can have the same version.
  - The interpreter must meet the same demands as the default, and not be
    free-threaded, or the script exits 2. For a version that isn't
    downloaded, it says to run `uv python install`, and gives uv's own
    error, since the cause can be another. For one of uv's builds without
    Xft, from before 0.14.0, it says to update uv and run `uv python
    upgrade`, which replaces the build even when the version stays the
    same, and to name the version without a patch number, which would find
    the old build again.
- **No test is skipped for lack of a display, and none shares the
  developer's.** pytest always runs under `xvfb-run`, so the UI and system
  tests run too (`Continuous_Integration`).
  Xvfb is used even where there is a display: on the developer's desktop,
  their clicks and typing would take the focus from the test windows.
- **Nothing here needs a CI service** (`Run_CI_Locally`). The workflows on
  GitHub and a developer at the terminal run the same command.
- **A requirement has either tests or a justification, never both**
  (`Requirements_Traceability`). The justification, `verified_without_test`,
  says how a requirement without tests is verified instead. LOBSTER counts a
  requirement that has one as covered, whether it has tests or not, so with
  both, the last test could go without anyone noticing.
- **A requirement isn't required to have a test until its roadmap item
  closes** (`Requirements_Traceability`). The open item records that the
  requirement isn't implemented yet, so the report can be strict from the
  start without failing for the work still ahead. Closing the item without
  a test fails the next run.

## 3. Install trlc-gui from a clone

Covers `Local_Build_And_Install`, `Developer_Guide` and `Known_Problems`: the
use case *Install trlc-gui from a clone*. It is for developers, and in the README's part
for them; users follow [diagram 7](#7-install-trlc-gui-from-pypi). Before the
first release, at the end of 2026, it was the only way, so "the user" below is
whoever installs, and "the normal install" the one on uv's Python.

```mermaid
flowchart TD
    start((" ")):::initial --> pre("install uv and git, if they aren't<br/>there: the README names the lowest<br/>uv whose Python smooths text")
    pre --> clone("git clone the repository")
    clone --> what{"install the command,<br/>update it, or only build<br/>the distributions?"}
    what -->|"[build]"| build("uv build: the wheel and the<br/>sdist in dist/")
    build --> e0(((" "))):::final
    what -->|"[update]"| pull("git pull --ff-only in the clone")
    pull --> upg("uv tool upgrade --reinstall trlc-gui")
    upg --> e3(((" "))):::final
    what -->|"[install]"| ready("uv python upgrade 3.13:<br/>for smooth text")
    ready --> inst("uv tool install --managed-python<br/>--python 3.13 &lt;clone&gt;")
    inst --> m1{" "}
    m1 --> ok{"did it install?"}
    ok -->|"[no]"| m3{" "}
    m3 --> known{"is the error one the<br/>README lists?"}
    known -->|"[yes]"| fixkind{"an install problem?"}
    fixkind -->|"[yes]"| fix("run the fix the README gives:<br/>install fontconfig, or install<br/>again as given")
    fix --> m1
    fixkind -->|"[no: no display]"| fixdisp("start it from a desktop,<br/>or over ssh -X")
    fixdisp --> run
    known -->|"[no]"| report("report it, with the<br/>error output")
    report --> e1(((" "))):::final
    ok -->|"[yes]"| path{"is trlc-gui on the PATH?"}
    path -->|"[no]"| shell("uv tool update-shell,<br/>then open a new terminal")
    shell --> m2{" "}
    path -->|"[yes]"| m2
    m2 --> run("trlc-gui DIR")
    run --> started{"did its window open?"}
    started -->|"[no]"| m3
    started -->|"[yes]"| app("the application's<br/>activity diagram 1")
    app --> e2(((" "))):::final
    app -. "the system's Python was<br/>replaced and trlc-gui no longer starts" .-> upg
    app -. "the text is jagged,<br/>or it aborts with [xcb]" .-> pyup("uv python upgrade 3.13")
    pyup --> m2

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **One command installs, with uv and git, and no system package for
  Python.** `uv python upgrade 3.13` before it is only for smooth text. The
  install needs the network, for the dependencies and for the Python
  itself, about 30 MB, which uv downloads unless it has it; offline
  installs are not covered.
  `uv tool install` of the clone builds the wheel itself, with the same
  `uv_build` backend as `uv build`, so a user never needs the build branch; it is there for
  packaging and for checking what PyPI gets
  (`Local_Build_And_Install`).
- **The command names its Python** (`Python_With_Tk`): `--managed-python`,
  one of uv's own builds, so the same command gives the same Python on
  every distribution, and `--python 3.13`. `uv tool install` ignores the
  project's own choice, and left to itself can take the distribution's
  Python, which may lack Tkinter or be out of range, or a free-threaded
  build, which trlc's cvc5 dependency has no wheels for. That is also why
  it is 3.13 and not 3.14: asked for 3.14, uv 0.14.0 takes a free-threaded
  3.14 if that is the one the machine has; 3.13 it takes only when `t` is
  asked for.
- **The README talks of Python versions, not of distributions**
  (`Getting_Started_Guide`). uv brings the Python, so the instructions are
  the same everywhere. Its commands are held to working on Debian, those for
  users by `Working_Instructions`, in the official Python images: `python:3.11` to `python:3.14`, whose Python has
  Tkinter and a Tk with Xft, for the install on the system's Python, one
  of them for the normal install and for the message on Debian's own
  Python without python3-tk, and `python:3.13-slim`, without libtk or
  fonts, for the messages on any other. Package names appear only with the known
  problems. The normal install was also tried on 2026-12-24 on Debian 12
  and 13, Ubuntu 22.04, 24.04 and 26.04, and Fedora 45, and worked on all
  once fonts were there; that isn't repeated.
- **Smooth text is prepared before the install, and never enforced**
  (`Smooth_Fonts`, `Run_Without_Xft`). uv keeps a 3.13 it already has, and one from before uv
  0.14.0 has a Tk without Xft. `uv python upgrade 3.13`, with uv 0.14.0 or
  newer, replaces such a build, downloads one if there is none, and
  otherwise changes nothing (each tried on 2026-12-24). A user who skips
  it, or whose uv is older, gets a trlc-gui that works, with jagged text;
  the one exception seen is uv's 3.13.5 on some machines, below.
  `uv tool install` runs none of trlc-gui's code, so the install itself
  can't check, and trlc-gui doesn't mention it when it starts.
- **The system's Python is the alternative**: the `python3` on the PATH,
  with `--no-managed-python --python "$(command -v python3)"` in place of
  the two options. It must have Tkinter, be of a version `Python_Project`
  names and not be free-threaded. The full path is needed: uv takes a plain
  `python3` as "any version 3", and may pick a `python3.14` in a directory
  that comes earlier on the PATH, as it did on Debian 13 on 2026-12-24.
  `--no-managed-python` says outright that no Python of uv's is wanted.
  `uv tool upgrade --reinstall` stays on the same path. The rest of the flow
  is the same.
- **The dependencies come from the package index, not from `uv.lock`.**
  `uv tool install` resolves within the ranges in `pyproject.toml`, as an
  install from PyPI does, so the user may get a newer trlc 4.x than the
  one the tests ran with. Holding the user to the lock would make the
  local install differ from the published one (`Local_Build_And_Install`).
- **Updating is its own command, with `--reinstall`.** The version is
  always the placeholder 0.0.0, so uv may keep the code it built
  before. `uv tool upgrade --reinstall trlc-gui` rebuilds it from the
  clone every time. Without `--reinstall`, `uv tool upgrade` picked up
  only the first pull, and later ones said "Nothing to upgrade"; running
  the install again kept the old code with uv 0.11 and updated with uv
  0.14. Checked with uv 0.11.0, 0.11.14 and 0.14.0 on 2026-12-18, three
  pulls each. `uv tool uninstall trlc-gui` removes it. Update and
  uninstall checked on 2026-12-18, and every merge since by
  `tests/system/test_local_install.py`, which runs this diagram's build,
  install, update and uninstall from a clone.
- **Known problems come from the install, a start, or a later upgrade of
  the distribution.** Each one
  the README lists has the error the user sees and the command that fixes
  it (`Known_Problems`). Each is seen, and its fix run, before the
  README lists it:
  - without fontconfig and a font, as on a bare WSL distribution, the
    install succeeds and the first start prints `Missing_Fonts_Hint`'s
    message; the fix is to install the fontconfig package, with no
    reinstall;
  - with a Python 3.13 that a uv older than 0.14.0 downloaded, the text is
    jagged, with no message, so the README describes what it looks like.
    With uv's 3.13.5, trlc-gui on some machines instead aborts at the
    start, with `[xcb] Unknown sequence number`, as any program with a text
    label does there; the same build works in a container. The fix
    for both is `uv python upgrade 3.13`, with uv 0.14.0 or newer, which
    replaces the build even when the version stays the same. The installed
    tool follows it, with no reinstall (seen on 2026-12-24);
  - without `--python`, on a free-threaded build, the install fails: no
    cvc5 wheel; the fix is the install command as given;
  - on the system's Python without Tkinter, the install succeeds and
    the first start prints `Missing_Tkinter_Hint`'s message; for Debian's
    Python the fix is `sudo apt install python3-tk`, with no reinstall;
  - on a distribution's own Python, a distribution upgrade replaces it under
    the tool, which fails with `No module named 'trlc_gui'` before any of
    its own code runs; the fix is the update command, which rebuilds the
    tool. uv's Python isn't touched by such an upgrade;
  - `trlc-gui` isn't on the PATH: `uv tool update-shell`, below;
  - no display, as over SSH: `cannot open a window`; the fix is in the
    environment, a desktop session or `ssh -X`, and then the flow starts
    trlc-gui again, without installing.

  After an install fix, the flow checks the install again.
- **A command that isn't on the PATH isn't a failed install.** uv puts
  tools in `~/.local/bin` and warns when that isn't on the PATH, as it
  did when this diagram was checked on 2026-12-18.

## 4. Set up a clone for development

Covers `Developer_Guide`: the use case *Set up a clone for development*,
which includes *Run checks locally*.

```mermaid
flowchart TD
    start((" ")):::initial --> tools("install the tools: uv, its Python 3.13, git,<br/>fontconfig, Xvfb (the xvfb package), Node.js with npm,<br/>and the roadmap CLI at the<br/>version roadmap.toml pins")
    tools --> clone("git clone the repository")
    clone --> m1{" "}
    m1 --> check("scripts/check: diagram 2")
    check --> status{"exit status?"}
    status -->|"[2]"| missing("install what it says is missing")
    missing --> m1
    status -->|"[1]"| broken("report it: master is meant<br/>to pass every check")
    broken --> e1(((" "))):::final
    status -->|"[0]"| ready("ready: work on a branch, and<br/>open a pull request")
    ready --> e0(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **Nothing guards the clone itself.** A commit made on the local master by
  mistake can't be pushed: GitHub refuses it (`Only_Gate_Changes_Master`).
- **Node.js is a tool too.** The roadmap CLI is an npm package: installed
  with `npm install -g`, or run through `npx` with the network
  (diagram 2).
- **A missing tool is found by the check itself.** scripts/check exits 2
  and names what is missing before running any step (diagram 2), so the
  README's tool list and the check can't disagree for long.
- **A fresh clone of master passes.** Every commit on master is meant to
  have passed the gate, so a failure here points at the machine or the
  instructions, not at the code, and is worth reporting.

## 6. Apply the GitHub settings

Covers `Repository_Settings` and the requirements whose settings it applies,
named in the table below: the use cases *Apply the repository settings* and
*Check the settings for differences*.
The owner runs `scripts/setup-github` by hand, once, and again when the
settings in it change, or to turn the ruleset on again after a repair
([`merge-gate.md`](merge-gate.md#5-settings)).

```mermaid
flowchart TD
    start((" ")):::initial --> can{"usage right, gh installed, and logged in<br/>as an admin of carby/trlc-gui?"}
    can -->|"[no]"| missing("say what is wrong")
    missing --> e2((("exit 2"))):::final
    can -->|"[yes]"| read("read the settings and<br/>compare them with the script's")
    read -->|"[request failed]"| rfail("name the request")
    rfail --> e2
    read --> diff{"any difference?"}
    diff -->|"[no]"| same("say that all settings match")
    same --> e0((("exit 0"))):::final
    diff -->|"[yes]"| name("name each setting that differs,<br/>with both values, and for a missing key<br/>the command that sets it")
    name --> mode{"--check?"}
    mode -->|"[yes]"| e1((("exit 1"))):::final
    mode -->|"[no]"| apply("change those that it can, the repository's first,<br/>printing each one once it is changed")
    apply -->|"[request failed]"| afail("name the request, and say that it<br/>may have taken effect: run the script again")
    afail --> e1
    apply --> again("read and compare again")
    again -->|"[request failed]"| afail
    again --> ok{"any difference?"}
    ok -->|"[no]"| e0
    ok -->|"[yes]"| left("name what is left")
    left --> e1

    classDef initial fill:#000,stroke:#000
    classDef final stroke-width:3px
```

- **Exit 2 means that nothing was changed**, as in `scripts/check`, where it
  means that nothing was checked. After a failure half-way, running the
  script again carries on from there, since it only changes what differs.
- **Exit 1 from `--check` means only that a setting differs.** Any failure of
  the script itself, while nothing is changed, is exit 2.
- **The script names the repository**, `carby/trlc-gui`. Left to work it out
  from the clone's remotes, `gh` could choose a fork.

The settings, which the script holds as data:

| Setting | Value | Why | Requirement |
|---|---|---|---|
| Merge methods | squash only | Each pull request becomes one commit on a linear master (`Linear_Master`) | `Pull_Request_Settings` |
| Ruleset `master`, on `refs/heads/master` | active; the merge gate's App, `carby-merge-gate` (ID 6410044), may always bypass it, and nobody else, the owner included | The gate merges as the App (`Only_Gate_Changes_Master`) | `Only_Gate_Changes_Master` |
| Its rules | no updates; no force push; no deletion; linear history | "No updates" refuses every change that isn't by an exception | `Only_Gate_Changes_Master` |
| Default branch | `master` | The ruleset and the README name it | `Only_Gate_Changes_Master` |
| Offer to update a pull request's branch | off | It merges master into the branch, and this project rebases instead (`Up_To_Date_Branch`, `Single_Commit_Branch`) | `Pull_Request_Settings` |
| Delete a branch when its pull request is merged | on | A squashed branch has nothing more to give | `Pull_Request_Settings` |
| Auto-merge | off | Only the gate merges, when the owner starts it | `Pull_Request_Settings` |
| Issues | on | The way in for users | `Issues_Only` |
| Wiki, projects | off | The documents and the roadmap are in the repository | `Issues_Only` |
| Dependabot | alerts on, and pull requests for security updates on | It opens one only when a dependency has a known vulnerability and a fix, and the pull request goes through review and the gate like any other. Pull requests for new versions are asked for in `.github/dependabot.yml`, for actions only | `Vulnerability_Handling` |
| Private vulnerability reports | on | A public issue would tell everyone first | `Vulnerability_Handling` |
| Secret scanning, with push protection | on | GitHub's default for a public repository, held on | `Vulnerability_Handling` |
| Workflows' token | read only, and can't approve pull requests | A workflow asks for what more it needs | `Restricted_Workflows` |
| Actions | only by full commit hash | A tag can be moved to other code. Dependabot gives no alerts for an action named by its hash, so `.github/dependabot.yml` asks for their new versions | `Restricted_Workflows` |
| Workflows on pull requests from forks | wait for approval, for everyone outside the project | They run code that nobody has read | `Restricted_Workflows` |
| Environment `gate` | only the branch `master` may use it: one policy of its own, and none for a tag | A workflow on another branch, or on a tag named `master`, doesn't get what is in it (`Gate_Isolation`) | `Protected_Keys` |
| Environments `testpypi` and `pypi` | the same policy as `gate` | Only a workflow on master gets a login to TestPyPI or PyPI ([`delivery.md`](delivery.md)) | `Protected_Keys` |
| Ruleset `versions`, for the tags `v*` | no new, moved or deleted tag, but with a deploy key | Only the delivery pipeline makes a version ([`delivery.md`](delivery.md#3-settings)) | `Protected_Releases` |
| Deploy key and secret `RELEASE_KEY` in `pypi` | exactly one, that can write, and the secret nowhere else; made by hand | The one login that can make a version's tag | `Protected_Keys` |
| Immutable releases | on | What users get from a GitHub release can't be replaced ([`delivery.md`](delivery.md)) | `Protected_Releases` |
| Secret `GATE_APP_KEY` in the environment `gate` | present, put there by the owner | The App's private key. The script can't set it: GitHub never gives a secret's value, and the key isn't in the repository | `Protected_Keys` |
| Secret `GATE_APP_KEY` in the repository itself | absent | Workflows on every branch could read it there, so a key that has been there has to be replaced. The script only reports it | `Protected_Keys` |

- **The ruleset is found by its name**, and made if there is none. Its
  state, branches, exceptions and list of rules have to match exactly, so an
  added exception is a difference. The parameters of a rule aren't compared,
  and changing the ruleset sends the rules without any.
- **The owner can still suspend the ruleset**, to repair master or the gate
  ([`merge-gate.md`](merge-gate.md#5-settings)). It stops mistakes, not an
  owner who means to pass the gate by.
- **The repository's settings are changed before the ruleset**, since
  GitHub's documentation wants squash or rebase merging allowed before
  linear history can be required.
- **The environment is made before its key can be put in it.** On a
  repository that has none, a run makes it, says that the key is missing and
  exits 1. The owner then sets the key with the command that the script
  gives, and `--check` finds no difference. Of the secret, only whether it
  exists is seen, not whether it is the right key.
- **Any other setting, and any other ruleset, is left alone.**
- **GitHub may turn on Dependabot's alerts a little after it says so.** Then
  the script can fail at the next setting or name one that is left, and
  running it again puts that right. It doesn't notice if GitHub has paused
  the security updates.
- **The merge gate doesn't run this check.** It needs the network and the
  owner's login, which `scripts/check` must not depend on
  (`Run_CI_Locally`).
- **GitHub requires no pull request, approval or check.** The gate does all
  of that, and the ruleset refuses every change that isn't by an
  exception.

## 7. Install trlc-gui from PyPI

Covers `Install_From_PyPI` and `Working_Instructions`: the use case *Install
trlc-gui from PyPI*.
README.md gives these commands. The tests run them with the built wheel in
PyPI's place.

```mermaid
flowchart TD
    start((" ")):::initial --> have("have a Python of a supported version<br/>with Tkinter, not free-threaded;<br/>and uv, for its commands")
    have --> where{"install where?"}
    where -->|"[an existing virtual<br/>environment, active]"| venv("pip install trlc-gui, if it has pip,<br/>or uv pip install trlc-gui")
    where -->|"[the system's Python, with no<br/>virtual environment active]"| tool("uv tool install --no-managed-python<br/>--python &quot;$(command -v python3)&quot; trlc-gui")
    venv --> m1{" "}
    tool --> m1
    m1 --> ok{"did it install?"}
    ok -->|"[no]"| other("choose a supported Python: make the<br/>environment again on it, or have<br/>uv tool install use it")
    other --> where
    ok -->|"[yes]"| path{"is trlc-gui on the PATH?"}
    path -->|"[no]"| shell("activate the environment, or run<br/>uv tool update-shell and<br/>open a new terminal")
    shell --> m2{" "}
    path -->|"[yes]"| m2
    m2 --> run("trlc-gui DIR")
    run --> started{"did its window open?"}
    started -->|"[yes]"| app("the application's<br/>activity diagram 1")
    started -->|"[no]"| fix("run the fix that the message or<br/>the README's known problems give")
    fix --> m2
    app --> later{"later?"}
    later -->|"[update]"| up("pip install --upgrade trlc-gui,<br/>uv pip install --upgrade trlc-gui, or<br/>uv tool upgrade trlc-gui")
    up --> m1
    later -->|"[uninstall]"| un("pip uninstall trlc-gui,<br/>uv pip uninstall trlc-gui, or<br/>uv tool uninstall trlc-gui")
    un --> e1(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **The user brings the Python, so no command names a version**
  (`Install_From_PyPI`, `Python_With_Tk`). It can be the distribution's, uv's
  or another; trlc-gui works the same on each.
- **uv tool install, not pip, on the system's Python.** Debian and Ubuntu
  refuse a plain `pip install` outside a virtual environment. The full path
  of `python3` is needed for the reason in diagram 3. With a virtual
  environment active, it would be that environment's Python.
- **An unsupported Python fails the install**, with an error that names trlc or
  cvc5 and not the Python to use, so the README has to list it.
- **A trlc-gui installed from a clone is uninstalled first.** Otherwise
  `uv tool install` reports success and keeps the clone's code.
- **Updating needs no `--reinstall`**, unlike from a clone, since each release
  has a version of its own. `uv tool upgrade` stays on the system's Python.
- **Tried on 2026-12-28** on Debian 13's Python 3.13.5, with uv 0.14.0 and two
  versions of the wheel in a directory: each of the three ways installed the
  first, updated to the second and uninstalled it. pip asks before it
  uninstalls, and neither pip nor uv pip removes trlc and its dependencies.
- **The tests stand in for PyPI with a directory of wheels**, given in the
  variables `UV_FIND_LINKS` and `PIP_FIND_LINKS`, so the commands run as they
  are here, but for pip's question. The dependencies come from the real index, which is searched
  as well, and the highest version wins. So the two wheels are built from a
  copy, with versions that no release will reach, 9999.0.N and 9999.1.N, and each
  test checks which one it got. N is new for each run: uv would install its
  cached copy of a wheel rebuilt with the same version. That the commands work from PyPI
  itself is seen after a release.

## Traceability

| Diagram | Requirements |
|---|---|
| 2. Run the check suite | `Python_With_Tk`, `Continuous_Integration`, `Skip_Unaffected_Tests`, `Run_CI_Locally`, `Requirements_Traceability`, `Code_Coverage` |
| 3. Install trlc-gui from a clone | `Local_Build_And_Install`, `Developer_Guide`, `Getting_Started_Guide`, `Known_Problems`, `Working_Instructions`, `Python_With_Tk`, `Missing_Fonts_Hint`, `Missing_Tkinter_Hint`, `Smooth_Fonts`, `Run_Without_Xft`, `Command_Line_Launch` |
| 4. Set up a clone for development | `Developer_Guide`, `Run_CI_Locally` |
| 6. Apply the GitHub settings | `Repository_Settings`, `Only_Gate_Changes_Master`, `Pull_Request_Settings`, `Protected_Keys`, `Protected_Releases`, `Restricted_Workflows`, `Vulnerability_Handling`, `Issues_Only` |
| 7. Install trlc-gui from PyPI | `Install_From_PyPI`, `Working_Instructions`, `Known_Problems`, `Python_With_Tk`, `Command_Line_Launch`, `Missing_Fonts_Hint`, `Missing_Tkinter_Hint` |

## Decisions made while drawing

| Question | Decision | Where |
|---|---|---|
| A check that can't run on this machine? | Exit 2 before any step, which isn't a failure of the commit. Found in the first architecture review. | Diagram 2 |
| Stop the suite at the first failure? | No. Every step runs, and the command fails if any did. | Diagram 2 |
| How is it known that a group of tests can be skipped? | By comparing with master's tip. The gate in each clone looked for an earlier passed run in stored notes, since it checked every commit of a branch. Now all that is on master has passed, so nothing has to be stored. | `Skip_Unaffected_Tests`, diagram 2 |
| Skip by default, or when asked? | When asked, with `--since`. The scripts and workflows that check a change ask for it, and know master's tip. A run by hand stays the full one. | `Skip_Unaffected_Tests`, diagram 2 |
| Install from the clone, or from a wheel built first? | From the clone: one command, and `uv tool install` builds the wheel with the same backend. `uv build` is its own branch, for packaging. | `Local_Build_And_Install`, diagram 3 |
| Which Python does the install command name? | uv's own 3.13, with `--managed-python --python 3.13`, since 2026-12-24: from uv 0.14.0 on its Tk has Xft, so users need no system package, on any distribution. For two days before, the distribution's `/usr/bin/python3`; now the system's Python is the alternative, with `--no-managed-python` and the full path of `python3`. Not 3.14, which uv can answer with a free-threaded build. | `Local_Build_And_Install`, `Python_With_Tk`, diagram 3 |
| What if the installed Python's Tk can't smooth text? | trlc-gui runs with jagged text and says nothing. The README has the user bring uv's Python up to date before the install, and lists the cure as a known problem. Until 2026-12-24 each start printed a message. | `Run_Without_Xft`, `Known_Problems`, diagram 3 |
| Which Python do the checks run on? | One known Python, uv's 3.13, which `.python-version` names, unless `scripts/check --python` names another, such as `/usr/bin/python3`. A user's can be any supported one. The hosted CI is to run them on each. | `Python_Project`, `Python_With_Tk`, diagram 2 |
| Where does the default Python to test come from? | From `.python-version`, in the commit under test. The script used to have the path in it too. The gate runs master's script on the branch's commits, so with the default in the script, no branch could change the project's Python and pass. | `Hosted_Merge_Gate`, `Python_With_Tk`, diagram 2 |
| Name another Python to test with an option, or an environment variable? | An option, `--python`. A variable left set in a shell would put the merge gate's run on another Python than the gate promises, which is why the script unsets `UV_PYTHON`. | Diagram 2 |
| An install error the README doesn't list? | Reported, with uv's output, rather than guessed at. Each one found becomes a known problem in the README. | `Known_Problems`, diagram 3 |
| Install with the dependencies in `uv.lock`, or from the index? | From the index, within `pyproject.toml`'s ranges, as an install from PyPI does; the lock holds the project's own environment. Found in the DevOps review: the diagram first claimed the user ran what the tests ran. | `Local_Build_And_Install`, diagram 3 |
| How does a user get newer code into an installed trlc-gui? | `git pull --ff-only`, then `uv tool upgrade --reinstall trlc-gui`. Running the install again keeps the old code with uv 0.11 while the version stays the same, found in the DevOps review; plain `uv tool upgrade` picks up only the first pull, found while writing the README. | `Local_Build_And_Install`, diagram 3 |
| Where do missing fonts, or a missing Tkinter, show? | At the first start, not the install, which succeeds without them. So the flow checks that the window opened, and trlc-gui itself says what to install. Found in the DevOps review, for Tkinter. | `Missing_Fonts_Hint`, `Missing_Tkinter_Hint`, `Known_Problems`, diagram 3 |
| Requirements with no test yet, because they aren't implemented? | Pending while their roadmap item is open, read from the item's "Implement and verify `<package>.<Name>`" line, where the package is `TRLC_GUI` or `TRLC_GUI_Process`. They must have a test, or a `verified_without_test` justification, once the item closes. Found while implementing: a strict report would have failed every merge. | Diagram 2 |
| Where is a requirement's reason for having no test recorded? | In a `verified_without_test` field on the requirement in TRLC. `# lobster-exclude:` can't do it: in a test it excuses the test from tracing, not a requirement. A requirement with tests can't have the field: LOBSTER would count it as covered even after its last test was gone. | Diagram 2 |
| Does the protection of the remote's master hold for the owner too? | Yes, force pushes and deletion included, since the hosted gate was seen to work on 2026-12-27. The plan had been to leave force pushes to the owner, but GitHub can't allow those alone. | `Only_Gate_Changes_Master`, diagram 6 |
| Set GitHub up by hand, or with a script? | A script, `scripts/setup-github`, so the settings are reviewed, can be applied again, and can be checked for changes made on the web page. | `Repository_Settings`, diagram 6 |
| How many approvals does GitHub ask for? | None: the gate asks for the owner's, and only its App changes master. GitHub lets nobody approve their own pull request, so a rule there would stop the owner's. On 2026-12-26, before the gate, it was one. | `Owner_Starts_Gate`, diagram 6 |
