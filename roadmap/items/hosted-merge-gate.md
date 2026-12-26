+++
id = "hosted-merge-gate"
title = "Run the merge gate on GitHub"
bucket = "now"
rank = 1
filed = 2026-12-26
gate = "the requirements named below are verified as the test plan says, on carby/trlc-gui where it needs GitHub; the requirements they replace are removed with their code; and `scripts/setup-github --check` finds no difference with master changed only by the gate"

[refs]
files = ["requirements/process.trlc", "docs/process/activity-diagrams.md", "docs/process/use-cases.md", "docs/test-plan.md", "scripts/check", "scripts/setup-github", "README.md"]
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

To decide in the design:
- **Whether the gate makes a branch of its own.** It isn't needed while old branches are refused, as long as the gate leaves everything as it was after a failure. It becomes useful with gate-side rebasing, and in a merge queue.
- **How master advances**: GitHub's own squash merge, asked for by a GitHub App of the project's own, as tried below.
- **How one at a time is kept**, also after a run that was stopped half-way. GitHub's own setting for it makes a second run wait instead of refusing it.
- **What `scripts/setup-github` changes**: squash merges only, a linear history, the gate's check required, no approval required by GitHub itself.
- **The order of the change**: the last merge through the local gate brings in the hosted one, and the local one is removed after the hosted one is seen to work. The hooks refuse an update of master to a squashed commit (`Update_From_Remote`), also the one that removes them, so each clone has to turn them off first; `README.md` has to say so.
- **How actions stay up to date.** They have to be pinned to a commit hash, and Dependabot gives no alerts for those, so perhaps its pull requests for new versions, for GitHub Actions only.

**Tried on 2026-12-26** in a throwaway repository of the owner's, `carby/gate-trial`, with the App `carby-merge-gate` (ID 6410044; contents, pull requests, commit statuses and workflows: write):
- A ruleset whose only exception is the App, with the rules `update`, `deletion`, `non_fast_forward` and `required_linear_history`, refused the owner's push, force push, change through the API and merge button. Deleting master was refused too, as it is the default branch.
- The App merged two pull requests with the merge API, method `squash`, giving title, message and expected commit. Each became one commit with one parent, with the author of the pull request as author, GitHub as committer and a valid signature, and GitHub marked the pull request as merged. One of them changed a workflow, which needs the workflows permission.
- **The merge API accepted a branch that was behind master**, so the gate has to check that itself.
- The key of the App is a secret of an environment that only master may use. A workflow on another branch didn't get it, and its own token, with contents: write, was refused by the ruleset.
- Not tried: a second account, two attempts at once, and a run that is stopped.

Before the App is installed on carby/trlc-gui it gets a new key, and the trial's key is revoked.

Not part of it: the other Python versions (`test-every-python-version`, which builds on this) and publishing to PyPI (`packaging-requirements`).

Done when the gate is met and the diagrams in `docs/process/`, the test plan and `README.md` describe the hosted gate.
