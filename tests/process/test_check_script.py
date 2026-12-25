"""scripts/check's look at the machine, before any step (Run_CI_Locally,
Python_With_Tk), and its tests key, its skipping of the tests and its moving
paths aside (Skip_Unaffected_Tests).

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
              in_steps=(), **python_says):
    """Run the script, with args, from cwd on a stand-in machine.

    Its own interpreter is where/python3, which version None leaves out, and
    pinned is its .python-version, None for no such file. without names
    tools it lacks. found is what uv python find answers, None for no such
    build, and refused is the error of a uv that can't run in the project.
    checkout is a repository that holds the script and what goes with it,
    to run instead of files written to where. in_steps pairs the start of a
    uv command line with shell commands for the stub to run then.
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
            link.symlink_to(shutil.which(name))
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


# The tests key, the skip and the paths moved aside (Skip_Unaffected_Tests).

# The top-level paths the committed list names.
LISTED = ["docs", "lobster", "requirements", "roadmap", "CLAUDE.md",
          "LICENSE"]


class Checkout:
    """A small repository with the committed script and list, on a stand-in
    machine of its own, outside it."""

    def __init__(self, tmp_path):
        self.tmp_path = tmp_path
        self.where = tmp_path / "checkout"
        self.machine = tmp_path / "machine"
        self.where.mkdir()
        self.git("init", "--quiet", "--initial-branch=master")
        for path in ("scripts/check", "scripts/unread-paths",
                     "roadmap/roadmap.toml"):
            self.write(path, committed(path))
        self.write(".python-version", "3.13\n")
        self.write(".gitignore", "build/\n")
        for path in ("CLAUDE.md", "LICENSE", "README.md", "docs/a.md",
                     "docs/.hidden",
                     "lobster/trlc.yaml", "requirements/a.trlc",
                     "roadmap/README.md", "roadmap/.hidden",
                     "roadmap/items/a.md", "src/a.py", "tests/test_a.py"):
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

    def key(self, *args, **machine):
        done, _ = self.run("--tests-key", *args, **machine)
        assert (done.returncode, done.stderr) == (0, ""), done.stdout
        assert re.fullmatch(r"[0-9a-f]{40}\n", done.stdout), done.stdout
        return done.stdout.strip()

    def watch(self, start):
        """A stub's commands, for when a uv command line starting with start
        runs, that note which paths are there."""
        seen = self.tmp_path / "seen"
        return (start, f"""for p in * .[!.]* */* */.[!.]*; do
    [ ! -e "$p" ] && [ ! -h "$p" ] || echo "$p"
done > '{seen}'""")

    def seen(self):
        return set((self.tmp_path / "seen").read_text().splitlines())


PYTEST = "run --locked coverage run"
TIMING = "run --locked pytest"
COVERAGE = "run --locked coverage report"
TRACEABILITY = "run --locked python scripts/traceability.py"


def ran_tests(calls):
    """Whether uv was asked for the tests or their coverage."""
    return any(call.startswith((f"uv {PYTEST} ", f"uv {TIMING} ",
                                f"uv {COVERAGE} ")) for call in calls)


@pytest.fixture
def checkout(tmp_path):
    return Checkout(tmp_path)


def test_the_committed_list_names_what_the_requirement_does():
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    listed = committed("scripts/unread-paths").splitlines()
    assert sorted(path.rstrip("/") for path in listed) == sorted(LISTED)
    for path in listed:
        kind = "tree" if path.endswith("/") else "blob"
        entry = subprocess.run(
            ["git", "ls-tree", "HEAD", path.rstrip("/")], cwd=ROOT,
            check=True, capture_output=True, text=True).stdout
        assert entry.split()[1] == kind, path


