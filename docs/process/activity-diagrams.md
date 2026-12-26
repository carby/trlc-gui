# Development process activity diagrams

These diagrams show the control flow of the use cases in
[`use-cases.md`](use-cases.md): how a merge into master is checked before it
lands, what the one check command does, how a new user installs trlc-gui and
a new developer sets up a clone, following `README.md`, how a clone's
master catches up with the remote's, and how the GitHub repository gets its
settings. They cover the requirements in
[`requirements/process.trlc`](../../requirements/process.trlc), the package
`TRLC_GUI_Process`. The application's own activity diagrams are in
[`../gui/activity-diagrams.md`](../gui/activity-diagrams.md).

For now there is no CI service, only a remote on GitHub that clones share
and that protects master (diagram 6), so git hooks in each clone run the
merge gate (test plan, section 7). The
notation is the same as in `../gui/activity-diagrams.md`:

| Symbol | Meaning |
|---|---|
| filled circle | start |
| circle in a circle | end of the activity |
| rounded box | action |
| diamond with a question | decision, with guards such as `[yes]` on the arrows |
| empty diamond | merge |
| box around a part | partition: a guarded region |

The hosted merge gate that is to replace diagrams 1 and 5 is designed in
[`merge-gate.md`](merge-gate.md).

## 1. Gate a commit or merge on master

Covers `Merge_Gate`, `Continuous_Integration`, `Test_Every_Master_Commit`,
`Rebase_Before_Merge`, `Update_From_Remote`, `Skip_Unaffected_Tests` and
`Skip_Tests_By_Group`.

The gate has two parts: the merge command, `scripts/merge`, and the git
hooks. A branch is merged with `scripts/merge <branch>`, on master. It
brings an out-of-date branch up to date before the hooks see the merge,
since a hook can't swap the commits of a merge already in progress
(`Rebase_Before_Merge`):

