+++
id = "pypi-package"
title = "Make the package ready for PyPI, and test its installs"
filed = 2026-12-28
gate = "tests tagged with Package_Contents and Install_From_PyPI pass on the built wheel and sdist, and the message of Missing_Tkinter_Hint is as the requirement says"
closed = 2026-12-28
outcome = "shipped"
shipped_as = "branch pypi-package"

[refs]
files = ["pyproject.toml", "README.md", "src/trlc_gui/cli.py"]
+++

Make the wheel and the source distribution ready for PyPI, and test the installs that users will do, before anything is published.

- Implement and verify `TRLC_GUI_Process.Package_Contents`
- Implement and verify `TRLC_GUI_Process.Install_From_PyPI`

Why it matters: a file on PyPI can't be changed, so the metadata and the installs have to be right before `delivery-pipeline` makes the first release.

What it needs:
- **Metadata in pyproject.toml**, seen missing in a build on 2026-12-28: `description`, `readme = "README.md"`, project URLs and Python version classifiers.
- **README.md without relative links**, which lead nowhere on PyPI's page.
- **Tests of the installs with the built wheel** in place of PyPI, as `docs/test-plan.md`, section 5, says: pip and `uv pip` into an existing virtual environment, and `uv tool install` on the system's Python, each updated and uninstalled.
- **The message of `Missing_Tkinter_Hint`** in `src/trlc_gui/cli.py`: it still says to install again on uv's Python, not on one that has Tkinter, such as uv's.
- **The name trlc-gui on PyPI**: no project had it on 2026-12-28, but it isn't reserved. The owner can register the trusted publisher early, which doesn't reserve the name either; only the first upload does.

README.md's install commands switch to PyPI in `delivery-pipeline`, since they fail until something is published. `Install_From_PyPI` is seen to work from PyPI itself there too.

Done when the gate is met.

**2026-12-28: shipped in branch pypi-package.** The commands are tested with built wheels in PyPI's place. That they work from PyPI itself is seen after the first release, in delivery-pipeline, which also switches README.md to them. The name trlc-gui on PyPI is still not reserved.
