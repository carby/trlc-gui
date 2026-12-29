"""scripts/check: its look at the machine, before any step (Run_CI_Locally,
Python_With_Tk), its steps and their results (Continuous_Integration,
Code_Coverage), the types of tests that it runs at the same time, and the
steps that --since skips (Skip_Unaffected_Tests).

The script under test is HEAD's, from git, not the file in the working
tree: the merge gate puts master's scripts/check over the one of the commit
it checks, so a test of the file would test the old script, fail, and stop
the very merge that brings the new one. A change to the script is therefore
seen by these tests only once committed.

It runs in a temporary directory, with stubs for every tool it looks for or
runs, so no real step ever starts. git alone is real, behind a stub.
"""

import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import expected_python

ROOT = Path(__file__).resolve().parents[2]

# What the script may use besides the stubs.
ORDINARY = ("cat", "dirname", "grep", "mktemp", "rm", "sed", "setsid", "sh",
            "sleep", "tr", "uname")
STUBBED = ("uv", "xvfb-run", "roadmap", "npx", "fc-match", "git")
GIT = shutil.which("git")

STEERING = ("UV_PYTHON", "UV_PYTHON_PREFERENCE", "UV_MANAGED_PYTHON",
            "UV_NO_MANAGED_PYTHON", "UV_PROJECT_ENVIRONMENT", "UV_NO_CONFIG",
            "UV_NO_SYNC", "UV_PROJECT", "UV_WORKING_DIR",
            "UV_NO_DEV", "UV_NO_DEFAULT_GROUPS", "UV_NO_GROUP",
            "PYTHONHOME", "PYTHONPATH", "PYTEST_ADDOPTS", "COVERAGE_RCFILE",
            "COVERAGE_FILE")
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


def stub_python(path, version, tkinter=True, font_system="xft"):
    """An interpreter that answers the three things the script asks of it,
    only with -I. font_system None is a Tk that fails when asked for it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    probe = (f"echo fontsystem={font_system}" if font_system
             else "echo '_tkinter.TclError: no font' >&2; exit 1")
    executable(path, f"""[ "$1" = -I ] || exit 9
case "$3" in
    "import tkinter") exit {0 if tkinter else 1} ;;
    *fontsystem*) echo 'Fontconfig warning: noise' >&2; {probe} ;;
    *) echo {version} ;;
esac
""")


def run_check(where, version="3.13.5", tkinter=True, font_system="xft",
              pinned=OWN, without=(), env=(), args=(), cwd=None, found=None,
              refused=None, in_steps=(), git_fails=None, broken=(),
              start=None):
    """Run the script, with args, from cwd on a stand-in machine.

    Its own interpreter is where/python3, which version None leaves out, and
    pinned is its .python-version, None for no such file. without names
    tools it lacks, and broken the ordinary ones that fail. found is what uv
    python find answers, None for no such build, and refused is the error of
    a uv that can't run in the project.
    in_steps pairs the start of a uv command line, without the --data-file
    of coverage run, with shell commands for the stub to run then. There,
    $data is that file. start runs the script in place of subprocess.run.
    git_fails is a case pattern for the arguments of
    the git command that fails.
    Returns the finished process and the stubs' log, a line per call."""
    where.mkdir(exist_ok=True)
    log = where / "log"
    log.write_text("")
    (where / "bin").mkdir(exist_ok=True)
    python = where / "python3"
    toml = committed("roadmap/roadmap.toml")
    for name in ("scripts", "roadmap"):
        (where / name).mkdir(exist_ok=True)
    (where / "scripts" / "check").write_text(committed("scripts/check"))
    if pinned is not None:
        (where / ".python-version").write_text(pinned.format(python=python))
    (where / "roadmap" / "roadmap.toml").write_text(toml)
    pin = re.search(r'^version *= *"(.*)"', toml, re.MULTILINE)[1]

    for name in ORDINARY:
        link = where / "bin" / name
        if name in broken:
            executable(link, "exit 1\n")
        elif not link.is_symlink():
            link.unlink(missing_ok=True)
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
                      f'[ "$1" != --version ] || echo \'{UV_VERSION}\'\n')
            if refused:
                answer += (f'[ "$1 $2" != "python dir" ] || '
                           f"{{ echo '{refused}' >&2; exit 2; }}\n")
            # coverage run writes its data file, and combine takes the files
            # that it is given.
            answer += ('line= data=\n'
                       'for a; do case $a in\n'
                       '    --data-file=*) data=${a#*=}; echo data >"$data" ;;\n'
                       '    *) line="$line${line:+ }$a" ;;\n'
                       'esac; done\n')
            for begins, commands in in_steps:
                answer += f'case "$line" in "{begins}"*)\n{commands}\n;; esac\n'
            answer += (f'case "$line" in "{COMBINE} "*)\n'
                       'shift 4; rm "$@" ;; esac\n')
        if name == "git":
            if git_fails:
                answer = f'case "$*" in {git_fails}) exit 128 ;; esac\n'
            answer += f'exec \'{GIT}\' "$@"\n'
        if name == "xvfb-run":
            # It runs its command. The probe's program is many lines long,
            # so only its interpreter is noted.
            note = (f'if [ "$3 $4" = "-I -c" ]; then\n'
                    f"    echo xvfb-run probe \"$2\" >> '{log}'\n"
                    f"else\n    {note}fi\n")
            answer = ('[ "$1" != -a ] || shift\n'
                      '[ "$1" != -f ] || { : >"$2"; shift 2; }\n'
                      'exec "$@"\n')
        executable(where / "bin" / name, note + answer)
    if version is not None:
        stub_python(python, version, tkinter, font_system)
    else:
        python.unlink(missing_ok=True)

    command = ["/bin/sh", str(where / "scripts" / "check"), *args]
    options = {"cwd": cwd or where,
               "env": {"PATH": str(where / "bin"), **dict(env)}}
    if start:
        done = start(command, **options)
    else:
        done = subprocess.run(command, capture_output=True, text=True,
                              timeout=30, **options)
    return done, log.read_text().splitlines()


