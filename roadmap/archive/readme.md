+++
id = "readme"
title = "Write README.md (Getting_Started_Guide, Developer_Guide)"
filed = 2026-12-18
gate = "README.md is merged, and both requirements' inspection and demonstration are recorded in the closing note"

depends_on = ["local-build-and-install"]
closed = 2026-12-19
outcome = "shipped"
shipped_as = "branch readme"

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md", "docs/process/use-cases.md", "docs/process/activity-diagrams.md"]
+++

Write README.md to meet `TRLC_GUI.Getting_Started_Guide` (Must) and `TRLC_GUI.Developer_Guide` (Should), in requirements/process.trlc.

Why: there is no README, so nothing tells a new user that a working install needs `--managed-python` (for Tkinter) or `--python 3.11` (where uv's default Python is free-threaded), and nothing tells a developer to run scripts/setup-hooks before committing.

trlc-gui will be published on PyPI once the repository is on GitHub (decisions.md, 2026-12-18). Until then, the install commands are the local build and install of `Local_Build_And_Install`, from a clone: `uv tool install --managed-python --python 3.11 .`, checked on 2026-12-18 (docs/process/activity-diagrams.md, diagram 3). Switching the README to the PyPI install belongs to the packaging work.

Architecture: `docs/process/use-cases.md`, diagram 2 (Getting started), has the use cases the README serves: a user learns what trlc-gui is and why it uses Tkinter, installs it from a clone and fixes a known installation problem, and a developer sets up a clone for development. `docs/process/activity-diagrams.md`, diagrams 3 (Install trlc-gui from a clone) and 4 (Set up a clone for development), are the flows the README walks its reader through, step by step; its install and developer sections follow them, and each known problem is a loop in diagram 3. Diagrams 1 and 2 of the same file explain scripts/merge and scripts/check, for the developer part.

Verification method from the test plan, section 5: Inspection, Demonstration. Done when README.md is merged and the closing note records the review and the fresh-container and fresh-clone runs.

The lowest uv version to name, found on 2026-12-19 in debian:12: 0.6.8 for users (0.6.7 and older don't know `--managed-python`; 0.6.8 to 0.14.0 install, update twice with `uv tool upgrade --reinstall trlc-gui` and uninstall), and 0.11, the version tests/system/test_local_install.py and the checks run with, for developers. Plain `uv tool upgrade trlc-gui` installs only the first pull, so the update command has `--reinstall`.

**2026-12-19: shipped in branch readme.** README.md written for Getting_Started_Guide (1) to (7), in order, and Developer_Guide. Inspection: an architecture review checked it item by item against both requirements; its fixes are applied. Demonstration, in fresh debian:12 containers on 2026-12-18/19, with uv 0.14.0 from uv's installer. User, with only git, curl and ca-certificates installed (curl and its certificates for uv's installer, which (3) names): the README's clone, install, start (under Xvfb; a screenshot showed the window with the project's records, counts and diagnostics; xvfb, x11-apps and imagemagick were added after the install, only for the display and screenshot, and no system Python or Tk was installed), update after each of two pulls, uninstall and uv build all worked as written. Known problems, each error seen and its fix run: the free-threaded resolution error (fixed by the install as given), uv 0.6.0's unexpected --managed-python (fixed by uv self update, to 0.14.0), ModuleNotFoundError for tkinter on Debian's python3 without python3-tk (fixed by --reinstall --managed-python), command not found in a terminal without ~/.local/bin (fixed by uv tool update-shell and a new terminal), and no display over SSH (fixed by ssh -X: the window ran until stopped). wsl --update was not run, as it updates the machine's WSL; the README gives it as a Windows step. Lowest uv: 0.6.8 does the whole user flow, 0.6.7 and older don't know --managed-python. Developer, as root and again as a regular user with npm's prefix at ~/.local: apt install git xvfb nodejs npm (Node 18), the roadmap CLI 3.1.0, git switch master, scripts/setup-hooks, then scripts/check exit 0 (543 passed as the regular user), and a direct commit on master refused. Run with master at this branch: master before it fails scripts/check with uv 0.14 on test_installing_again_keeps_the_old_code, which this branch removes. Found while writing: plain uv tool upgrade trlc-gui installs only the first pull, with uv 0.11.0, 0.11.14 and 0.14.0, so the update command is uv tool upgrade --reinstall trlc-gui everywhere, and the install test pulls and updates twice.
