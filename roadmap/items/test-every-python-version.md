+++
id = "test-every-python-version"
title = "Test every supported Python version in a hosted CI"
bucket = "next"
rank = 1
filed = 2026-12-22
gate = "a requirement says that every supported Python version is tested; the hosted CI runs scripts/check on CPython 3.11, 3.12, 3.13 and 3.14 for every pull request in the merge gate, each result names the version it really ran on, and a failure on any of them stops the merge"
depends_on = ["checks-on-any-python", "hosted-merge-gate"]
updated = 2026-12-28

[refs]
files = ["requirements/gui.trlc", "requirements/process.trlc", "scripts/check"]
+++

Run the full checks on every Python version `Python_Project` supports, CPython 3.11 to 3.14, as regression tests in GitHub's CI. 3.15 joins when `python-3-15` is done.

Why: since `smooth-fonts`, trlc-gui supports four versions, but the checks run on one, the 3.13 that `.python-version` names, unless a developer names another. On the others it has only been seen to install and start, in containers, on 2026-12-22. A user from PyPI can have any of them, most likely the system's own (`Install_From_PyPI`). `Python_Project`'s rationale already says the checks run on one version until a hosted CI can run them on each.

What it needs:
- **A requirement** in `requirements/process.trlc`, with its row in the test plan, saying that each supported version is tested. None does today; ask before adding it.
- **The Python to test as a setting**, from `checks-on-any-python`. Without it every job would silently test the same Python.
- **A job per version** that calls `scripts/check`, the same command as by hand (`Run_CI_Locally`), and with the version really used in its result.
- **A decision on which builds**: uv's own Pythons give every version on one machine image; the official images python:3.11 to python:3.14 give the same versions with Debian's Tk. They differ in Tk (9.0 against 8.6), so perhaps both.
- **Jobs in the merge gate only.** The user decided on 2026-12-28 that a push is checked on one version, to keep it fast, and that the gate runs them all.

Done when the gate is met.