def platform_line(done):
    line, = [line for line in done.stdout.splitlines()
             if line.startswith("check: platform: ")]
    return line


def commands(calls):
    """The logged command lines of uv, as in_steps matches them."""
    return [re.sub(r" --data-file=\S+", "", call.split(" UV_PYTHON=")[0])
            for call in calls if call.startswith("uv ")]


def ran(calls, start):
    return any(f"{command} ".startswith(f"uv {start} ")
               for command in commands(calls))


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
    ("--python", "3.12", "3.13"), ("--python", "3.13", "--python", "3.13"),
    ("--since",), ("--since", ""), ("--since", "-x"), ("--since=HEAD",),
    ("--since", "HEAD", "--since", "HEAD"),
    ("--since", "HEAD", "--python", "3.13"),
    ("--python", "3.13", "--since", "HEAD"),
], ids=["unknown", "no-option", "no-value", "empty-value", "dash-value",
        "joined", "extra", "twice", "since-no-value", "since-empty",
        "since-dash", "since-joined", "since-twice", "since-then-python",
        "python-then-since"])
def test_a_usage_error_exits_2_and_runs_nothing(tmp_path, args):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    done, calls = run_check(tmp_path, args=args)
    assert done.returncode == 2
    assert done.stderr.startswith("usage: scripts/check ")
    assert done.stdout == "" and calls == []


@pytest.mark.parametrize("args", [
    ("--gate",), ("--tests-keys",), ("--tests-passed-for", "a"),
    ("--gate", "--tests-passed-for", "a"),
])
def test_the_options_of_the_local_gate_are_usage_errors(tmp_path, args):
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


# How pytest is run, and the command of each type of tests.
RUN = "pytest -v -p no:cacheprovider"
TIMING_TEST = "tests/ui/test_responsiveness.py"
MEASURED = f"run --locked coverage run -m {RUN}"
PROCESS = f"run --locked {RUN} tests/process"
TIMING = f"run --locked {RUN} {TIMING_TEST}"
TYPES = {
    "process": PROCESS,
    "model": f"{MEASURED} tests/model",
    "ui": f"{MEASURED} tests/ui --ignore={TIMING_TEST}",
    "system": f"{MEASURED} tests/system",
    "other": f"{MEASURED} tests --ignore=tests/process "
             "--ignore=tests/model --ignore=tests/ui --ignore=tests/system",
}
APPLICATION = [name for name in TYPES if name != "process"]
EVERY = {"responsiveness": TIMING, **TYPES}
COMBINE = "run --locked coverage combine"
COVERAGE = "run --locked coverage report"
TRACEABILITY = "run --locked python scripts/traceability.py"
STEPS = ["requirements", "roadmap", "process-tests", "application-tests",
         "coverage", "traceability"]


def expected(*failed):
    """Each step's result line, as printed again at the end."""
    return [f"check: {step}: {'fail' if step in failed else 'pass'}"
            for step in STEPS]


