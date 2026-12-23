+++
id = "checks-on-any-python"
title = "Run the checks on any supported Python version"
filed = 2026-12-23
gate = "scripts/check runs on a Python given to it, 3.11 to 3.14, says which in its platform line, and fails if the tests ran on another; with none given it runs on the distribution's, as before; it has passed once on each of 3.11, 3.12, 3.13 and 3.14"
closed = 2026-12-23
outcome = "shipped"
shipped_as = "branch checks-on-any-python"
reason = "as-planned"

[refs]
files = ["scripts/check", "tests/test_check_script.py", "tests/test_project.py", "tests/system/test_local_install.py", "tests/conftest.py", "tests/ui/test_app.py"]
+++

Split from `uv-python-by-default` on 2026-12-23: its first step, useful by itself.

trlc-gui supports CPython 3.11 to 3.14 (`Python_Project`), but the checks can only run on the machine's `/usr/bin/python3`, 3.13 here. On the other versions it has only been seen to install and start. `/usr/bin/python3` is written into:
- `scripts/check`, which also unsets `UV_PYTHON`: a hosted job for another version would test `/usr/bin/python3` all the same, and show green;
- `tests/test_project.py`, where a test fails on any other Python;
- `tests/system/test_local_install.py`, which only ever installs on that one;
- `tests/test_check_script.py`, which follows `scripts/check`;
- `.python-version` and `python-preference`, the project's default.

Instead, an option of `scripts/check` names the Python to test, a version or a path, with today's as the default. The script passes it on to uv, still ignores a stray `UV_PYTHON`, and puts the version really used in the platform line; a test fails if the run is on another Python than the one asked for. The path stays only where it is itself what is tested or told, as in README.md's install command and the start-up messages.

**Tried on 2026-12-23**, on the builds uv 0.14.0 downloads (3.11.18, 3.12.16, 3.13.18 and 3.14.11, with Tk 9.0.5): the application works on all four, and three tests don't. `test_project.py` wants the distribution's Python. `test_app.py`'s zoom keys expect Tk 8.6's names, `plus`, `equal` and `minus`, where Tk 9 reports `+`, `=` and `-`; the keys themselves work. `conftest.py` expects no frozen objects at the end, but CPython 3.12 starts with 375 of its own; a run without a load shows it.

What it doesn't do: the merge gate still runs on one version, the default. Every version on every change is `test-every-python-version`, in a hosted CI. What a user installs doesn't change; that is `uv-python-by-default`.

Done when the gate is met, and what failed on a version is fixed or has an item of its own.

**2026-12-23: shipped in branch checks-on-any-python, as planned.** `scripts/check --python` takes a version that uv has downloaded, or an interpreter's path. On 2026-12-23 it passed on 3.11.18, 3.12.16, 3.13.18 and 3.14.11, uv's builds with Tk 9.0.5, and by default on Debian 13's 3.13.5. The three tests that failed on those builds are fixed. A free-threaded build is refused.
