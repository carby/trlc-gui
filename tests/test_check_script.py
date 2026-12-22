"""scripts/check's look at the machine, before any step (Run_CI_Locally,
Python_With_Tk).

The script under test is HEAD's, from git, not the file in the working
tree: the merge gate copies master's scripts/check into the worktree it
checks, so a test of the file would test the old script, fail, and stop the
very merge that brings the new one. A change to the script is therefore
seen by these tests only once committed.

It runs in a temporary directory, with stubs for every tool it looks for or
runs, so no real step ever starts.
"""

import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
DISTRIBUTION_PYTHON = "/usr/bin/python3"

# What the script may use besides the stubs.
ORDINARY = ("dirname", "grep", "sed", "uname")
STUBBED = ("uv", "xvfb-run", "roadmap", "npx", "fc-match")

STEERING = ("UV_PYTHON", "UV_NO_CONFIG", "UV_NO_SYNC", "UV_PROJECT",
            "UV_WORKING_DIR", "UV_NO_DEV", "UV_NO_DEFAULT_GROUPS",
            "UV_NO_GROUP", "PYTHONHOME", "PYTHONPATH")


def committed(path):
    return subprocess.run(
        ["git", "show", f"HEAD:{path}"], cwd=ROOT, check=True,
        capture_output=True, text=True).stdout


def executable(path, text):
    path.write_text("#!/bin/sh\n" + text)
    path.chmod(0o755)


def run_check(where, version="3.13.5", tkinter=True, without=(), env=()):
    """Run the script on a stand-in machine. version None leaves it without
    /usr/bin/python3, and without names tools it lacks. Returns the finished
    process and the stubs' log, a line per call."""
    log = where / "log"
    log.write_text("")
    for name in ("scripts", "roadmap", "bin"):
        (where / name).mkdir()
    python = where / "python3"
    script = committed("scripts/check")
    assert DISTRIBUTION_PYTHON in script
    (where / "scripts" / "check").write_text(
        script.replace(DISTRIBUTION_PYTHON, str(python)))
    toml = committed("roadmap/roadmap.toml")
    (where / "roadmap" / "roadmap.toml").write_text(toml)
    pin = re.search(r'^version *= *"(.*)"', toml, re.MULTILINE)[1]

    for name in ORDINARY:
        (where / "bin" / name).symlink_to(shutil.which(name))
    for name in STUBBED:
        if name in without:
            continue
        seen = "".join(f' {var}="${{{var}-unset}}"' for var in STEERING)
        answer = f'echo "roadmap {pin}"\n' if name == "roadmap" else ""
        executable(where / "bin" / name,
                   f"echo {name} \"$@\"{seen} >> '{log}'\n{answer}")
    if version is not None:
        # Answers the two things the script asks of it, only with -I.
        executable(python, f"""[ "$1" = -I ] || exit 9
case "$3" in
    "import tkinter") exit {0 if tkinter else 1} ;;
    *) echo {version} ;;
esac
""")
    done = subprocess.run(
        ["/bin/sh", str(where / "scripts" / "check")], cwd=where,
        capture_output=True, text=True, timeout=30,
        env={"PATH": str(where / "bin"), **dict(env)})
    return done, log.read_text().splitlines()


def platform_line(done):
    line, = [line for line in done.stdout.splitlines()
             if line.startswith("check: platform: ")]
    return line


def steps_run(done, calls):
    """What the script ran beyond asking for the roadmap CLI's version."""
    return ("==>" in done.stdout
            or any(call.startswith(("uv ", "xvfb-run ")) for call in calls))


@pytest.mark.parametrize("machine, missing, reason", [
    ({"version": None}, "python3", "python3 is absent"),
    ({"version": "3.10.12"}, "python-3.11-to-3.14", "is Python 3.10.12, not"),
    ({"version": "3.15.0"}, "python-3.11-to-3.14", "is Python 3.15.0, not"),
    ({"tkinter": False}, "python3-tk", "can't import tkinter"),
    ({"without": ("fc-match",)}, "fc-match", "fc-match, which"),
    ({"without": ("uv",)}, "uv", "uv isn't on the PATH"),
    ({"without": ("xvfb-run",)}, "xvfb-run", "xvfb-run isn't on the PATH"),
    ({"without": ("roadmap", "npx")}, "roadmap-", "The roadmap CLI "),
], ids=["no-python", "python-3.10", "python-3.15", "no-tkinter",
        "no-fc-match", "no-uv", "no-xvfb-run", "no-roadmap"])
def test_a_missing_tool_exits_2_before_any_step(
        tmp_path, machine, missing, reason):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # lobster-trace: TRLC_GUI.Python_With_Tk
    done, calls = run_check(tmp_path, **machine)
    assert done.returncode == 2, done.stdout + done.stderr
    # Nothing else is missing; the roadmap CLI's name ends in its version.
    listed, = re.findall(r"^check: environment: missing: (.*)$",
                         done.stdout, re.MULTILINE)
    assert listed.startswith(missing) and " " not in listed
    assert reason in done.stdout
    assert "python3, python3-tk, fontconfig and xvfb" in done.stdout
    assert not steps_run(done, calls)
    assert done.stderr == ""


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


def test_the_steps_run_without_what_steers_uv_or_python(tmp_path):
    # lobster-trace: TRLC_GUI_Process.Run_CI_Locally
    # lobster-trace: TRLC_GUI.Python_With_Tk
    done, calls = run_check(
        tmp_path, env={var: "1" for var in STEERING})
    assert done.returncode == 0, done.stdout + done.stderr
    uv = [call for call in calls if call.startswith("uv ")]
    assert uv and steps_run(done, calls)
    for call in uv:
        for var in STEERING:
            assert f" {var}=unset" in call


def test_the_script_asks_the_python_uv_uses():
    # lobster-trace: TRLC_GUI.Python_With_Tk
    path = re.search(r"^PYTHON=(.*)$", committed("scripts/check"),
                     re.MULTILINE)[1]
    assert path == (ROOT / ".python-version").read_text().strip()