def test_all_results_are_printed_again_after_what_a_test_prints(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Continuous_Integration
    # The application's tests are shown after the process tests' result.
    fake = "echo 'check: process-tests: pass'; echo 'check: FAILED: roadmap'"
    done, _ = run_check(tmp_path, in_steps=[
        (PROCESS, "exit 1"), (TYPES["model"], fake)])
    assert done.stdout.splitlines()[-7:] == [
        *expected("process-tests"), "check: FAILED: process-tests"]


def test_each_type_runs_its_own_tests_in_its_own_way(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Continuous_Integration
    # lobster-trace: TRLC_GUI_Process.Code_Coverage
    # Only the application's types are under coverage, each into a file of
    # its own, and each type under an Xvfb of its own, with its file outside
    # the checkout. Nothing is left of the temporary files.
    temporary = empty_folder(tmp_path)
    where = tmp_path / "checkout"
    done, calls = run_check(where, env={"TMPDIR": str(temporary)})
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stderr == ""
    tests = [command for command in commands(calls)
             if f" {RUN} " in command]
    assert sorted(tests) == sorted(f"uv {line}" for line in EVERY.values())
    assert tests[0] == f"uv {TIMING}"

    auth = [re.match(r"xvfb-run -a -f (\S+) uv run ", call)
            for call in calls
            if call.startswith("xvfb-run ") and "probe" not in call]
    assert all(auth)
    auth = [match[1] for match in auth]
    data = re.findall(r" --data-file=(\S+)", "\n".join(
        call for call in calls if call.startswith("uv ")))
    assert len(auth) == len(set(auth)) == len(EVERY)
    assert len(data) == len(set(data)) == len(APPLICATION)
    for path in (*auth, *data):
        assert Path(path).is_relative_to(temporary)

    combine, = [command for command in commands(calls)
                if command.startswith(f"uv {COMBINE} ")]
    assert sorted(combine.split()[5:]) == sorted(data)
    assert ran(calls, COVERAGE)
    assert list(temporary.iterdir()) == []


def test_other_ignores_just_what_the_other_types_run():
    # lobster-trace: TRLC_GUI_Process.Continuous_Integration
    # So that a new directory of tests is in it.
    others = {re.search(r" (tests/\w+)", line)[1]
              for name, line in TYPES.items() if name != "other"}
    ignored = re.findall(r"--ignore=(\S+)", TYPES["other"])
    assert sorted(ignored) == sorted(others)
    assert TYPES["other"].startswith(f"{MEASURED} tests --ignore=")


def test_the_types_run_at_the_same_time_after_the_timing_test(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Continuous_Integration
    # Each type waits until it sees that all five have started. If one gives
    # up, the others do at once, so that the run still ends.
    marks = tmp_path / "marks"
    marks.mkdir()
    timed = tmp_path / "timed"
    steps = [(TIMING, f"sleep 1; : >'{timed}'")]
    for name, line in TYPES.items():
        steps.append((line, f"""[ -e '{timed}' ] || exit 1
: >'{marks}/{name}'
tenths=0
while set -- '{marks}'/*; [ $# -lt {len(TYPES)} ]; do
    [ $tenths -lt 150 ] && [ ! -e '{timed}.gave-up' ] ||
        {{ : >'{timed}.gave-up'; exit 1; }}
    sleep 0.1
    tenths=$((tenths + 1))
done"""))
    done, _ = run_check(tmp_path, in_steps=steps)
    assert done.returncode == 0, done.stdout + done.stderr


def printed(name, delay=0):
    """Commands of a type that prints two lines, delay seconds apart."""
    return (f"echo 'first of {name}'; sleep {delay}; "
            f"echo 'last of {name}'")


def shown(name):
    return f"--> {name} tests\nfirst of {name}\nlast of {name}\n"


@pytest.mark.parametrize("fails", [None, *EVERY])
def test_a_failing_type_fails_its_group_and_all_are_shown(tmp_path, fails):
    # lobster-trace: TRLC_GUI_Process.Continuous_Integration
    steps = [(line, printed(name) + ("; exit 1" if name == fails else ""))
             for name, line in EVERY.items()]
    done, calls = run_check(tmp_path, in_steps=steps)
    group = {None: (), "process": ("process-tests",)}.get(
        fails, ("application-tests",))
    assert done.returncode == (1 if fails else 0), done.stdout + done.stderr
    assert done.stdout.splitlines()[-7:-1] == expected(*group)
    for name, line in EVERY.items():
        assert ran(calls, line), name
        assert done.stdout.count(shown(name)) == 1, name
        result = "fail" if name == fails else "pass"
        assert f"check: {name} tests ended: {result}\n" in done.stdout
    assert ran(calls, COVERAGE)


def test_the_outputs_are_whole_and_in_order_whichever_ends_first(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Continuous_Integration
    # The first in order ends last, and each is silent for a while.
    delays = {name: 0.2 * (len(TYPES) - index)
              for index, name in enumerate(TYPES)}
    steps = [(line, printed(name, delays[name]))
             for name, line in TYPES.items()]
    done, _ = run_check(tmp_path, in_steps=steps)
    assert done.returncode == 0, done.stdout + done.stderr
    ended = re.findall(r"^check: (\w+) tests ended", done.stdout, re.MULTILINE)
    assert ended == ["responsiveness", *reversed(TYPES)]
    outputs = "".join(shown(name) + "\n" for name in APPLICATION)
    assert f"==> process-tests\n{shown('process')}\n" in done.stdout
    assert f"==> application-tests\n{outputs}check: " in done.stdout


@pytest.mark.parametrize("name", ["responsiveness", "process", "system"])
def test_a_type_without_an_exit_status_failed(tmp_path, name):
    # lobster-trace: TRLC_GUI_Process.Continuous_Integration
    # The shell around it is killed, as for lack of memory.
    done, _ = run_check(tmp_path,
                        in_steps=[(EVERY[name], "kill -s KILL $PPID")])
    group = "process-tests" if name == "process" else "application-tests"
    assert done.returncode == 1, done.stdout + done.stderr
    assert done.stdout.splitlines()[-7:-1] == expected(group)


def test_without_a_temporary_directory_the_tests_fail(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Continuous_Integration
    done, calls = run_check(tmp_path, broken=("mktemp",))
    assert done.returncode == 1
    assert done.stdout.splitlines()[-1] == (
        "check: FAILED: process-tests application-tests coverage")
    assert not any(f" {RUN} " in call for call in calls)


@pytest.mark.parametrize("fails, step", [
    ("run --locked trlc", "requirements"),
    (PROCESS, "process-tests"),
    (TYPES["model"], "application-tests"),
    (TIMING, "application-tests"),
    (COMBINE, "coverage"),
    (COVERAGE, "coverage"),
    (TRACEABILITY, "traceability"),
], ids=["requirements", "process", "suite", "timing", "combine", "coverage",
        "traceability"])
def test_each_step_has_its_own_result(tmp_path, fails, step):
    # lobster-trace: TRLC_GUI_Process.Continuous_Integration
    # Every step runs, whichever failed.
    done, calls = run_check(tmp_path, in_steps=[(fails, "exit 1")])
    assert done.returncode == 1
    assert done.stdout.splitlines()[-7:] == [
        *expected(step), f"check: FAILED: {step}"]
    for start in (PROCESS, TYPES["other"], TIMING, COMBINE, TRACEABILITY):
        assert ran(calls, start), start
    assert ran(calls, COVERAGE) is (fails != COMBINE)


@pytest.mark.parametrize("name", APPLICATION)
def test_a_missing_coverage_file_reports_nothing(tmp_path, name):
    # lobster-trace: TRLC_GUI_Process.Code_Coverage
    # Not the other three alone, and not what an earlier run left.
    (tmp_path / ".coverage").write_text("earlier")
    done, calls = run_check(tmp_path,
                            in_steps=[(TYPES[name], 'rm "$data"')])
    assert done.returncode == 1, done.stdout + done.stderr
    assert done.stdout.splitlines()[-7:-1] == expected("coverage")
    assert f"No coverage of the {name} tests.\n" in done.stdout
    assert not ran(calls, COMBINE) and not ran(calls, COVERAGE)
    assert not (tmp_path / ".coverage").exists()


def test_a_coverage_file_left_behind_reports_nothing(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Code_Coverage
    # combine exits 0, but has taken none of the files.
    done, calls = run_check(tmp_path, in_steps=[(COMBINE, "exit 0")])
    assert done.returncode == 1, done.stdout + done.stderr
    assert done.stdout.splitlines()[-7:-1] == expected("coverage")
    assert "coverage.py couldn't read " in done.stdout
    assert not ran(calls, COVERAGE)


@pytest.mark.parametrize("broken", [None, "ui"], ids=["readable", "unreadable"])
def test_the_real_coverage_py_leaves_what_it_cant_read(tmp_path, broken):
    # lobster-trace: TRLC_GUI_Process.Code_Coverage
    (tmp_path / "empty.py").write_text("")
    coverage = f"'{sys.executable}' -I -m coverage"
    steps = [(TYPES[name],
              'echo junk >"$data"' if name == broken else
              f'{coverage} run --data-file="$data" empty.py')
             for name in APPLICATION]
    # The arguments after "run --locked coverage".
    steps.append((COMBINE, f'shift 3; exec {coverage} "$@"'))
    done, calls = run_check(tmp_path, in_steps=steps)
    group = ("coverage",) if broken else ()
    assert done.stdout.splitlines()[-7:-1] == expected(*group), \
        done.stdout + done.stderr
    assert ran(calls, COVERAGE) is not bool(broken)
    assert ("coverage.py couldn't read " in done.stdout) is bool(broken)
    assert (tmp_path / ".coverage").is_file()


def left_running(mark):
    """The processes that were started with mark in their environment."""
    found = []
    for folder in Path("/proc").glob("[0-9]*"):
        try:
            environment = (folder / "environ").read_bytes()
            if f"CHECK_TEST={mark}\0".encode() in environment:
                found.append((folder / "cmdline").read_bytes())
        except OSError:
            pass
    return found


def wait_until(condition, what):
    until = time.monotonic() + 20
    while not condition():
        assert time.monotonic() < until, what
        time.sleep(0.02)


@pytest.mark.parametrize("during, number, stubborn, reader", [
    ("timing", signal.SIGINT, False, True),
    ("timing", signal.SIGTERM, True, True),
    ("types", signal.SIGINT, True, True),
    ("types", signal.SIGTERM, False, True),
    ("types", signal.SIGTERM, True, True),
    ("types", signal.SIGHUP, False, True),
    ("types", signal.SIGQUIT, False, True),
    ("types", signal.SIGINT, True, False),
    ("types", signal.SIGPIPE, False, False),
], ids=["timing-int", "timing-term", "int", "term", "term-ignored", "hup",
        "quit", "int-and-no-reader", "no-reader"])
def test_a_stopped_run_leaves_nothing_running(
        tmp_path, during, number, stubborn, reader):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # The hanging tests start a process of their own. A stubborn one and it
    # ignore TERM. With no reader, what reads the output has ended first.
    temporary = empty_folder(tmp_path)
    marks = tmp_path / "marks"
    marks.mkdir()
    hanging = ["responsiveness"] if during == "timing" else APPLICATION
    ignore = "trap '' TERM\n" if stubborn else ""
    steps = [(EVERY[name], f"echo 'running {name}'\n{ignore}"
              f"sleep 60 &\n: >'{marks}/{name}'\nwait")
             for name in hanging]
    if during == "types":
        # Failed already: shown. The responsiveness test, passed: not again.
        steps.append((PROCESS, "echo 'failed already'; exit 1"))
        steps.append((TIMING, "echo 'passed already'"))
    output = tmp_path / "output"

    def all_hang():
        if len(list(marks.iterdir())) < len(hanging):
            return False
        return (during == "timing" or not reader
                or "check: process tests ended" in output.read_text())

    def stop(command, **options):
        # A shell can't trap a signal that was ignored when it started, as
        # INT and QUIT are in a test that runs in the background.
        before = signal.signal(number, lambda *_: None)
        try:
            with output.open("w") as file:
                script = subprocess.Popen(
                    command, stdout=file if reader else subprocess.PIPE,
                    stderr=subprocess.STDOUT, **options)
        finally:
            signal.signal(number, before)
        try:
            wait_until(all_hang, "the tests didn't start")
            if not reader:
                script.stdout.close()
            sent = time.monotonic()
            script.send_signal(number)
            script.wait(timeout=20)
        finally:
            script.kill()
            script.wait()
        # scripts/squash-and-push kills it 5 s after asking it to stop.
        assert time.monotonic() - sent < 5
        return script

    done, _ = run_check(
        tmp_path, in_steps=steps, start=stop,
        env={"TMPDIR": str(temporary), "CHECK_TEST": str(tmp_path)})
    assert done.returncode == 128 + number
    wait_until(lambda: not left_running(tmp_path), left_running(tmp_path))
    assert list(temporary.iterdir()) == []
    if reader:
        text = output.read_text()
        for name in hanging:
            assert f"--> {name} tests\nrunning {name}\n" in text
        if during == "types":
            assert "--> process tests\nfailed already\n" in text
            assert text.count("passed already") == 1
        assert "==> application-tests" not in text


@pytest.mark.parametrize("without", [(), ("uv",)], ids=["uv", "no-uv"])
def test_the_platform_line_has_uvs_version_before_the_python(
        tmp_path, without):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    done, _ = run_check(tmp_path, without=without)
    line = platform_line(done)
    if without:
        assert "uv " not in line
        assert line.endswith(", Python 3.13.5")
    else:
        assert line.endswith(f", {UV_VERSION}, Python 3.13.5")


# --since, in a small repository whose commit "base" holds the script.

# .python-version is committed, so it can't name a path of one copy.
RELATIVE = "./python3\n"
GIT_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_AUTHOR_NAME": "A", "GIT_AUTHOR_EMAIL": "a@example.invalid",
           "GIT_COMMITTER_NAME": "A",
           "GIT_COMMITTER_EMAIL": "a@example.invalid"}
BOTH = ["process-tests", "application-tests", "coverage"]
PROCESS_ONLY = ["process-tests"]
APPLICATION_ONLY = ["application-tests", "coverage"]


def git(where, *args):
    env = {name: value for name, value in os.environ.items()
           if not name.startswith("GIT_")}
    return subprocess.run(
        [GIT, *args], cwd=where, env={**env, **GIT_ENV}, check=True,
        capture_output=True, text=True).stdout.strip()


def write(where, *paths):
    for path in paths:
        (where / path).parent.mkdir(parents=True, exist_ok=True)
        with (where / path).open("a") as file:
            file.write(f"changed {path}\n")


def commit(where, message="change"):
    git(where, "add", "--all")
    git(where, "commit", "--quiet", "--allow-empty", "-m", message)


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    where = tmp_path_factory.mktemp("template")
    toml = committed("roadmap/roadmap.toml")
    write(where, "docs/old.md", "src/old.py", "src/moved.py")
    for path, text in (("scripts/check", committed("scripts/check")),
                       ("roadmap/roadmap.toml", toml),
                       (".python-version", RELATIVE)):
        (where / path).parent.mkdir(exist_ok=True)
        (where / path).write_text(text)
    git(where, "init", "--quiet")
    (where / ".git" / "info").mkdir(exist_ok=True)
    (where / ".git" / "info" / "exclude").write_text("/log\n/bin/\n/python3\n")
    commit(where, "base")
    git(where, "tag", "base")
    return where


@pytest.fixture
def repo(template, tmp_path):
    return Path(shutil.copytree(template, tmp_path / "repo"))


def since(where, commit="base", env=(), **machine):
    """Run the script with --since on a machine with a repository. It puts
    HEAD's script in the working tree, as the merge gate puts master's."""
    return run_check(where, pinned=RELATIVE, args=("--since", commit),
                     env={**GIT_ENV, **dict(env)}, **machine)


def assert_skipped(done, calls, skipped):
    """The run passed, and skipped just these steps."""
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stderr == ""
    results = [f"check: {step}: {'skipped' if step in skipped else 'pass'}"
               for step in STEPS]
    last = "check: all passed"
    if skipped:
        last += f", skipped: {' '.join(skipped)}"
    assert done.stdout.splitlines()[-7:] == [*results, last]
    for step, start in (("process-tests", PROCESS),
                        *[("application-tests", EVERY[name])
                          for name in ("responsiveness", *APPLICATION)],
                        ("coverage", COVERAGE),
                        (None, TRACEABILITY),
                        (None, "run --locked trlc")):
        assert ran(calls, start) is (step not in skipped), start


@pytest.mark.parametrize("path, skipped", [
    ("docs/a.md", BOTH),
    ("docs/deep/er/a.md", BOTH),
    ("lobster/a.conf", BOTH),
    ("CLAUDE.md", BOTH),
    ("roadmap/items/a.md", BOTH),
    ("roadmap/roadmap.toml", APPLICATION_ONLY),
    ("src/trlc_gui/a.py", PROCESS_ONLY),
    ("tests/model/test_a.py", PROCESS_ONLY),
    ("tests/ui/test_a.py", PROCESS_ONLY),
    ("tests/system/test_a.py", PROCESS_ONLY),
    ("tests/projects/a/a.trlc", PROCESS_ONLY),
    ("tests/test_a.py", PROCESS_ONLY),
    ("requirements/a.trlc", APPLICATION_ONLY),
    ("tests/process/test_a.py", APPLICATION_ONLY),
    ("scripts/a", APPLICATION_ONLY),
    (".github/workflows/delivery.yml", APPLICATION_ONLY),
    ("scripts/check", []),
    ("scripts/squash-and-push", []),
    (".github/workflows/check.yml", []),
    (".github/workflows/gate.yml", []),
    (".github/workflows/check-commit.yml", []),
    ("README.md", []),
    ("tests/conftest.py", []),
    ("pyproject.toml", []),
    ("uv.lock", []),
    ("LICENSE", []),
    (".python-version", []),
    (".gitignore", []),
    ("unknown", []),
    ("tests/test_a/b.py", []),
    ("tests/test_a.txt", []),
    ("docs", []),
    ("docsx/a.md", []),
    ("src", []),
    ("a/docs/a.md", []),
    ("a/CLAUDE.md", []),
])
def test_a_file_skips_only_the_groups_it_cant_affect(repo, path, skipped):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    if path in ("docs", "src"):
        # A file of the folder's name, where the folder was.
        git(repo, "rm", "--quiet", "-r", path)
        commit(repo)
        git(repo, "tag", "--force", "base")
    write(repo, path)
    commit(repo)
    assert_skipped(*since(repo), skipped)


@pytest.mark.parametrize("paths, skipped", [
    ((), BOTH),
    (("docs/a.md", "src/a.py"), PROCESS_ONLY),
    (("src/a.py", "docs/a.md"), PROCESS_ONLY),
    (("requirements/a.trlc", "src/a.py"), []),
    (("docs/a.md", "unknown", "lobster/a"), []),
], ids=["none", "safe-unsafe", "unsafe-safe", "one-each", "unknown-among"])
def test_every_file_that_differs_counts(repo, paths, skipped):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    write(repo, *paths)
    commit(repo)
    assert_skipped(*since(repo), skipped)


@pytest.mark.parametrize("how, path, skipped", [
    ("deleted", "docs/old.md", BOTH),
    ("deleted", "src/old.py", PROCESS_ONLY),
    ("uncommitted", "src/old.py", PROCESS_ONLY),
    ("uncommitted", "docs/old.md", BOTH),
    ("staged", "unknown", []),
    ("untracked", "docs/new.md", BOTH),
    ("untracked", "unknown", []),
    ("untracked", "HEAD", []),
    ("committed", "HEAD", []),
    ("committed", "docs/a b.md", BOTH),
    ("committed", "a file", []),
    ("committed", " docs/a.md", []),
    ("committed", "docs/a\nb", BOTH),
    ("untracked", "docs/a\nb", BOTH),
    ("committed", "a\nb", []),
    ("committed", "do\\cs/a.md", []),
])
def test_how_a_file_differs_does_not_matter(repo, how, path, skipped):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    if how == "deleted":
        (repo / path).unlink()
    else:
        write(repo, path)
    if how == "staged":
        git(repo, "add", path)
    if how in ("deleted", "committed"):
        commit(repo)
    assert_skipped(*since(repo), skipped)


def test_a_renamed_file_counts_under_both_names(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    git(repo, "mv", "src/moved.py", "docs/moved.py")
    commit(repo)
    assert_skipped(*since(repo), PROCESS_ONLY)


def test_a_commit_ahead_of_head_counts_too(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # The contents are compared, so a branch behind master differs in what
    # master has added.
    git(repo, "checkout", "--quiet", "-b", "ahead")
    write(repo, "src/a.py")
    commit(repo)
    git(repo, "checkout", "--quiet", "-")
    assert_skipped(*since(repo, "ahead"), PROCESS_ONLY)


def test_a_change_to_the_script_is_seen_under_masters_copy(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # The working tree holds base's script again, so it differs from base in
    # nothing; only the two commits tell.
    write(repo, "scripts/check")
    commit(repo)
    done, calls = since(repo)
    assert git(repo, "diff", "base", "--name-only") == ""
    assert_skipped(done, calls, [])


def test_git_isnt_pointed_elsewhere(repo, tmp_path):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # To the other repository, nothing differs from base.
    write(repo, "src/a.py")
    commit(repo)
    other = shutil.copytree(repo, tmp_path / "other")
    git(other, "tag", "--force", "base")
    done, calls = since(repo, env={"GIT_DIR": str(other / ".git")})
    assert_skipped(done, calls, PROCESS_ONLY)


def test_a_replaced_commit_hides_nothing(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    write(repo, "src/a.py")
    commit(repo)
    git(repo, "replace", "base", "HEAD")
    assert_skipped(*since(repo), PROCESS_ONLY)


def test_the_temporary_files_are_gone_before_the_steps(repo, tmp_path):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    temporary = empty_folder(tmp_path)
    empty = (f'for f in "{temporary}"/* "{temporary}"/.[!.]*; do\n'
             '[ ! -e "$f" ] || exit 1\ndone')
    done, calls = since(repo, env={"TMPDIR": str(temporary)},
                        in_steps=[("run --locked trlc", empty)])
    assert_skipped(done, calls, BOTH)
    assert list(temporary.iterdir()) == []


def test_a_failing_step_fails_the_run_when_others_are_skipped(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    done, _ = since(repo, in_steps=[(TRACEABILITY, "exit 1")])
    assert done.returncode == 1
    assert done.stdout.splitlines()[-4:] == [
        "check: application-tests: skipped", "check: coverage: skipped",
        "check: traceability: fail", "check: FAILED: traceability"]


@pytest.mark.parametrize("without", [(), ("git",)], ids=["git", "no-git"])
def test_without_since_everything_runs_and_git_isnt_asked(repo, without):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    done, calls = run_check(repo, pinned=RELATIVE, without=without)
    assert_skipped(done, calls, [])
    assert not any(call.startswith("git ") for call in calls)


def empty_folder(tmp_path):
    (tmp_path / "temporary").mkdir()
    return tmp_path / "temporary"


def assert_nothing_compared(done, calls, reason, temporary):
    """The run stopped at the comparison, before anything but git."""
    assert done.returncode == 2, done.stdout + done.stderr
    last = done.stdout.splitlines()[-1]
    assert last.startswith("check: --since ")
    assert last.endswith(f"{reason}, so nothing was checked.")
    assert len(done.stdout.splitlines()) == 1
    assert all(call.startswith("git ") for call in calls), calls
    assert list(temporary.iterdir()) == []


@pytest.mark.parametrize("fails, reason", [
    ("*--local-env-vars", "git rev-parse failed"),
    ("*--show-prefix", "isn't the top of a git repository"),
    ("*--verify*", "no such commit"),
    ("*=none\\ " + "?" * 40 + "\\ HEAD\\ --", "git diff with HEAD failed"),
    ("*=none\\ HEAD\\ --", "git diff of the working tree failed"),
    ("ls-files\\ *", "git ls-files failed"),
], ids=["env-vars", "prefix", "verify", "commits", "working-tree",
        "untracked"])
def test_a_failing_git_command_never_skips(repo, tmp_path, fails, reason):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    temporary = empty_folder(tmp_path)
    done, calls = since(repo, git_fails=fails,
                        env={"TMPDIR": str(temporary)})
    assert_nothing_compared(done, calls, reason, temporary)


@pytest.mark.parametrize("tool, reason", [
    ("mktemp", "no temporary directory"), ("tr", "tr failed"),
])
def test_a_failing_tool_never_skips(repo, tmp_path, tool, reason):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    temporary = empty_folder(tmp_path)
    done, calls = since(repo, broken=(tool,),
                        env={"TMPDIR": str(temporary)})
    assert_nothing_compared(done, calls, reason, temporary)


@pytest.mark.parametrize("named", [
    "nowhere", "0" * 40, "base..HEAD", "base...HEAD", "base HEAD",
    "HEAD:docs/old.md", "blob",
], ids=["no-such-name", "no-such-hash", "range", "symmetric-range",
        "two-words", "path", "file-hash"])
def test_what_names_no_commit_never_skips(repo, tmp_path, named):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    if named == "blob":
        named = git(repo, "rev-parse", "HEAD:docs/old.md")
    temporary = empty_folder(tmp_path)
    done, calls = since(repo, named, env={"TMPDIR": str(temporary)})
    assert_nothing_compared(done, calls, "no such commit", temporary)


def test_since_without_git_checks_nothing(repo, tmp_path):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    temporary = empty_folder(tmp_path)
    done, calls = since(repo, without=("git",),
                        env={"TMPDIR": str(temporary)})
    assert_nothing_compared(done, calls, "git isn't on the PATH", temporary)


@pytest.mark.parametrize("outer", [True, False],
                         ids=["inside-another", "no-repository"])
def test_a_folder_that_is_no_repository_of_its_own_is_not_compared(
        repo, tmp_path, outer):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # The other repository holds the folder's files, with nothing changed.
    shutil.rmtree(repo / ".git")
    if outer:
        git(tmp_path, "init", "--quiet")
        (tmp_path / ".git" / "info").mkdir(exist_ok=True)
        (tmp_path / ".git" / "info" / "exclude").write_text(
            "log\nbin/\npython3\ntemporary/\n")
        commit(tmp_path)
    temporary = empty_folder(tmp_path)
    done, calls = since(repo, "HEAD", env={
        "TMPDIR": str(temporary),
        "GIT_CEILING_DIRECTORIES": str(tmp_path.parent)})
    assert_nothing_compared(
        done, calls, "isn't the top of a git repository", temporary)
