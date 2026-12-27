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
[carby/trlc-gui](https://github.com/carby/trlc-gui) on GitHub. Only its
owner changes its master directly. Everyone else is a contributor, who
proposes changes in pull requests. Steps 5 to 7 say where the two differ.

As a contributor, fork the repository on GitHub first, and clone your fork.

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

2. **Make sure the clone has a local master branch**, as the merge gate
   guards master. A clone whose default branch is another one has none
   until you switch to it:

   ```bash
   git switch master
   ```

   Master has to track the one in carby/trlc-gui. In a clone of that
   repository it already does. In a clone of a fork, make it do so, or it
   follows the fork's master, which may be old:

   ```bash
   git remote add github https://github.com/carby/trlc-gui.git
   git fetch github
   git branch -u github/master master
   ```

3. **Turn on the merge gate**, once per clone. Git doesn't copy hooks or
   their settings with a clone:

   ```bash
   scripts/setup-hooks
   ```

   From then on, a commit made directly on master is refused, and merging
   a branch into master runs every check first.

4. **Run every check**, as the merge gate does:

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

5. **Work on a branch.** How it gets into master depends on who you are.

   **As a contributor**, update master (step 6), commit on a branch from it,
   run every check, and push the branch to your fork:

   ```bash
   git switch -c <branch>
   git commit
   scripts/check
   git push -u origin <branch>
   ```

   Then open a pull request against master of carby/trlc-gui. The merge
   gate checks every commit, so each one has to pass on its own, not only
   the last. Don't merge the branch into your own master, which follows the
   repository's. The pull request needs an approving review of its latest
   commits, by someone other than whoever pushed them last, and the owner
   takes it in.

   **As the owner**, merge the branch from a checkout of master that has no
   uncommitted changes, then push the result:

   ```bash
   scripts/merge <branch>
   git push
   ```

   It rebases a branch that is behind master, then merges it with the
   checks; the merge only completes if they pass. A commit skips tests that
   already passed with the same content, and the merge says so: all of them
   if it changes only `docs/`, those in `tests/process/` if it changes only
   `src/`, and the others if it changes only `scripts/`. To run everything
   anyway:

   ```bash
   CI_FULL=1 scripts/merge <branch>
   ```

   A commit that fails stops the merge and leaves it in progress. Run `git
   merge --abort`, fix the commit on the branch and merge again. If the
   failure wasn't the commit's fault, run it again instead:

   ```bash
   CI_FULL=1 git commit
   ```

   To take in a pull request, don't use GitHub's merge button, which skips
   the merge gate: follow
   [the use cases](docs/process/use-cases.md#3-github-repository), and read
   the commits before anything runs them.

6. **Update master from the remote**, which is carby/trlc-gui. Only
   the owner can push master to it, or move it back. To update, on master,
   with your changes committed or stashed:

   ```bash
   git pull --ff-only
   ```

   It runs no checks and makes no merge commit. While master can be
   updated this way, every merge into it is refused, so update before you
   merge. Without the network, `git merge --ff-only @{upstream}` updates
   to what was last fetched.
   [Diagram 5](docs/process/activity-diagrams.md#5-update-master-from-the-remote)
   gives the reasons for what follows.

   **A plain `git pull` says `Refused: master is behind the remote's
   master`.** Abort the merge it started, then update:

   ```bash
   git merge --abort
   git pull --ff-only
   ```

   **git says `Not possible to fast-forward`.** After a plain `git pull`,
   it is `divergent branches`, `master's tip isn't an ancestor`, or, if
   you pull with rebase, a refusal that leaves a rebase in progress. Both
   your master and the remote's have moved on. If `git status` shows a
   merge in progress, run `git merge --abort` first; if a rebase, `git
   rebase --abort`. List your local merges, oldest first, then move master
   back to where the two parted, update, and merge those branches again in
   that order:

   ```bash
   git log --reverse --merges --first-parent @{upstream}..master
   git reset --keep $(git merge-base master @{upstream})
   git pull --ff-only
   scripts/merge <branch>
   ```

   To bring back a branch you have deleted, run
   `git branch <name> <merge commit>^2` for its merge in that list.

   **`Refused: the remote's master has commits that were made directly on
   it`.** Only the owner can fix this: as a contributor, report it in an
   issue. The owner merges the remote's master through the gate, then
   pushes. This runs the checks on every commit the clone lacks, not only
   the direct one. The reset drops changes you had staged:

   ```bash
   git reset --merge
   git merge --no-ff @{upstream}
   git push
   ```

   If the checks fail, don't push. Run `git merge --abort`, move the
   remote's master back, which only the owner can, and bring the change in
   again on a branch.

   **The refusal says master `must track the remote's master`**, or git
   says `There is no tracking information`. Make master track it, then
   update. The reset puts back the files a refused pull left behind, and
   drops changes you had staged:

   ```bash
   git reset --merge
   git fetch <remote>
   git branch -u <remote>/master master
   git pull --ff-only
   ```

   **`git pull --ff-only` is refused and suggests
   `git merge --no-ff <branch>`.** Your clone's master has the gate from
   before it allowed this update. Put master's files back, and list the
   commits made directly on the remote's master:

   ```bash
   git reset --merge
   git log --oneline --first-parent --no-merges master..@{upstream}
   ```

   If it lists none, turn the hooks off for one command, this once. If it
   lists any, they skipped the gate: merge the remote's master as above
   instead.

   ```bash
   git -c core.hooksPath=/dev/null pull --ff-only
   ```

7. **Set up the GitHub repository**, as the owner. This needs `python3`
   3.11 or newer, and [GitHub's CLI](https://cli.github.com/), `gh`, logged
   in as the owner (`gh auth login`):

   ```bash
   scripts/setup-github
   scripts/setup-github --check
   ```

   The first gives carby/trlc-gui the settings listed in
   [diagram 6](docs/process/activity-diagrams.md#6-apply-the-github-settings),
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
