# Decisions

Decisions that belong to no single item: conventions, architecture choices,
things this project doesn't do. A decision about one item goes in that item's
prose instead. **Search this file and `done.md` before proposing work.**

Record a decision with `npx --no -- roadmap decide`. Entries are appended
oldest first, and each entry is **append-only**: `check --base` fails on a
changed or removed line from the first entry on. To reverse a decision, record
a new one that says so.

## 2026-12-18: trlc-gui is published on PyPI, after the repository is on GitHub

Users will install trlc-gui from PyPI as a uv tool, e.g. `uv tool install --managed-python trlc-gui`; the name trlc-gui was still free on PyPI on 2026-12-18. This fits Command_Line_Launch, whose rationale already has trlc-gui distributed as a Python package. Ruled out: a standalone binary (PyInstaller, AppImage), which would have to bundle Tk and the ~42 MB cvc5 solver, and a git URL as the lasting install route. Publishing waits until the repository is on GitHub, which also brings the hosted CI to publish from and the license decision (trlc is GPLv3, and the loader copies part of trlc 4). Until then, trlc-gui is built and installed from a local clone (Local_Build_And_Install).
