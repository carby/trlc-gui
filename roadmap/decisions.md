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

## 2026-12-23: trlc-gui supports the CPython versions that python.org supports

The supported versions follow python.org's own list (https://devguide.python.org/versions/): a version joins once it is released and the dependencies install on it, and is dropped when it reaches its end of life. On 2026-12-23 the list is 3.11 to 3.15. trlc-gui supports 3.11 to 3.14 (Python_Project); 3.15 waits for trlc (item python-3-15), and 3.11 reaches its end of life in October 2027. uv guarantees them all (its own list is 3.10 to 3.15 on the same day), so it needs no list of its own. Free-threaded builds stay out while trlc's cvc5 has no wheels for them.

## 2026-12-23: Installing on uv's own Python needs uv 0.14.0 or newer

0.14.0 is the oldest uv seen to download Python builds whose Tk smooths text; 0.13.7's don't, though both offer a CPython 3.12.16, so the Python version can't tell them apart. Older versions of uv aren't supported for that install, since uv is easy to upgrade. uv keeps a build it already has, so a user with an older one gets a working trlc-gui with unsmoothed text and the message of Unsmoothed_Text_Hint; nothing more is done for that case. This holds for uv-python-by-default, once that is built; today's install, on the distribution's Python, still works with the uv that README.md names.

## 2026-12-24: trlc-gui is installed on uv's own Python 3.13 by default, and checked on it

The normal install is `uv tool install --managed-python --python 3.13`, with uv 0.14.0 or newer, and the project's environment and the merge gate use the same Python, so the checks test what users get. This carries out the decision of 2026-12-22 and replaces /usr/bin/python3 as the way to install. The distribution's Python stays supported, and is tested with `scripts/check --python /usr/bin/python3`. Rejected: 3.14, since uv answers it with a free-threaded build when that is the only 3.14 it has, and trlc's cvc5 has no wheels for one; keeping the gate on the distribution's Python, which would test the alternative install and leave the normal one to runs by hand.

## 2026-12-24: A machine without fonts gets a message of trlc-gui's own

uv's Python can't bring fontconfig and a font as python3-tk does, and without them Tk fails with a long Tcl error that doesn't say what to install. trlc-gui names the package and exits with status 1, and README.md lists the problem (Missing_Fonts_Hint). Rejected: only listing it in README.md, which a user who installs from PyPI may never see.

## 2026-12-24: Jagged text is an acceptable fallback that only README.md deals with

On a Tk without Xft, trlc-gui starts with text that isn't smoothed and prints nothing about it. README.md says before the install what smooth text needs, uv 0.14.0 or newer and uv python upgrade 3.13, and lists the same cure as a known problem. This removes Unsmoothed_Text_Hint and replaces the part of the decision of 2026-12-23 on uv 0.14.0 that relies on its message; uv 0.14.0 stands. Jagged text works, so it isn't worth a message at every start. The one exception seen, uv's CPython 3.13.5, aborts on some machines at any text label in any program; the same command replaces it, and README.md lists it. A check during the install isn't possible: uv tool install runs none of trlc-gui's code. A machine without fonts still gets its message (Missing_Fonts_Hint), since there no window can open. scripts/check still asks for a Tk with Xft, which the font tests need.

## 2026-12-24: Debian is the reference, and README.md talks of Python versions, not distributions

README.md says which Python versions trlc-gui works on and gives one set of instructions, held to working on Debian and tested in the official Python container images, which run it. uv brings the Python, so which distribution ships which version no longer matters to a user. Other distributions aren't tested or listed: Debian's derivatives are close to it, and the further from Debian a user has chosen to go, the more they are used to working such things out. Package names appear only in the known problems. Rejected: a table of distributions, and containers of each.

## 2026-12-25: trlc-gui is licensed under GPLv3 or later

The loader has a copy of part of trlc, and trlc-gui runs on trlc, which is GPLv3 or later, so trlc-gui has to be passed on under the GPL's terms; the same "or later" lets code move both ways (License). The copyright line names Tommy Derngren. Rejected: MIT or Apache-2.0, which could cover only the parts not from trlc, while what users get would still fall under the GPL; a license header in every source file, since LICENSE, the package metadata and README.md say it.

