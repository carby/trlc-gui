+++
id = "readme"
title = "Write README.md (Getting_Started_Guide, Developer_Guide)"
bucket = "next"
rank = 21
filed = 2026-12-18
gate = "README.md is merged, and both requirements' inspection and demonstration are recorded in the closing note"

depends_on = ["local-build-and-install"]

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md", "docs/process/use-cases.md", "docs/process/activity-diagrams.md"]
+++

Write README.md to meet `TRLC_GUI.Getting_Started_Guide` (Must) and `TRLC_GUI.Developer_Guide` (Should), in requirements/process.trlc.

Why: there is no README, so nothing tells a new user that a working install needs `--managed-python` (for Tkinter) or `--python 3.11` (where uv's default Python is free-threaded), and nothing tells a developer to run scripts/setup-hooks before committing.

trlc-gui will be published on PyPI once the repository is on GitHub (decisions.md, 2026-12-18). Until then, the install commands are the local build and install of `Local_Build_And_Install`, from a clone: `uv tool install --managed-python --python 3.11 .`, checked on 2026-12-18 (docs/process/activity-diagrams.md, diagram 3). Switching the README to the PyPI install belongs to the packaging work.

Architecture: `docs/process/use-cases.md`, diagram 2 (Getting started), has the use cases the README serves: a user learns what trlc-gui is and why it uses Tkinter, installs it from a clone and fixes a known installation problem, and a developer sets up a clone for development. `docs/process/activity-diagrams.md`, diagrams 3 (Install trlc-gui from a clone) and 4 (Set up a clone for development), are the flows the README walks its reader through, step by step; its install and developer sections follow them, and each known problem is a loop in diagram 3. Diagrams 1 and 2 of the same file explain scripts/merge and scripts/check, for the developer part.

Verification method from the test plan, section 5: Inspection, Demonstration. Done when README.md is merged and the closing note records the review and the fresh-container and fresh-clone runs.

The lowest uv version to name: 0.11, the one tests/system/test_local_install.py was written against and passes with (0.11.14 on 2026-12-18). Its `test_installing_again_keeps_the_old_code` guards the advice to update with `uv tool upgrade trlc-gui` rather than by installing again.
