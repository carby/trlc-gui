# The merge gate on GitHub

How a change gets from a branch to master: the two pipelines on GitHub, the
gate's decisions, which part of the version a change raises, who may do what,
and how the gate in each clone was retired. It covers the section "Hosted merge
gate" of [`requirements/process.trlc`](../../requirements/process.trlc), and
`Semantic_Version` and `Version_Override` as far as the gate goes. The notation
is that of [`activity-diagrams.md`](activity-diagrams.md).

## 1. From a branch to master

```mermaid
flowchart TD
    start((" ")):::initial --> push("the author runs scripts/squash-and-push, which squashes the branch,<br/>checks that commit and pushes it [section 7],<br/>and opens a pull request")
    push --> pipe("check pipeline: check<br/>the newest commit")
    pipe --> ok{"passed?"}
    ok -->|"[no]"| fix("the author fixes it")
    fix --> push
    ok -->|"[yes]"| look("the owner sees that it is one commit, reviews it,<br/>and approves it if it is someone else's")
    look --> gate("the owner starts the gate for that commit:<br/>scripts/merge &lt;number&gt; [diagram 2]")
    gate --> res{"result?"}
    res -->|"[merged]"| done(((" "))):::final
    res -->|"[refused: busy]"| wait("wait for the other merge")
    wait --> rebase("run scripts/squash-and-push again: one commit<br/>on the newest master, checked and force-pushed")
    res -->|"[refused: behind master]"| rebase
    res -->|"[refused: several commits]"| rebase
    rebase --> pipe
    res -->|"[failed]"| fix

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **A branch is squashed before it is pushed**, so each commit that gets to
  GitHub is checked, and its message is the pull request's title and
  description. Nothing stops a push of several commits, but the gate refuses
  the pull request (`Single_Commit_Branch`). `scripts/squash-and-push` does it all
  (`Squash_Before_Push`, section 7), also again after a review. By hand, amend
  the one commit and force-push it.
- **One definition of the checks.** `check-commit.yml` is a workflow that
  other workflows call: it checks out one commit, installs the tools and
  runs `scripts/check`, within a time limit. The check pipeline and the gate
  both call it, so they can't drift apart (`Check_Pipeline`,
  `Hosted_Merge_Gate`). The pipeline runs the `scripts/check` of the commit;
  the gate has master's copied over it first. Both fetch master's tip and give
  it as `--since`, so the tests that the change can't affect are skipped
  (`Skip_Unaffected_Tests`, [diagram 2](activity-diagrams.md#2-run-the-check-suite)).
  The pipeline fetches `refs/heads/master` of this repository, also for a fork.
  The gate fetches the commit that its run is from, which `admit` has seen to be
  master's tip. In a push that same variable, `github.sha`, is the pushed commit,
  which would be compared with itself, so the two callers each name theirs. A
  fork's branch from before 2026-12-29 can have a `scripts/check` that refuses
  the option: it has to be rebased onto master, which the gate asks for anyway. A check that is too costly for
  each push becomes another job in the gate. On GitHub the two are named
  `pull request check / run` and `gate check / run`. A pull request from this
  repository also gets a skipped `pull request check`, whose title in the list of
  runs says that there is nothing to do.
- **The check pipeline**, `check.yml`, runs on a push to any branch but
  master, and on a pull request from a fork, whose pushes happen elsewhere,
  on its newest commit rather than GitHub's trial merge. A new push stops
  the run for the commit before it. Pushes and pull requests are kept apart
  in this: a skipped run for the one was seen to stop the real run for the
  other.
- **`scripts/merge <number>`** shows the title, description and newest commit
  of the pull request, starts the gate for that commit, waits, and says how it
  went. It warns if the check pipeline hasn't passed for the commit: a pull
  request that breaks `scripts/check` or a workflow passes the gate, which uses
  master's, and would break the next one. It decides nothing: the gate
  runs the same checks again. It never starts the gate twice, and it goes by the
  pull request and the run, not by a comment alone: anyone can write one.

## 2. The gate

`gate.yml` is started by hand (`workflow_dispatch`) with the number of the
pull request and the commit. It has four jobs. The decisions are in a
script, `scripts/hosted-gate`, so that tests can cover them without GitHub.

| Job | Runs | Does |
|---|---|---|
| `admit` | always first | decides whether to go on, works out the part of the version, and remembers it with the title and description |
| `check` | if admitted | the checks, by `check-commit.yml` |
| `merge` | only if `check` passed and the run wasn't stopped | decides again, and merges |
| `report` | whatever happened | says how it went on the pull request |

```mermaid
flowchart TD
    start((" ")):::initial --> free{"started by the owner, on refs/heads/master,<br/>and not a re-run?"}
    free -->|"[no]"| refuse("admit nothing")
    free -->|"[yes]"| busy{"is an earlier gate run<br/>still going?"}
    busy -->|"[yes]"| refuse
    busy -->|"[no]"| admit{"may this commit be merged?<br/>[table below]"}
    admit -->|"[no]"| refuse
    admit -->|"[yes]"| part{"which part of the version<br/>does it raise? [section 3]"}
    part -->|"[a wrong Release line,<br/>or it can't be calculated]"| refuse
    part -->|"[major, minor or patch]"| note("remember the title, the description and the part,<br/>and say the part on the pull request")
    note --> check("run the checks on the commit,<br/>with master's scripts/check")
    check --> passed{"passed?"}
    passed -->|"[no, stopped or timed out]"| report
    passed -->|"[yes]"| again{"still the owner's first attempt,<br/>and may the commit still be merged?"}
    again -->|"[no]"| report
    again -->|"[yes]"| merge("have GitHub squash and merge that commit,<br/>with the title, description and part remembered")
    merge --> report("report: say on the pull request how it went,<br/>why, and what to do, with a link to the run")
    refuse --> report
    report --> e1(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

The commit may be merged if all of these hold (`Up_To_Date_Branch`,
`Single_Commit_Branch`, `Owner_Starts_Gate`, `Linear_Master`). They are
checked at the start, and again just before the merge:

| Condition | Told if not |
|---|---|
| The pull request is open, not a draft, and into master | what it is instead |
| The commit is its newest | review the new commit, and start again |
| Master's tip is the commit that this gate run is from, and the pull request contains it | rebase onto master as one commit, force-push, and start again |
| The pull request has one commit on top of master's tip | squash the branch into one commit, force-push, and start again; or, if it has none, that it changes nothing |
| The description isn't empty | write one: it becomes the commit message |
| Neither the title nor the description has a text that makes GitHub skip workflows, such as `[skip ci]` | take it out: nothing would be delivered, and nobody would see it |
| The owner opened the pull request and pushed the commit, or has approved that very commit | the owner has to approve it; or, for a pull request of the owner's that someone else pushed to, which GitHub doesn't let the owner approve, amend the commit and force-push it as the owner |

- **How many commits** is in the same answer from GitHub as whether the branch
  is behind: its comparison of master's tip with the commit. A merge of master
  into the branch counts as a commit too, and so does a change made on
  GitHub's web page, so a branch updated in those ways is refused.
- **GitHub still does a squash merge** of that one commit. It marks the pull
  request as merged and takes the title and the description as the message,
  which a merge that only moves master forward wouldn't.
- **Who pushed a commit** is in the repository's activity on GitHub, where
  the author in the commit itself can be anyone. If it isn't found there, as
  for a fork, the owner's approval is needed. What counts is the owner's
  latest review that approves or asks for changes.
- **One at a time without a lock** (`One_Merge_At_A_Time`). GitHub numbers
  the runs of a workflow. A run that finds an earlier one that isn't
  completed refuses, so of two that start together the first one goes on. A
  run that is stopped or dies is completed to GitHub, so nothing is left
  behind that blocks the next. Only runs from master, started by the owner,
  count: runs of a branch's own `gate.yml` are numbered in the same series.
- **The merging job also has a `concurrency` group**, so that two never
  merge at the same time, whatever the list of runs says. Alone, it would
  make a second attempt wait instead of refusing it.
- **No re-runs.** A re-run keeps its old number, and "Re-run failed jobs"
  was seen to skip `admit` and reuse its answer. So `merge` itself refuses
  any attempt but the first, and anyone but the owner.
- **`merge` has no condition of its own**, so GitHub doesn't start it after
  a failed check or a stop. A job that always runs was seen to go on after a
  run had been stopped, which is why merging and reporting are two jobs.
- **The gate needs no branch of its own** while branches behind master are
  refused: the pull request's newest commit has exactly the content that
  the squashed one gets. Seen in the trial of 2026-12-26: for a branch at
  master's tip the two had the same git tree, for one behind it not.
- **Nothing to roll back.** The merge is the gate's last change to the
  repository, and GitHub does it whole or not at all. Everything before it
  only reads, or writes comments.
- **A time limit on each job** ends a run that hangs. To GitHub that is the
  same as a stop, so the report says "stopped or timed out". If GitHub kills
  the report too, the pull request says nothing, but the next attempt works.
- **If GitHub doesn't answer the merge request**, the job looks at whether
  the pull request was merged before it calls that a failure.
- **GitHub makes the commit**: its author is who opened the pull request, and
  its message the title and the description, without the carriage returns
  that GitHub's web page puts in it, and last lines `Release: <part>` (section 3)
  and `Pull-request: #<number>`, beside any `Co-Authored-By`. The number leads to the pull request, and a
  comment there, made before the checks start, to the run.
- **A refusal isn't a failed run.** GitHub shows a gate run on master's
  commit, not the pull request's, so a refusal would mark a good commit as
  failed. Failed checks still do.

## 3. Which part of the version a change raises

`admit` works it out once the commit may be merged, and says it on the pull
request before the checks start, so the owner can still stop the run
(`Semantic_Version`, `Version_Override`).

```mermaid
flowchart TD
    start((" ")):::initial --> line{"Release lines in the title<br/>and the description?"}
    line -->|"[one not valid,<br/>or two that differ]"| no("refuse: say which lines are valid")
    line -->|"[major]"| own{"did the owner open the pull request and push the commit,<br/>and does the commit's own message ask for it too?"}
    own -->|"[no]"| no2("refuse: only the owner<br/>may ask for a major version")
    own -->|"[yes]"| asked("the part asked for")
    line -->|"[minor or patch]"| asked
    line -->|"[none]"| unsure{"is a product requirement gone<br/>that an open item names?"}
    unsure -->|"[yes]"| no3("refuse: ask for<br/>a Release line")
    unsure -->|"[no]"| gone{"is an implemented product requirement<br/>gone after the change?"}
    gone -->|"[yes]"| one{"is there a release<br/>1.0.0 or later?"}
    one -->|"[yes]"| major("major")
    one -->|"[no]"| minor("minor")
    gone -->|"[no]"| new{"does the change<br/>implement one?"}
    new -->|"[yes]"| minor
    new -->|"[no]"| patch("patch")

    classDef initial fill:#000,stroke:#000
```

- **A `Release` line** is a whole line, `Release: major`, `Release: minor` or
  `Release: patch`, in the title or the description. A line that starts with
  `Release:`, indented or in other letter case too, and isn't exactly one of these
  is refused, and quoted in the answer: a mistyped one would otherwise be passed
  over in silence. One function finds the lines, for the gate and later for the
  release, so the two can't disagree on what a line is.
- **A major version has to be asked for in the pushed commit too.** Anyone with
  write access can edit the description of the owner's pull request, but not what
  the owner pushed.
- **Implemented** means that the requirement is in `requirements/gui.trlc` and
  that no open roadmap item says to implement and verify it, the phrase that
  `scripts/traceability.py` looks for. "Before" is master's tip, "after" the pull
  request's commit.
- **Gone** means no longer in the file at all. An implemented requirement that an
  open item names again, as when it is to be reworked, isn't gone. It counts as
  implemented anew when that item closes. A renamed one is gone, and only the
  author can say that nothing was removed.
- **A requirement that is gone while an open item named it** may never have been
  implemented, or have been one to rework. The gate can't tell, so it asks the
  author for a `Release` line.
- **Nothing of the pull request is checked out.** The gate reads the
  requirements and the items of both commits as text, in one request to GitHub
  (`Gate_Isolation`). If GitHub doesn't give them whole, the gate fails. If the
  commit has no `requirements/gui.trlc`, it refuses and asks for a `Release`
  line, with which such a change can still be merged.
- **Whether 1.0.0 is out** is seen from the tags, `v1.0.0` and so on. There are
  none before the first release. Right after the merge that asks for 1.0.0 its
  tag isn't there yet, so a removal merged in those minutes would count as a
  minor. That can happen once, and the gate says "before 1.0.0", so the owner can
  see it.
- **What the owner is told** is the part, whether it was asked for or
  calculated, and the requirements that decided it. If it was asked for, the
  calculated part is told too, so that a `Release: patch` can't hide a removal.
  It is about the next release: a change that users don't install makes none by
  itself (`Release_On_Package_Change`).
- **The commit on master records the part.** If the message has no `Release`
  line, the gate adds the calculated one. So each commit has one, and the
  delivery pipeline only has to take the highest since the latest release: it
  raises what the owner was shown, even if the rules have changed since. A commit
  without one, as after a repair by hand, counts as a patch.

## 4. Who can do what

```mermaid
flowchart LR
    subgraph prcode [Runs code from the pull request]
        pipeline("check.yml")
        check("gate.yml, job check")
    end
    subgraph trusted [Runs only what is on master]
        admit("gate.yml, job admit")
        merge("gate.yml, job merge")
        report("gate.yml, job report")
    end
    env[("environment gate:<br/>the App's key")]
    master[("master")]
    pr[("the pull request")]

    pipeline -->|"token: read"| pr
    check -->|"token: read"| pr
    admit -->|"token: read, comment"| pr
    report -->|"token: comment"| pr
    env -->|"only for workflows on master"| merge
    merge ==>|"App: merge"| master
    check -.->|"passed or not"| merge
```

- **Only the App changes master.** `carby-merge-gate` is a GitHub App of the
  owner's, and the one exception in the ruleset (`Only_Gate_Changes_Master`).
  The token that every workflow gets is refused, whatever permissions a
  branch's workflow gives itself.
- **Its key is in the environment `gate`**, which only master may use. Only
  the step that signs in as the App gets it, in the job that merges, and
  that job checks out nothing from the pull request (`Gate_Isolation`). The
  App may write contents, pull requests and workflows, nothing else.
- **A merge isn't listed as a deployment.** GitHub lists each job with an
  environment as one, unless it says `deployment: false`. In the trial
  repository, a job on another branch and one on a tag named `master` were
  still refused the environment, and one on master got the key.
- **The job that runs the code of the pull request** has a token that can
  only read, and git isn't left with one. It takes `scripts/check` from
  master, and with it the list of what can't affect the tests, and works out
  what to skip before it runs any code of the pull request. The only thing used from it is whether it
  passed. No workflow uses a cache, also not the one that uv's action has on
  by default: what is cached from a gate run could be read by every later
  run. A process test holds the workflows to this.
- **Title, description and names from a pull request are data**: they reach
  a script through the environment or a file, never as part of a command.
- **Actions made by others** are pinned to a commit hash, which
  `scripts/setup-github` has GitHub demand. `dependabot.yml` asks for pull
  requests for new versions of actions only, once a month.
- **Master is always `refs/heads/master`** in full, since a tag can have the
  name master too.
- **Write access is a matter of trust.** Someone who has it can't change
  master, but a workflow on their own branch can comment under the same name
  as the gate, and stop the gate's runs. What is on master is the proof, not
  the comment.
- **What this doesn't stop**: tests weakened by the pull request, or code in
  it that fakes a pass, which is for the review to find; a title or
  description edited in the seconds between `scripts/merge` showing it and
  the gate reading it; and someone, or an agent, with the owner's login
  (`separate-agent-login` in the roadmap).

## 5. Settings

`scripts/setup-github` changes these from diagram 6 in
[`activity-diagrams.md`](activity-diagrams.md#6-apply-the-github-settings):

| Setting | From | To |
|---|---|---|
| Merge methods | merge commits only | squash only |
| Ruleset `master`: exceptions | the owner | the App, and nobody else |
| Its rules | pull request with approval, no force push, no deletion | no updates, no force push, no deletion, linear history |
| Environment `gate` | none | only the branch master may use it |

"No updates" refuses every change that isn't by an exception, so requiring
pull requests, approvals or checks in GitHub as well would add nothing: the
gate does all of that. The key itself is put there by hand, and the script
says if it is missing.

**To repair master or the gate**, the owner turns the ruleset off on the
web page, repairs, and runs `scripts/setup-github`, which turns it on
again.

## 6. The changeover

1. **The hosted gate was added** on 2026-12-27, through the gate in each
   clone, as the last merge commit.
2. **The gate in the clones was retired** by the first pull request through the
   hosted one: git hooks, their notes with results, the skipping of tests,
   and the old `scripts/merge <branch>`.
3. **The owner's way in was closed**: the owner is no exception in the ruleset
   any more. Before that, one pull request in carby/trlc-gui was seen to be
   refused as second, as behind master and for a failing test.

**Before a clone pulls the first squashed commit, its hooks have to be
turned off**, with the commands in step 7 of "For developers" in
[`README.md`](../../README.md#for-developers). They refuse that commit and
advise a merge and a push, which is wrong now. If they are still on once the
commit is in, they refuse every new commit and branch.

## 7. Squash, check and push a branch

`scripts/squash-and-push` takes a working branch to GitHub as one checked commit
(`Squash_Before_Push`). It is started on that branch, on the developer's own
computer.

```mermaid
flowchart TD
    start((" ")):::initial --> fit{"on a branch other than master, with all of<br/>the history, and nothing uncommitted?"}
    fit -->|"[no]"| stop("say why, and what to do.<br/>Nothing is pushed")
    fit -->|"[yes]"| ask("ask for master's tip and the branch's on GitHub,<br/>and fetch master")
    ask --> theirs{"does the branch on GitHub have a commit<br/>that is neither in the working branch<br/>nor made by this command?"}
    theirs -->|"[yes]"| stop
    theirs -->|"[no]"| msg{"is there a message<br/>that the gate would take?"}
    msg -->|"[no]"| stop
    msg -->|"[yes]"| shown{"was a commit shown with --no-push,<br/>and the branch or the message<br/>changed since?"}
    shown -->|"[yes, and this is without --no-push]"| stop
    shown -->|"[no, or --no-push again]"| squash{"merge the working branch with master,<br/>aside from the checkout: a conflict?"}
    squash -->|"[yes, or nothing changed]"| stop
    squash -->|"[no]"| known{"did a commit with this content, message<br/>and master's tip as parent pass before?"}
    known -->|"[yes: take that one]"| later
    known -->|"[no]"| made("make that commit, and show its message,<br/>the files it changes and where it is to go")
    made --> check("check it out in a temporary clone, run<br/>its scripts/check --since master's tip<br/>there, and remove the clone")
    check --> passed{"passed?"}
    passed -->|"[no]"| stop
    passed -->|"[yes]"| note("note that this commit passed")
    note --> later{"--no-push?"}
    later -->|"[yes]"| show("note that it was shown, and<br/>say how to push it later")
    later -->|"[no]"| moved{"has master moved<br/>on GitHub since?"}
    moved -->|"[yes]"| stop
    moved -->|"[no]"| push{"push the commit as the branch, only if the<br/>branch there is still as it was: pushed?"}
    push -->|"[no]"| stop
    push -->|"[yes]"| next("say what is next: open the pull request,<br/>or change its title and description with the message")
    show --> e1(((" "))):::final
    next --> e1
    stop --> e2(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

- **The working branch is only read.** The squash is a merge that git works out
  without a checkout (`git merge-tree`, git 2.38 or newer), so no file, index or
  branch changes, also not if it conflicts. To solve a conflict, merge or
  rebase onto master on the working branch, and run it again.
- **The commit that is checked is the one that is pushed.** The checks run in a
  clone in a temporary folder, which shares the repository's objects and runs
  no git hooks. What they leave there can't get into the commit, and the
  repository doesn't know of the clone. Uncommitted and untracked files stop
  the command, since they would be missing from the commit without anyone
  noticing. It can't notice files that git is told to overlook: those that are
  ignored, or marked `assume-unchanged` or `skip-worktree`.
- **The message** comes from `-F <file>`, or `-F -` for the command's input. If
  none is given, it is the one from the last time for this branch, or else that
  of the branch's only commit on top of master. If there is neither, the
  command stops and says to give one.
- **The message is checked first**, by the rules of the gate that it can break
  (section 2): it needs a title and a description, no text that makes GitHub
  skip workflows, and no wrong `Release` line. That takes no time, and the gate
  would refuse it minutes later.
- **`--no-push`** is for showing the commit to someone before it leaves the
  computer. The command without it then pushes that very commit, without
  checking it again. If only master has moved, it makes and checks a new
  commit of the same change. If the branch or the message has changed, it stops:
  nobody has seen that commit, so it takes another `--no-push` first. It stops
  too if `--no-push` has only failed so far.
- **What it remembers** is in git's own configuration of the branch, beside the remote
  it tracks: the message, the commit that passed, the one that was pushed, and
  which state of the branch and the message was shown. So it follows the branch when that is
  renamed, and goes when it is deleted. A failed check keeps the message.
- **Nobody else's work is overwritten.** The push replaces the branch on GitHub,
  so the command stops if the commit there is someone else's, such as a suggestion
  accepted on the web page. Merge it into the working branch, and run the
  command again. A push by someone else during the checks is refused by git
  itself (`--force-with-lease` with the commit that was seen, and never
  `--force`).
- **Where to**: master is fetched from the remote that the local master tracks.
  The branch goes to the remote that git is set to push it to, or else to the
  same one. From a fork that has to be set (`remote.pushDefault`), as
  `README.md` says. Both are shown before the checks start.
- **Git's settings and the caller's shell** don't change what it does: it clears the
  variables that point git at a repository, which an alias or a hook sets, and
  pushes the commit alone, no tags.
- **If it is stopped**, it stops the checks, and removes the clone. If it is
  killed outright (`kill -9`), the clone stays in the temporary folder, and the
  checks run to their end there. Nothing is pushed.
- **It uses git alone**, and no login to GitHub but the one that git pushes with. So
  it opens no pull request, and doesn't see whether there is one.
- **It is no gate.** Anyone can push without it. The check pipeline checks the
  commit again, and the merge gate decides.
- **Exit status**: 0 if it did what was asked, 1 if it stopped, 2 on wrong use
  or if this machine lacks what the checks need.

## Traceability

| Part | Requirements |
|---|---|
| 1. From a branch to master | `Check_Pipeline`, `Skip_Unaffected_Tests`, `Up_To_Date_Branch`, `Single_Commit_Branch`, `One_Merge_At_A_Time` |
| 2. The gate | `Hosted_Merge_Gate`, `One_Merge_At_A_Time`, `Up_To_Date_Branch`, `Single_Commit_Branch`, `Linear_Master`, `Owner_Starts_Gate` |
| 3. Which part of the version a change raises | `Semantic_Version`, `Version_Override`, `Gate_Isolation` |
| 4. Who can do what | `Gate_Isolation`, `Only_Gate_Changes_Master` |
| 5. Settings | `Only_Gate_Changes_Master`, `Pull_Request_Settings`, `Protected_Keys`, `Repository_Settings` |
| 7. Squash, check and push a branch | `Squash_Before_Push` |

## Decisions made while drawing

| Question | Decision |
|---|---|
| Who makes the commit on master? | GitHub's squash merge, asked for by the App. A commit pushed by the gate would leave the pull request unmerged on GitHub. |
| Keep a lock, or look at the other runs? | Look at the runs. A lock, such as a branch, is left behind by a run that dies, and then needs a rule for when it is stale. |
| Rebase in the gate? | Not now: `Up_To_Date_Branch`. When it does, it needs a branch of its own, and part 2 changes. |
| Squash a branch of several commits, or refuse it? | Refuse it. Then the one commit that was checked and reviewed is the one that is merged, and squashing before the push stays a habit. |
| Skip tests? | Those that the change can't affect, since 2026-12-29: master, which passed them, has the same of all that they read. At first none were, since the gate checks only one commit for each pull request, but waiting for them turned out to be most of the time that a change takes. |
| Start the gate with a command, a label or a comment? | A command. A label or a comment starts a workflow with text from others in it, and names no commit. |
| Record the calculated part, or calculate it again for the release? | Record it, as the line that an author can write too. Calculating again could give something else than the owner was shown. |
| Check now and push later? | Yes, with `--no-push`: the owner approves a change before it is pushed, and the checks take minutes. What is pushed later is the very commit that passed. |
| Check in a worktree, or in a clone? | In a clone that shares the objects. A worktree is registered in the repository, and stays so if the command is killed. |
| Open the pull request in the same command? | No. It would need a login to GitHub's API beside git's, and it is one command more, or a form on the web page. |
| Keep the squashed commit on a branch? | No. A second branch for each one has to be cleaned up, and is easily mistaken for the working branch. |
| Keep the name `scripts/merge`? | Yes. It is still how a change is merged, and agents and people know it. |

## What was tried

In `carby/gate-trial`, on 2026-12-26, besides what the roadmap item
lists: `scripts/check` passed on GitHub's Ubuntu machine as it is, in two
minutes; two gate runs started together each saw the other; and a check that
failed, one that ran too long and a run that was stopped were each reported.
Not tried, since it needs a second account: approvals, and an attempt by
someone else.
