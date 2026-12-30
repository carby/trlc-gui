# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

trlc-gui is a read-only Tkinter desktop browser for requirements written in [TRLC](https://github.com/bmw-software-engineering/trlc). Its own requirements are written in TRLC too, and every test traces to one. Linux only (WSL included), CPython 3.11 to 3.14, by default uv's own 3.13 (`.python-version`), run through uv 0.14.0 or newer.

## Commands

```bash
scripts/check                                        # every check the merge gate runs; needs uv and its Python 3.13, xvfb-run, fc-match and the pinned roadmap CLI
scripts/check --since master                         # the same without the tests that the changes since then can't affect, as the gate and squash-and-push run it
scripts/check --python 3.12                          # the same on another Python: a version uv has downloaded, or an interpreter's path
uv run trlc-gui requirements                         # run the app, here on its own requirements
uv run --locked pytest tests/model                   # tests that need no display
xvfb-run -a uv run --locked pytest tests/ui/test_app.py -k <name>   # UI tests: always under Xvfb
uv run --locked trlc requirements                    # validate the requirements
uv run --locked python scripts/traceability.py       # requirement-to-test report, in build/lobster/
roadmap check                                        # validate the roadmap
scripts/squash-and-push --no-push -F -               # squash the branch, check that commit, push nothing; the message on stdin
scripts/squash-and-push                              # push that commit; only with the user's OK
scripts/merge <number>                               # have the merge gate merge a pull request; only with the user's OK
scripts/setup-github --check                         # compare the GitHub repository's settings with the script's; needs gh, logged in as the owner
```

- `scripts/check` exits 1 if a step failed, and 2 if a tool is missing, or the comparison for `--since` failed, and nothing was checked. There is no linter.
- `scripts/check` has a list for each of its two groups of tests, `tests/process/` and the rest, of the paths that can't affect it. If a new test reads a path on its group's list, take that path off, in `docs/process/activity-diagrams.md` too: nothing else notices.
- UI and system tests are silently **skipped** without a display when run by hand; under `TRLC_GUI_CI=1`, which `scripts/check` sets, they fail instead. Use Xvfb even on a desktop, where real clicks and typing steal the focus from test windows.
- Branch coverage of `trlc_gui` must be at least 98%. `tests/ui/test_responsiveness.py` runs first, alone and without coverage, since tracing and other tests break its timing.
- `scripts/check` then runs each directory of `tests/` at the same time as the others, as a type of its own: process, model, ui, system, and one type for everything else. A test that needs the machine to itself, or that shares anything outside its own temporary directory, breaks this.

## Branches and merging

The main branch is `master` on GitHub, `carby/trlc-gui`. It is linear, and changes only through the merge gate there (`docs/process/merge-gate.md`):

- Never commit on master or push to it. Work on a branch from the newest master.
- **Push only with `scripts/squash-and-push`**, on the working branch. It makes one commit of the branch on top of the newest master, runs `scripts/check` on that commit, and pushes it only if everything passes; the working branch and its commits stay local, as they are. Run it with `--no-push` first, show the user that commit, and push it with the plain command after their OK. After a review, or when master has moved, commit on the same branch and run it again.
- Its message says all that the change does, and is the title and description of the pull request too (`gh pr create --title ... --body-file ...`; not `--fill`, which reads the working branch's own commits): the gate makes those the commit on master, and refuses an empty description. Change both if one changes.
- The gate works out which part of the version a change raises: minor if it implements a product requirement, major if it removes one (minor before 1.0.0), else patch. A line `Release: major`, `Release: minor` or `Release: patch` in both the commit message and the description replaces that; major only by the owner. See `docs/process/merge-gate.md`, section 3.
- **A merge that changes `src/`, `LICENSE` or the project's metadata or build system in `pyproject.toml` publishes a new version on PyPI by itself**, which can't be replaced (`docs/process/delivery.md`). Say so when asking for the OK to merge. The version in `pyproject.toml` is a placeholder, `0.0.0`: never change it.
- Each push has its newest commit checked on GitHub, with `scripts/check`.
- `scripts/merge <number>` starts the gate for the pull request's newest commit, waits and says how it went. It takes one at a time, and refuses a branch that is behind master or has more than one commit: make it one commit on top of master, force-push and start again. Starting it is the owner's approval, so only with the user's explicit OK.
- The gate uses master's `scripts/check` and workflows, so a change to those is first used on the next pull request.
- Update master with `git pull --ff-only`. If that is refused in an old clone, see "For developers" in `README.md`.

## Working on a roadmap item

Follow `docs/process/roadmap-item-workflow.md`; read it before starting an item. In short:

1. Read the item and the requirement it maps to.
2. Change the architecture diagrams in `docs/`. An architect agent reviews the diff, then the user approves it.
3. Plan the implementation and the verification, following `docs/test-plan.md`. Agents that suit the change (architect, DevOps, front-end, UX...) review the plan, then the user approves it.
4. Agents on a cheaper model implement it, in parallel where tasks don't share files.
5. Another agent reviews the finished diff, then the user approves it.
6. `scripts/squash-and-push` pushes the approved commit, and the lead opens the pull request. After the user's OK, an agent on a cheaper model runs `scripts/merge <number>`.

This workflow is a standing request to use subagents for those steps. Never pass a user approval without the user's explicit OK.

## Requirements, tests and roadmap move together

- `requirements/gui.trlc` says what the application does (package `TRLC_GUI`), `requirements/process.trlc` how it is built and tested (package `TRLC_GUI_Process`), and `model.rsl` holds their type and checks (package `TRLC_GUI`). Names in comments and docs such as `Read_Only` or `Latest_Load_Wins` are requirements defined there.
- **Every test needs a tag** as a comment in its body: `# lobster-trace: TRLC_GUI.<Requirement>` (`TRLC_GUI_Process.<Requirement>` for a process requirement), or `# lobster-exclude: <reason>` if it verifies none. The traceability step fails without it.
- Every requirement needs a test, a `verified_without_test` justification, or an open roadmap item whose prose says exactly ``Implement and verify `TRLC_GUI.<Name>` `` (or `` `TRLC_GUI_Process.<Name>` ``). `scripts/traceability.py` matches that phrase, and refuses a requirement that has both a test and the justification.
- A new requirement also gets a row in `docs/test-plan.md`, section 5.
- Work is queued in `roadmap/`, one file per item in `roadmap/items/`. Use the `roadmap` CLI (`new`, `move`, `close`, `decide`) and never edit the index in `roadmap/README.md` or `done.md` by hand: they are generated. Close an item in the same branch as its code.
- Search `roadmap/done.md` and `roadmap/decisions.md` before proposing work. `roadmap/archive/` and `decisions.md` are append-only. Ask before filing an item: people decide its bucket.
- Fix a roadmap mistake that is on master with a new change, not by rewriting history.

## Architecture

`docs/gui/` holds the design as diagrams, and the code is meant to match it: update them when the design changes. Start with `component-diagrams.md` and `package-diagrams.md`.

Data flows one way: a directory goes to `ProjectLoader`, which runs trlc and returns a frozen `Project` snapshot, which `App` hands to the views.

- **Import rules**, enforced by `tests/test_imports.py`: only `model/loader.py` imports trlc; nothing in `model/` imports tkinter; views import only `model.project` and `ui/text_size.py`, never each other, and report events to `App` through callbacks; `App` and the views may import `text_size`, which imports only tkinter; `cli` imports the UI and model late, so `--help` and `--version` need neither Tk nor trlc. An import not drawn in `package-diagrams.md` fails.
- **Threads**: Tk runs only on the main thread. Each load gets its own daemon thread with its own trlc objects, and only frozen data crosses back, through a queue `App` polls every 50 ms. When loads overlap, only the latest one's result is shown. A watcher thread compares file stamps so the UI can offer a reload. `CollectorPause` turns garbage collection off process-wide during loads.
- **Coupling to trlc 4.x**: `loader.py` copies trlc's `perform_checks()` loop, to attach each diagnostic to its record, and turns trlc's `sys.exit` on internal errors into an exception. A test pins the copy to the installed trlc and fails first if trlc changes.
- **File discovery** is shared by the loader and the watcher, so the watcher watches exactly what trlc loads.
- **Never write to the opened project.** trlc is the only allowed runtime dependency (`Minimal_Dependencies`).

## Writing tests

- Tests of anything but the application, such as `scripts/`, `.github/`, `README.md` and `pyproject.toml`, go in `tests/process/`. The rest of `tests/` tests `src/`. No test may change the checkout; nothing enforces that.
- `tests/projects/` holds small TRLC projects. The `project("name")` fixture copies one and fails the test if anything in the copy changes.
- UI tests use the `tk_root` fixture and a real `BackgroundLoader` around a scripted `ProjectLoader`, plus `FakeWatcher`. Wait with `wait_for_load(app)` rather than sleeping: time-dependent code takes its clock and sleep as parameters.
- Don't assume font widths in UI tests. If text must fit, set the font size in pixels.
