+++
id = "packaging-requirements"
title = "Write requirements for packaging, installation, CI deployment and getting started"
filed = 2026-12-15
updated = 2026-12-27
closed = 2026-12-28
outcome = "shipped"
shipped_as = "branch packaging-requirements"
reason = "changed"
continued_in = "pypi-package"

[refs]
files = ["requirements/gui.trlc", "requirements/process.trlc", "docs/gui/package-diagrams.md", "docs/process/use-cases.md", "docs/process/activity-diagrams.md"]
+++

The requirements cover how the project is built and how the developer runs it, but not how trlc-gui reaches a user. `Python_With_Tk` holds for the installation README.md gives, but the wheel can't carry it: a plain `uv tool install trlc-gui` can pick another Python, or the distribution's without python3-tk. Found in the architecture review of python-with-tk. `installable-with-default-python` is another case of the same gap: uv's default Python can be a free-threaded build that trlc can't install on.

Why it matters: `Command_Line_Launch` promises a command that starts like any installed program. Today that holds only for someone who knows which uv flags to pass, and nothing written tells them.

The purpose is to write requirements, with their verification in the test plan, for:
- **Packaging:** what the published package contains and where it is published.
- **Installation:** which commands are supported, and that they give a Python that meets `Python_With_Tk`, first `uv tool install --managed-python --python 3.13 trlc-gui`.
- **Deployment in CI:** how a CI job installs and runs trlc-gui, or its checks, on a fresh machine.
- **End-user guidance:** instructions that get a new user up and running (the one-line error when tkinter is missing is `Missing_Tkinter_Hint`, in `smooth-fonts`).

**Both ways to install must work from PyPI**: into a virtual environment, and globally. Seen to work with the wheel on Debian 12 and 13 and Ubuntu 24.04 and 26.04, on 2026-12-22:
- `/usr/bin/python3 -m venv <dir>`, then that environment's `pip install`; needs python3-tk and python3-venv;
- `pipx install --python /usr/bin/python3`; needs python3-tk and pipx;
- `uv tool install --python /usr/bin/python3`; needs python3-tk and uv.

A plain `pip install` outside a virtual environment is refused there (`externally-managed-environment`). `uv-python-by-default` makes the global install need uv alone.

Decided on 2026-12-18 (decisions.md): trlc-gui is published on PyPI, once the repository is on GitHub. Until then, `Local_Build_And_Install` covers building and installing from a clone, and `Getting_Started_Guide` the end-user guidance; what is left here is publishing, installing from PyPI, and deployment in CI. Publishing needs, found in the DevOps review of the branch that made the decision (the license, also found there, is chosen: `License`):
- package metadata in pyproject.toml: `description`, `readme = "README.md"` (so PyPI shows the README, and the sdist has it), project URLs and Python version classifiers;
- reserving the name trlc-gui on PyPI early, rather than relying on it being free.

Architecture: the local install is drawn in `docs/process/use-cases.md`, diagram 2, and `docs/process/activity-diagrams.md`, diagram 3. Installing from PyPI belongs beside them: a use case in diagram 2 and a flow next to diagram 3, which the README then switches to. Publishing from a hosted CI would extend the check pipeline in diagram 1 of the use cases.

Done when those requirements are filed in `requirements/`, the test plan says how each is verified, and each requirement that needs work has its own roadmap item. `installable-with-default-python` may be folded into one of them.

When the repository is public: replace the README's `git clone <repository> trlc-gui` placeholder with its URL, and switch its install commands to PyPI. Point the messages of `Missing_Tkinter_Hint` and `Missing_Fonts_Hint` to the public instructions too.

**2026-12-27: the publishing itself, with the version policy, is now `delivery-pipeline`** (`Delivery_Pipeline`, `Release_On_Source_Change`, `Semantic_Version`, `Version_Request_Check`), which depends on this item. So nothing blocks this one any more. The package metadata has to be in place before the first release, since a file on PyPI can't be changed. The README's switch to PyPI belongs in the pull request that turns the pipeline on: before it, the commands would fail, and after it, the page on PyPI would show the old ones until the next release.

**2026-12-28: shipped in branch packaging-requirements, changed from the plan; the rest continues in `pypi-package`.** The requirements are Package_Contents, Install_From_PyPI and those of the Delivery section. The user dropped the one on installing in CI, a misunderstanding, and had the normal install move from uv's Python to the user's own (decisions.md, 2026-12-28).
