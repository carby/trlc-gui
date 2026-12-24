+++
id = "uv-python-by-default"
title = "Install on uv's own Python by default, with no system package"
filed = 2026-12-22
gate = "README.md's normal install needs uv and, on a machine that has git and fonts as a desktop does, no sudo, and gives smooth text in a fresh container; the install on the system's Python works in the official images python:3.11 to python:3.14; Python_With_Tk, Python_Project, Local_Build_And_Install and Getting_Started_Guide say so; the wheel still installs with pip into a virtual environment"
depends_on = ["smooth-fonts", "checks-on-any-python"]
updated = 2026-12-24
closed = 2026-12-24
outcome = "shipped"
shipped_as = "branches checks-follow-python-version and uv-python-by-default"
reason = "as-planned"

[refs]
files = ["requirements/gui.trlc", "requirements/process.trlc"]
+++

Make uv's own Python the normal way to install trlc-gui, so that a user runs one command and never hears of python3-tk, Xft or `/usr/bin/python3`. The system's Python stays supported, for pip in a virtual environment and for those who prefer it.

Why: implementation details like the Tk package are trlc-gui's concern, not the user's. `smooth-fonts` moved to the distribution's Python because no uv build could smooth text. On 2026-12-22, while that was being tested, the builds uv 0.14.0 downloads turned out to have Xft. It would also cover distributions whose own Python is out of range, such as Ubuntu 22.04 (3.10) and Fedora 45 (3.15); not tried.

**What is known**, from 2026-12-22 on Debian 13:
- uv 0.14.0's CPython 3.11.18, 3.12.16, 3.13.18 and 3.14.11 have Tk 9.0.5 with Xft built in, and draw fontconfig's sans-serif. On 3.13.18 the UI tests pass, and of the others only the one that wants the distribution's Python fails; the system tests weren't run.
- uv 0.13.7's builds don't: 3.12.16, 3.13.15 and 3.14.10 have Tk 9.0.4 without Xft. **3.12.16 exists both ways**, so a Python version can't tell a good build from a bad one, and uv keeps a build it already has.
- Without any font or fontconfig configuration on the machine (Debian 13 with only Xvfb), Tk with Xft crashes at start: `failed to allocate font due to internal system font engine problem`. A desktop has both; a bare WSL distribution may not.

**Decided on 2026-12-23** (decisions.md):
- The lowest uv is 0.14.0. With an older downloaded Python, trlc-gui works with unsmoothed text. Only README.md deals with that (decision of 2026-12-24).
- The Python versions are python.org's supported ones; today 3.11 to 3.14, and 3.15 once trlc installs on it.

**To find out in the design:**
- The command: it must name a version, such as `--managed-python --python 3.13`, since uv's default can be free-threaded (`installable-with-default-python`).
- Which Python the merge gate runs on by default, now that the version to test is a setting (`checks-on-any-python`).
- Fonts under WSL without a desktop, and a message for the crash above.

**Settled in the design on 2026-12-24:** the command is `uv tool install --managed-python --python 3.13 <clone>`, since uv can answer 3.14 with a free-threaded build. The project's environment and the merge gate move to uv's 3.13 too. A machine without fonts gets a message: Implement and verify `TRLC_GUI.Missing_Fonts_Hint`. An older 3.13 of uv's is replaced by `uv python upgrade 3.13`, with no reinstall; README.md runs it before the install.

trlc-gui prints nothing about jagged text. `TRLC_GUI.Unsmoothed_Text_Hint` is removed from `requirements/gui.trlc` in the same commit as its code and tests: the traceability check fails if either goes first.

README.md names the Python versions that work and no Linux distributions, except in the known problems, and is tested in the official Python images; Debian is the reference (decision of 2026-12-24).

It takes two merges, since the gate runs master's `scripts/check`: first, on the branch `checks-follow-python-version`, the script takes its default Python from `.python-version`; then, on `uv-python-by-default`, the project moves to uv's. `README.md` and `CLAUDE.md` change with the second.

The first step, no hard-coded Python in the checks, is an item of its own since 2026-12-23: `checks-on-any-python`.

Done when the gate is met. The PyPI instructions (`packaging-requirements`) should then give this command first.

**2026-12-24: shipped in branches checks-follow-python-version and uv-python-by-default, as planned.** README.md's normal install is uv python upgrade 3.13 and uv tool install --managed-python --python 3.13, with uv 0.14.0 or newer, and the project and the merge gate use the same Python. On 2026-12-24 its commands were run as written in fresh containers. In python:3.13 the normal install, an update and an uninstall worked, and a screenshot showed smooth text (Tk 9.0.5 with Xft). In python:3.11 to python:3.14 the install on the system's Python worked, also with a Python of uv's there. The known problems were reproduced and their fixes run: missing python3-tk, libtk and fonts, jagged text on 3.13.15, a free-threaded Python, and a trlc-gui not on the PATH. uv's 3.13.5 aborts at the first text label on the development machine but not in a container; the cause isn't known. The wheel installs with pip in a virtual environment. scripts/check passed on uv's 3.13.18, Debian's 3.13.5, and 3.11.18, 3.12.16 and 3.14.11.

**2026-12-24: corrected after the review.** The install on the system's Python now names its full path, `--python "$(command -v python3)"`: uv takes a plain `python3` as any version 3, and on the development machine it chose a `python3.14` in `/usr/local/bin` over Debian's own. The new command was run in python:3.11 to python:3.14, and the other install commands and fixes again; only in python:3.12 did uv have a Python of its own there too.
