+++
id = "delivery-pipeline"
title = "Release to PyPI and GitHub by itself after a merge"
filed = 2026-12-27
gate = "a merge that changes src/ is seen to give a version that raises the part the merge gate showed, as a tag, on PyPI and as a GitHub release, and a merge that changes only documentation to give none; each install command in README.md is seen to work from PyPI"
depends_on = ["packaging-requirements", "pypi-package"]
updated = 2026-12-28
closed = 2026-12-29
outcome = "shipped"
shipped_as = "pull requests 13 to 16"

[refs]
files = ["requirements/process.trlc", "docs/process/merge-gate.md", "scripts/setup-github", "pyproject.toml", "README.md"]
+++

Have a pipeline on GitHub, `delivery.yml`, bring external services up to date after each merge. Its first delivery is a new version on PyPI and GitHub when a merge changes what users install.

Agreed with the user on 2026-12-28, in three pull requests:
1. **Trial**: `delivery.yml`, started by hand, builds the package with a trial version, such as 0.1.0.dev1, and uploads it to TestPyPI. That shows the login and the project's page to work. Done on 2026-12-28: 0.1.0.dev1 was uploaded by the first run, the user found the page right, and it was seen to install from TestPyPI on Debian's Python and to open a project.
2. **Versions**: the gate works out which part of the version a change raises, shows it and records it in the commit on master, with the override. The number itself is worked out by the release, in step 3. Done on 2026-12-28.
3. **Going live**: each merge that changes the package makes a release, and README.md switches to the commands of `Install_From_PyPI`. Merging the last of it publishes 0.1.0. In two pull requests: first the version tags' protection and `scripts/release`, which decides whether there is a release and which version. After each merge `delivery.yml` then runs `plan` and `build`, and publishes nothing. Then the jobs that publish, the placeholder version and README.md. Done on 2026-12-28.

- Implement and verify `TRLC_GUI_Process.Delivery_Pipeline`
- Implement and verify `TRLC_GUI_Process.Release_On_Package_Change`
- Implement and verify `TRLC_GUI_Process.Semantic_Version`
- Implement and verify `TRLC_GUI_Process.Version_Override`

Why it matters: before this, trlc-gui could be installed only from a clone, and nothing published it.

The design is in `docs/process/delivery.md`. Seen on GitHub on 2026-12-28, before the last pull request:
- **The trigger**: the merge of pull request 15 started the pipeline by itself, which planned 0.1.0 and built it.
- **The tags' protection**: a tag `vtest` was refused to the owner, and made and deleted with the deploy key. In `carby/gate-trial`, under the same rules, a workflow's own token was refused too.
- **The key can't bring in new workflow files**, since `gh` registered it with a login that may not. The pipeline only tags commits that are on master, which works.
- **The GitHub release**, in `carby/gate-trial`: made with both files and locked, also with a draft of the same tag left behind.

Seen after the merge of the last one, pull request 16, on 2026-12-28:
- **The release**: the pipeline tagged v0.1.0, uploaded to PyPI and made the GitHub release, on its first attempt. PyPI and GitHub have the same two files.
- **The install commands in README.md**: pip, `uv pip` and `uv tool install` each installed 0.1.0 from PyPI on Debian's Python and uninstalled it, and it opened a window. The update commands ran, with nothing newer to update to.

Still to be seen, before this can close:
- **A merge that changes only documentation** releases nothing. The merge of this very note is one.
- **A merge that changes `src/`** gives a version that raises the part the gate showed, 0.1.1 or 0.2.0, and the update commands then install it. 0.1.0 was the first, with nothing to raise.

Published documentation and reports are an example of what the pipeline can deliver later, not part of this.

Done when the gate is met.

**2026-12-29: shipped in pull requests 13 to 16.** What was left was seen on GitHub and PyPI on 2026-12-28 and 2026-12-29:
- **Merges that don't change the package** released nothing: pull requests 17 to 20.
- **A merge that changes `src/`**, pull request 21: the gate showed a minor raise, for the new requirement `No_Code_From_Current_Directory`, and the pipeline released 0.2.0 on its first attempt: the tag v0.2.0, PyPI and a GitHub release. PyPI and GitHub have the same two files.
- **The update commands in README.md**, on Debian's Python: pip, `uv pip` and `uv tool upgrade` each updated 0.1.0 to 0.2.0 from PyPI.
