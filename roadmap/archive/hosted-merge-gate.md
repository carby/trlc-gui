+++
id = "hosted-merge-gate"
title = "Run the merge gate on GitHub"
filed = 2026-12-26
gate = "the requirements named below are verified as the test plan says, on carby/trlc-gui where it needs GitHub; the requirements they replace are removed with their code; and `scripts/setup-github --check` finds no difference with master changed only by the gate"
closed = 2026-12-28
outcome = "shipped"
shipped_as = "pull requests 1 and 3 to 7"

[refs]
files = ["requirements/process.trlc", "docs/process/activity-diagrams.md", "docs/process/use-cases.md", "docs/process/merge-gate.md", "docs/test-plan.md", "scripts/check", "scripts/setup-github", "README.md"]
+++

Run the merge gate in GitHub Actions, one pull request at a time, squash each into one commit on a linear master, and take the gate out of the clones.

- Implement and verify `TRLC_GUI_Process.Check_Pipeline`
- Implement and verify `TRLC_GUI_Process.Hosted_Merge_Gate`
- Implement and verify `TRLC_GUI_Process.One_Merge_At_A_Time`
- Implement and verify `TRLC_GUI_Process.Up_To_Date_Branch`
- Implement and verify `TRLC_GUI_Process.Linear_Master`
- Implement and verify `TRLC_GUI_Process.Owner_Starts_Gate`
- Implement and verify `TRLC_GUI_Process.Gate_Isolation`
- Implement and verify `TRLC_GUI_Process.Only_Gate_Changes_Master`

What was wrong: GitHub protected master since 2026-12-26 (`github-repo-setup`, archived) but ran no checks. Its merge button would have skipped the gate, so the owner merged with `scripts/merge` on their own computer and pushed past the protection.

Why it mattered: a local gate can be got round; each merge kept the developer's computer busy; and a contributor's code ran there, with the owner's files and logins.

Decided by the user on 2026-12-26:
- **Two pipelines with the same checks**: one on each push, for the newest commit, and the gate, which may add checks that are too costly for the first.
- **One merge at a time, no queue.** The gate refuses a second attempt, and a branch that isn't based on the newest master.
- **Squashed commits and a linear master**, with the pull request's title and description as the message.
- **The owner starts the gate**, and approves the pull requests of others. Once the gate has proved itself, all the owner's own changes to master are refused too, force pushes and deletion included. To repair master or the gate, the owner suspends the rule and restores it with `scripts/setup-github`.
- **Replaced, and removed with their code**: `Test_Every_Master_Commit`, `Merge_Gate`, `Skip_Unaffected_Tests`, `Skip_Tests_By_Group`, `Rebase_Before_Merge`, `Update_From_Remote` and `Protected_Remote_Master`. That is `scripts/merge`, the hooks, the CI notes, the tests keys and their tests. `scripts/check` stays. `Continuous_Integration`, `Run_CI_Locally`, `Code_Coverage`, `Repository_Settings` and `Developer_Guide` refer to these or to the local gate, and change at the same time.

**If pull requests become more frequent**, the gate has to change, in two steps, neither part of this item: first it rebases branches itself and accepts those based on an older master, so that it runs continuously without anyone trying again; then, far off, a proper merge queue.

The design is in `docs/process/merge-gate.md`, with the order of the changeover.

**Tried on 2026-12-26** in a throwaway repository of the owner's, `carby/gate-trial`, with the App `carby-merge-gate` (ID 6410044; contents, pull requests, commit statuses and workflows: write):
- A ruleset whose only exception is the App, with the rules `update`, `deletion`, `non_fast_forward` and `required_linear_history`, refused the owner's push, force push, change through the API and merge button. Deleting master was refused too, as it is the default branch.
- The App merged two pull requests with the merge API, method `squash`, giving title, message and expected commit. Each became one commit with one parent, with the author of the pull request as author, GitHub as committer and a valid signature, and GitHub marked the pull request as merged. One of them changed a workflow, which needs the workflows permission.
- **The merge API accepted a branch that was behind master**, so the gate has to check that itself.
- The key of the App is a secret of an environment that only master may use. A workflow on another branch didn't get it, and its own token, with contents: write, was refused by the ruleset.
- Not tried: a second account, two attempts at once, and a run that is stopped.

**Rehearsed on 2026-12-27** in `carby/gate-trial`, with this item's code and only the repository's name changed:
- `scripts/setup-github`, from the settings that carby/trlc-gui had then: GitHub took every change, and `--check` found no difference.
- Refused, each with its reason on the pull request: the second of two gates started together, an empty description, and a branch behind master.
- Not merged: a pull request with a failing test that also replaced `scripts/check` with one that always passes; a run stopped during the checks, one stopped after them, and one past its time limit. A re-run of failed jobs did nothing. The next attempt always worked.
- Merged: a pull request with quotes, commands and line endings in its title and description, which reached the commit message as plain text; and one that changed a workflow, and whose test found no login and couldn't push.
- A gate started by a workflow on another branch was refused: GitHub names `github-actions[bot]` as who started it.
- Not seen: a pull request that changes `gate.yml` itself, though GitHub runs master's; and what needs a second account, which is approvals and a start by someone else.

**Seen in carby/trlc-gui on 2026-12-27**, after the App was installed there with a new key and without the permission to write commit statuses:
- The gate merged pull request 1, which retired the gate in the clones.
- It refused pull request 2 while it was busy with 1, and as behind master once 1 was merged. Rebased, its failing test kept it from being merged. It was closed.

Left before this item closes, once the owner is no exception any more and `scripts/setup-github --check` finds no difference in carby/trlc-gui: a push, a force push and GitHub's merge button are seen to be refused for the owner, and turning the ruleset off and on again as `README.md` says is seen to work.

Not part of it: the other Python versions (`test-every-python-version`, which builds on this) and publishing to PyPI (`delivery-pipeline`).

Done when the gate is met and the diagrams in `docs/process/`, the test plan and `README.md` describe the hosted gate.

**2026-12-28: shipped in pull requests 1 and 3 to 7.** What was left was seen in carby/trlc-gui on 2026-12-27, once the owner was no exception any more. GitHub's own record of the ruleset has all of these refusals:
- **Refused for the owner**: a push to master, a force push, and GitHub's own merge of pull request 7, which was asked for through the API rather than with the button on the page.
- **The ruleset turned off and on again**: turned off through the API, turned on by `scripts/setup-github`, after which `--check` found no difference and a push was refused again.
- **Several commits**: in `carby/gate-trial`, a pull request of two commits was refused before any check ran (`Single_Commit_Branch`).

On 2026-12-28 `scripts/setup-github --check` finds no difference, and pull requests 8 to 17 have been merged by the gate. Still not seen, since it needs a second account: an approval of someone else's pull request, and a start by someone else. Unit tests cover both.
