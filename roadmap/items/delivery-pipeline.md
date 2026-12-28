+++
id = "delivery-pipeline"
title = "Release to PyPI and GitHub by itself after a merge"
bucket = "now"
rank = 3
filed = 2026-12-27
gate = "a merge that changes src/ is seen to give a version that raises the part the merge gate showed, as a tag, on PyPI and as a GitHub release, and a merge that changes only documentation to give none; each install command in README.md is seen to work from PyPI"
depends_on = ["packaging-requirements", "pypi-package"]
updated = 2026-12-28

[refs]
files = ["requirements/process.trlc", "docs/process/merge-gate.md", "scripts/setup-github", "pyproject.toml", "README.md"]
+++

Have a pipeline on GitHub, `delivery.yml`, bring external services up to date after each merge. Its first delivery is a new version on PyPI and GitHub when a merge changes what users install.

Agreed with the user on 2026-12-28, in three pull requests:
1. **Trial**: `delivery.yml`, started by hand, builds the package with a trial version, such as 0.1.0.dev1, and uploads it to TestPyPI. That shows the login and the project's page to work. Done on 2026-12-28: 0.1.0.dev1 was uploaded by the first run, the user found the page right, and it was seen to install from TestPyPI on Debian's Python and to open a project.
2. **Versions**: the gate works out which part of the version a change raises, shows it and records it in the commit on master, with the override. The number itself is worked out by the release, in step 3. Done on 2026-12-28.
3. **Going live**: each merge that changes the package makes a release, and README.md switches to the commands of `Install_From_PyPI`. Merging the last of it publishes 0.1.0. In two pull requests: first the version tags' protection and `scripts/release`, which decides whether there is a release and which version. After each merge `delivery.yml` then runs `plan` and `build`, and publishes nothing. Then the jobs that publish, the placeholder version and README.md.

- Implement and verify `TRLC_GUI_Process.Delivery_Pipeline`
- Implement and verify `TRLC_GUI_Process.Release_On_Package_Change`
- Implement and verify `TRLC_GUI_Process.Semantic_Version`
- Implement and verify `TRLC_GUI_Process.Version_Override`

These requirements changed on 2026-12-28 and are ahead of what is built:
- **`Getting_Started_Guide`:** README.md, and `tests/process/test_readme.py` with it, still gives the install from a clone on uv's Python 3.13. It switches to the commands of `Install_From_PyPI` in the pull request that turns the pipeline on, and the install from a clone moves to its part for developers (`Developer_Guide`).
- **`docs/process/activity-diagrams.md`**: diagram 7 becomes the users' way to install, and diagram 3, whose notes still call uv's Python 3.13 the normal install, the developers'.

Why it matters: trlc-gui can be installed only from a clone today, and nothing publishes it.

The design is in `docs/process/delivery.md`. Still to be seen on GitHub, before the last pull request:
- **The trigger.** The gate merges as a GitHub App, whose merges should start a workflow on master, unlike those made with the token of a workflow. Not tried yet; merging the first of the two pull requests shows it, and that `plan` says 0.1.0.
- **The tags' protection.** That a deploy key can make a tag `v*`, tried as `vtest`, that the owner and a workflow's token can't.
- **The GitHub release**, with a run that is interrupted and done again, in the repository `carby/gate-trial`.
- **The name** `trlc-gui` still being free on PyPI, just before the merge that publishes.

Approving a merge that changes `src/` then also approves publishing it, and a version on PyPI can be withdrawn but not replaced. `docs/process/roadmap-item-workflow.md` has to say so.

Published documentation and reports are an example of what the pipeline can deliver later, not part of this.

Done when the gate is met.
