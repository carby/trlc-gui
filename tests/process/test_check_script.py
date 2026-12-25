"""scripts/check's look at the machine, before any step (Run_CI_Locally,
Python_With_Tk), and its tests keys, its skipping of the two groups of tests
and its moving paths aside (Skip_Unaffected_Tests, Skip_Tests_By_Group).

The script under test is HEAD's, from git, not the file in the working
tree: the merge gate copies master's scripts/check into the worktree it
checks, so a test of the file would test the old script, fail, and stop the
very merge that brings the new one. A change to the script is therefore
seen by these tests only once committed.

It runs in a temporary directory, with stubs for every tool it looks for or
runs, so no real step ever starts. Where it needs git, it is the real one, in
a small repository there, with no network.
"""

import os
import re
import shutil
import signal
import subprocess
from pathlib import Path

import pytest
from conftest import expected_python

ROOT = Path(__file__).resolve().parents[2]

# What the script may use besides the stubs.
ORDINARY = ("dirname", "git", "grep", "mkdir", "mktemp", "mv", "rmdir", "sed",
            "uname")
STUBBED = ("uv", "xvfb-run", "roadmap", "npx", "fc-match")

STEERING = ("UV_PYTHON", "UV_PYTHON_PREFERENCE", "UV_MANAGED_PYTHON",
            "UV_NO_MANAGED_PYTHON", "UV_PROJECT_ENVIRONMENT", "UV_NO_CONFIG",
            "UV_NO_SYNC", "UV_PROJECT", "UV_WORKING_DIR",
            "UV_NO_DEV", "UV_NO_DEFAULT_GROUPS", "UV_NO_GROUP",
            "PYTHONHOME", "PYTHONPATH", "PYTEST_ADDOPTS", "COVERAGE_RCFILE")
# What the stubs log: those, and what the script tells the tests.
LOGGED = STEERING + ("TRLC_GUI_PYTHON",)
FIND = "uv python find --system --managed-python "
# The calls of uv and xvfb-run that only look at the machine.
LOOKS = (FIND, "uv python dir ", "uv --version ", "xvfb-run probe ")
# A .python-version naming the machine's own stand-in interpreter.
OWN = "{python}\n"
UV_VERSION = "uv 0.14.0 (x86_64-unknown-linux-gnu)"


def committed(path):
    return subprocess.run(
        ["git", "show", f"HEAD:{path}"], cwd=ROOT, check=True,
        capture_output=True, text=True).stdout


def executable(path, text):
    path.write_text("#!/bin/sh\n" + text)
    path.chmod(0o755)


def stub_python(path, version, tkinter=True, font_system="xft",
                build="('main', 'Aug 10 2026 12:06:59')"):
    """An interpreter that answers the four things the script asks of it,
    only with -I. font_system None is a Tk that fails when asked for it, and
    build None a Python that can't say when it was built."""
    path.parent.mkdir(parents=True, exist_ok=True)
    probe = (f"echo fontsystem={font_system}" if font_system
             else "echo '_tkinter.TclError: no font' >&2; exit 1")
    built = f'echo "{build}"' if build else "exit 1"
    executable(path, f"""[ "$1" = -I ] || exit 9
case "$3" in
    "import tkinter") exit {0 if tkinter else 1} ;;
    *fontsystem*) echo 'Fontconfig warning: noise' >&2; {probe} ;;
    *python_build*) {built} ;;
    *) echo {version} ;;
esac
""")


def git_environment(ceiling):
    """Without git's variables, which the merge gate's hooks export, without
    the machine's configuration, and with no repository above ceiling."""
    env = {name: value for name, value in os.environ.items()
           if not name.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
               GIT_CEILING_DIRECTORIES=str(ceiling),
               GIT_AUTHOR_NAME="A", GIT_AUTHOR_EMAIL="a@example.invalid",
               GIT_COMMITTER_NAME="A", GIT_COMMITTER_EMAIL="a@example.invalid")
    return env


def run_check(where, version="3.13.5", tkinter=True, font_system="xft",
              pinned=OWN, without=(), env=(), args=(), cwd=None, found=None,
              refused=None, checkout=None, uv_version=UV_VERSION,
              in_steps=(), git_fails=None, **python_says):
    """Run the script, with args, from cwd on a stand-in machine.

    Its own interpreter is where/python3, which version None leaves out, and
    pinned is its .python-version, None for no such file. without names
    tools it lacks. found is what uv python find answers, None for no such
    build, and refused is the error of a uv that can't run in the project.
    checkout is a repository that holds the script and what goes with it,
    to run instead of files written to where. in_steps pairs the start of a
    uv command line with shell commands for the stub to run then.
    git_fails is part of a git command line that fails then.
    python_says goes to stub_python().
    Returns the finished process and the stubs' log, a line per call."""
    where.mkdir(exist_ok=True)
    log = where / "log"
    log.write_text("")
    (where / "bin").mkdir(exist_ok=True)
    python = where / "python3"
    toml = committed("roadmap/roadmap.toml")
    if checkout is None:
        checkout = where
        for name in ("scripts", "roadmap"):
            (where / name).mkdir()
        (where / "scripts" / "check").write_text(committed("scripts/check"))
        if pinned is not None:
            (where / ".python-version").write_text(
                pinned.format(python=python))
        (where / "roadmap" / "roadmap.toml").write_text(toml)
    pin = re.search(r'^version *= *"(.*)"', toml, re.MULTILINE)[1]

    for name in ORDINARY:
        link = where / "bin" / name
        if not link.is_symlink():
            link.unlink(missing_ok=True)
            link.symlink_to(shutil.which(name))
    if git_fails:
        # Not written through the link, to the real one.
        (where / "bin" / "git").unlink()
        executable(where / "bin" / "git",
                   f'case "$*" in *"{git_fails}"*)\n'
                   "    echo fatal: it fails >&2; exit 128 ;;\nesac\n"
                   f'exec {shutil.which("git")} "$@"\n')
    for name in STUBBED:
        if name in without:
            (where / "bin" / name).unlink(missing_ok=True)
            continue
        seen = "".join(f' {var}="${{{var}-unset}}"' for var in LOGGED)
        note = f"echo {name} \"$@\"{seen} >> '{log}'\n"
        answer = f'echo "roadmap {pin}"\n' if name == "roadmap" else ""
        if name == "uv":
            find = (f"echo '{found}'" if found else
                    "{ echo 'error: No interpreter found' >&2; exit 2; }")
            answer = (f'[ "$1 $2" != "python find" ] || {find}\n'
                      f'[ "$1" != --version ] || echo \'{uv_version}\'\n')
            if refused:
                answer += (f'[ "$1 $2" != "python dir" ] || '
                           f"{{ echo '{refused}' >&2; exit 2; }}\n")
            for start, commands in in_steps:
                answer += f'case "$*" in "{start}"*)\n{commands}\n;; esac\n'
        if name == "xvfb-run":
            # It runs its command. The probe's program is many lines long,
            # so only its interpreter is noted.
            note = (f'if [ "$3 $4" = "-I -c" ]; then\n'
                    f"    echo xvfb-run probe \"$2\" >> '{log}'\n"
                    f"else\n    {note}fi\n")
            answer = '[ "$1" != -a ] || shift\nexec "$@"\n'
        executable(where / "bin" / name, note + answer)
    if version is not None:
        stub_python(python, version, tkinter, font_system, **python_says)
    else:
        python.unlink(missing_ok=True)

    def interruptible():
        # A shell can't trap a signal that was ignored when it started, as
        # they are in a background job.
        for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP,
                       signal.SIGQUIT, signal.SIGPIPE):
            signal.signal(number, signal.SIG_DFL)

    isolated = {name: value
                for name, value in git_environment(where.parent).items()
                if name.startswith("GIT_")}
    done = subprocess.run(
        ["/bin/sh", str(checkout / "scripts" / "check"), *args],
        cwd=cwd or checkout,
        capture_output=True, text=True, timeout=30, preexec_fn=interruptible,
        env={"PATH": str(where / "bin"), **isolated, **dict(env)})
    return done, log.read_text().splitlines()