```mermaid
flowchart TD
    start((" ")):::initial --> ready{"on master, nothing in progress,<br/>no changes, and the argument<br/>names one branch?"}
    ready -->|"[no]"| no("refuse and say why")
    no --> end0(((" "))):::final
    ready -->|"[yes]"| upd{"could master be updated from<br/>the remote? [diagram 5]"}
    upd -->|"[yes]"| no
    upd -->|"[no]"| based{"master's tip an ancestor<br/>of the branch's tip?"}
    based -->|"[yes]"| m1{" "}
    based -->|"[no]"| onmaster{"the branch's tip already<br/>in master's history?"}
    onmaster -->|"[yes]"| uptodate("say: already up to date")
    uptodate --> end3(((" "))):::final
    onmaster -->|"[no]"| elsewhere{"the branch checked out, or being<br/>rebased, in another worktree?"}
    elsewhere -->|"[yes]"| no
    subgraph rebase ["Rebase the branch"]
        direction TB
        wt("create a clean worktree,<br/>detached at the branch's tip")
        wt --> rb("rebase it onto master's tip")
        rb --> conflict{"stopped on a conflict?"}
        conflict -->|"[no]"| move("move the branch to the rebased tip,<br/>only if it hasn't moved meanwhile")
    end
    elsewhere -->|"[no]"| wt
    conflict -->|"[yes]"| abort("abort the rebase: master and the<br/>branch are as they were; say how<br/>to rebase by hand")
    abort --> end1(((" "))):::final
    move --> nothing{"the rebased tip is<br/>master's tip?"}
    nothing -->|"[yes]"| none("say: every commit is already<br/>on master, nothing to merge")
    none --> end4(((" "))):::final
    nothing -->|"[no]"| m1
    m1 --> merge("git merge --no-ff &lt;branch&gt;:<br/>the gate below")
    merge --> end2(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

Then the gate itself.
The `prepare-commit-msg` hook runs this before every commit, including the
merge commit `git merge` makes and the one `git commit` makes to conclude a
merge that stopped on a conflict. A hook that exits non-zero stops the
commit or merge. `pre-merge-commit` and `pre-commit` looked like the obvious
hooks, but git runs `pre-merge-commit` before it writes `MERGE_HEAD`, so the
hook can't tell which commits are being merged, and `--no-verify` skips
both. `prepare-commit-msg` has neither problem.

```mermaid
flowchart TD
    start((" ")):::initial --> hook("prepare-commit-msg fires")
    hook --> branch{"on master?"}
    branch -->|"[no]"| allow0("allow: exit 0")
    allow0 --> end0(((" "))):::final
    branch -->|"[yes]"| merging{"a merge in progress?<br/>(MERGE_HEAD exists)"}
    merging -->|"[no]"| refuse("refuse: commit on a branch<br/>and merge it into master")
    refuse --> exit1a("exit 1")
    exit1a --> end1(((" "))):::final

    merging -->|"[yes]"| remote{"could master be updated from<br/>the remote? [diagram 5]"}
    remote -->|"[yes]"| refuse3("refuse: abort the merge and<br/>git pull --ff-only first")
    refuse3 --> exit1e("exit 1")
    exit1e --> end6(((" "))):::final
    remote -->|"[no]"| stale{"a head based on an older master?<br/>(master's tip not its ancestor)"}
    stale -->|"[yes]"| refuse2("refuse: abort the merge and<br/>merge with scripts/merge,<br/>which rebases first")
    refuse2 --> exit1d("exit 1")
    exit1d --> end5(((" "))):::final
    stale -->|"[no]"| list("list the commits the merge brings<br/>onto master (master..MERGE_HEAD),<br/>oldest first")
    list --> m1{" "}
    m1 --> more{"a commit left?"}
    more -->|"[yes]"| next("take the next one")
    next --> noted{"has a CI note for its tree,<br/>made with master's check command,<br/>and no CI_FULL?"}
    noted -->|"[yes]"| reuse("keep the note's result:<br/>an earlier fail still counts")
    reuse --> m1
    subgraph one ["Check one commit"]
        direction TB
        wt("create a clean, detached worktree<br/>at exactly that commit, with<br/>master's check command copied in")
        wt --> unaffected("for each group of tests, process and<br/>application, unless CI_FULL is set: look for<br/>its newest run with the same tests key")
        unaffected --> suite("run the check command in the worktree,<br/>giving it the keys of the groups whose<br/>newest run passed [diagram 2]")
        suite --> ran{"did it run to its end?<br/>(exit 0 or 1)"}
        ran -->|"[yes]"| note("record the result as a note on the commit:<br/>pass or fail, the failed steps, its tree,<br/>the platform, whose check command, the date,<br/>and, for each group of tests, its key and its<br/>result, or the commit it was run on")
        note --> rm("remove the worktree")
    end
    noted -->|"[no]"| wt
    rm --> m1
    ran -->|"[no]"| unchecked("refuse without a note: the machine lacks<br/>something, or the check was stopped;<br/>git commit runs the gate again")
    unchecked --> exit1c("exit 1")
    exit1c --> end4(((" "))):::final

    more -->|"[no]"| tree("write the index as a tree: the merge result")
    tree --> tmp("make a temporary commit of that tree,<br/>with parents master and MERGE_HEAD")
    tmp --> anyfail{"a brought-in commit failed?"}
    anyfail -->|"[yes]"| fail
    anyfail -->|"[no]"| ff{"could it have been a fast-forward?<br/>(one head, master its ancestor,<br/>the same tree as the head, the head's<br/>note says pass, by master's check command)"}
    ff -->|"[yes]"| take("take over the head's note,<br/>with a taken from: line;<br/>no run of the merge result")
    ff -->|"[no]"| wt2("check it as <i>Check one commit</i> does;<br/>refused without a note if it<br/>didn't run to its end")
    take --> m2{" "}
    wt2 --> m2
    m2 --> all{"the merge result passed?"}
    all -->|"[no]"| fail("refuse: print the failed commits<br/>and steps; the merge stays<br/>in progress")
    fail --> exit1b("exit 1")
    exit1b --> end2(((" "))):::final
    all -->|"[yes]"| keep("remember the passing tree<br/>and the merge's parents")
    keep --> allow("allow: exit 0")
    allow --> made("git creates the merge commit")
    made --> guard("reference-transaction hook:<br/>let master move to it, since it's the merge<br/>whose tree and parents just passed")
    guard --> post("post-merge or post-commit hook:<br/>record a pass note on the merge commit,<br/>whose tree and parents are the ones that passed")
    post --> end3(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **New changes reach master only by a merge.** A commit made directly on
  master is refused with a hint to use a branch. Merges into master never
  fast-forward
  (`branch.master.mergeOptions --no-ff`, set by `scripts/setup-hooks`), so
  every merge creates a merge commit and the hook runs. A merge that stops on a conflict is
  concluded with `git commit`, which runs the same hook, so it's gated
  through the same steps.
- **A master that can be updated from the remote is updated first**, by a
  fast-forward (`Update_From_Remote`, diagram 5). Any merge into it is
  refused until then, before any rebase or run.
- **A branch based on an older master is rebased first.** Its commits were
  checked against code master no longer has (`Rebase_Before_Merge`).
  `scripts/merge` rebases it onto master's tip in a clean, detached worktree
  of its own, so the developer's working tree stays out of it, and only
  then moves the branch to the rebased commits. The rebased commits are new
  commits with no CI notes, so the gate below runs each of them, and the
  merge is one that could have been a fast-forward, so the merge result
  takes over the tip's note instead of a run of its own. Git can copy a
  commit's notes onto its rebased copy (`notes.rewriteRef`); the rebase
  turns that off, and the gate ignores a note made with another master's
  check command, or for another tree, anyway, so a rebased commit always gets
  its own check. A rebase that
  stops on a conflict is aborted, leaving master and the branch as they
  were: the developer rebases by hand and merges again. The rebase doesn't
  use recorded resolutions (rerere), move other branches
  (`rebase.updateRefs`) or squash `fixup!` commits, whatever the clone's
  settings, flattens merge commits inside the branch, and drops a commit
  whose change is already on master. The branch only moves if it still
  points where the rebase started, and one checked out or being rebased in
  another worktree isn't moved. It is merged by its full ref name, so a tag
  with the same name can't be merged instead. Any other failure of the rebase
  is reported as such, not as a conflict. The clone's hooks run inside the
  rebase's worktree too, but HEAD is detached there, so the gate lets them
  through. A rebased
  commit that fails its run stops the merge with the branch already rebased;
  the old tip stays in the branch's reflog.
- **A merge that skipped the rebase is refused.** A plain `git merge`, or
  `git commit` concluding one, of a head that master's tip isn't an
  ancestor of is refused before any run, pointing at `scripts/merge`. Git
  only runs the hook when the merge commit is made, so after a conflict the
  refusal comes once the conflicts are resolved: use `scripts/merge` from the
  start. That
  covers a commit named instead of a branch, and an octopus merge with an
  out-of-date head, which have no single branch to move: they are rebased
  by hand first.
- **Every commit that lands is checked.** A merge brings the branch's own
  commits onto master too, so each one gets a check of its own in a clean worktree
  at exactly that commit, as `Test_Every_Master_Commit` asks. A commit that
  already has a note for its tree made with the current master's check command isn't
  run again, so retrying a merge only checks what's new. A note made with
  another master's check command, such as one git copied onto a rebased
  commit, or one written without a `check command:` line, is run again and
  replaced. A commit with a failed note can't be fixed, since commits don't
  change: the branch has to be rewritten without it before the merge can
  pass. If the failure wasn't the commit's fault, `CI_FULL=1` runs it again.
  Only exit status 1 is a failure: a check that was killed, or that this
  machine can't run, leaves no note, and any earlier one as it was.
- **Tests that would only repeat a passed run are skipped**
  (`Skip_Unaffected_Tests`), for each of two groups on its own
  (`Skip_Tests_By_Group`): the *process tests*, in `tests/process`, and the
  *application's tests*, all the others, with the coverage. The other checks
  still run. The check command gives each commit two *tests keys*, one a
  group: a hash of all that the group's tests depend on (diagram 2). The
  gate records both in the note. If a group was run on any commit with the
  same key and passed, the gate tells the check command so, and it skips
  that group. Most often that commit is the parent, but the gate needn't
  care: it searches the notes for the key. The two groups of one commit can
  have been run on two different commits.
- **Only a real run counts, and the newest one decides.** The note has two
  lines for each group, here for one that ran and one that was skipped:

  ```text
  process tests key: <key>
  process tests: pass, run at <time>
  application tests key: <key>
  application tests: taken over from <commit>
  ```

  The result is `pass` or `fail`, by what the check command's output shows;
  for the application's tests it is a pass only if the coverage passed too.
  The check command calls the steps `process-tests`, `application-tests` and
  `coverage`, so the names in the note's `failed:` line stay apart. It
  prints all results again at its end, and the gate goes by the last line
  for each step, so nothing a test prints can pass for a result.
  If the output shows neither, there is no result line. A commit that failed
  only another check, or only the other group, still has a passed run. Of
  the notes with the group's key and a run of its own, the gate takes the
  one with the latest time, and skips only if that is a pass. So a failure
  found later, for example by a forced run, isn't outweighed by an older
  pass. The time is the group's own, since a commit checked again can run
  one group and find its own earlier run of the other; it then keeps that
  run's line as it was. If no such note is found, or something fails, the
  group runs. If the hooks don't run from master, the gate counts nothing as
  recorded, so both run then too. A note from before the groups has neither
  line, so the first commit after this change runs in full.
- **`CI_FULL=1 scripts/merge <branch>` runs everything**, whatever the notes
  say, and records it. It works with the `git commit` that retries a merge
  too, and is also the way to run a commit with a failed note again: while
  the merge is still in progress, as `CI_FULL=1 git commit`. It is a
  variable because it can't skip anything. Left set in a shell, though, it
  would run a failing commit again at every retry until it happens to pass,
  so the gate prints that it is on. The gate
  reads it once and unsets it, and `CI_FROM_MASTER`, for the check command,
  or they would steer the tests of the gate itself.
- **A skip is easy to see.** For each commit and group the gate prints
  whether the tests are skipped, and on which commit they were run, or that
  no passed run has the key. The result line names the groups not run.
- **A note counts only for the files it was made for.** Each note has a
  `tree:` line, and the gate uses a note only if that is the tree of the
  commit it is on. With `notes.rewriteRef` set, `git rebase -i` after a
  stopped merge copies a note onto a commit the developer has just changed,
  and squashing two commits joins their notes. So a note must also have
  exactly one `result:` and one `tree:` line. One helper reads all notes. A
  note from before the `tree:` line existed counts for nothing.
- **The merge result is checked before it exists.** The merged files are in
  the index, not yet in a commit. A temporary commit with the same tree and
  parents is checked instead. The real merge commit has the same tree and
  parents, so the post hook moves the pass onto it as a note. Both are
  compared, not only the tree: a passing result left behind by an aborted
  commit would otherwise let through any merge with the same files.
- **A merge that could have been a fast-forward isn't run twice.** When the
  merge has one head, the commit at the tip of master is an ancestor of it,
  and the merge result has exactly the head's tree, the result holds the
  same code the head's own run checked. If the head's CI note says pass, the
  merge result isn't run again (`Merge_Gate`), and the merge commit gets the
  head's note with a `taken from: <commit>` line (`Test_Every_Master_Commit`),
  so the note shows it wasn't a run of its own. The decision comes after the
  brought-in commits are checked, so a head with no note yet is run there,
  once, and that run counts. Only a CI note made with the current master's
  check command counts: not a run by hand, and not a note from another check
  command, such as the branch's own when the hooks don't run from master. The
  tree is compared too, so a merge whose result was changed before its
  commit, with `git merge --no-commit`, is still run. The merge commit is
  still made (`--no-ff`), and the `reference-transaction` hook lets master
  move only to it.
- **A brought-in commit that failed stops the merge at once.** The merge
  result isn't run first, since the merge can't pass anyway.
- **A refused merge stays in progress.** The developer fixes the branch and
  merges again, or gives up with `git merge --abort`.
- **Master can't move any other way.** `prepare-commit-msg` only runs when
  a commit is made, so the `reference-transaction` hook guards the ref
  itself. Git runs it for every ref update, and it lets master move forward
  only to a merge commit whose first parent is master and whose tree
  `ci-gate` just passed, or to the remote's master (diagram 5). Any other
  fast-forward, by `git merge`, `git reset`, `git branch -f` or
  `git update-ref`, is refused. Moving master back to one of its own
  ancestors is allowed.
- **A refused move can leave files behind.** Git updates the index and the
  working tree before it moves the ref, so a refused fast-forward or reset
  leaves the other commit's files there. `git reset --merge` puts master's
  back and keeps changes that weren't staged, and the refusal says so.
- **The gate runs as committed on master.** A merge writes the branch's
  files into the working tree before any hook runs, so hooks read from the
  working tree would let a branch change the gate that checks it.
  `scripts/setup-hooks` points `core.hooksPath` at wrappers inside the git
  directory, which run `.githooks/` from master, and the gate puts master's
  `scripts/check` into each worktree before running it. A change to the gate
  or the check command takes effect once it is on master. Each note names the
  master whose check command ran.
- **What a local gate can't stop.** It catches mistakes, not someone set on
  getting round it. `--no-verify` skips neither hook, but:
  - a clone without `scripts/setup-hooks` has no hooks;
  - `git -c core.hooksPath= ...` turns them off for one command;
  - the notes aren't protected: a note written by hand with
    `git notes --ref=ci add`, with a `check command: master's, at <master>`
    line naming the current master and a `tree:` line naming the commit's
    tree, marks a commit as passed without a
    check, and the gate then reuses that note. On the head of a merge that
    could have been a fast-forward, it even skips the run of the merge
    result, so the code lands with no run at all. With a group's key and
    result too, it skips that group on every commit with that key;
  - the wrappers `scripts/setup-hooks` put in the git directory can be
    edited or replaced;
  - the remote runs no checks, and the gate guards only the local master:
    the owner can push a merge that was never checked, for example from
    another branch, a contributor with write access can merge an approved
    pull request on GitHub, and other clones then update to it;
  - a remote-tracking branch can be moved by hand, and master then
    fast-forwards to it.

  A note holds one key for each group. If a commit is checked again on another platform, an
  earlier failure there, under the old key, is no longer on record, and an
  older pass with that key counts again. The newest run is told by the clock. If it was ahead when a pass was
  noted, a failure found after it was put right looks older. And one failure
  isn't recorded: that of a merge result with a run of its own,
  since the commit it would be noted on is never made. A retry can then find
  an older pass with the same key and skip those tests. A merge with
  `scripts/merge` normally takes over the head's note and has no such run.

  A hosted merge gate closes these gaps later.
- The notes are kept under their own ref, `refs/notes/ci`, so they don't mix
  with other notes. `git log --notes=ci` shows them.

### The same scheme on GitHub Actions

The repository is on GitHub, and the gate is to follow. Skipping tests is
made to move with it:
what differs is only where the passed keys are kept.

| Part | Local merge gate | GitHub Actions |
|---|---|---|
| Make the keys | `scripts/check --tests-keys` | the same, in a step; a clone of depth 1 is enough |
| Find a passed run | search the notes for each key | `actions/cache/restore`, once for each key; only `cache-hit == 'true'` counts |
| Skip or run | `scripts/check --gate`, with `--tests-passed-for <key>` for each one found | the same |
| Record a pass | the commit's note | `actions/cache/save` for each group, only after a real run of it that passed, even if the other group failed: a small file naming the commit (of a pull request its head, not the temporary merge commit), shown in the job summary of a run that skips. The save and the restore must give the same `path`, one for each group. The save steps run even if the check step failed, and go by the result it printed for the group |
| Force a full run | `CI_FULL=1` | a manual start with an input for it, which deletes a group's entry if its tests fail |

- The job always starts, and skips inside `scripts/check`. A required
  workflow that a path filter skips stays pending and blocks the merge.
- The workflow also has to run on pushes to master. A pull request finds only
  the keys saved by its own earlier runs and on its base branch, and what it
  saves, no other branch finds. So each merge that changes what the tests
  depend on is run once more on master, and then a pull request that changes
  only `docs` skips. GitHub drops an entry unused for 7 days, which only
  costs a run.
- Each Python version is a job with its own platform line, so with its own
  key. The check that a merge requires is one last job, which always runs
  and fails unless every version passed: a job that is skipped because
  another failed counts as a success.
- With a merge queue, the workflow needs the `merge_group` trigger too.
- A new kernel on GitHub's machines gives new keys. Whether to leave it out
  of the line there can wait until it is seen to matter.
- Not settled here, but for the move itself:
  - how a hosted gate checks every commit of a branch
    (`Test_Every_Master_Commit`), since GitHub runs a pull request's merge
    result, not each commit;
  - whose check command runs. Here it is master's, but a pull request on
    GitHub runs its own `scripts/check` and workflow, so it can weaken its
    own check.

## 2. Run the check suite

Covers `Continuous_Integration`, `Run_CI_Locally`, `Requirements_Traceability`,
`Code_Coverage`, `Test_Every_Master_Commit`, `Skip_Unaffected_Tests`,
`Skip_Tests_By_Group` and `Python_With_Tk`. This is the one command.
Diagram 1 runs it in a worktree, and a developer runs it by hand in their
own working tree.

```mermaid
flowchart TD
    start((" ")):::initial --> plat("unset what steers uv or Python<br/>elsewhere; print the platform: kernel,<br/>distribution, WSL or not,<br/>and the Python and uv versions")
    plat --> env{"does this machine have uv, xvfb-run,<br/>fc-match, the pinned roadmap CLI, and the<br/>Python to test, of 3.11 to 3.14,<br/>with a Tk that smooths text?"}
    env -->|"[no]"| exit2("exit 2: nothing checked")
    exit2 --> d2(((" "))):::final
    env -->|"[yes]"| s1("trlc on requirements/")
    s1 --> s2("roadmap check, at the version<br/>roadmap.toml pins")
    s2 --> toldp{"told that the process tests<br/>passed for their key here?"}
    toldp -->|"[no]"| proc("run the process tests, under Xvfb; in the<br/>gate's worktree, with the paths that can't<br/>affect them moved aside meanwhile")
    toldp -->|"[yes: only the gate does]"| overp("say that they are taken over")
    proc --> back{"is the checkout as before,<br/>and every path back?"}
    back -->|"[yes]"| m2{" "}
    back -->|"[no: a test changed it]"| sum
    overp --> m2
    m2 --> tolda{"told that the application's tests<br/>passed for their key here?"}
    tolda -->|"[no]"| app("run the application's tests, under Xvfb<br/>and coverage; in the gate's worktree, with<br/>the paths that can't affect them<br/>moved aside meanwhile")
    tolda -->|"[yes: only the gate does]"| over("say that they and the<br/>coverage are taken over")
    app --> cov("coverage report: branch coverage<br/>of trlc_gui, fails below 98%")
    cov --> back2{"is the checkout as before,<br/>and every path back?"}
    back2 -->|"[yes]"| m1{" "}
    back2 -->|"[no]"| sum
    over --> m1
    m1 --> s4("build the LOBSTER report,<br/>which fails for a requirement<br/>with no test, no justification<br/>and no open roadmap item")
    s4 --> sum("print each step's result")
    sum --> ok{"did every step pass?"}
    ok -->|"[yes]"| exit0("exit 0")
    ok -->|"[no]"| exit1("exit 1")
    exit0 --> d0(((" "))):::final
    exit1 --> d1(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **Every step runs, even after one fails.** The result then lists every
  problem in the commit at once, and the note in diagram 1 can name each
  failed step. The command still fails if any step failed
  (`Continuous_Integration`).
- **Each group of tests has a list of what can't affect it**
  (`Skip_Tests_By_Group`):

  | `scripts/unread-by-process-tests` | `scripts/unread-by-application-tests` |
  |---|---|
  | `src/` | `scripts/` |
  | `tests/` | `.githooks/` |
  | `!tests/process/` | `tests/process/` |
  | `!tests/conftest.py` | `README.md` |
  | `roadmap/` | `roadmap/` |
  | `!roadmap/roadmap.toml` | |
  | `docs/`, `lobster/`, `requirements/`, `CLAUDE.md`, `LICENSE` | the same five |

  A line is a path from the top, with a trailing `/` for a folder. One with
  a `!` is something directly in a listed folder that can affect the group
  after all. What no list names, such as `pyproject.toml`, `uv.lock` or a
  new top-level folder, affects both groups. Something new in `tests/` counts as the
  application's.
- **`scripts/check --tests-keys` prints the two tests keys**, each after its
  group's name, and runs nothing (`Skip_Unaffected_Tests`). A key is a hash
  of:
  - the group's name, so that the two never have the same key;
  - the hashes git already has for each top-level file and folder, from `git
    ls-tree --full-tree HEAD`, without the paths on the group's list. Of a
    path left out, its name and kind stay, so that removing it gives another
    key, and so do its `!` entries, with their hashes. A folder that isn't
    listed but has a listed path in it, as `tests` has for the application,
    is given by its entries. A listed name that isn't the folder or plain
    file it should be, such as a symlink, stays in;
  - the group's list, since the application's key leaves `scripts` out;
  - the check command itself, which in the merge gate is master's;
  - the platform line, and which build of Python the tests run on, since
    two builds can have the same version.

  A file moved from `src` to a new folder, another Python, or another check
  command therefore gives two other keys. In the merge gate the check
  command is master's, so a commit that changes `scripts/check` still skips
  the application's tests: the new script runs them from the first commit
  checked after it has landed. An empty listing counts
  as an error. Without a readable list, nothing is left out of that group's
  key and nothing is moved aside below: both use the same list.
- **`scripts/check --tests-passed-for <key>` skips the group** whose key it
  works out to be that one itself, the application's with the coverage. It
  can be given twice, once for each group. A key that is neither's skips
  nothing, and without the option, as in a run by hand, everything runs. It
  is an option for the same reason as `--python` below: nothing left in a
  shell can skip the tests. The machine must have every tool even so, which
  keeps one rule for exit 2.
- **The lists are the commit's own, and each commit proves them.** The gate
  also gives `--gate`, which says that the worktree is the gate's own. The
  script then moves the paths on a group's list aside while that group runs,
  to a folder under `build/`, all but those with a `!`, and puts them back
  before the next step. Of a folder with `!` entries it moves only what git
  has in HEAD, since pytest makes a `tests/__pycache__` again. If moving
  them fails, it exits 2. If a test made something where a listed path was,
  the commit fails, what was moved stays under `build/`, and neither a later
  group, with its coverage, nor the traceability step runs: a run without
  some of the files could pass, and that pass would count later. The note
  then has no result for what didn't run. The same goes if a test changed
  any other file: the script compares what git says of the checkout before
  and after each group. If git can't say, it exits 2. A test that reads one, checks that it exists or
  starts a program that does fails in the commit that adds it, and so does a
  list with a path that a test needs. A branch that takes `docs` off a list
  gets keys that include `docs`. Only a read through git, such as `git show
  HEAD:docs/...` or in a clone a test makes, isn't seen.
- **The script moves its own folder aside** while the application's tests
  run. The shell has the file open and reads on from it, but nothing may be
  looked up in `scripts/` until it is back, so the whole list is read before
  the first path is moved. Otherwise the rest of it would seem empty, and
  nothing would say that those paths weren't moved.
- **The process tests run with `uv run --no-sync`.** `uv run` would build the
  project again once `src` is gone, and fail. pytest is run as a Python
  module, since uv would take any pytest on the PATH if the environment had
  none. The steps before have made the
  environment. They run without coverage, as they run none of the
  application's code.
- **A test that checks both sides is split in two.** The README has to have
  the headings that the application's messages name. As for its commands,
  `tests/conftest.py`, which affects both groups, says what they are: a
  process test holds `README.md` to it, and one of the application's tests
  holds the messages to it. The test that builds the wheel copies what the
  build needs, with a stand-in for `LICENSE`, and leaves `README.md` out as
  long as the package's metadata doesn't name it.
- **A test that reads a listed path passes by hand and fails in the gate**,
  since a run by hand never moves the developer's files. So when a group
  fails with `--gate`, the script says which paths were moved aside and why.
- **The platform line includes all that `uv --version` prints**, since the
  install tests run the uv on the PATH. It also names the processor
  architecture, which nothing else in the line does. What it leaves out, such as fonts, Xvfb and the
  package index, can break the tests of any commit, so a skip only puts off
  noticing it until the next full run.
- **A machine that can't run the checks isn't a failing commit.** If a
  tool the steps need is missing, the command exits 2 before any step, and
  the gate stops the merge without writing a note, so a retry after fixing
  the machine checks the commit afresh. A fail note written by mistake can
  be removed with `git notes --ref=ci remove <commit>`. The font tests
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
  and exits 2. So the merge gate, which runs master's script on a
  branch's commits, follows a branch that changes the file. The platform
  line gives the version, and the note in diagram 1 shows which one each
  commit was tested on.
- **Nothing in the shell steers the run.**
  scripts/check first unsets what would steer uv or Python elsewhere:
  `UV_PYTHON`, `UV_PYTHON_PREFERENCE`, `UV_MANAGED_PYTHON`,
  `UV_NO_MANAGED_PYTHON`, `UV_PROJECT_ENVIRONMENT`, `UV_NO_CONFIG`,
  `UV_NO_SYNC`, `UV_PROJECT`, `UV_WORKING_DIR`,
  `UV_NO_DEV`, `UV_NO_DEFAULT_GROUPS`, `UV_NO_GROUP`, `PYTHONHOME`,
  `PYTHONPATH`, `PYTEST_ADDOPTS` and `COVERAGE_RCFILE`. With one of them the tests could run on another Python or
  other code than the note says, or fail and blame the commit.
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
    shell can change it. The hooks never give it: the merge gate always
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
  tests run too, and a group that runs, runs in full
  (`Test_Every_Master_Commit`).
  Xvfb is used even where there is a display: on the developer's desktop,
  their clicks and typing would take the focus from the test windows.
- **Nothing here needs a CI service** (`Run_CI_Locally`). The hooks in
  diagram 1 and a developer at the terminal run the same command. Only a CI
  run, the gate's or a hosted one, may have it leave out a group of tests,
  or move paths aside. A later hosted merge gate would call this command too.
- **A requirement isn't required to have a test until its roadmap item
  closes** (`Requirements_Traceability`). The open item records that the
  requirement isn't implemented yet, so the report can be strict from the
  start without failing for the work still ahead. Closing the item without
  a test fails the next run.

## 3. Install trlc-gui from a clone

Covers `Local_Build_And_Install` and `Getting_Started_Guide`: the use case
*Install trlc-gui from a clone*, as the README walks a user through it.
Until trlc-gui is on PyPI, which waits for a hosted CI to publish it,
this is the only way to install it.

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
  packaging and for checking what PyPI will later get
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
  the same everywhere. Its commands are held to working on Debian, in the
  official Python images: `python:3.11` to `python:3.14`, whose Python has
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
  is the same. pip in a virtual environment gives the same install; that way
  waits for PyPI to be worth describing.
- **The dependencies come from the package index, not from `uv.lock`.**
  `uv tool install` resolves within the ranges in `pyproject.toml`, as an
  install from PyPI will, so the user may get a newer trlc 4.x than the
  one the tests ran with. Holding the user to the lock would make the
  local install differ from the published one (`Local_Build_And_Install`).
- **Updating is its own command, with `--reinstall`.** The version is
  fixed at 0.1.0 until releases begin, so uv may keep the code it built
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
  it (`Getting_Started_Guide`). Each is seen, and its fix run, before the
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
which includes *Turn on the merge gate* and *Run checks locally*.

```mermaid
flowchart TD
    start((" ")):::initial --> tools("install the tools: uv, its Python 3.13, git,<br/>fontconfig, Xvfb (the xvfb package), Node.js with npm,<br/>and the roadmap CLI at the<br/>version roadmap.toml pins")
    tools --> clone("git clone the repository")
    clone --> master{"is there a local<br/>master branch?"}
    master -->|"[no]"| sw("git switch master")
    sw --> m0{" "}
    master -->|"[yes]"| m0
    m0 --> hooks("scripts/setup-hooks:<br/>turn on the merge gate")
    hooks --> m1{" "}
    m1 --> check("scripts/check: diagram 2")
    check --> status{"exit status?"}
    status -->|"[2]"| missing("install what it says is missing")
    missing --> m1
    status -->|"[1]"| broken("report it: master is meant<br/>to pass every check")
    broken --> e1(((" "))):::final
    status -->|"[0]"| ready("ready: work on a branch,<br/>merge with scripts/merge<br/>(diagram 1)")
    ready --> e0(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **The merge gate is turned on before any work.** Git copies neither
  `core.hooksPath` nor `branch.master.mergeOptions` with a clone, so until
  `scripts/setup-hooks` runs, a commit on master isn't refused
  (`Merge_Gate`, `Developer_Guide`).
- **The gate needs a local master branch.** The hooks guard
  `refs/heads/master`, and without it they treat the clone as having
  nothing to protect and do nothing. A clone whose default branch is
  another one has no local master until `git switch master` makes it.
- **Node.js is a tool too.** The roadmap CLI is an npm package: installed
  with `npm install -g`, or run through `npx` with the network
  (diagram 2).
- **A missing tool is found by the check itself.** scripts/check exits 2
  and names what is missing before running any step (diagram 2), so the
  README's tool list and the check can't disagree for long.
- **A fresh clone of master passes.** Every commit on master is meant to
  have passed the gate, so a failure here points at the machine or the
  instructions, not at the code, and is worth reporting.

## 5. Update master from the remote

Covers `Update_From_Remote`. The developer runs `git pull --ff-only` on
master. Git does the work, and the `reference-transaction` hook decides
whether master may move:

```mermaid
flowchart TD
    start((" ")):::initial --> clean("commit or stash any changes")
    clean --> pull("git pull --ff-only, on master:<br/>git fetches the remote's master")
    pull --> has{"does the local master have<br/>commits the remote's lacks?"}
    has -->|"[no]"| behind{"is it behind?"}
    behind -->|"[no]"| utd("say: already up to date")
    utd --> e0(((" "))):::final
    subgraph hook ["reference-transaction hook"]
        direction TB
        same{"the new tip is the tip, as fetched,<br/>of the remote's master that<br/>the local master tracks?"}
        same -->|"[yes]"| merges{"are the commits master lacks on<br/>its first-parent line all merges?"}
    end
    behind -->|"[yes]"| files("git updates the index<br/>and the working tree")
    files --> same
    merges -->|"[yes]"| move("master moves to the remote's tip:<br/>no run, no merge commit, no CI note")
    move --> e1(((" "))):::final
    same -->|"[no]"| refuse("refuse: say how to make master<br/>track the remote's master")
    refuse --> reset2("git reset --merge<br/>puts master's files back")
    reset2 --> track("git branch -u &lt;remote&gt;/master master,<br/>then update again")
    track --> e2(((" "))):::final
    merges -->|"[no]"| direct("refuse: name the direct commits")
    direct --> reset("git reset --merge<br/>puts master's files back")
    reset --> gated("git merge --no-ff @{upstream}:<br/>the gate checks every commit [diagram 1]")
    gated --> passed{"passed?"}
    passed -->|"[yes]"| fixed("the owner runs git push:<br/>other clones can now update to it")
    fixed --> e3(((" "))):::final
    passed -->|"[no]"| repair("git merge --abort, then have the owner<br/>move the remote's master back, and bring<br/>the change in again on a branch")
    repair --> e6(((" "))):::final

    has -->|"[yes]"| only{"is it behind too?"}
    only -->|"[no]"| push("nothing to update: the owner<br/>runs git push when ready")
    push --> e4(((" "))):::final
    only -->|"[yes]"| stop("git stops, changing nothing:<br/>not possible to fast-forward")
    stop --> back("move master back to where they parted:<br/>git reset --keep $(git merge-base master @{upstream})")
    back --> again("git pull --ff-only, then scripts/merge<br/>each local branch again [diagram 1]")
    again --> e5(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **Only the remote's master counts.** The hook takes master's upstream
  setting, and requires it to be a branch named master on a remote. With a
  local branch or another remote branch as the upstream, unchecked work
  could otherwise be fast-forwarded into master. Only exactly the fetched
  tip is let through.
- **Only merges.** The gate leaves a merge commit for every change, so a
  direct commit on the remote's first-parent line skipped the gate. It gets
  in through a merge, which checks it. Once that merge is pushed, other
  clones can update to it: on its first-parent line they see only merges.
- **A direct commit that fails its run blocks every clone's update**, since
  no merge can leave it out. The remote's master has to be moved back, with a
  force push that only the owner can make (`Protected_Remote_Master`).
- **Master is updated before anything is merged into it.** While master
  could be updated, `scripts/merge` and `ci-gate` refuse a merge of any
  branch. A branch started from the remote's newer master would bring all
  of its commits through the gate again, and any other would make the two
  masters diverge. They use the same rule as the hook, from one helper, so
  a remote's master that can't be fast-forwarded to can still be merged.
  They go by what was last fetched, and don't fetch themselves. Until such
  a remote's master has been merged or repaired, other branches can still be
  merged; that makes the two masters diverge, but lets nothing unchecked
  in, and the way back is the one for a diverged master.
- **`--ff-only` is needed**, since `branch.master.mergeOptions --no-ff`
  makes a plain `git pull` try a merge. The gate refuses that before any
  run, and names the right command.
- **A diverged master is redone, not merged.** Its local merges were checked
  against a master that isn't the newest any more, so their branches are
  merged again, and `scripts/merge` rebases them (`Rebase_Before_Merge`).
  A branch that was deleted is brought back first, with
  `git branch <name> <merge commit>^2`.
- **A remote master that was moved back** makes the local one look ahead.
  `git fetch` says `(forced update)`. Pushing then would bring back what
  was withdrawn.
- **`git reset --merge` drops staged changes**, so changes are committed or
  stashed before the pull.
- **The CI notes stay in the clone that made them.** Git doesn't share
  `refs/notes/ci` by default, so `git log --notes=ci` shows no result for a
  commit that came from the remote.
- **The first update to this rule** is judged by the hooks on the clone's
  older master, which refuse it. That clone turns the hooks off for one
  command: `git -c core.hooksPath=/dev/null pull --ff-only`. That skips
  this rule too, so the README has the developer look for direct commits
  first.

## 6. Apply the GitHub settings

Covers `Protected_Remote_Master`, `Only_Gate_Changes_Master` and
`Repository_Settings`: the use cases *Apply the repository settings* and
*Check the settings for differences*.
The owner runs `scripts/setup-github` by hand, once, and again when the
settings in it change, or to turn the ruleset on again after a repair
([`merge-gate.md`](merge-gate.md#4-settings)).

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

| Setting | Value | Why |
|---|---|---|
| Merge methods | squash only | Each pull request becomes one commit on a linear master (`Linear_Master`) |
| Ruleset `master`, on `refs/heads/master` | active; the merge gate's App, `carby-merge-gate` (ID 6410044), and the admin role may always bypass it, and nobody else | The gate merges as the App (`Only_Gate_Changes_Master`). In a repository owned by a user, only the owner has the admin role, and is an exception until step 3 of [the changeover](merge-gate.md#5-the-changeover) |
| Its rules | no updates; no force push; no deletion; linear history | "No updates" refuses every change that isn't by an exception |
| Default branch | `master` | The ruleset and the README name it |
| Offer to update a pull request's branch | off | It merges master into the branch, and this project rebases instead (`Rebase_Before_Merge`) |
| Delete a branch when its pull request is merged | on | A squashed branch has nothing more to give |
| Auto-merge | off | Only the gate merges, when the owner starts it |
| Issues | on | The way in for users |
| Wiki, projects | off | The documents and the roadmap are in the repository |
| Dependabot | alerts on, and pull requests for security updates on | It opens one only when a dependency has a known vulnerability and a fix, and the pull request goes through review and the gate like any other. Pull requests for new versions are asked for in `.github/dependabot.yml`, for actions only |
| Private vulnerability reports | on | A public issue would tell everyone first |
| Secret scanning, with push protection | on | GitHub's default for a public repository, held on |
| Workflows' token | read only, and can't approve pull requests | A workflow asks for what more it needs |
| Actions | only by full commit hash | A tag can be moved to other code. Dependabot gives no alerts for an action named by its hash, so `.github/dependabot.yml` asks for their new versions |
| Workflows on pull requests from forks | wait for approval, for everyone outside the project | They run code that nobody has read |
| Environment `gate` | only the branch `master` may use it: one policy of its own, and none for a tag | A workflow on another branch, or on a tag named `master`, doesn't get what is in it (`Gate_Isolation`) |
| Secret `GATE_APP_KEY` in that environment | present, put there by the owner | The App's private key. The script can't set it: GitHub never gives a secret's value, and the key isn't in the repository |
| Secret `GATE_APP_KEY` in the repository itself | absent | Workflows on every branch could read it there, so a key that has been there has to be replaced. The script only reports it |

- **The ruleset is found by its name**, and made if there is none. Its
  state, branches, exceptions and list of rules have to match exactly, so an
  added exception is a difference, in whatever order GitHub gives them. The
  parameters of a rule aren't compared, and changing the ruleset sends the
  rules without any.
- **Until step 3 of the changeover the owner is an exception too**, beside
  the App, and can push to master past the gate. That step takes the owner
  out of the script's exceptions, and out of this table.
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

## Traceability

| Diagram | Requirements |
|---|---|
| 1. Gate a commit or merge on master | `Merge_Gate`, `Continuous_Integration`, `Test_Every_Master_Commit`, `Rebase_Before_Merge`, `Update_From_Remote`, `Skip_Unaffected_Tests`, `Skip_Tests_By_Group` |
| 2. Run the check suite | `Python_With_Tk`, `Continuous_Integration`, `Run_CI_Locally`, `Requirements_Traceability`, `Code_Coverage`, `Test_Every_Master_Commit`, `Skip_Unaffected_Tests`, `Skip_Tests_By_Group` |
| 3. Install trlc-gui from a clone | `Local_Build_And_Install`, `Getting_Started_Guide`, `Python_With_Tk`, `Missing_Fonts_Hint`, `Missing_Tkinter_Hint`, `Smooth_Fonts`, `Run_Without_Xft`, `Command_Line_Launch` |
| 4. Set up a clone for development | `Developer_Guide`, `Merge_Gate`, `Run_CI_Locally` |
| 5. Update master from the remote | `Update_From_Remote`, `Merge_Gate`, `Test_Every_Master_Commit` |
| 6. Apply the GitHub settings | `Repository_Settings`, `Protected_Remote_Master`, `Only_Gate_Changes_Master` |

## Decisions made while drawing

| Question | Decision | Where |
|---|---|---|
| Check before or after a commit lands on master? | Before. The run is a merge gate, and a failing merge doesn't complete. | `Merge_Gate`, diagram 1 |
| Commits made directly on master? | Refused. Work happens on branches and comes in through a merge. | `Merge_Gate`, diagram 1 |
| Fast-forward merges into master? | Turned off with `branch.master.mergeOptions --no-ff`, so every merge makes a merge commit and the gate runs. Only an update from the remote fast-forwards. | Diagrams 1 and 5 |
| Other ways to move master: a fast-forward, `git reset`, `git branch -f`, `git update-ref`? | Refused by a `reference-transaction` hook, unless master moves back to an ancestor or on to the remote's master. Found while implementing: `prepare-commit-msg` never sees them. | Diagrams 1 and 5 |
| Whose hooks and check command gate a merge? | Master's, extracted by `scripts/run-hook-from-master`. Found in the first architecture review: with `core.hooksPath=.githooks`, a branch that replaced both hooks merged a failing test unchecked. | Diagram 1 |
| How does a clone get the per-clone settings? | `scripts/setup-hooks` sets `core.hooksPath` and `branch.master.mergeOptions`. Git doesn't copy either with a clone. | Diagram 1 |
| A merge that stopped on a conflict? | Gated when `git commit` concludes it, by the same hook and steps. | Diagram 1 |
| What makes the remote's commits trusted? | They are on the remote's master as last fetched, which advanced only by merges. Rejected: trusting it whatever is on it, which lets a direct commit in unnoticed; and requiring a passing CI note on each commit, which needs `refs/notes/ci` pushed, fetched and merged between clones. | `Update_From_Remote`, diagram 5 |
| A command of its own for updating master? | No: the hook sees every ref update, so `git pull --ff-only` does it. Making a plain `git pull` work needs `pull.ff only`, which applies to every branch in the clone and breaks a pull that rebases. Found in the architecture review. | Diagram 5 |
| Merge a branch while master is behind the remote's? | Refused: update first. Refusing only a merge of the remote's tip itself missed a branch started from it, which brought every remote commit through the gate again. Found in the architecture review. | `Update_From_Remote`, diagrams 1 and 5 |
| Which hook runs the gate? | `prepare-commit-msg`. `pre-merge-commit` runs before `MERGE_HEAD` exists, and `--no-verify` skips it and `pre-commit`. Found while implementing. | Diagram 1 |
| Check the developer's working tree, or the commit? | The commit, in a clean detached worktree. The working tree can hold changes that aren't committed. | Diagram 1 |
| Check the branch's own commits, or only the merge result? | Both. Every commit that lands on master needs a check of its own (`Test_Every_Master_Commit`), though it may take over an earlier test result (`Skip_Unaffected_Tests`), and the merge can only pass if all of them passed. | Diagram 1 |
| How is the merge result checked before it's committed? | As a temporary commit of the index's tree with the same parents. The real merge commit gets the pass note afterwards. | Diagram 1 |
| Run the merge result when the merge could have been a fast-forward? | No, when the head's CI note says pass and the result has the head's tree: the merge commit takes over that note, with a `taken from:` line. A head with no note is run first, among the brought-in commits, and that run counts. | `Merge_Gate`, `Test_Every_Master_Commit`, diagram 1 |
| Skip on a head's note made with another check command? | No. The note's `check command:` line must name the current master, otherwise the merge result is run. A head based on master's tip is noted with that master's check command anyway, so this costs nothing in the normal flow, and a note from a branch's own check command or written by hand can't skip the run. Found in the architecture review. | `Merge_Gate`, diagram 1 |
| Bring an out-of-date branch up to date, or merge it as it is? | Rebase it onto master first (`Rebase_Before_Merge`), in `scripts/merge` rather than a hook: `prepare-commit-msg` runs inside a merge whose heads git already holds, so it can't swap in the rebased commits. The gate refuses an out-of-date head, so the rebase can't be skipped. | `Rebase_Before_Merge`, diagram 1 |
| Where does the rebase happen? | In a clean worktree detached at the branch's tip, so the developer's working tree isn't touched and a conflict leaves the branch as it was. | Diagram 1 |
| Merge a commit, or several branches at once, that are out of date? | Refused by the gate: there is no single branch to move. Rebase by hand, then merge. | Diagram 1 |
| Reuse a brought-in commit's note made with another master's check command? | No: the commit is run again. Such a note may have been copied by a rebase from the commit's pre-rebase original, which was checked against an older master. Found in the DevOps review of `Rebase_Before_Merge`. | `Rebase_Before_Merge`, diagram 1 |
| Which commits skip a group of tests? | One with the same key for the group as a passed run: most often because it changes only paths that the group doesn't read. The list names what is safe, so a new top-level folder means a full run. Rejected: working out which tests a change in `src` affects, where a mistake lets a broken commit through. | `Skip_Unaffected_Tests`, diagram 1 |
| Can a note land on a commit it wasn't made for? | Yes: `git rebase -i` after a stopped merge can copy it there, if the clone's git is set to copy notes. So each note names its tree, and counts only for that tree. Found in the architecture review; the gap was there before the tests could be skipped. | `Test_Every_Master_Commit`, diagram 1 |
| Compare the changed paths with the parent, or a key? | A key, made of git's own hashes of the top-level entries, and of the entries of `tests` and `roadmap` where a list needs them. It needs no care with moved files and merge commits, and it needs only the commit itself, so it works in a hosted CI, whose clones have neither the parent nor the notes. On the 265 commits so far it skips the same 124. | `Skip_Unaffected_Tests`, diagrams 1 and 2 |
| Whose list of safe paths? | The commit's own, which is part of its key. With master's list, a branch that took `docs` off it and added a test that reads `docs` could land broken: found in the CI review. | `Skip_Unaffected_Tests`, diagram 2 |
| What if a test starts reading a listed path? | It fails in the gate, where those paths are moved aside while the tests run. Rejected: an audit hook in the tests, which misses existence checks and other programs. Found in both reviews. | `Skip_Unaffected_Tests`, diagrams 1 and 2 |
| One key for all tests, or one a group? | One for the process tests and one for the application's, since 2026-12-25. Neither group reads what the other tests, and each is in a folder of its own. Of the 282 commits until then, 89 changed, apart from documents, only `src` and its tests, and 36 only what the process tests read. Rejected: a key for each test, or for each folder under `tests/`, which needs a reliable list for each and joined coverage results. | `Skip_Tests_By_Group`, diagrams 1 and 2 |
| One list of safe paths, or one a group? | One a group. In one file, each line would need to say which group it is for. The `!` lines keep the lists short, where naming every file in `tests/` would be forgotten for the next one. | `Skip_Tests_By_Group`, diagram 2 |
| Who makes the key? | `scripts/check`, which works the platform out anyway and is the one command that the local gate and a hosted CI share. | `Skip_Unaffected_Tests`, diagram 2 |
| Check old history? | No. Only the commits a merge brings onto master are checked. | Diagram 1 |
| A check that can't run on this machine? | Exit 2 before any step, and the gate records nothing and stops the merge. Found in the first architecture review: a missing tool was noted as the commit's failure, and the gate reuses notes. | Diagram 2 |
| Stop the suite at the first failure? | No. Every step runs, and the command fails if any did. | Diagram 2 |
| What if the gate is interrupted or killed? | Ctrl-C, TERM or a hang-up stop the merge at once, and the worktree and temporary files are removed. A check killed outright can leave a worktree registered; the next gate prunes it. Found in the first architecture review. | Diagram 1 |
| Where do the results go? | Git notes under `refs/notes/ci`. | Diagram 1 |
| Install from the clone, or from a wheel built first? | From the clone: one command, and `uv tool install` builds the wheel with the same backend. `uv build` is its own branch, for packaging. | `Local_Build_And_Install`, diagram 3 |
| Which Python does the install command name? | uv's own 3.13, with `--managed-python --python 3.13`, since 2026-12-24: from uv 0.14.0 on its Tk has Xft, so users need no system package, on any distribution. For two days before, the distribution's `/usr/bin/python3`; now the system's Python is the alternative, with `--no-managed-python` and the full path of `python3`. Not 3.14, which uv can answer with a free-threaded build. | `Local_Build_And_Install`, `Python_With_Tk`, diagram 3 |
| What if the installed Python's Tk can't smooth text? | trlc-gui runs with jagged text and says nothing. The README has the user bring uv's Python up to date before the install, and lists the cure as a known problem. Until 2026-12-24 each start printed a message. | `Run_Without_Xft`, `Getting_Started_Guide`, diagram 3 |
| Which Python do the checks run on? | The one users get: uv's 3.13, which `.python-version` names, unless `scripts/check --python` names another, such as `/usr/bin/python3` for the alternative install. A hosted CI is to run them on each. | `Python_Project`, `Python_With_Tk`, diagram 2 |
| Where does the default Python to test come from? | From `.python-version`, in the commit under test. The script used to have the path in it too. The gate runs master's script on the branch's commits, so with the default in the script, no branch could change the project's Python and pass. | `Merge_Gate`, `Python_With_Tk`, diagram 2 |
| Name another Python to test with an option, or an environment variable? | An option, `--python`. A variable left set in a shell would put the merge gate's run on another Python than the gate promises, which is why the script unsets `UV_PYTHON`. | Diagram 2 |
| An install error the README doesn't list? | Reported, with uv's output, rather than guessed at. Each one found becomes a known problem in the README. | `Getting_Started_Guide`, diagram 3 |
| Install with the dependencies in `uv.lock`, or from the index? | From the index, within `pyproject.toml`'s ranges, as an install from PyPI will; the lock holds the project's own environment. Found in the DevOps review: the diagram first claimed the user ran what the tests ran. | `Local_Build_And_Install`, diagram 3 |
| How does a user get newer code into an installed trlc-gui? | `git pull --ff-only`, then `uv tool upgrade --reinstall trlc-gui`. A plain `git pull` is refused in a clone with the merge gate on (diagram 5). Running the install again keeps the old code with uv 0.11 while the version stays 0.1.0, found in the DevOps review; plain `uv tool upgrade` picks up only the first pull, found while writing the README. | `Local_Build_And_Install`, diagram 3 |
| Where do missing fonts, or a missing Tkinter, show? | At the first start, not the install, which succeeds without them. So the flow checks that the window opened, and trlc-gui itself says what to install. Found in the DevOps review, for Tkinter. | `Missing_Fonts_Hint`, `Missing_Tkinter_Hint`, `Getting_Started_Guide`, diagram 3 |
| A clone with no local master branch? | `git switch master` before `scripts/setup-hooks`: without it the hooks do nothing. Found in the DevOps review. | `Developer_Guide`, diagram 4 |
| Turn on the merge gate before or after the first check? | Before: the check doesn't need it, but a commit made before it is on isn't refused on master. | `Developer_Guide`, diagram 4 |
| Does the gate make the developer wait? | Yes. A merge only completes once its checks have passed. | Diagram 1 |
| Requirements with no test yet, because they aren't implemented? | Pending while their roadmap item is open, read from the item's "Implement and verify `<package>.<Name>`" line, where the package is `TRLC_GUI` or `TRLC_GUI_Process`. They must have a test, or a `verified_without_test` justification, once the item closes. Found while implementing: a strict report would have failed every merge. | Diagram 2 |
| Where is a requirement's reason for having no test recorded? | In a `verified_without_test` field on the requirement in TRLC. `# lobster-exclude:` can't do it: in a test it excuses the test from tracing, not a requirement. | Diagram 2 |
| Does the protection of the remote's master hold for the owner too? | Not until the hosted gate has been seen to work: until then the owner is an exception beside the gate's App. Then nobody is, force pushes and deletion included ([`merge-gate.md`](merge-gate.md), part 5). Until 2026-12-27 the plan was to leave force pushes to the owner, but GitHub can't allow those alone. | `Only_Gate_Changes_Master`, diagram 6 |
| Set GitHub up by hand, or with a script? | A script, `scripts/setup-github`, so the settings are reviewed, can be applied again, and can be checked for changes made on the web page. | `Repository_Settings`, diagram 6 |
| How many approvals does GitHub ask for? | None: the gate asks for the owner's, and only its App changes master. GitHub lets nobody approve their own pull request, so a rule there would stop the owner's. On 2026-12-26, before the gate, it was one. | `Owner_Starts_Gate`, diagram 6 |
