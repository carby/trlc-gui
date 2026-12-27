+++
id = "delivery-pipeline"
title = "Release to PyPI and GitHub by itself after a merge"
bucket = "now"
rank = 2
filed = 2026-12-27
gate = "a pull request that asks for the wrong version is seen to fail its check; a merge that changes src/ is seen to give the same new version as a tag, on PyPI and as a GitHub release, and a merge that changes only documentation to give none"
depends_on = ["packaging-requirements"]
updated = 2026-12-27

[refs]
files = ["requirements/process.trlc", "docs/process/merge-gate.md", "scripts/setup-github", "pyproject.toml"]
+++

Have a pipeline on GitHub release a new version after each merge that changes what users install.

- Implement and verify `TRLC_GUI_Process.Delivery_Pipeline`
- Implement and verify `TRLC_GUI_Process.Release_On_Source_Change`
- Implement and verify `TRLC_GUI_Process.Semantic_Version`
- Implement and verify `TRLC_GUI_Process.Version_Request_Check`

Why it matters: trlc-gui can be installed only from a clone today, and nothing publishes it.

For the design to settle:
- **Where the version is kept.** The pipeline cannot commit a new version, since only the merge gate changes master (`Only_Gate_Changes_Master`). Suggested: the tag is the version, and the pipeline sets it in its own checkout before it builds, so pyproject.toml on master keeps a placeholder. An install from a clone then shows the placeholder.
- **How the check of the requested version sees what it needs.** The user decided on 2026-12-27 that a pull request asks with a line in its description, such as `Release: minor`, that a patch is the default, and that the check pipeline has to catch a wrong one. The check needs master to compare with, but `check-commit.yml` fetches only one commit, and `scripts/check` has to give the same answer by hand (`Run_CI_Locally`), also on a branch that isn't squashed yet.
- **How a pull request asks for 1.0.0.** The user decided on 2026-12-27 that before 1.0.0, what would be a major version is a minor one, and that 1.0.0 is the owner's choice, for a change that implements or removes a product requirement. Suggested: a line `Release: 1.0.0`.
- **How a failed delivery is completed**, at each step: tagged but not on PyPI, on PyPI but with no GitHub release, or only one of the two files uploaded.
- **The first version.** There is no release to compare with, so the first run releases. Suggested: 0.1.0.
- **The login.** Suggested: PyPI trusted publishing, so that no password is stored, from an environment that only master may use, in a job that builds nothing. `scripts/setup-github` then has to know the environment. The owner registers the publisher on PyPI by hand, which can be done before the first upload.
- **The trigger.** The gate merges as a GitHub App, whose merges should start a workflow on master, unlike those made with the token of a workflow. Not tried yet.

Approving a merge that changes `src/` then also approves publishing it, and a version on PyPI can be withdrawn but not replaced. `docs/process/roadmap-item-workflow.md` has to say so.

Publishing documentation and reports was only an example from the user on 2026-12-27, and is not part of this.

Done when the gate is met.