def platform_line(done):
    line, = [line for line in done.stdout.splitlines()
             if line.startswith("check: platform: ")]
    return line


def step_calls(calls):
    """The stubs' calls made by the steps."""
    return [call for call in calls
            if call.startswith(("uv ", "xvfb-run "))
            and not call.startswith(LOOKS)]


def steps_run(done, calls):
    """Whether the script ran anything of the steps: asking for the roadmap
    CLI's version, or uv and Tk about the Python, is not."""
    return "==>" in done.stdout or bool(step_calls(calls))


def got(call, var, value):
    """Whether a logged call had var set to value, "unset" for not at all."""
    return f" {var}={value} " in f"{call} "


def only_missing(done, calls):
    """What a run that checked nothing lists as missing: exactly one thing,
    before any step."""
    assert done.returncode == 2, done.stdout + done.stderr
    listed, = re.findall(r"^check: environment: missing: (.*)$",
                         done.stdout, re.MULTILINE)
    assert " " not in listed
    assert not steps_run(done, calls)
    assert done.stderr == ""
    return listed


@pytest.mark.parametrize("machine, missing, reason", [
    ({"version": None}, "python3", "python3 is absent"),
    ({"version": "3.10.12"}, "python-3.11-to-3.14", "is Python 3.10.12, not"),
    ({"version": "3.15.0"}, "python-3.11-to-3.14", "is Python 3.15.0, not"),
    ({"tkinter": False}, "python3-tk", "can't import tkinter"),
    ({"without": ("fc-match",)}, "fc-match", "fc-match, which"),
    ({"without": ("uv",)}, "uv", "uv isn't on the PATH"),
    ({"without": ("xvfb-run",)}, "xvfb-run", "xvfb-run isn't on the PATH"),
    ({"without": ("roadmap", "npx")}, "roadmap-", "The roadmap CLI "),
    ({"args": ("--python", "3.12")}, "python-3.12",
     "Download it with: uv python install 3.12"),
    ({"args": ("--python", "3.12"), "without": ("uv",)}, "uv",
     "uv isn't on the PATH"),
    ({"args": ("--python", "/nowhere/python3")}, "python3",
     "/nowhere/python3 is absent"),
    ({"version": "3.14.0t"}, "python-with-GIL",
     "is a free-threaded build, Python 3.14.0t"),
], ids=["no-python", "python-3.10", "python-3.15", "no-tkinter",
        "no-fc-match", "no-uv", "no-xvfb-run", "no-roadmap",
        "version-not-downloaded", "version-without-uv", "path-absent",
        "free-threaded"])
def test_a_missing_tool_exits_2_before_any_step(
        tmp_path, machine, missing, reason):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # lobster-trace: TRLC_GUI.Python_With_Tk
    done, calls = run_check(tmp_path, **machine)
    # Nothing else is missing; the roadmap CLI's name ends in its version.
    assert only_missing(done, calls).startswith(missing)
    assert reason in done.stdout
    assert "fontconfig and xvfb. For the roadmap CLI:" in done.stdout
    # Not the distribution's Python, so not its packages.
    assert "python3, python3-tk," not in done.stdout


