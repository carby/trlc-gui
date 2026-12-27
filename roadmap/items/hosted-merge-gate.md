+++
id = "hosted-merge-gate"
title = "Run the merge gate on GitHub"
bucket = "now"
rank = 1
filed = 2026-12-26
gate = "the requirements named below are verified as the test plan says, on carby/trlc-gui where it needs GitHub; the requirements they replace are removed with their code; and `scripts/setup-github --check` finds no difference with master changed only by the gate"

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

What is wrong: GitHub protects master since 2026-12-26 (`github-repo-setup`, archived) but runs no checks. Its merge button would skip the gate, so the owner merges with `scripts/merge` on their own computer and pushes past the protection.

Why it matters: a local gate can be got round, by the ways that diagram 1 in `docs/process/activity-diagrams.md` lists; each merge keeps the developer's computer busy; and a contributor's code runs there, with the owner's files and logins.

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

Before the App is installed on carby/trlc-gui it gets a new key, the trial's key is revoked, and it loses the permission to write commit statuses, which the gate doesn't use.

Not part of it: the other Python versions (`test-every-python-version`, which builds on this) and publishing to PyPI (`packaging-requirements`).

Done when the gate is met and the diagrams in `docs/process/`, the test plan and `README.md` describe the hosted gate.
