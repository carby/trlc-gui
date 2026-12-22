# Decisions

Decisions that belong to no single item: conventions, architecture choices,
things this project doesn't do. A decision about one item goes in that item's
prose instead. **Search this file and `done.md` before proposing work.**

Record a decision with `npx --no -- roadmap decide`. Entries are appended
oldest first, and each entry is **append-only**: `check --base` fails on a
changed or removed line from the first entry on. To reverse a decision, record
a new one that says so.

## 2026-12-18: trlc-gui is published on PyPI, after the repository is on GitHub

Users will install trlc-gui from PyPI as a uv tool, e.g. `uv tool install --managed-python --python 3.11 trlc-gui`; the name trlc-gui was still free on PyPI on 2026-12-18. This fits Command_Line_Launch, whose rationale already has trlc-gui distributed as a Python package. Ruled out: a standalone binary (PyInstaller, AppImage), which would have to bundle Tk and the ~42 MB cvc5 solver, and a git URL as the lasting install route. Publishing waits until the repository is on GitHub, which also brings the hosted CI to publish from, with PyPI's trusted publishing, and the license, which must be compatible with GPLv3: trlc is GPLv3, and the loader copies part of trlc 4. It also needs the package metadata (description, license, readme, project URLs), a versioning and release-tag policy, since PyPI accepts each version only once, and the name reserved on PyPI rather than relied on being free. Until then, trlc-gui is built and installed from a local clone (Local_Build_And_Install).

## 2026-12-22: trlc-gui runs on the Linux distribution's own Python

Users install it with `uv tool install --python /usr/bin/python3 trlc-gui` and the distribution's Tkinter package, not with uv's own Python builds, whose Tk has no Xft and draws unsmoothed text (Python_With_Tk, Smooth_Fonts). This replaces the example command in the decision of 2026-12-18; publishing on PyPI stands. Rejected: loading the distribution's Tk into uv's Python with LD_PRELOAD, too fragile for a published package.

## 2026-12-22: uv's own Python is to be the normal way to install

The distribution's Python, decided earlier today, ships first because it is built, tested and doesn't depend on a very recent uv. But uv 0.14.0's Python builds turned out to smooth text too, so its reason no longer holds for new builds, and needing python3-tk shows users an implementation detail. The aim is that the normal install needs uv alone (item uv-python-by-default). Installing into a virtual environment and globally, from PyPI, must both keep working.