def test_asking_for_the_key_prints_it_alone_and_runs_nothing(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # With a Tk that would fail the look at the machine: it isn't asked.
    done, calls = checkout.run("--tests-key", font_system="x11",
                               without=("fc-match", "xvfb-run"))
    assert (done.returncode, done.stderr) == (0, ""), done.stdout
    assert re.fullmatch(r"[0-9a-f]{40}\n", done.stdout), done.stdout
    assert not step_calls(calls)
    assert not any(call.startswith(("xvfb-run ", "roadmap ", "npx "))
                   for call in calls)
    assert done.stdout.strip() == checkout.key(cwd=checkout.where / "docs")


@pytest.mark.parametrize("path", [
    "docs/a.md", "docs/new.md", "lobster/trlc.yaml", "requirements/a.trlc",
    "roadmap/items/a.md", "roadmap/README.md", "CLAUDE.md", "LICENSE", None,
], ids=["docs", "docs-new", "lobster", "requirements", "roadmap-item",
        "roadmap-index", "claude-md", "license", "empty-commit"])
def test_the_key_stays_for_what_cant_affect_the_tests(checkout, path):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    before = checkout.key()
    if path:
        checkout.write(path, "changed\n")
    checkout.commit("--allow-empty")
    assert checkout.key() == before


def test_the_key_is_the_same_in_a_clone_of_depth_1(checkout, tmp_path):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    checkout.write("src/a.py", "changed\n")
    checkout.commit()
    clone = tmp_path / "clone"
    checkout.git("clone", "--quiet", "--depth=1",
                 checkout.where.as_uri(), str(clone))
    assert checkout.git("rev-list", "--count", "HEAD", cwd=clone) == "1\n"
    assert checkout.key(checkout=clone) == checkout.key()


def change(checkout, what):
    where = checkout.where
    if what == "move-from-src-to-docs":
        (where / "src/a.py").rename(where / "docs/a.py")
    elif what == "docs-a-symlink":
        shutil.rmtree(where / "docs")
        (where / "docs").symlink_to("src")
    elif what == "claude-md-a-folder":
        (where / "CLAUDE.md").unlink()
        checkout.write("CLAUDE.md/a.md", "a\n")
    elif what == "docs-removed":
        shutil.rmtree(where / "docs")
    elif what == "claude-md-removed":
        (where / "CLAUDE.md").unlink()
    elif what == "docs-into-requirements":
        (where / "docs").rename(where / "requirements/docs")
    elif what == "list":
        checkout.write("scripts/unread-paths", "docs/\n")
    else:
        checkout.write(what, "changed\n")
    checkout.commit()


@pytest.mark.parametrize("what", [
    "README.md", "roadmap/roadmap.toml", "src/a.py", "tests/test_a.py",
    "new/a", "new-file", ".python-version", "move-from-src-to-docs",
    "docs-a-symlink", "claude-md-a-folder", "list", "docs-removed",
    "claude-md-removed", "docs-into-requirements",
])
def test_the_key_changes_for_what_can_affect_the_tests(checkout, what):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    before = checkout.key()
    change(checkout, what)
    assert checkout.key() != before


@pytest.mark.parametrize("machine", [
    {"version": "3.13.6"},
    {"uv_version": "uv 0.14.1 (x86_64-unknown-linux-gnu)"},
    {"uv_version": "uv 0.14.0 (aarch64-unknown-linux-gnu)"},
    {"build": "('main', 'Sep  1 2026 08:00:00')"},
], ids=["python", "uv", "processor", "python-rebuilt"])
def test_the_key_changes_with_the_platform(checkout, machine):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    assert checkout.key() != checkout.key(**machine)


def test_when_the_python_was_built_is_not_in_the_platform_line(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    done, _ = run_check(tmp_path, build="built-then")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "built-then" not in done.stdout


def test_the_key_is_of_the_python_the_option_names(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    python = str(checkout.machine / "python3")
    assert checkout.key("--python", python) != checkout.key()


def test_the_key_is_of_the_script_that_runs(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # As in the merge gate, which puts master's over the commit's own.
    before = checkout.key()
    checkout.write("scripts/check", committed("scripts/check") + "# more\n")
    assert checkout.key() != before


@pytest.mark.parametrize("listed", ["absent", "symlink"])
def test_without_a_readable_list_nothing_is_left_out(checkout, listed):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    file = checkout.where / "scripts/unread-paths"
    file.unlink()
    if listed == "symlink":
        checkout.write("docs/list", committed("scripts/unread-paths"))
        file.symlink_to("../docs/list")
    checkout.commit()
    before = checkout.key()
    checkout.write("docs/a.md", "changed\n")
    checkout.commit()
    assert checkout.key() != before

    done, _ = checkout.run("--gate", in_steps=[checkout.watch(PYTEST)])
    assert done.returncode == 0, done.stdout + done.stderr
    assert {"docs/a.md", "CLAUDE.md", "roadmap/README.md"} <= checkout.seen()


def break_key(checkout, how):
    """Leave no way to make a key; how the machine then differs."""
    if how == "no-repository":
        shutil.rmtree(checkout.where / ".git")
    elif how == "empty-listing":
        checkout.git("rm", "-r", "--quiet", "--cached", ".")
        checkout.git("commit", "--quiet", "--message", "nothing")
    elif how == "no-python-build":
        return {"build": None}
    elif how == "no-roadmap-toml":
        (checkout.where / "roadmap/roadmap.toml").unlink()
    else:
        return {"version": None}
    return {}


@pytest.mark.parametrize("how", [
    "no-repository", "empty-listing", "no-roadmap-toml", "no-python",
    "no-python-build"])
def test_a_key_that_cant_be_made_exits_2_and_prints_none(checkout, how):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    machine = break_key(checkout, how)
    done, calls = checkout.run("--tests-key", **machine)
    assert (done.returncode, done.stdout) == (2, "")
    assert done.stderr
    assert not step_calls(calls)


@pytest.mark.parametrize("how", ["no-repository", "empty-listing"])
def test_the_tests_run_if_the_key_cant_be_made(checkout, how):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    key = checkout.key()
    break_key(checkout, how)
    done, calls = checkout.run("--gate", "--tests-passed-for", key)
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stderr
    assert "check: tests: pass\n" in done.stdout
    assert "taken over" not in done.stdout
    assert any(call.startswith(f"uv {PYTEST}") for call in calls)


@pytest.mark.parametrize("args", [
    ("--tests-key", "--gate"), ("--tests-key", "--tests-passed-for", "a"),
    ("--tests-key", "--tests-key"), ("--gate", "--gate"),
    ("--tests-passed-for", "a"), ("--gate", "--tests-passed-for"),
    ("--gate", "--tests-passed-for", ""),
    ("--gate", "--tests-passed-for", "--gate"),
    ("--gate", "--tests-passed-for", "a", "--tests-passed-for", "a"),
    ("--python", "3.13", "--python", "3.13"), ("--gate", "a"),
])
def test_options_that_dont_go_together_run_nothing(tmp_path, args):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    done, calls = run_check(tmp_path, args=args)
    assert done.returncode == 2
    assert done.stderr.startswith("usage: scripts/check ")
    assert done.stdout == "" and calls == []


@pytest.mark.parametrize("python", [False, True], ids=["default", "python"])
def test_tests_that_passed_for_the_key_are_skipped(checkout, python):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    option = (("--python", str(checkout.machine / "python3"))
              if python else ())
    key = checkout.key(*option)
    done, calls = checkout.run(*option, "--gate", "--tests-passed-for", key)
    assert (done.returncode, done.stderr) == (0, ""), done.stdout
    lines = done.stdout.splitlines()
    assert lines[0].startswith("check: platform: ")
    for name, result in [("requirements", "pass"), ("roadmap", "pass"),
                         ("tests", "taken over"), ("coverage", "taken over"),
                         ("traceability", "pass")]:
        assert f"check: {name}: {result}" in lines
    assert lines[-1] == "check: all passed; tests and coverage taken over"
    assert not ran_tests(calls)
    assert any(call.startswith(f"uv {TRACEABILITY}") for call in calls)
    assert not (checkout.where / "build").exists()


def test_a_skip_still_fails_with_another_check(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    done, _ = checkout.run(
        "--gate", "--tests-passed-for", checkout.key(),
        in_steps=[("run --locked trlc", "exit 1")])
    assert done.returncode == 1
    assert done.stdout.splitlines()[-1] == (
        "check: FAILED: requirements; tests and coverage taken over")


def test_the_tests_run_for_another_key(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    key = checkout.key()
    checkout.write("src/a.py", "changed\n")
    checkout.commit()
    done, calls = checkout.run("--gate", "--tests-passed-for", key)
    assert done.returncode == 0, done.stdout + done.stderr
    assert "check: tests: pass\n" in done.stdout
    assert "check: coverage: pass\n" in done.stdout
    assert "taken over" not in done.stdout
    assert any(call.startswith(f"uv {PYTEST}") for call in calls)


def test_the_tests_are_those_under_tests(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # Not the whole checkout, where pytest would collect a test in docs/.
    done, calls = checkout.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert any(call.startswith(f"uv {PYTEST} -m pytest tests --ignore=")
               for call in calls)


def test_without_gate_nothing_is_moved(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    before = checkout.files()
    done, _ = checkout.run(in_steps=[checkout.watch(PYTEST)])
    assert done.returncode == 0, done.stdout + done.stderr
    assert {"docs/a.md", "lobster/trlc.yaml", "requirements/a.trlc",
            "roadmap/README.md", "CLAUDE.md"} <= checkout.seen()
    assert not (checkout.where / "build").exists()
    assert checkout.files() == before


@pytest.mark.parametrize("during", [PYTEST, TIMING],
                         ids=["suite", "timing"])
def test_the_gate_moves_the_listed_paths_aside_for_the_tests(
        checkout, during):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    before = checkout.files()
    done, _ = checkout.run("--gate", in_steps=[checkout.watch(during)])
    assert (done.returncode, done.stderr) == (0, ""), done.stdout
    seen = checkout.seen()
    for name in LISTED:
        assert (name in seen) == (name == "roadmap"), name
    assert [path for path in seen if path.startswith("roadmap/")] == [
        "roadmap/roadmap.toml"]
    assert {"README.md", "src/a.py", "tests/test_a.py",
            "scripts/unread-paths"} <= seen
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
            "roadmap/.hidden", "roadmap/items", "CLAUDE.md"} <= checkout.seen()


def test_only_a_listed_name_of_the_right_kind_is_moved(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # A folder without the /, a file with it, a path below the top, what
    # isn't listed, git's own, build/, and a symlink all stay. The last
    # line has no newline.
    checkout.write("scripts/unread-paths",
                   "src\nREADME.md/\ntests/test_a.py\n.git\nbuild/\n"
                   "link\nlink/\nnowhere/\n\ndocs/")
    (checkout.where / "link").symlink_to("src")
    checkout.commit()
    checkout.write("build/kept", "kept\n")
    done, _ = checkout.run("--gate", in_steps=[checkout.watch(PYTEST)])
    assert (done.returncode, done.stderr) == (0, ""), done.stdout
    seen = checkout.seen()
    assert "docs" not in seen
    assert {"src/a.py", "README.md", "tests/test_a.py", ".git", "build/kept",
            "link", "CLAUDE.md"} <= seen


@pytest.mark.parametrize("during", [PYTEST, TIMING, COVERAGE],
                         ids=["suite", "timing", "coverage"])
def test_a_failing_gate_run_puts_back_and_names_what_it_moved(
        checkout, during):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    before = checkout.files()
    done, _ = checkout.run("--gate", in_steps=[(during, "exit 1")])
    assert done.returncode == 1
    assert checkout.files() == before
    if during == COVERAGE:
        assert "moved aside" not in done.stdout
    else:
        assert "check: tests: fail\n" in done.stdout
        assert "moved aside" in done.stdout
        for name in LISTED:
            assert name in done.stdout.split("moved aside")[1], name


def test_a_failing_run_by_hand_names_nothing_moved(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    done, _ = checkout.run(in_steps=[(PYTEST, "exit 1")])
    assert done.returncode == 1
    assert "moved aside" not in done.stdout


@pytest.mark.parametrize("name", ["INT", "TERM", "HUP", "QUIT", "PIPE"])
def test_an_interrupted_run_puts_the_paths_back(checkout, name):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # The stub's parent is the script: xvfb-run's stub execs it.
    before = checkout.files()
    done, calls = checkout.run(
        "--gate", in_steps=[(PYTEST, f"kill -{name} $PPID")])
    assert done.returncode == 130, done.stdout + done.stderr
    assert checkout.files() == before
    assert not any(call.startswith(f"uv {TRACEABILITY}") for call in calls)


@pytest.mark.parametrize("fails", ["at-once", "part-way"])
def test_a_move_that_fails_exits_2_with_nothing_left_aside(checkout, fails):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    if fails == "at-once":
        checkout.write("build", "a file, not a folder\n")
    elif os.geteuid() == 0:
        pytest.skip("root may write to a read-only folder")
    else:
        # docs/ and the others before it move, then roadmap/'s files don't.
        (checkout.where / "roadmap").chmod(0o555)
    before = checkout.files()
    try:
        done, calls = checkout.run("--gate")
    finally:
        (checkout.where / "roadmap").chmod(0o755)
    assert done.returncode == 2, done.stdout + done.stderr
    assert "can't move aside" in done.stderr
    assert checkout.files() == before
    assert not ran_tests(calls)


@pytest.mark.parametrize("path, kept", [
    ("docs", "docs/a.md"), ("CLAUDE.md", "CLAUDE.md"),
    ("roadmap/items", "roadmap/items/a.md"),
])
def test_a_test_that_writes_where_a_path_was_fails_the_commit(
        checkout, path, kept):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # A test writes where a moved path was: nothing is moved onto it.
    before = checkout.files()
    made = f"{path}/new" if path != "CLAUDE.md" else path
    done, calls = checkout.run("--gate", in_steps=[(
        PYTEST, f"mkdir -p \"$(dirname '{made}')\"; echo new > '{made}'")])
    assert done.returncode == 1, done.stdout + done.stderr
    lines = done.stdout.splitlines()
    assert f"check: a test made {path}, where" in done.stdout
    assert "the commit has to change" in done.stdout
    # Both results, so that the CI note records the failed tests.
    assert "check: tests: fail" in lines
    assert "check: coverage: pass" in lines
    assert lines[-1] == "check: FAILED: tests"
    assert not any(call.startswith(f"uv {TRACEABILITY}") for call in calls)
    assert (checkout.where / made).read_text() == "new\n"
    aside, = (checkout.where / "build").iterdir()
    assert f"is left in {aside}" in done.stdout
    assert (aside / kept).read_text() == before[kept]
    # Everything else is back.
    for name, text in before.items():
        if name != kept and not name.startswith(f"{path}/"):
            assert (checkout.where / name).read_text() == text, name


def test_an_interrupted_run_that_cant_put_back_exits_2(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # Not the signal's 130: something couldn't be put back.
    done, _ = checkout.run(
        "--gate", in_steps=[(PYTEST, "mkdir docs\nkill -TERM $PPID")])
    assert done.returncode == 2, done.stdout + done.stderr
    aside, = (checkout.where / "build").iterdir()
    assert (aside / "docs/a.md").is_file()


def test_a_path_that_cant_be_put_back_for_another_reason_exits_2(checkout):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # The folder it was in is gone.
    done, calls = checkout.run(
        "--gate", in_steps=[(PYTEST, "mv roadmap elsewhere")])
    assert done.returncode == 2, done.stdout + done.stderr
    assert "a test made" not in done.stdout
    assert "check: tests: " not in done.stdout
    aside, = (checkout.where / "build").iterdir()
    assert (aside / "roadmap/README.md").is_file()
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
