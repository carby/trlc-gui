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

## Supported platforms

- **Linux**, including Linux under WSL 2 on Windows. trlc-gui isn't
  supported on macOS or on Windows outside WSL.
- **CPython 3.11**, which the install command below gets for you and the
  tests run on. trlc also installs on CPython 3.12 to 3.14, which aren't
  tested, but not on a free-threaded build such as `3.14t`, nor on 3.15
  yet.
- **A display**: an X11 desktop, a Wayland one with XWayland (most have
  it), or WSLg under WSL.

## Before you install

You need:

- **uv 0.6.8 or newer**: check with `uv --version`. To install it, see
  [uv's installation guide](https://docs.astral.sh/uv/getting-started/installation/),
  for example `curl -LsSf https://astral.sh/uv/install.sh | sh`, which
  needs curl. Update an older uv with `uv self update`.
- **git**: on Debian or Ubuntu, `sudo apt install git`.
- **Network access** to the Python package index (PyPI) and to uv's Python
  downloads.

You don't need to install Python, Tkinter or any other system package: uv
downloads a Python that has Tkinter built in.

## Install, update and uninstall

trlc-gui isn't on PyPI yet, so you install it from a clone of its
repository. Ask whoever pointed you to trlc-gui for the repository's URL
or path, and clone it:

```bash
git clone <repository> trlc-gui
cd trlc-gui
```

**Install** the `trlc-gui` command:

```bash
uv tool install --managed-python --python 3.11 .
```

Both options matter. `--managed-python` uses one of uv's own Python
builds, which always include Tkinter. `--python 3.11` stops uv from
picking a free-threaded Python, which trlc can't install on.

**Update** to newer code: pull it into the clone, then reinstall from it.
uv rebuilds from the directory you installed from, so keep the clone
there. In the clone:

```bash
git pull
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

To build the wheel and the source distribution instead, into `dist/`, run
`uv build` in the clone. You don't need it to install.

## Start it

```bash
trlc-gui path/to/your/requirements
```

Without a directory, it opens the current one. It finds every `.rsl`,
`.trlc` and `.trlc.md` file under the directory, as the `trlc` command
does. File › Open… (Ctrl+O) picks another directory, and F5 reloads.

`trlc-gui --help` lists the options: `--version` prints the versions of
trlc-gui and trlc, for bug reports, and `--debug` prints what each load
found to standard error.

## Known problems

Each entry gives what you see, and the command that fixes it.

**The install fails with `No solution found when resolving dependencies`**,
saying that `cvc5==1.3.4 has no wheels with a free-threading compatible
ABI tag`. uv picked a free-threaded Python. Install with the version
named, in the clone:

```bash
uv tool install --managed-python --python 3.11 .
```

**The install fails with `error: unexpected argument '--managed-python'
found`.** Your uv is older than 0.6.8. Update it, then run the install
command again:

```bash
uv self update
```

If uv came from a package manager rather than uv's installer, update it
with that package manager.

**`trlc-gui` stops at once with `ModuleNotFoundError: No module named
'tkinter'`.** It was installed without `--managed-python`, on a system
Python that has no Tkinter. Reinstall it, in the clone:

```bash
uv tool install --reinstall --managed-python --python 3.11 .
```

**`trlc-gui: command not found`**, or your shell's equivalent, after a
successful install. The
directory uv puts commands in, usually `~/.local/bin`, isn't on your
`PATH`; uv warned about it during the install. Add it, then open a new
terminal:

```bash
uv tool update-shell
```

**`trlc-gui: cannot open a window: no display name and no $DISPLAY
environment variable`**, or another `cannot open a window` error. There's
no display to open a window on, as over SSH without X11 forwarding.
Start trlc-gui from a desktop session, or connect with X11 forwarding:

```bash
ssh -X <host>
```

Under WSL, the display is WSLg, which needs Windows 11, or Windows 10
21H2 or later, and an up-to-date WSL: in Windows, run `wsl --update`,
then `wsl --shutdown`, and start the Linux terminal again.

If something else goes wrong, report it to whoever pointed you to
trlc-gui, with the whole error output and what `trlc-gui --version` and
`uv --version` print.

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

To work on trlc-gui, in a fresh clone:

1. **Install the tools**: uv 0.11 or newer, the version the checks are
   tested with, and git, as above, plus Xvfb, for the tests that open
   windows, and Node.js 18 or newer with npm, for the roadmap CLI. On
   Debian or Ubuntu:

   ```bash
   sudo apt install git xvfb nodejs npm
   npm config set prefix ~/.local
   npm install -g simple-agentic-roadmap-skill@3.1.0
   ```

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

5. **Work on a branch, and merge it** from a checkout of master that has
   no uncommitted changes:

   ```bash
   scripts/merge <branch>
   ```

   It rebases a branch that is behind master, then merges it with the
   checks; the merge only completes if they pass.

Where things are:

- **Requirements**: `requirements/`, in TRLC: `gui.trlc` for the
  application, `process.trlc` for how it is built, tested and installed.
- **Test plan**: `docs/test-plan.md`.
- **Roadmap**: `roadmap/README.md`, with one file per item in
  `roadmap/items/`, and the decisions in `roadmap/decisions.md`.
- **Architecture**: `docs/gui/` for the application, `docs/process/` for
  the development process, both as diagrams.
- **Working on a roadmap item**: `docs/process/roadmap-item-workflow.md`,
  the steps, reviews and approvals from requirement to merge.
