# trlc-gui

trlc-gui is a desktop application for browsing requirements written in
[TRLC](https://github.com/bmw-software-engineering/trlc), the Treat
Requirements Like Code language. Start it on a directory of `.rsl` and
`.trlc` files, and it shows:

- every record in a tree, by package and section, with how many errors and
  warnings each has;
- the selected record's fields, with links to the records it references;
- every diagnostic trlc reports (parse errors, failed checks and lint
  issues), each tied to its record where it can be.

It loads the files with trlc's own Python package, so it reports the same
errors, warnings and lint issues as the `trlc` command with its default
options. It never writes to the project. When a file
changes on disk, it offers to reload.

## Before you install

You need:

- **Linux**, or WSL 2 on Windows, with a display.
- **git**.
- **uv 0.14.0 or newer**: check with `uv --version`. To install it, see
  [uv's installation guide](https://docs.astral.sh/uv/getting-started/installation/).
  Update an older one with `uv self update`, or the way you installed it.
- **Network access**, to the Python package index (PyPI) and to uv's Python
  downloads.

trlc-gui works with Python 3.11 to 3.14. Free-threaded versions, such as
`3.14t`, are blocked by lack of support in trlc.

## Install, update and uninstall

trlc-gui isn't on PyPI yet, so you install it from a clone of its
repository:

```bash
git clone https://github.com/carby/trlc-gui.git
cd trlc-gui
```

**Install** the `trlc-gui` command:

```bash
uv python upgrade 3.13
uv tool install --managed-python --python 3.13 .
```

The first command is for smooth text: it downloads uv's Python 3.13, about
30 MB, or replaces an older build of it that uv has. Without it, the text may
be jagged.

To install on **the system's Python** instead, run this in place of the two
commands above:

```bash
uv tool install --no-managed-python --python "$(command -v python3)" .
```

It must be Python 3.11 to 3.14, not free-threaded, and have Tkinter.

**Update** to newer code: pull it into the clone, then reinstall from it.
uv rebuilds from the directory you installed from, so keep the clone
there. In the clone:

```bash
git pull --ff-only
uv tool upgrade --reinstall trlc-gui
```

Keep `--reinstall`: the version stays 0.1.0 until releases begin, so
without it uv may keep the code it built before. uv may still say
`Nothing to upgrade`, as the version hasn't changed; the new code is
installed anyway.

**Uninstall**:

```bash
uv tool uninstall trlc-gui
```

## Start it

```bash
trlc-gui path/to/your/requirements
```

Without a directory, it opens the current one. It finds every `.rsl`,
`.trlc` and `.trlc.md` file under the directory, as the `trlc` command
does. File › Open… (Ctrl+O) picks another directory, and F5 reloads.
Ctrl+Plus and Ctrl+Minus make the text larger and smaller, and Ctrl+0 gives
the default size again; the View menu has the same three.

`trlc-gui --help` lists the options: `--version` prints the versions of
trlc-gui and trlc, for bug reports, and `--debug` prints what each load
found to standard error.

## Known problems

Each entry gives what you see, and how to fix it. Run the `uv tool install`
commands in the clone.

**The text is jagged**, with no message, **or `trlc-gui` stops at once with
lines beginning `[xcb]`.** It runs on an older build of uv's Python. Most
only draw jagged text; 3.13.5 stops on some machines. With uv 0.14.0 or
newer, replace the build; you don't need to install trlc-gui again:

```bash
uv python upgrade 3.13
```

If that doesn't help, trlc-gui is installed on another Python: install it
again with the two commands under
[Install](#install-update-and-uninstall).

**`trlc-gui` stops with `trlc-gui: cannot load Tkinter:`** and the reason.
The Python it is installed on has no working Tkinter. If that is Debian's
own `/usr/bin/python3`, install the package, then start trlc-gui again:

```bash
sudo apt install python3-tk
```

For any other Python, install trlc-gui again, on uv's:

```bash
uv python upgrade 3.13
uv tool install --managed-python --python 3.13 .
```

**`trlc-gui` stops with `trlc-gui: cannot open a window: no font was
found`.** The machine has no fonts, as can happen without a desktop.
Install the package that brings one, then start trlc-gui again:

```bash
sudo apt install fontconfig
```

**The install fails with `No solution found when resolving
dependencies`**, saying that `cvc5==1.3.4 has no wheels with a
free-threading compatible ABI tag`. uv picked a free-threaded Python, which
trlc doesn't support yet: cvc5 is one of its dependencies. Install on uv's
Python 3.13:

```bash
uv python upgrade 3.13
uv tool install --managed-python --python 3.13 .
```

**After a system upgrade, `trlc-gui` stops with
`ModuleNotFoundError: No module named 'trlc_gui'`.** You installed it on
the system's Python, and the upgrade replaced that. Rebuild it:

```bash
uv tool upgrade --reinstall trlc-gui
```

**`trlc-gui: command not found`**, or your shell's equivalent, after a
successful install. The directory uv puts commands in, usually
`~/.local/bin`, isn't on your `PATH`; uv warned about it during the
install. Add it, then open a new terminal:

```bash
uv tool update-shell
```

**`trlc-gui: cannot open a window: no display name and no $DISPLAY
environment variable`**, or another `cannot open a window` error that isn't
about fonts. There's no display to open a window on, as over SSH without
X11 forwarding. Start trlc-gui from a desktop session, or connect with X11
forwarding:

```bash
ssh -X <host>
```

Under WSL, the display is WSLg, which needs Windows 11, or Windows 10
21H2 or later, and an up-to-date WSL: in Windows, run `wsl --update`,
then `wsl --shutdown`, and start the Linux terminal again.

If something else goes wrong, report it in the repository's
[issues](https://github.com/carby/trlc-gui/issues), with the whole error
output and what `trlc-gui --version` and `uv --version` print. Don't
report a security vulnerability there, where everyone can read it: use
[GitHub's private report
form](https://github.com/carby/trlc-gui/security/advisories/new).

## Why Python and Tkinter

trlc-gui needs more from trlc than its command line gives. The `trlc`
command prints diagnostics for people to read. Its one machine-readable
output, `--debug-api-dump`, is a debugging aid with no promise of
stability, and it leaves out what the GUI shows: where each record is in
the files, its type and section, and which diagnostics belong to it. A GUI
in another language would need its own TRLC parser, and its results could
differ from trlc's. So trlc-gui uses trlc's Python package, the same code
the `trlc` command runs.

Being in Python, it uses Tkinter for its window. Tkinter is part of
Python's standard library, so trlc is the only package trlc-gui depends
on.

## For developers

The project lives in
[carby/trlc-gui](https://github.com/carby/trlc-gui) on GitHub. Every change
gets to its master through a pull request and the merge gate, which checks it
on GitHub and is started by the project's owner. Everyone else is a
contributor: fork the repository on GitHub first, and clone your fork.

To work on trlc-gui, in a fresh clone:

1. **Install the tools**: uv 0.14.0 or newer, and its Python 3.13, which
   the checks run on; git; fontconfig's `fc-match`, for the font tests;
   Xvfb, for the tests that open windows; and Node.js 18 or newer with npm,
   for the roadmap CLI. On Debian:

   ```bash
   sudo apt install git fontconfig xvfb nodejs npm
   uv python upgrade 3.13
   npm config set prefix ~/.local
   npm install -g simple-agentic-roadmap-skill@3.1.0
   ```

   If the clone already has a `.venv` made on an older 3.13, delete it; uv
   makes it again.

   The prefix lets npm install into `~/.local/bin`, where uv's installer
   put uv, without root. The roadmap CLI must be the version
   `roadmap/roadmap.toml` pins, 3.1.0 today. If it isn't installed,
   `scripts/check` runs that version through `npx`, which needs the
   network.

2. **Run every check**, as the merge gate does:

   ```bash
   scripts/check
   ```

   It checks the requirements and the roadmap, runs the tests under Xvfb
   with coverage, and builds the traceability report. It exits 0 when all
   pass, 1 when one fails, and 2, before checking anything, when a tool is
   missing, which it names. A fresh clone of master passes, so a failure
   there is worth reporting.

   `--python` runs them on another Python: a version that
   `uv python install` has downloaded, such as `3.12`, or the path of an
   interpreter. For example, this runs them on the system's own, which
   needs the python3-tk package:

   ```bash
   scripts/check --python /usr/bin/python3
   ```

3. **Propose a change.** Work on a branch from the newest master. When it is
   done, rebase it onto master if that has moved, squash it into one commit in
   a throwaway branch, with a message that says all that the change does, run
   every check on that commit, and push it:

   ```bash
   git switch -c <branch>-squashed <branch>
   git reset --soft master
   git commit
   scripts/check
   git push origin <branch>-squashed:<branch>
   ```

   Then open a pull request against master of carby/trlc-gui. Its title and
   description become the message of the commit on master, so a pull request
   without a description is refused. GitHub runs every check on the newest
   commit; for a fork, once the owner has allowed it. A pull request of
   several commits is refused when it is to be merged. GitHub's web page adds
   a commit for each change made there, so squash those too.

   The merge gate works out whether the change raises the major, minor or patch
   part of the next version, and says so on the pull request. If that is wrong,
   put a line such as `Release: minor` in the commit message and the
   description. Only the owner may ask for `major`.

   After a review, or when master has moved, change that one commit, rebase
   it onto master, and push again with `git push --force-with-lease`.

4. **Merge a pull request**, as the owner. This needs `python3` 3.11 or newer,
   and [GitHub's CLI](https://cli.github.com/), `gh`, logged in as the owner
   (`gh auth login`). See that the pull request is one commit, and for someone
   else's, approve that commit on GitHub. Then:

   ```bash
   scripts/merge <number>
   ```

   It starts the merge gate for the newest commit, waits, and says how it
   went. The gate runs every check again, and makes the pull request one
   commit on master. It takes one pull request at a time and refuses one that
   is behind master or has several commits: then make it one commit on top of
   master, force-push and start again.
   [The merge gate](https://github.com/carby/trlc-gui/blob/master/docs/process/merge-gate.md)
   describes all of it.

5. **Update master** with `git pull --ff-only`. In a clone of a fork, make
   master follow carby/trlc-gui first:

   ```bash
   git remote add github https://github.com/carby/trlc-gui.git
   git fetch github
   git branch -u github/master master
   ```

   **In a clone from before 2026-12-28 that ran `scripts/setup-hooks`**, turn
   its git hooks off before the first update:

   ```bash
   git config --unset core.hooksPath
   git config --unset branch.master.mergeOptions
   rm -r "$(git rev-parse --git-common-dir)/ci-hooks"
   ```

   Otherwise the update is refused, with advice to merge and push that no
   longer holds: don't follow it.

6. **Set up the GitHub repository**, as the owner, with the tools of step 4
   and from an up-to-date master, since the settings are those in the
   script:

   ```bash
   scripts/setup-github
   scripts/setup-github --check
   ```

   The first gives carby/trlc-gui the settings listed in
   [diagram 6](https://github.com/carby/trlc-gui/blob/master/docs/process/activity-diagrams.md#6-apply-the-github-settings),
   changing only those that differ. The second changes nothing: it names
   each setting that differs, and fails if any does, so it also shows what
   was changed on the web page. Run the first again when the settings in
   the script change.

   The merge gate on GitHub needs the private key of its App, as the secret
   `GATE_APP_KEY` in the environment `gate`. The script reports whether the
   secret is there, but can't set it: while it is missing, both commands
   say so and fail. With the key in `key.pem`, set it once the first
   command has made the environment:

   ```bash
   gh secret set GATE_APP_KEY --repo carby/trlc-gui --env gate < key.pem
   ```

   To repair master, or a gate too broken to merge its own repair, turn the
   ruleset `master` off on GitHub, under *Rulesets* in the repository's
   settings, push the repair, and turn it on again with
   `scripts/setup-github`.

To build the wheel and the source distribution into `dist/`, run
`uv build`. Installing doesn't need it.

Where things are:

- **Requirements**: `requirements/`, in TRLC: `gui.trlc` for the
  application (package `TRLC_GUI`), `process.trlc` for how it is built,
  tested and installed (package `TRLC_GUI_Process`).
- **Test plan**: `docs/test-plan.md`.
- **Roadmap**: `roadmap/README.md`, with one file per item in
  `roadmap/items/`, and the decisions in `roadmap/decisions.md`.
- **Architecture**: `docs/gui/` for the application, `docs/process/` for
  the development process, both as diagrams.
- **Working on a roadmap item**: `docs/process/roadmap-item-workflow.md`,
  the steps, reviews and approvals from requirement to merge.

## License

Copyright (C) 2026 Tommy Derngren

trlc-gui is free software: you can redistribute it and/or modify it under
the terms of the GNU General Public License as published by the Free
Software Foundation, either version 3 of the License, or (at your option)
any later version. It comes without any warranty. The full text is in
`LICENSE`.

Part of `src/trlc_gui/model/loader.py` is copied from
[TRLC](https://github.com/bmw-software-engineering/trlc), copyright
BMW AG, under the same license.