## 2026-12-26: Master is linear: each pull request is squashed into one commit by a gate on GitHub

The hosted merge gate checks one squashed commit for each pull request, one pull request at a time, and refuses a branch that is not based on the newest master. This is to replace the gate in each clone, its merge commits, its check of every commit of a branch and its skipping of tests. The old merge commits stay in the history. Rejected: a merge queue, since there are too few pull requests; checking every commit of a branch, which only merge commits need. If pull requests become more frequent, the gate first does the rebasing and accepts branches based on an older master, so that it runs without anyone trying again, and much later a merge queue takes over.

## 2026-12-27: Only new and removed product requirements can make a major version

From 1.0.0 on, a release is a major version if it removes an implemented requirement in requirements/gui.trlc. If it implements one, it is a minor version, or a major one if the author asks for that. If it changes the description of one, the author says whether it is a patch or a minor version. Anything else is a patch (Version_Request_Check). Before 1.0.0 there are no major versions, and 1.0.0 is made only when asked for by number, by a change that implements or removes a requirement. Rejected: every new requirement as a major version, which would be simpler to check, but doesn't follow semver.org and raises the major number with each feature until it warns nobody; and a rule of its own for a dropped Python version, which counts as a changed description.

## 2026-12-28: The merge gate calculates the version, and the author can override it

The gate calculates which part of the version a change raises from the product requirements it implements or removes: a removed one makes a major version, a new one a minor, anything else a patch, and before 1.0.0 a major counts as a minor (Semantic_Version). A line 'Release: major', 'Release: minor' or 'Release: patch' in the commit message replaces the result, and only the repository's owner may ask for a major version so, which is also how 1.0.0 is made (Version_Override). This replaces the decision of 2026-12-27 on versions, whose rules were too complicated. Rejected: having every author name the version and a check on each push refuse a wrong one; having to name one when a requirement's text changes; asking for 1.0.0 by number.

## 2026-12-28: trlc-gui is installed from PyPI on the user's own Python, and no command names a version

Users install with pip or uv into an existing virtual environment, or with uv tool install on the system's Python (Install_From_PyPI). uv's own Python is one more Python to install on, no longer the normal one, so Tkinter becomes something the user's Python must have (Python_With_Tk). This replaces the decision of 2026-12-24 to install on uv's Python 3.13, and the part of the decision of 2026-12-22 that aims for an install that needs uv alone. Installing from a clone is for developers, and its command may still name a version. Tried on 2026-12-28 with uv 0.14.0: with --managed-python and no version, uv takes Python 3.15 or a free-threaded 3.14 where it can, and trlc installs on neither. Rejected: naming 3.13 or a range of versions in the command; pipx, one more way to test for what uv does already; pip install --break-system-packages, which can conflict with the distribution's packages; a requirement on installing trlc-gui in a CI job.

## 2026-12-28: One pipeline delivers to every external service, and the package decides a release

The delivery pipeline is for any external service that has to follow master, each with a requirement of its own (Delivery_Pipeline); PyPI and GitHub releases come first. A release is made when src/, LICENSE, or the project's metadata or build system in pyproject.toml changes (Release_On_Package_Change, until now Release_On_Source_Change). The first version is 0.1.0. The tag holds the version, and pyproject.toml the placeholder 0.0.0. TestPyPI is for trials started by hand. Rejected: a release for every change of README.md, most of which are for developers, though PyPI's page then waits for the next release; a release for uv.lock and the development dependencies, which no user gets; sending each release to TestPyPI first, whose outages would stop it.

## 2026-12-30: Rust with egui was blocked by what trlc's command gives, not rejected for good

trlc-gui could have been written in Rust with egui. But trlc's command doesn't give all the data that the GUI shows: the source locations of records, all the sections they are in, and which diagnostics belong to them are missing (Use_TRLC_API). A GUI in Rust would have needed a TRLC parser of its own, whose results could differ from trlc's. So Python, whose trlc package has more of the data, is the only practical language for now, and Tkinter the simplest window for it. If the data yielded by the trlc CLI is more complete one day, the question can be opened again. The aim until then is to use only trlc's Python API; what still needs its internals is in docs/trlc-upstream-wishlist.md.
