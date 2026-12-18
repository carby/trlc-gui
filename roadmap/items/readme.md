+++
id = "readme"
title = "Write README.md (Getting_Started_Guide, Developer_Guide)"
bucket = "next"
rank = 21
filed = 2026-12-18
gate = "README.md is merged, and both requirements' inspection and demonstration are recorded in the closing note"

depends_on = ["local-build-and-install"]

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

Write README.md to meet `TRLC_GUI.Getting_Started_Guide` (Must) and `TRLC_GUI.Developer_Guide` (Should), in requirements/process.trlc.

Why: there is no README, so nothing tells a new user that a working install needs `--managed-python` (for Tkinter) or `--python 3.13` (where uv's default Python is free-threaded), and nothing tells a developer to run scripts/setup-hooks before committing.

trlc-gui will be published on PyPI once the repository is on GitHub (decisions.md, 2026-12-18). Until then, the install commands are the local build and install of `Local_Build_And_Install`, from a clone: `uv tool install --managed-python --python 3.11 .`, checked on 2026-12-18 (docs/process/activity-diagrams.md, diagram 3). Switching the README to the PyPI install belongs to the packaging work.

Verification method from the test plan, section 5: Inspection, Demonstration. Done when README.md is merged and the closing note records the review and the fresh-container and fresh-clone runs.