def test_the_distributions_python_is_named_with_its_packages(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    done, calls = run_check(
        tmp_path, args=("--python", "/usr/bin/python3-nowhere"))
    assert only_missing(done, calls) == "python3"
    assert "python3, python3-tk, fontconfig and xvfb" in done.stdout


@pytest.mark.parametrize("version", ["3.11.2", "3.14.0", None])
def test_the_platform_line_ends_with_the_python_version(tmp_path, version):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # Without an interpreter it stays one line, with no error text in it.
    done, _ = run_check(tmp_path, version=version)
    line = platform_line(done)
    if version is None:
        assert "Python" not in line and "not found" not in line
    else:
        assert line.endswith(f", Python {version}")
    assert done.stdout.splitlines()[1] == ""
    assert done.stderr == ""


@pytest.mark.parametrize("env", [{}, {var: "1" for var in LOGGED}],
                         ids=["no-stray", "stray"])
def test_the_steps_run_without_what_steers_uv_or_python(tmp_path, env):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # lobster-trace: TRLC_GUI.Python_With_Tk
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # Without --python, the steps get nothing that names a Python, and the
    # tests are told of the one .python-version names, over any stray value.
    done, calls = run_check(tmp_path, env=env)
    assert done.returncode == 0, done.stdout + done.stderr
    assert any(call.startswith("uv ") for call in calls)
    assert not any(call.startswith(FIND) for call in calls)
    for call in step_calls(calls):
        for var in STEERING:
            assert got(call, var, "unset"), call
        assert got(call, "TRLC_GUI_PYTHON", tmp_path / "python3"), call


@pytest.mark.parametrize("env", [{}, {var: "1" for var in LOGGED}],
                         ids=["no-stray", "stray"])
@pytest.mark.parametrize("named", ["version", "absolute", "relative"])
def test_the_steps_run_on_the_python_the_option_names(tmp_path, named, env):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # lobster-trace: TRLC_GUI.Python_Project
    # Run from another directory, which a relative path is relative to.
    elsewhere = tmp_path / "elsewhere"
    python = elsewhere / "other" / "bin" / "python3"
    stub_python(python, "3.12.7")
    option = {"version": "3.12", "absolute": str(python),
              "relative": "other/bin/python3"}[named]
    done, calls = run_check(
        tmp_path, args=("--python", option), cwd=elsewhere, env=env,
        found=python if named == "version" else None)
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stderr == ""
    assert platform_line(done).endswith(f", Python 3.12.7 ({python})")

    finds = [call for call in calls if call.startswith("uv python find ")]
    if named == "version":
        find, = finds
        assert find.startswith(f"{FIND}3.12 ")
        for var in STEERING:
            assert got(find, var, "unset"), find
    else:
        assert not finds

    steps = step_calls(calls)
    assert any(call.startswith("uv ") for call in steps)
    assert any(call.startswith("xvfb-run ") for call in steps)
    given = {"UV_PYTHON": python,
             "UV_PYTHON_PREFERENCE": "managed",
             "UV_PROJECT_ENVIRONMENT": "build/venv-3.12.7",
             "TRLC_GUI_PYTHON": python}
    for call in steps:
        for var in LOGGED:
            assert got(call, var, given.get(var, "unset")), call


@pytest.mark.parametrize("args", [
    ("--pyton", "3.12"), ("3.12",), ("--python",), ("--python", ""),
    ("--python", "--help"), ("--python=3.12",),
    ("--python", "3.12", "3.13"),
], ids=["unknown", "no-option", "no-value", "empty-value", "dash-value",
        "joined", "extra"])
def test_a_usage_error_exits_2_and_runs_nothing(tmp_path, args):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    done, calls = run_check(tmp_path, args=args)
    assert done.returncode == 2
    assert done.stderr.startswith("usage: scripts/check ")
    assert done.stdout == "" and calls == []


@pytest.mark.parametrize("pinned", ["3.12\n", "3.12"],
                         ids=["newline", "no-newline"])
def test_the_default_can_be_a_version(tmp_path, pinned):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # lobster-trace: TRLC_GUI.Python_With_Tk
    python = tmp_path / "uvs" / "python3"
    stub_python(python, "3.12.7")
    done, calls = run_check(tmp_path, pinned=pinned, found=python)
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stderr == ""
    assert platform_line(done).endswith(", Python 3.12.7")
    find, = [call for call in calls if call.startswith("uv python find ")]
    assert find.startswith(f"{FIND}3.12 ")
    assert f"xvfb-run probe {python}" in calls
    # uv reads .python-version itself, so the steps aren't given a Python.
    for call in step_calls(calls):
        for var in STEERING:
            assert got(call, var, "unset"), call
        assert got(call, "TRLC_GUI_PYTHON", python), call


def test_the_default_can_be_a_relative_path(tmp_path):
    # lobster-trace: TRLC_GUI.Python_With_Tk
    # Relative to the checkout, wherever the script is run from.
    (tmp_path / "elsewhere").mkdir()
    done, calls = run_check(tmp_path, pinned="./python3\n",
                            cwd=tmp_path / "elsewhere")
    assert done.returncode == 0, done.stdout + done.stderr
    assert platform_line(done).endswith(", Python 3.13.5")
    assert not any(call.startswith(FIND) for call in calls)


@pytest.mark.parametrize("pinned", [
    None, "", "\n", "3.13\n3.12\n", "3.13\n3.12", "3.13\n\n", "# 3.13\n",
    "3.13#\n", "3.13 3.12\n", " 3.13\n", "3.13\r\n", "-3.13\n",
], ids=["absent", "empty", "empty-line", "two-lines", "two-unended",
        "blank-line", "comment", "hash", "two-words", "indented", "crlf",
        "dash"])
def test_a_python_version_file_not_of_one_line_exits_2(tmp_path, pinned):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # lobster-trace: TRLC_GUI.Python_With_Tk
    # uv would find a build, if it were asked.
    python = tmp_path / "uvs" / "python3"
    stub_python(python, "3.13.5")
    done, calls = run_check(tmp_path, pinned=pinned, found=python)
    assert only_missing(done, calls) == ".python-version"
    assert ".python-version must hold one line" in done.stdout
    assert "Fix it in the commit" in done.stdout


@pytest.mark.parametrize("pinned", [None, "# 3.13\n3.12\n"],
                         ids=["absent", "not-one-line"])
def test_the_option_leaves_python_version_unread(tmp_path, pinned):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    done, _ = run_check(tmp_path, pinned=pinned,
                        args=("--python", str(tmp_path / "python3")))
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stderr == ""


@pytest.mark.parametrize("pinned, args", [
    (OWN, ()), ("3.13\n", ()), (OWN, ("--python", "3.13")),
    (OWN, ("--python", "/nowhere/python3")),
], ids=["path", "version", "option-version", "option-path"])
def test_a_uv_that_cant_run_here_is_all_that_is_reported(
        tmp_path, pinned, args):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # The Python has faults of its own, which aren't reported with it.
    error = "error: Required uv version >=9 does not match"
    done, calls = run_check(tmp_path, pinned=pinned, args=args,
                            tkinter=False, refused=error)
    assert only_missing(done, calls) == "uv"
    assert error in done.stdout


@pytest.mark.parametrize("args", [(), ("--python", "3.13")],
                         ids=["default", "option"])
def test_a_version_uv_doesnt_find_is_reported_with_uvs_error(tmp_path, args):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    done, calls = run_check(tmp_path, pinned="3.13\n", args=args)
    assert only_missing(done, calls) == "python-3.13"
    assert "Download it with: uv python install 3.13" in done.stdout
    assert "error: No interpreter found" in done.stdout


def test_a_tk_with_xft_passes_whatever_else_it_prints(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # lobster-trace: TRLC_GUI.Python_With_Tk
    done, calls = run_check(tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"xvfb-run probe {tmp_path / 'python3'}" in calls
    assert done.stderr == ""


@pytest.mark.parametrize("font_system", ["x11", "unknown"])
@pytest.mark.parametrize("named", ["version", "path"])
def test_a_tk_without_xft_exits_2_before_any_step(
        tmp_path, named, font_system):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # lobster-trace: TRLC_GUI.Python_With_Tk
    python = tmp_path / "uvs" / "python3"
    stub_python(python, "3.12.7", font_system=font_system)
    option = {"version": "3.12", "path": str(python)}[named]
    done, calls = run_check(
        tmp_path, args=("--python", option),
        found=python if named == "version" else None)
    assert only_missing(done, calls) == "Tk-with-Xft"
    assert f"it answers {font_system}." in done.stdout
    # A newer build of the same version is advised only for uv's builds.
    advised = "uv python upgrade 3.12" in done.stdout
    assert advised == ("0.14.0 or newer" in done.stdout)
    assert advised == (named == "version")


def test_a_default_version_without_xft_is_advised_an_upgrade(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    python = tmp_path / "uvs" / "python3"
    stub_python(python, "3.13.5", font_system="x11")
    done, calls = run_check(tmp_path, pinned="3.13\n", found=python)
    assert only_missing(done, calls) == "Tk-with-Xft"
    assert "uv python upgrade 3.13" in done.stdout


def test_a_tk_that_fails_when_asked_is_shown_its_error(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # Not as a Tk without Xft, which another Python would cure.
    done, calls = run_check(tmp_path, font_system=None, pinned=OWN)
    assert only_missing(done, calls) == "working-Tk"
    assert "_tkinter.TclError: no font" in done.stdout
    assert "upgrade" not in done.stdout


def test_tk_isnt_asked_without_xvfb_run(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    done, calls = run_check(tmp_path, font_system="x11",
                            without=("xvfb-run",))
    assert only_missing(done, calls) == "xvfb-run"


@pytest.mark.parametrize("named, patch", [("3.12", False), ("3.12.7", True)])
def test_the_upgrade_advice_leaves_out_a_patch_number(tmp_path, named, patch):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # 3.12.7 would find the same build again after the upgrade.
    python = tmp_path / "other" / "python3"
    stub_python(python, "3.12.7", font_system="x11")
    done, calls = run_check(tmp_path, args=("--python", named), found=python)
    assert only_missing(done, calls) == "Tk-with-Xft"
    assert "uv python upgrade 3.12\n" in done.stdout
    assert ("name the version as 3.12," in done.stdout) is patch


def ask_tk(before=""):
    """Run the script's own question to Tk, which the stand-in interpreters
    only pretend to answer, on the Python the tests run on."""
    probe = re.search(r"^xft_probe='(.*?)'$", committed("scripts/check"),
                      re.MULTILINE | re.DOTALL)[1]
    return subprocess.run([expected_python(), "-I", "-c", before + probe],
                          capture_output=True, text=True, timeout=60)


def test_the_question_to_tk_is_answered_by_a_real_one(tk_root):
    # lobster-trace: TRLC_GUI.Python_With_Tk
    done = ask_tk()
    assert (done.returncode, done.stdout) == (0, "fontsystem=xft\n"), \
        done.stderr


@pytest.mark.parametrize("fails, answer", [
    (None, "fontsystem=x11\n"),
    ("::tk::pkgconfig", "fontsystem=unknown\n"),
    ("measure", ""),
    ("Tk", ""),
], ids=["another-font-system", "no-such-command", "no-font", "no-display"])
def test_the_question_to_tk_tells_no_xft_from_no_answer(fails, answer):
    # lobster-trace: TRLC_GUI.Python_With_Tk
    # tkinter with a stand-in for Tk, which fails at one point.
    before = f"""
import tkinter, tkinter.font
def reach(point):
    if point == {fails!r}:
        raise tkinter.TclError("fails at " + point)
class Root:
    def __init__(self):
        reach("Tk")
        self.tk = self
    def call(self, command, *rest):
        reach(command)
        return "x11"
class Font:
    def measure(self, text):
        reach("measure")
tkinter.Tk = Root
tkinter.font.nametofont = lambda name: Font()
"""
    done = ask_tk(before)
    assert done.stdout == answer
    assert (done.returncode == 0) is bool(answer)
    assert ("TclError: fails at" in done.stderr) is (not answer)


# The tests keys, the skips and the paths moved aside, for each of the two
# groups of tests (Skip_Unaffected_Tests, Skip_Tests_By_Group).

GROUPS = ("process", "application")
# The design's lists (docs/process/activity-diagrams.md, diagram 2).
BOTH_LEAVE_OUT = ["docs/", "lobster/", "requirements/", "CLAUDE.md",
                  "LICENSE"]
LISTS = {
    "process": ["src/", "tests/", "!tests/process/", "!tests/conftest.py",
                "roadmap/", "!roadmap/roadmap.toml", *BOTH_LEAVE_OUT],
    "application": ["scripts/", ".githooks/", "tests/process/", "README.md",
                    "roadmap/", *BOTH_LEAVE_OUT],
}


def list_path(group):
    return f"scripts/unread-by-{group}-tests"


class Checkout:
    """A small repository with the committed script and lists, on a stand-in
    machine of its own, outside it."""

    def __init__(self, tmp_path):
        self.tmp_path = tmp_path
        self.where = tmp_path / "checkout"
        self.machine = tmp_path / "machine"
        self.where.mkdir()
        self.git("init", "--quiet", "--initial-branch=master")
        for path in ("scripts/check", *map(list_path, GROUPS),
                     "roadmap/roadmap.toml"):
            self.write(path, committed(path))
        self.write(".python-version", "3.13\n")
        self.write(".gitignore", "build/\n__pycache__/\n")
        for path in (".githooks/hook", "CLAUDE.md", "LICENSE", "README.md",
                     "docs/a.md", "docs/.hidden", "lobster/trlc.yaml",
                     "pyproject.toml", "requirements/a.trlc",
                     "roadmap/README.md", "roadmap/.hidden",
                     "roadmap/items/a.md", "src/a.py", "src/b.py",
                     "tests/conftest.py",
                     "tests/process/test_p.py", "tests/test_a.py"):
            self.write(path, f"{path}\n")
        self.commit()

    def git(self, *args, cwd=None):
        return subprocess.run(
            ["git", *args], cwd=cwd or self.where,
            env=git_environment(self.tmp_path), check=True,
            capture_output=True, text=True).stdout

    def write(self, path, text):
        file = self.where / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def commit(self, *options):
        self.git("add", "--all")
        self.git("commit", "--quiet", "--message", "change", *options)

    def files(self):
        """Every file but git's and the reports', with what it holds."""
        found = {}
        for path in sorted(self.where.rglob("*")):
            name = path.relative_to(self.where)
            if name.parts[0] not in (".git", "build") and path.is_file():
                found[str(name)] = path.read_text()
        return found

    def run(self, *args, checkout=None, **machine):
        return run_check(
            self.machine, args=args, checkout=checkout or self.where,
            found=self.machine / "python3", **machine)

    def keys(self, *args, **machine):
        done, _ = self.run("--tests-keys", *args, **machine)
        assert (done.returncode, done.stderr) == (0, ""), done.stdout
        found = re.fullmatch(
            r"process ([0-9a-f]{40})\napplication ([0-9a-f]{40})\n",
            done.stdout)
        assert found, done.stdout
        return dict(zip(GROUPS, found.groups()))

    def changed(self, before):
        """The groups whose key is no longer the one in before."""
        after = self.keys()
        return {group for group in GROUPS if after[group] != before[group]}

    def watch(self, start):
        """A stub's commands, for when a uv command line starting with start
        runs, that note which paths are there."""
        seen = self.tmp_path / "seen"
        return (start, f"""for p in * .[!.]* */* */.[!.]* .[!.]*/*; do
    [ ! -e "$p" ] && [ ! -h "$p" ] || echo "$p"
done > '{seen}'""")

    def seen(self):
        return set((self.tmp_path / "seen").read_text().splitlines())

    def aside(self):
        """The one folder of what couldn't be put back."""
        folder, = (self.where / "build").iterdir()
        return folder


PROCESS = "run --no-sync python -m pytest tests/process"
PYTEST = "run --locked coverage run"
TIMING = "run --locked pytest"
COVERAGE = "run --locked coverage report"
TRACEABILITY = "run --locked python scripts/traceability.py"
RUNS = {"process": [PROCESS], "application": [PYTEST, TIMING]}
STEPS = ["process-tests", "application-tests", "coverage"]


def ran(calls, start):
    """Whether uv was asked for what starts with start."""
    return any(call.startswith(f"uv {start} ") for call in calls)


def ran_group(calls, group):
    return any(ran(calls, start) for start in RUNS[group])


def results(done):
    """The three test steps' results: the last line for each, as the merge
    gate reads them."""
    return list(dict(re.findall(
        rf"^check: ({'|'.join(STEPS)}): (.*)$", done.stdout,
        re.MULTILINE)).items())


def expected(*values):
    return list(zip(STEPS, values))


def test_all_results_are_printed_again_after_what_a_test_prints(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # The application's tests run after the process tests' result is out.
    fake = "echo 'check: process-tests: pass'; echo 'check: FAILED: roadmap'"
    done, _ = checkout.run("--gate", in_steps=[
        (PROCESS, "exit 1"), (PYTEST, fake)])
    assert done.stdout.splitlines()[-7:] == [
        "check: requirements: pass", "check: roadmap: pass",
        "check: process-tests: fail", "check: application-tests: pass",
        "check: coverage: pass", "check: traceability: pass",
        "check: FAILED: process-tests"]


@pytest.fixture
def checkout(tmp_path):
    return Checkout(tmp_path)


@pytest.mark.parametrize("group", GROUPS)
def test_the_committed_lists_are_the_designs(group):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # No comments or blank lines: every line is a path.
    listed = committed(list_path(group))
    assert listed == "".join(f"{line}\n" for line in LISTS[group])
    for line in LISTS[group]:
        path = line.lstrip("!")
        kind = "tree" if path.endswith("/") else "blob"
        entry = subprocess.run(
            ["git", "ls-tree", "HEAD", path.rstrip("/")], cwd=ROOT,
            check=True, capture_output=True, text=True).stdout
        assert entry.split()[1] == kind, path


def test_asking_for_the_keys_prints_them_alone_and_runs_nothing(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # With a Tk that would fail the look at the machine: it isn't asked.
    done, calls = checkout.run("--tests-keys", font_system="x11",
                               without=("fc-match", "xvfb-run"))
    assert (done.returncode, done.stderr) == (0, ""), done.stdout
    assert len(done.stdout.splitlines()) == 2
    assert not step_calls(calls)
    assert not any(call.startswith(("xvfb-run ", "roadmap ", "npx "))
                   for call in calls)
    assert checkout.keys() == checkout.keys(cwd=checkout.where / "docs")


@pytest.mark.parametrize("path, groups", [
    ("docs/a.md", ""), ("docs/new.md", ""), ("lobster/trlc.yaml", ""),
    ("requirements/a.trlc", ""), ("roadmap/items/a.md", ""),
    ("roadmap/README.md", ""), ("roadmap/new", ""), ("CLAUDE.md", ""),
    ("LICENSE", ""), (None, ""),
    ("src/a.py", "application"), ("src/new.py", "application"),
    ("tests/test_a.py", "application"), ("tests/new.py", "application"),
    ("tests/new/a.py", "application"),
    ("tests/process/test_p.py", "process"),
    ("tests/process/new.py", "process"), ("scripts/new", "process"),
    (".githooks/hook", "process"), ("README.md", "process"),
    ("roadmap/roadmap.toml", "process"),
    ("tests/conftest.py", "both"), ("pyproject.toml", "both"),
    (".python-version", "both"), ("new/a", "both"), ("new-file", "both"),
])
def test_each_groups_key_changes_only_for_what_can_affect_it(
        checkout, path, groups):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    before = checkout.keys()
    if path == "roadmap/roadmap.toml":
        checkout.write(path, 'version = "0.0"\n')
    elif path:
        checkout.write(path, "changed\n")
    checkout.commit("--allow-empty")
    assert checkout.changed(before) == (
        set(GROUPS) if groups == "both" else {groups} - {""})


def change(checkout, what):
    where = checkout.where
    if what == "move-from-src-to-docs":
        (where / "src/a.py").rename(where / "docs/a.py")
    elif what == "docs-into-requirements":
        (where / "docs").rename(where / "requirements/docs")
    elif what.endswith(" removed"):
        path = where / what.split()[0]
        shutil.rmtree(path) if path.is_dir() else path.unlink()
    elif what.endswith(" a symlink"):
        path = where / what.split()[0]
        shutil.rmtree(path) if path.is_dir() else path.unlink()
        path.symlink_to("pyproject.toml")
    elif what == "claude-md-a-folder":
        (where / "CLAUDE.md").unlink()
        checkout.write("CLAUDE.md/a.md", "a\n")
    checkout.commit()


@pytest.mark.parametrize("what, groups", [
    ("move-from-src-to-docs", "application"),
    ("docs-into-requirements", "both"),
    ("docs removed", "both"), ("CLAUDE.md removed", "both"),
    ("src removed", "both"), ("tests/process removed", "both"),
    ("README.md removed", "both"), (".githooks removed", "both"),
    ("tests/conftest.py removed", "both"),
    ("docs a symlink", "both"), ("claude-md-a-folder", "both"),
    ("tests/process a symlink", "both"), ("README.md a symlink", "both"),
])
def test_the_keys_change_for_a_path_removed_or_of_another_kind(
        checkout, what, groups):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    before = checkout.keys()
    change(checkout, what)
    assert checkout.changed(before) == (
        set(GROUPS) if groups == "both" else {groups})


@pytest.mark.parametrize("group", GROUPS)
def test_a_groups_list_is_in_its_key(checkout, group):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # The application's key leaves scripts/ out, so the list goes in by
    # itself. The process key has all of scripts/.
    before = checkout.keys()
    checkout.write(list_path(group),
                   committed(list_path(group)) + "nowhere\n")
    checkout.commit()
    assert checkout.changed(before) == (
        {"process"} if group == "process" else set(GROUPS))


def test_the_two_keys_differ_even_with_nothing_left_out(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    for group in GROUPS:
        (checkout.where / list_path(group)).unlink()
    checkout.commit()
    keys = checkout.keys()
    assert keys["process"] != keys["application"]


def test_the_keys_are_the_same_in_a_clone_of_depth_1(checkout, tmp_path):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    checkout.write("src/a.py", "changed\n")
    checkout.commit()
    clone = tmp_path / "clone"
    checkout.git("clone", "--quiet", "--depth=1",
                 checkout.where.as_uri(), str(clone))
    assert checkout.git("rev-list", "--count", "HEAD", cwd=clone) == "1\n"
    assert checkout.keys(checkout=clone) == checkout.keys()


@pytest.mark.parametrize("machine", [
    {"version": "3.13.6"},
    {"uv_version": "uv 0.14.1 (x86_64-unknown-linux-gnu)"},
    {"uv_version": "uv 0.14.0 (aarch64-unknown-linux-gnu)"},
    {"build": "('main', 'Sep  1 2026 08:00:00')"},
], ids=["python", "uv", "processor", "python-rebuilt"])
def test_the_keys_change_with_the_platform(checkout, machine):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    before, after = checkout.keys(), checkout.keys(**machine)
    assert all(before[group] != after[group] for group in GROUPS)


def test_when_the_python_was_built_is_not_in_the_platform_line(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    done, _ = run_check(tmp_path, build="built-then")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "built-then" not in done.stdout


def test_the_keys_are_of_the_python_the_option_names(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    python = str(checkout.machine / "python3")
    before, after = checkout.keys(), checkout.keys("--python", python)
    assert all(before[group] != after[group] for group in GROUPS)


def test_the_keys_are_of_the_script_that_runs(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # As in the merge gate, which puts master's over the commit's own. The
    # application's key leaves the file in scripts/ out, so only so it sees.
    before = checkout.keys()
    checkout.write("scripts/check", committed("scripts/check") + "# more\n")
    assert checkout.changed(before) == set(GROUPS)


@pytest.mark.parametrize("how", ["absent", "symlink"])
@pytest.mark.parametrize("group", GROUPS)
def test_without_a_readable_list_only_that_group_leaves_nothing_out(
        checkout, group, how):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    file = checkout.where / list_path(group)
    file.unlink()
    if how == "symlink":
        checkout.write("docs/list", committed(list_path(group)))
        file.symlink_to("../docs/list")
    checkout.commit()
    before = checkout.keys()
    checkout.write("docs/a.md", "changed\n")
    checkout.commit()
    assert checkout.changed(before) == {group}

    for other in GROUPS:
        done, _ = checkout.run(
            "--gate", in_steps=[checkout.watch(RUNS[other][0])])
        assert done.returncode == 0, done.stdout + done.stderr
        assert ("docs" in checkout.seen()) == (other == group), other


def break_keys(checkout, how):
    """Leave no way to make a key; how the machine then differs."""
    if how == "no-repository":
        shutil.rmtree(checkout.where / ".git")
    elif how == "empty-listing":
        checkout.git("rm", "-r", "--quiet", "--cached", ".")
        checkout.git("commit", "--quiet", "--message", "nothing")
    elif how.startswith("ls-tree"):
        return {"git_fails": how}
    elif how == "no-python-build":
        return {"build": None}
    else:
        return {"version": None}
    return {}


@pytest.mark.parametrize("how", [
    "no-repository", "empty-listing", "no-python", "no-python-build",
    "ls-tree HEAD:tests", "ls-tree HEAD:roadmap"])
def test_keys_that_cant_be_made_exit_2_and_print_none(checkout, how):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    machine = break_keys(checkout, how)
    done, calls = checkout.run("--tests-keys", **machine)
    assert (done.returncode, done.stdout) == (2, "")
    assert done.stderr
    assert not step_calls(calls)


def test_the_tests_run_if_the_keys_cant_be_made(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    keys = checkout.keys()
    done, calls = checkout.run(
        "--gate", *passed_for(keys["process"], keys["application"]),
        **break_keys(checkout, "no-python-build"))
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stderr
    assert results(done) == expected("pass", "pass", "pass")
    assert all(ran_group(calls, group) for group in GROUPS)


@pytest.mark.parametrize("args", [
    ("--tests-key",), ("--tests-keys", "--gate"),
    ("--tests-keys", "--tests-passed-for", "a"),
    ("--tests-keys", "--tests-keys"), ("--gate", "--gate"),
    ("--tests-passed-for", "a"), ("--gate", "--tests-passed-for"),
    ("--gate", "--tests-passed-for", ""),
    ("--gate", "--tests-passed-for", "--gate"),
    ("--gate", *("--tests-passed-for", "a") * 3),
    ("--python", "3.13", "--python", "3.13"), ("--gate", "a"),
])
def test_options_that_dont_go_together_run_nothing(tmp_path, args):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    done, calls = run_check(tmp_path, args=args)
    assert done.returncode == 2
    assert done.stderr.startswith("usage: scripts/check ")
    assert done.stdout == "" and calls == []


@pytest.mark.parametrize("fails", [
    "rev-parse HEAD", "status", "diff", "ls-tree --name-only HEAD:tests"])
def test_a_gate_run_whose_git_fails_judges_nothing(checkout, fails):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # Rather than run with paths left in place, or not know what changed.
    files = checkout.files()
    done, calls = checkout.run("--gate", git_fails=fails)
    assert done.returncode == 2, done.stdout + done.stderr
    assert not any(ran_group(calls, group) for group in GROUPS)
    assert checkout.files() == files


@pytest.mark.parametrize("damage", [
    "echo new >> pyproject.toml", "mv pyproject.toml build/",
    "echo a > new-file",
    "echo a >> changed-before",
    "git -c user.name=a -c user.email=a@b.invalid commit -qam a",
    "mkdir build/gone; mv build/aside.*/* build/gone/"],
    ids=["changed", "removed", "made", "changed-again", "committed",
         "aside-emptied"])
def test_nothing_more_is_tested_once_a_test_changed_the_checkout(
        checkout, damage):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # The application's tests could pass on files that aren't the commit's.
    # One file differs from the start, as master's check command does.
    checkout.write("changed-before", "a\n")
    checkout.commit()
    checkout.write("changed-before", "b\n")
    done, calls = checkout.run("--gate", in_steps=[(PROCESS, damage)])
    assert done.returncode == 1, done.stdout + done.stderr
    assert "a test changed the checkout" in done.stdout
    assert results(done) == expected("fail", "not run", "not run")
    assert not ran_group(calls, "application")
    assert not ran(calls, TRACEABILITY)


def test_the_developers_own_diff_program_changes_nothing(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # It gets temporary files with new names each time, and may print them.
    checkout.git("config", "diff.external", "echo")
    checkout.write("pyproject.toml", "changed\n")
    done, _ = checkout.run("--gate")
    assert done.returncode == 0, done.stdout + done.stderr


def passed_for(*keys):
    return [arg for key in keys for arg in ("--tests-passed-for", key)]


SKIPS = {
    ("process",): (expected("taken over", "pass", "pass"),
                   "process tests taken over"),
    ("application",): (expected("pass", "taken over", "taken over"),
                       "application's tests and coverage taken over"),
    ("application", "process"): (
        expected("taken over", "taken over", "taken over"),
        "process tests taken over; application's tests and coverage taken "
        "over"),
}


@pytest.mark.parametrize("python", [False, True], ids=["default", "python"])
@pytest.mark.parametrize("skipped", SKIPS, ids="-".join)
def test_a_group_that_passed_for_its_key_is_skipped(
        checkout, skipped, python):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    option = (("--python", str(checkout.machine / "python3"))
              if python else ())
    keys = checkout.keys(*option)
    done, calls = checkout.run(
        *option, "--gate", *passed_for(*(keys[group] for group in skipped)))
    assert (done.returncode, done.stderr) == (0, ""), done.stdout
    lines = done.stdout.splitlines()
    assert lines[0].startswith("check: platform: ")
    steps, words = SKIPS[skipped]
    assert results(done) == steps
    for name in ("requirements", "roadmap", "traceability"):
        assert f"check: {name}: pass" in lines
    assert lines[-1] == f"check: all passed; {words}"
    for group in GROUPS:
        assert ran_group(calls, group) == (group not in skipped), group
    assert ran(calls, COVERAGE) == ("application" not in skipped)
    assert ran(calls, TRACEABILITY)


@pytest.mark.parametrize("group", GROUPS)
def test_only_the_key_that_matches_skips(checkout, group):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    key = checkout.keys()[group]
    done, calls = checkout.run("--gate", *passed_for("0" * 40, key))
    assert done.returncode == 0, done.stdout + done.stderr
    assert f"check: {'0' * 40} is no tests key here" in done.stdout
    assert key not in re.findall(r"check: (\w+) is no tests key", done.stdout)
    assert not ran_group(calls, group)
    assert all(ran_group(calls, other) for other in GROUPS if other != group)


def test_a_key_of_neither_group_skips_nothing(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    keys = checkout.keys()
    checkout.write("tests/conftest.py", "changed\n")
    checkout.commit()
    done, calls = checkout.run(
        "--gate", *passed_for(keys["process"], keys["application"]))
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.count(" is no tests key here") == 2
    assert results(done) == expected("pass", "pass", "pass")
    assert "taken over" not in done.stdout
    assert all(ran_group(calls, group) for group in GROUPS)


def test_a_skip_still_fails_with_another_check(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    done, _ = checkout.run(
        "--gate", *passed_for(checkout.keys()["application"]),
        in_steps=[("run --locked trlc", "exit 1")])
    assert done.returncode == 1
    assert done.stdout.splitlines()[-1] == (
        "check: FAILED: requirements; application's tests and coverage "
        "taken over")


def test_the_process_tests_run_first_and_without_coverage(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # The application's are all the others: not the whole checkout, where
    # pytest would collect a test in docs/.
    done, calls = checkout.run()
    assert done.returncode == 0, done.stdout + done.stderr
    tests = [command for call in calls
             for command in [call.split(" UV_PYTHON=")[0]]
             if command.startswith("uv run ")
             and ("pytest" in command or command == f"uv {COVERAGE}")]
    assert tests == [
        f"uv {PROCESS}",
        f"uv {PYTEST} -m pytest tests --ignore=tests/process "
        "--ignore=tests/ui/test_responsiveness.py",
        f"uv {TIMING} tests/ui/test_responsiveness.py",
        f"uv {COVERAGE}"]
    assert [call for call in calls if call.startswith("xvfb-run -a uv run")
            and "--no-sync" in call]


@pytest.mark.parametrize("fails, steps", [
    (PROCESS, ("fail", "pass", "pass")),
    (PYTEST, ("pass", "fail", "pass")),
    (TIMING, ("pass", "fail", "pass")),
    (COVERAGE, ("pass", "pass", "fail")),
], ids=["process", "suite", "timing", "coverage"])
def test_each_step_has_its_own_result(checkout, fails, steps):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    done, calls = checkout.run(in_steps=[(fails, "exit 1")])
    assert done.returncode == 1
    assert results(done) == expected(*steps)
    assert ran(calls, TRACEABILITY)


def test_without_gate_nothing_is_moved(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    before = checkout.files()
    for start in (PROCESS, PYTEST):
        done, _ = checkout.run(in_steps=[checkout.watch(start)])
        assert done.returncode == 0, done.stdout + done.stderr
        assert {"docs/a.md", "src/a.py", "tests/test_a.py", "tests/process",
                "roadmap/README.md", "CLAUDE.md", "scripts/check",
                "README.md"} <= checkout.seen()
    assert not (checkout.where / "build").exists()
    assert checkout.files() == before


# What is there of the checkout while each group runs with --gate.
THERE = {
    "process": {".git", ".githooks", ".gitignore", ".python-version",
                "README.md", "pyproject.toml", "roadmap", "scripts", "tests",
                ".githooks/hook", "roadmap/roadmap.toml", "scripts/check",
                "scripts/unread-by-application-tests",
                "scripts/unread-by-process-tests", "tests/conftest.py",
                "tests/process"},
    "application": {".git", ".gitignore", ".python-version",
                    "pyproject.toml", "src", "tests", "src/a.py", "src/b.py",
                    "tests/conftest.py", "tests/test_a.py"},
}


@pytest.mark.parametrize("during, group", [
    (PROCESS, "process"), (PYTEST, "application"), (TIMING, "application"),
], ids=["process", "suite", "timing"])
def test_every_listed_path_is_gone_while_its_group_runs(
        checkout, during, group):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    before = checkout.files()
    done, _ = checkout.run("--gate", in_steps=[checkout.watch(during)])
    assert (done.returncode, done.stderr) == (0, ""), done.stdout
    seen = checkout.seen() - {"build"}
    assert {path for path in seen if not path.startswith(".git/")} - {
        path for path in seen
        if path.startswith("build/")} == THERE[group]
    assert checkout.files() == before
    assert list((checkout.where / "build").iterdir()) == []
    assert "moved aside" not in done.stdout


@pytest.mark.parametrize("during", [COVERAGE, TRACEABILITY],
                         ids=["coverage", "traceability"])
def test_the_paths_are_back_after_the_tests(checkout, during):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    done, _ = checkout.run("--gate", in_steps=[checkout.watch(during)])
    assert done.returncode == 0, done.stdout + done.stderr
    assert {"docs/a.md", "docs/.hidden", "requirements/a.trlc",
            "roadmap/.hidden", "roadmap/items", "CLAUDE.md", "README.md",
            "scripts/check", ".githooks/hook",
            "tests/process"} <= checkout.seen()


def test_of_a_folder_with_bang_lines_only_what_git_has_is_moved(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # pytest makes tests/__pycache__ again, which would be in the way. A
    # folder listed whole goes with all that is in it.
    checkout.write("tests/__pycache__/a.pyc", "cache\n")
    checkout.write("src/__pycache__/a.pyc", "cache\n")
    done, _ = checkout.run("--gate", in_steps=[(
        PROCESS, "[ -f tests/__pycache__/a.pyc ] && [ ! -e src ] || exit 1\n"
                 "mv tests/__pycache__ build/cache; mkdir tests/__pycache__")])
    assert done.returncode == 0, done.stdout + done.stderr
    assert (checkout.where / "tests/test_a.py").is_file()
    assert (checkout.where / "src/__pycache__/a.pyc").is_file()


def test_only_a_listed_name_of_the_right_kind_is_left_out(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # A folder without the /, a file with it, a path more than a folder deep,
    # a path out of the checkout, git's own, build/, a symlink, what is in a
    # symlink and a ! line outside a listed folder all stay, and stay in the
    # key. The last line has no newline.
    checkout.write(list_path("application"),
                   "src\nREADME.md/\ntests/process/test_p.py\n.git\n"
                   ".git/hooks/\nbuild/\nlink\nlink/\nlink/a.py\nnowhere/\n"
                   "../machine/\n!LICENSE\nlobster//\n\ndocs/")
    (checkout.where / "link").symlink_to("src")
    checkout.commit()
    checkout.write("build/kept", "kept\n")
    before = checkout.keys()
    done, _ = checkout.run("--gate", in_steps=[checkout.watch(PYTEST)])
    assert (done.returncode, done.stderr) == (0, ""), done.stdout
    seen = checkout.seen()
    assert "docs" not in seen
    assert {"src/a.py", "README.md", "tests/process", ".git", ".git/hooks",
            "build/kept", "link", "LICENSE", "lobster/trlc.yaml"} <= seen
    assert checkout.machine.is_dir()
    for path in ("src/a.py", "README.md", "tests/process/test_p.py",
                 "LICENSE"):
        checkout.write(path, "changed\n")
        checkout.commit()
        assert "application" in checkout.changed(before), path
        before = checkout.keys()


# Names that a careless script would split, or take for an option.
ODD = ["a b.py", " led", "-x", "*", "é.py", ".dot", "..two"]


def test_odd_names_are_left_out_and_put_back(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # In a folder with ! lines, where each name is moved by itself. One that
    # git prints quoted stays, and stays in the key.
    for name in [*ODD, 'q"uote']:
        checkout.write(f"tests/{name}", "odd\n")
    checkout.commit()
    before, files = checkout.keys(), checkout.files()
    done, _ = checkout.run("--gate", in_steps=[checkout.watch(PROCESS)])
    assert (done.returncode, done.stderr) == (0, ""), done.stdout
    assert checkout.files() == files
    assert {path for path in checkout.seen() if path.startswith("tests/")} == {
        "tests/conftest.py", "tests/process", 'tests/q"uote'}
    for name in ODD:
        checkout.write(f"tests/{name}", "changed\n")
    checkout.commit()
    assert checkout.changed(before) == {"application"}
    checkout.write('tests/q"uote', "changed\n")
    before = checkout.keys()
    checkout.commit()
    assert checkout.changed(before) == set(GROUPS)


def test_symlinks_in_a_folder_with_bang_lines(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # One that no ! line names goes with the folder. What a ! line names
    # stays, whatever it is by now.
    (checkout.where / "tests/link").symlink_to("conftest.py")
    (checkout.where / "tests/conftest.py").unlink()
    (checkout.where / "tests/conftest.py").symlink_to("../pyproject.toml")
    checkout.commit()
    done, _ = checkout.run("--gate", in_steps=[checkout.watch(PROCESS)])
    assert (done.returncode, done.stderr) == (0, ""), done.stdout
    assert "tests/link" not in checkout.seen()
    assert "tests/conftest.py" in checkout.seen()
    assert (checkout.where / "tests/link").is_symlink()


@pytest.mark.parametrize("during, group", [
    (PROCESS, "process"), (PYTEST, "application"), (TIMING, "application"),
    (COVERAGE, None),
], ids=["process", "suite", "timing", "coverage"])
def test_a_failing_gate_run_puts_back_and_names_what_it_moved(
        checkout, during, group):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    before = checkout.files()
    done, _ = checkout.run("--gate", in_steps=[(during, "exit 1")])
    assert done.returncode == 1
    assert checkout.files() == before
    if group is None:
        assert "moved aside" not in done.stdout
        return
    named = done.stdout.split("These paths were moved aside")[1]
    named = named.split("A test that does")[0]
    assert f"{list_path(group)} says" in named
    for line in LISTS[group]:
        if not line.startswith("!"):
            assert f" {line}" in named, line


def test_a_failing_run_by_hand_names_nothing_moved(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    done, _ = checkout.run(in_steps=[(PYTEST, "exit 1")])
    assert done.returncode == 1
    assert "moved aside" not in done.stdout


@pytest.mark.parametrize("during", [PROCESS, PYTEST],
                         ids=["first-group", "second-group"])
@pytest.mark.parametrize("name", ["INT", "TERM", "HUP", "QUIT", "PIPE"])
def test_an_interrupted_run_puts_the_paths_back(checkout, name, during):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # The stub's parent is the script: xvfb-run's stub execs it.
    before = checkout.files()
    done, calls = checkout.run(
        "--gate", in_steps=[(during, f"kill -{name} $PPID")])
    assert done.returncode == 130, done.stdout + done.stderr
    assert checkout.files() == before
    assert list((checkout.where / "build").iterdir()) == []
    assert not ran(calls, TRACEABILITY)


@pytest.mark.parametrize("fails", ["at-once", "part-way"])
def test_a_move_that_fails_exits_2_with_nothing_left_aside(checkout, fails):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    if fails == "at-once":
        checkout.write("build", "a file, not a folder\n")
    elif os.geteuid() == 0:
        pytest.skip("root may write to a read-only folder")
    else:
        # src/ and tests/'s files move, then roadmap/'s don't.
        (checkout.where / "roadmap").chmod(0o555)
    before = checkout.files()
    try:
        done, calls = checkout.run("--gate")
    finally:
        (checkout.where / "roadmap").chmod(0o755)
    assert done.returncode == 2, done.stdout + done.stderr
    assert "can't move aside" in done.stderr
    assert checkout.files() == before
    assert not any(ran_group(calls, group) for group in GROUPS)


# For each group, a path it moves, a file of it, and where that then waits.
BLOCKED = [
    ("process", "docs", "docs/a.md", "top/docs/a.md"),
    ("process", "src", "src/a.py", "top/src/a.py"),
    ("process", "CLAUDE.md", "CLAUDE.md", "top/CLAUDE.md"),
    ("process", "roadmap/items", "roadmap/items/a.md",
     "sub/roadmap/items/a.md"),
    ("process", "tests/test_a.py", "tests/test_a.py",
     "sub/tests/test_a.py"),
    ("application", "docs", "docs/a.md", "top/docs/a.md"),
    ("application", "scripts", "scripts/check", "top/scripts/check"),
    ("application", "README.md", "README.md", "top/README.md"),
    ("application", "tests/process", "tests/process/test_p.py",
     "sub/tests/process/test_p.py"),
]


@pytest.mark.parametrize("group, path, kept, waits", BLOCKED,
                         ids=[f"{case[0]}-{case[1]}" for case in BLOCKED])
def test_a_test_that_writes_where_a_path_was_fails_the_commit(
        checkout, group, path, kept, waits):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # Nothing is moved onto it, and nothing more is tested: a run without
    # some of the files could pass.
    before = checkout.files()
    made = path if path == kept else f"{path}/new"
    done, calls = checkout.run("--gate", in_steps=[(
        RUNS[group][0],
        f"mkdir -p \"$(dirname '{made}')\"; echo new > '{made}'")])
    assert done.returncode == 1, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert f"check: a test made {path}, where" in done.stdout
    assert "the commit has to change" in done.stdout
    if group == "process":
        assert results(done) == expected("fail", "not run", "not run")
        assert not ran_group(calls, "application")
        assert not ran(calls, COVERAGE)
    else:
        assert results(done) == expected("pass", "fail", "pass")
    assert lines[-1] == f"check: FAILED: {group}-tests"
    assert not ran(calls, TRACEABILITY)
    assert (checkout.where / made).read_text() == "new\n"
    aside = checkout.aside()
    assert f"is left in {aside}" in done.stdout
    assert (aside / waits).read_text() == before[kept]
    # Everything else is back.
    for name, text in before.items():
        if name != kept and not name.startswith(f"{path}/"):
            assert (checkout.where / name).read_text() == text, name


def test_a_folder_that_a_test_made_a_symlink_isnt_written_through(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    done, _ = checkout.run("--gate", in_steps=[(
        PROCESS, "mv roadmap elsewhere && /bin/ln -s elsewhere roadmap")])
    assert done.returncode == 1, done.stdout + done.stderr
    assert (checkout.aside() / "sub/roadmap/README.md").is_file()
    assert not (checkout.where / "elsewhere/README.md").exists()


def test_a_blocked_run_leaves_a_passed_application_group_unrun(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # Nothing is taken over either, and what the failing test printed can't
    # stand in for a step that didn't run.
    fake = "".join(f"echo 'check: {step}: pass'\n" for step in STEPS[1:])
    done, _ = checkout.run(
        "--gate", *passed_for(checkout.keys()["application"]),
        in_steps=[(PROCESS, f"{fake}mkdir docs")])
    assert done.returncode == 1, done.stdout + done.stderr
    assert dict(results(done)) == dict(
        expected("fail", "not run", "not run"))
    assert done.stdout.splitlines()[-1] == "check: FAILED: process-tests"


def test_an_interrupted_run_that_cant_put_back_exits_2(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # Not the signal's 130: something couldn't be put back.
    done, _ = checkout.run(
        "--gate", in_steps=[(PYTEST, "mkdir docs\nkill -TERM $PPID")])
    assert done.returncode == 2, done.stdout + done.stderr
    assert (checkout.aside() / "top/docs/a.md").is_file()


def test_a_path_that_cant_be_put_back_for_another_reason_exits_2(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # The folder it was in is gone.
    done, calls = checkout.run(
        "--gate", in_steps=[(PROCESS, "mv roadmap elsewhere")])
    assert done.returncode == 2, done.stdout + done.stderr
    assert "a test made" not in done.stdout
    assert not results(done)
    assert not ran_group(calls, "application")
    assert (checkout.aside() / "sub/roadmap/README.md").is_file()
    assert (checkout.where / "docs/a.md").is_file()


@pytest.mark.parametrize("without", [(), ("uv",)], ids=["uv", "no-uv"])
def test_the_platform_line_has_uvs_version_before_the_python(
        tmp_path, without):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    done, _ = run_check(tmp_path, without=without)
    line = platform_line(done)
    if without:
        assert "uv " not in line
        assert line.endswith(", Python 3.13.5")
    else:
        assert line.endswith(f", {UV_VERSION}, Python 3.13.5")
