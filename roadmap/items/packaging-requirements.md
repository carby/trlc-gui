+++
id = "packaging-requirements"
title = "Write requirements for packaging, installation, CI deployment and getting started"
bucket = "later"
rank = 4
filed = 2026-12-15
blocked_on = "the repository being published on GitHub: PyPI is chosen (decisions.md, 2026-12-18), and publishing needs the public repository, a hosted CI to publish from, and a license"

[refs]
files = ["requirements/gui.trlc", "requirements/process.trlc", "docs/gui/package-diagrams.md", "docs/process/use-cases.md", "docs/process/activity-diagrams.md"]
+++

The requirements cover how the project is built and how the developer runs it, but not how trlc-gui reaches a user. `Python_With_Tk` holds only in the project's own environment: `uv tool install` ignores `[tool.uv]`, and the wheel doesn't carry it. So a plain `uv tool install trlc-gui` on Debian or Ubuntu without python3-tk can get a system Python with no tkinter. The user then sees a stack trace from `import tkinter` in `cli.py` instead of a hint. Found in the architecture review of python-with-tk. `installable-with-default-python` is another case of the same gap: uv's default Python can be a free-threaded build that trlc can't install on.

Why it matters: `Command_Line_Launch` promises a command that starts like any installed program. Today that holds only for someone who knows which uv flags to pass, and nothing written tells them.

The purpose is to write requirements, with their verification in the test plan, for:
- **Packaging:** what the published package contains and where it is published.
- **Installation:** which commands are supported, and that they give a Python with tkinter, e.g. `uv tool install --managed-python trlc-gui`.
- **Deployment in CI:** how a CI job installs and runs trlc-gui, or its checks, on a fresh machine.
- **End-user guidance:** instructions that get a new user up and running, and a one-line error that names the fix when tkinter is missing.

Decided on 2026-12-18 (decisions.md): trlc-gui is published on PyPI, once the repository is on GitHub. Until then, `Local_Build_And_Install` covers building and installing from a clone, and `Getting_Started_Guide` the end-user guidance; what is left here is publishing, installing from PyPI, deployment in CI, and the one-line error when tkinter is missing. Publishing needs, found in the DevOps review of the branch that made the decision:
- the license: GPLv3-compatible, since the loader copies part of trlc 4, which is GPLv3; today there is no LICENSE file, and the sdist has neither it nor the README;
- package metadata in pyproject.toml: `description`, `license`, `readme = "README.md"` (so PyPI shows the README), project URLs and Python version classifiers;
- a versioning and release-tag policy: the version is a static 0.1.0, and PyPI accepts each version only once;
- PyPI trusted publishing from the hosted CI;
- reserving the name trlc-gui on PyPI early, rather than relying on it being free.

Architecture: the local install is drawn in `docs/process/use-cases.md`, diagram 2, and `docs/process/activity-diagrams.md`, diagram 3. Installing from PyPI belongs beside them: a use case in diagram 2 and a flow next to diagram 3, which the README then switches to. Publishing from a hosted CI would extend the check pipeline in diagram 1 of the use cases.

Done when those requirements are filed in `requirements/`, the test plan says how each is verified, and each requirement that needs work has its own roadmap item. `installable-with-default-python` may be folded into one of them.

When the repository is public: replace the README's `git clone <repository> trlc-gui` placeholder with its URL, and switch its install commands to PyPI.
