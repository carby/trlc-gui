+++
id = "delivery-pipeline"
title = "Release to PyPI and GitHub by itself after a merge"
bucket = "now"
rank = 3
filed = 2026-12-27
gate = "a merge that changes src/ is seen to give the version that the merge gate showed as a tag, on PyPI and as a GitHub release, and a merge that changes only documentation to give none; each install command in README.md is seen to work from PyPI"
depends_on = ["packaging-requirements", "pypi-package"]
updated = 2026-12-28

[refs]
files = ["requirements/process.trlc", "docs/process/merge-gate.md", "scripts/setup-github", "pyproject.toml", "README.md"]
+++

Have a pipeline on GitHub release a new version after each merge that changes what users install.

- Implement and verify `TRLC_GUI_Process.Delivery_Pipeline`
- Implement and verify `TRLC_GUI_Process.Release_On_Source_Change`
- Implement and verify `TRLC_GUI_Process.Semantic_Version`
- Implement and verify `TRLC_GUI_Process.Version_Override`

These requirements changed on 2026-12-28 and are ahead of what is built:
- **`Getting_Started_Guide`:** README.md, and `tests/process/test_readme.py` with it, still gives the install from a clone on uv's Python 3.13. It switches to the commands of `Install_From_PyPI` in the pull request that turns the pipeline on, and the install from a clone moves to its part for developers (`Developer_Guide`).
- **`docs/process/activity-diagrams.md`**: diagram 7 becomes the users' way to install, and diagram 3, whose notes still call uv's Python 3.13 the normal install, the developers'.

Why it matters: trlc-gui can be installed only from a clone today, and nothing publishes it.

For the design to settle:
- **Where the version is kept.** The pipeline cannot commit a new version, since only the merge gate changes master (`Only_Gate_Changes_Master`). Suggested: the tag is the version, and the pipeline sets it in its own checkout before it builds, so pyproject.toml on master keeps a placeholder. An install from a clone then shows the placeholder.
- **How the gate calculates the version.** It has to know which product requirements are implemented before and after the change, as `scripts/traceability.py` does from the open roadmap items. It may read files from the pull request, but not run any of its code (`Gate_Isolation`).
- **How a release learns what each merged change raises**, when several are delivered together: the pipeline can read `Release:` lines in the commit messages on master, but the parts that the gate calculated have to be recorded somewhere, or calculated again.
- **How a failed delivery is completed**, at each step: tagged but not on PyPI, on PyPI but with no GitHub release, or only one of the two files uploaded.
- **The first version is 0.1.0**, decided by the user on 2026-12-28. There is no release to compare with, so the first run releases.
- **The login.** Suggested: PyPI trusted publishing, so that no password is stored, from an environment that only master may use, in a job that builds nothing. `scripts/setup-github` then has to know the environment. The owner registers the publisher on PyPI by hand, which can be done before the first upload.
- **The trigger.** The gate merges as a GitHub App, whose merges should start a workflow on master, unlike those made with the token of a workflow. Not tried yet.

Approving a merge that changes `src/` then also approves publishing it, and a version on PyPI can be withdrawn but not replaced. `docs/process/roadmap-item-workflow.md` has to say so.

Publishing documentation and reports was only an example from the user on 2026-12-27, and is not part of this.

Done when the gate is met.
