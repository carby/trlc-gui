+++
id = "uv-python-by-default"
title = "Install on uv's own Python by default, with no system package"
bucket = "now"
rank = 1
filed = 2026-12-22
gate = "scripts/check runs on a Python given to it, 3.11 to 3.14, and fails if the tests ran on another; README.md's normal install needs uv and no sudo, and gives smooth text in fresh containers of every distribution it covers; Python_With_Tk, Python_Project, Local_Build_And_Install and Getting_Started_Guide say so; the wheel still installs with pip into a virtual environment"
depends_on = ["smooth-fonts"]
updated = 2026-12-23

[refs]
files = ["requirements/gui.trlc", "requirements/process.trlc"]
+++

Make uv's own Python the normal way to install trlc-gui, so that a user runs one command and never hears of python3-tk, Xft or `/usr/bin/python3`. The distribution's Python stays supported, for pip in a virtual environment and for those who prefer it.

Why: implementation details like the Tk package are trlc-gui's concern, not the user's. `smooth-fonts` moved to the distribution's Python because no uv build could smooth text. On 2026-12-22, while that was being tested, the builds uv 0.14.0 downloads turned out to have Xft. It would also cover distributions whose own Python is out of range, such as Ubuntu 22.04 (3.10) and Fedora 45 (3.15); not tried.

**What is known**, from 2026-12-22 on Debian 13:
- uv 0.14.0's CPython 3.11.18, 3.12.16, 3.13.18 and 3.14.11 have Tk 9.0.5 with Xft built in, and draw fontconfig's sans-serif. On 3.13.18 the UI tests pass, and of the others only the one that wants the distribution's Python fails; the system tests weren't run.
- uv 0.13.7's builds don't: 3.12.16, 3.13.15 and 3.14.10 have Tk 9.0.4 without Xft. **3.12.16 exists both ways**, so a Python version can't tell a good build from a bad one, and uv keeps a build it already has.
- Without any font or fontconfig configuration on the machine (Debian 13 with only Xvfb), Tk with Xft crashes at start: `failed to allocate font due to internal system font engine problem`. A desktop has both; a bare WSL distribution may not.

**Decided on 2026-12-23** (decisions.md):
- The lowest uv is 0.14.0. With an older downloaded Python, trlc-gui works with unsmoothed text, and `Unsmoothed_Text_Hint` is to say how to fix it: upgrade uv, then `uv python install --reinstall`. That command is still to be tried from such an install, and whether trlc-gui itself must be installed again after it.
- The Python versions are python.org's supported ones; today 3.11 to 3.14, and 3.15 once trlc installs on it.

**To find out in the design:**
- The command: it must name a version, such as `--managed-python --python 3.13`, since uv's default can be free-threaded (`installable-with-default-python`).
- Which Python the merge gate runs on by default, once the version to test is a setting (below).
- Fonts under WSL without a desktop, and a message for the crash above.

**First step: no hard-coded Python in the checks.** It needs none of the answers above, nor GitHub. `/usr/bin/python3` is written into:
- `scripts/check`, which also unsets `UV_PYTHON`: a hosted job for another version would test `/usr/bin/python3` all the same, and show green;
- `tests/test_project.py`, where a test fails on any other Python;
- `tests/system/test_local_install.py`, which only ever installs on that one;
- `tests/test_check_script.py`, which follows `scripts/check`;
- `.python-version` and `python-preference`, the project's default.

Instead, one setting names the Python to test, a version or a path, with a default. `scripts/check` passes it on to uv, still ignores a stray `UV_PYTHON`, and puts the version really used in the platform line; a test fails if the run is on another Python than the one asked for. The path stays only where it is itself what is tested or told, as in README.md's install command and the start-up messages. Tried on CPython 3.11, 3.12, 3.13 and 3.14 on this machine. `test-every-python-version` builds on it.

Done when the gate is met. The PyPI instructions (`packaging-requirements`) should then give this command first.
