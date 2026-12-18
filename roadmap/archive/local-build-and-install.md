+++
id = "local-build-and-install"
title = "Implement and test Local_Build_And_Install"
filed = 2026-12-18
gate = "a test tagged `# lobster-trace: TRLC_GUI.Local_Build_And_Install` passes in CI"
closed = 2026-12-18
outcome = "shipped"
shipped_as = "branch local-build-and-install"

[refs]
files = ["requirements/process.trlc", "tests/system/test_install.py", "tests/system/test_local_install.py", "docs/test-plan.md", "docs/process/use-cases.md", "docs/process/activity-diagrams.md"]
+++

Implement and verify `TRLC_GUI.Local_Build_And_Install` (Must):

> From a clone of the repository, on a machine with uv, git and network access to the package index and to uv's Python downloads: a single uv command shall build trlc-gui into a wheel and a source distribution; a single uv tool install command, naming the clone and CPython 3.11, shall install the trlc-gui command with a uv-managed Python interpreter that has Tkinter, without the user installing any system package; a single uv command shall update the installed command to the clone's current code; and a single uv command shall uninstall it. The install shall take the dependencies from the package index, within the version ranges in pyproject.toml.

Why: PyPI is the chosen route (decisions.md, 2026-12-18) but waits for GitHub, so a clone is the only way to get trlc-gui until then.

Mostly works already: on 2026-12-18, `uv build` gave `trlc_gui-0.1.0-py3-none-any.whl` and `trlc_gui-0.1.0.tar.gz`, and `uv tool install --managed-python --python 3.13 .` gave a working `trlc-gui --version`; so did `--python 3.11`, the version the requirement names, with Python 3.11.15 and Tk 9.0. `uv tool upgrade trlc-gui` installed a change made in the clone afterwards, and `uv tool uninstall trlc-gui` removed the command. What is missing is the test. The installability test in tests/system/test_install.py builds only the wheel, and installs with the interpreter running the tests, not with `--managed-python`. Extend it, or add a sibling test, to check both distributions, the install command the README gives (without the `--constraints` from uv.lock that the existing test uses, since the requirement has the install resolve from the index, so this test needs the network), the update and the uninstall.

Architecture: `docs/process/activity-diagrams.md`, diagram 3 (Install trlc-gui from a clone), is the flow to test: its `uv build` branch and its `uv tool install --managed-python --python 3.11` of the clone, and the decisions made while drawing it, at the end of that file. `docs/process/use-cases.md`, diagram 2, has the use cases: *Install trlc-gui from a clone*, which includes *Build the wheel and sdist* and *Install with a uv-managed Python*. `docs/gui/package-diagrams.md` shows what the wheel contains.

Verification method from the test plan, section 5: Test. Level: System.

Done when a test tagged `# lobster-trace: TRLC_GUI.Local_Build_And_Install` passes in CI.

**2026-12-18: shipped in branch local-build-and-install.** tests/system/test_local_install.py runs process activity diagram 3 from a git clone of HEAD: uv build gives the wheel and sdist with every module, uv tool install --managed-python --python 3.11 of the clone gives a uv-managed Python 3.11 with Tkinter and a receipt with no constraints, trlc-gui --help runs by name, a repeat install after git pull keeps the old code while uv tool upgrade installs the change, and uv tool uninstall removes it. Checked on 2026-12-18 that a repeat install keeps the old code, as the diagram says. Architecture review: one must-fix, applied: in the merge gate the commit under test is on no branch, so the clone was detached and `git pull` failed (reproduced from a worktree detached at a commit-tree commit); the upstream stand-in now puts HEAD on a branch, and the test passes from such a commit. Should-fixes applied: the user's git configuration is left out (GIT_CONFIG_GLOBAL, no hooks or signing on the test's commit); more uv and Python variables are cleared (resolution, prerelease, exclude-newer, build and source settings, Python downloads, config file); the Tcl/Tk library must be in the uv-managed Python, and paths are resolved; the probe runs with -I; trlc's range is read from pyproject.toml; the repeat-install check is its own test, tagged Getting_Started_Guide; a failed step reports the uv version; the section 5 row of the test plan matches the test. Nits applied: shorter timeouts for git and probes, the upgraded Python checked, this note's requirement text and refs. Seen to fail on 2026-12-18: no --managed-python (system 3.11 has no Tkinter), install instead of upgrade, no uninstall, --python 3.12, a commit on no branch (before the fix).
