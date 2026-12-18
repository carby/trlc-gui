+++
id = "local-build-and-install"
title = "Implement and test Local_Build_And_Install"
bucket = "next"
rank = 20
filed = 2026-12-18
gate = "a test tagged `# lobster-trace: TRLC_GUI.Local_Build_And_Install` passes in CI"

[refs]
files = ["requirements/process.trlc", "tests/system/test_install.py", "docs/test-plan.md", "docs/process/use-cases.md", "docs/process/activity-diagrams.md"]
+++

Implement and verify `TRLC_GUI.Local_Build_And_Install` (Must):

> From a clone of the repository, with only uv installed, a single uv command shall build trlc-gui into a wheel and a source distribution, and a single uv tool install command, naming the clone and a supported CPython version, shall install the trlc-gui command with a uv-managed Python interpreter that has Tkinter, without the user installing any system package.

Why: PyPI is the chosen route (decisions.md, 2026-12-18) but waits for GitHub, so a clone is the only way to get trlc-gui until then.

Mostly works already: on 2026-12-18, `uv build` gave `trlc_gui-0.1.0-py3-none-any.whl` and `trlc_gui-0.1.0.tar.gz`, and `uv tool install --managed-python --python 3.13 .` gave a working `trlc-gui --version`; so did `--python 3.11`, the version the requirement names, with Python 3.11.15 and Tk 9.0. `uv tool upgrade trlc-gui` installed a change made in the clone afterwards, and `uv tool uninstall trlc-gui` removed the command. What is missing is the test. The installability test in tests/system/test_install.py builds only the wheel, and installs with the interpreter running the tests, not with `--managed-python`. Extend it, or add a sibling test, to check both distributions, the install command the README gives (without the `--constraints` from uv.lock that the existing test uses, since the requirement has the install resolve from the index, so this test needs the network), the update and the uninstall.

Architecture: `docs/process/activity-diagrams.md`, diagram 3 (Install trlc-gui from a clone), is the flow to test: its `uv build` branch and its `uv tool install --managed-python --python 3.11` of the clone, and the decisions made while drawing it, at the end of that file. `docs/process/use-cases.md`, diagram 2, has the use cases: *Install trlc-gui from a clone*, which includes *Build the wheel and sdist* and *Install with a uv-managed Python*. `docs/gui/package-diagrams.md` shows what the wheel contains.

Verification method from the test plan, section 5: Test. Level: System.

Done when a test tagged `# lobster-trace: TRLC_GUI.Local_Build_And_Install` passes in CI.
