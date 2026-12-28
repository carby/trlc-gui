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

Have a pipeline on GitHub, `delivery.yml`, bring external services up to date after each merge. Its first delivery is a new version on PyPI and GitHub when a merge changes what users install.

Agreed with the user on 2026-12-28, in three pull requests:
1. **Trial**: `delivery.yml`, started by hand, builds the package with a trial version, such as 0.1.0.dev1, and uploads it to TestPyPI. That shows the login and the project's page to work.
2. **Versions**: the gate calculates the version and shows it, with the override.
3. **Going live**: each merge that changes the package makes a release, and README.md switches to the commands of `Install_From_PyPI`. Merging this one publishes 0.1.0.

- Implement and verify `TRLC_GUI_Process.Delivery_Pipeline`
- Implement and verify `TRLC_GUI_Process.Release_On_Package_Change`
- Implement and verify `TRLC_GUI_Process.Semantic_Version`
- Implement and verify `TRLC_GUI_Process.Version_Override`

These requirements changed on 2026-12-28 and are ahead of what is built:
- **`Getting_Started_Guide`:** README.md, and `tests/process/test_readme.py` with it, still gives the install from a clone on uv's Python 3.13. It switches to the commands of `Install_From_PyPI` in the pull request that turns the pipeline on, and the install from a clone moves to its part for developers (`Developer_Guide`).
- **`docs/process/activity-diagrams.md`**: diagram 7 becomes the users' way to install, and diagram 3, whose notes still call uv's Python 3.13 the normal install, the developers'.

Why it matters: trlc-gui can be installed only from a clone today, and nothing publishes it.

For the design to settle:
- **Where the version is kept**: the tag is the version, and the pipeline sets it in its own checkout before it builds. pyproject.toml on master has the placeholder 0.0.0, which an install from a clone then shows (user, 2026-12-28).
- **How the gate calculates the version.** It has to know which product requirements are implemented before and after the change, as `scripts/traceability.py` does from the open roadmap items. It may read files from the pull request, but not run any of its code (`Gate_Isolation`).
- **How a release learns what each merged change raises**, when several are delivered together: the pipeline can read `Release:` lines in the commit messages on master, but the parts that the gate calculated have to be recorded somewhere, or calculated again.
- **How a failed delivery is completed**, at each step: tagged but not on PyPI, on PyPI but with no GitHub release, or only one of the two files uploaded.
- **The first version is 0.1.0**, decided by the user on 2026-12-28. There is no release to compare with, so the first run releases.
- **The login**: PyPI's trusted publishing, so that no password is stored, in a job that builds nothing, from an environment that only master may use: `testpypi` for TestPyPI, and `pypi` for the real one. `scripts/setup-github` has to know both. The user registered the pending publisher on TestPyPI on 2026-12-28, for the workflow `delivery.yml`; the one on PyPI is still to be registered, before step 3. TestPyPI is for trials only: a release doesn't go there first.
- **The trigger.** The gate merges as a GitHub App, whose merges should start a workflow on master, unlike those made with the token of a workflow. Not tried yet.

Approving a merge that changes `src/` then also approves publishing it, and a version on PyPI can be withdrawn but not replaced. `docs/process/roadmap-item-workflow.md` has to say so.

Published documentation and reports are an example of what the pipeline can deliver later, not part of this.

Done when the gate is met.
