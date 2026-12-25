"""The merge gate and the check command together (Skip_Unaffected_Tests,
Skip_Tests_By_Group): a wrong skip would land a broken commit on master.

The gate, ci-notes and ci-note-merge are the real ones, and so is
scripts/check, HEAD's from git, as in test_check_script.py and for the same
reason. Only the tools outside it are stand-ins. The stand-in for the tests
runs the scripts in the small repository's tests/ and tests/process/, which
read its files, so a skip that shouldn't happen shows as a broken commit that
is let through.
"""

import os

import pytest
from test_check_script import committed, executable, stub_python
from test_ci_notes import Gate, Repository

# It notes in the log which commit's tests it ran, and of which group.
# STAND_BROKEN is a machine where the tests of the group it names fail,
# whatever the commit, and STAND_UV another version of uv.
UV = """tests() {
    git log -1 --format="$1 %s" >> "$STUB_LOG"
    [ "$STAND_BROKEN" != "$1" ] || exit 1
    for test in $2/*; do
        [ -d "$test" ] || sh "$test" || exit 1
    done
}
case "$*" in
    --version) echo "uv ${STAND_UV:-1}" ;;
    "run --locked trlc requirements") grep -qx good requirements/r ;;
    "run --no-sync python -m pytest tests/process")
        tests process tests/process ;;
    "run --locked coverage run -m pytest tests --ignore=tests/process "*)
        tests application tests ;;
    "run --locked coverage report") ! grep -qx uncovered src/app ;;
esac
"""

LISTS = ("scripts/unread-by-process-tests",
         "scripts/unread-by-application-tests")
# A test of each group that reads a listed path, and the lists without it.
READS_DOCS = {"tests/docs": "grep -qx good docs/f",
              "tests/process/docs": "grep -qx good docs/f"}
UNLISTED = {name: committed(name).replace("docs/\n", "").strip()
            for name in LISTS}
# A change that only the application's tests read, and one that only the
# process tests do.
APP = {"src/app": "ok\nmore"}
TOOL = {"scripts/tool": "ok\nmore"}
PASSED = ["process tests: pass", "application tests: pass"]


def ran(*commits, groups=("process", "application")):
    """The calls for the tests of these commits, named by their numbers."""
    return [f"{group} commit {commit}" for commit in commits
            for group in groups]


def taken(process, application):
    """What a note says of two groups taken over from these commits."""
    return [f"process tests: taken over from {process}",
            f"application tests: taken over from {application}"]


class Real(Gate):
    """Gate, with the real check command on a stand-in machine. Its calls are
    the groups that ran, each with its commit's subject."""

    def __init__(self, repo, tmp_path):
        super().__init__(repo, tmp_path)
        (self.master_files / "scripts" / "check").write_text(
            committed("scripts/check"))
        stubs = tmp_path / "bin"
        stub_python(stubs / "python3", "3.13.5")
        executable(stubs / "uv", UV)
        executable(stubs / "xvfb-run", '[ "$1" != -a ] || shift\nexec "$@"\n')
        executable(stubs / "roadmap", 'echo "roadmap 1"\n')
        executable(stubs / "fc-match", "")
        self.path = f"{stubs}{os.pathsep}{os.environ['PATH']}"
        files = {
            ".python-version": f"{stubs / 'python3'}\n",
            # The commits' own check command fails: only master's may run.
            "scripts/check": "#!/bin/sh\nexit 1\n",
            **{name: committed(name) for name in LISTS},
            "scripts/tool": "ok\n", "shared": "ok\n",
            "roadmap/roadmap.toml": 'version = "1"\n',
            "requirements/r": "good\n", "docs/f": "good\n",
            "src/app": "ok\n", "tests/app": "grep -qx ok src/app\n",
            "tests/conftest.py": "",
            "tests/process/tool": "grep -qx ok scripts/tool\n"}
        for name, content in files.items():
            (repo.where / name).parent.mkdir(parents=True, exist_ok=True)
            (repo.where / name).write_text(content)
        (repo.where / "scripts" / "check").chmod(0o755)
        repo.git("add", "--all")
        repo.git("commit", "--quiet", "-m", "files")

    def run(self, hooked=True, **env):
        return super().run(hooked, PATH=self.path, **env)

    def attempt(self, *commits, **env):
        """Merges a branch with these commits, as far as the gate lets it."""
        made = self.branch(*commits)
        self.start()
        return made, self.run(**env)

    def refused(self, done):
        assert done.returncode == 1, done.stdout + done.stderr
        self.repo.git("merge", "--abort")


@pytest.fixture
def gate(tmp_path):
    return Real(Repository(tmp_path / "repo"), tmp_path)


def test_a_path_taken_off_the_lists_is_in_the_keys(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made, done = gate.attempt({**UNLISTED, **READS_DOCS}, {"docs/f": "bad"})
    gate.refused(done)
    assert gate.recorded(made[0]) == PASSED
    assert gate.recorded(made[1]) == ["process tests: fail",
                                      "application tests: fail"]


@pytest.mark.parametrize("group, test", [
    ("process", {"tests/process/docs": "grep -qx good docs/f"}),
    ("process", {"tests/process/src": "grep -qx ok src/app"}),
    ("process", {"tests/process/other": "test -f tests/app"}),
    ("application", {"tests/docs": "grep -qx good docs/f"}),
    ("application", {"tests/scripts": "grep -qx ok scripts/tool"}),
    ("application", {"tests/other": "test -f tests/process/tool"}),
], ids=["process-docs", "process-src", "process-tests", "application-docs",
        "application-scripts", "application-tests"])
def test_a_test_that_reads_a_listed_path_fails_at_once(gate, group, test):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made, done = gate.attempt(test)
    assert "were moved aside" in done.stdout
    gate.refused(done)
    assert gate.recorded(made[0]) == [
        line.replace("pass", "fail") if line.startswith(group) else line
        for line in PASSED]


def test_a_chain_of_commits_names_the_one_tested_up_to_the_merge(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    made, done = gate.attempt(APP, {"docs/f": "1"}, {"docs/f": "2"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == ran("1.0")
    head = gate.finish()
    skipped = taken(made[0], made[0])
    assert [gate.recorded(commit) for commit in [*made, head]] == [
        PASSED, skipped, skipped, skipped]
    # Each was checked with master's script, not only the first.
    master = gate.repo.git("rev-parse", "--short", f"{head}^1")
    for commit in made:
        assert (f"check command: master's, at {master}"
                in gate.repo.note(commit))


def test_each_group_runs_only_for_what_can_affect_it(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made, done = gate.attempt(
        {"docs/f": "1"}, APP, TOOL, {"docs/f": "2"}, {"shared": "more"},
        {"tests/new": "true"}, {"tests/process/new": "true"},
        {"tests/conftest.py": "more=1"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == [
        *ran("1.0"), *ran("1.1", groups=["application"]),
        *ran("1.2", groups=["process"]), *ran("1.4"),
        *ran("1.5", groups=["application"]),
        *ran("1.6", groups=["process"]), *ran("1.7")]
    # The two groups of one commit, taken over from two others.
    assert gate.recorded(made[3]) == taken(made[2], made[1])


def test_a_change_to_the_check_command_skips_the_applications_tests(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # The gate runs master's, whatever the commit has.
    _, done = gate.attempt(APP, {"scripts/check": "exit 2"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == [*ran("1.0"), *ran("1.1", groups=["process"])]


@pytest.mark.parametrize("bad, fixed, fails", [
    ({"src/app": "bad"}, {"src/app": "ok"}, "application"),
    ({"scripts/tool": "bad"}, {"scripts/tool": "ok"}, "process"),
], ids=["application", "process"])
def test_a_group_that_passed_counts_though_the_other_failed(
        gate, bad, fixed, fails):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made, done = gate.attempt(bad)
    gate.refused(done)
    assert gate.calls == ran("1.0")
    # Only the group that failed runs again on the commit that mends it.
    more, done = gate.attempt({**fixed, "docs/f": "1"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == ran("2.0", groups=[fails])
    other, = {"process", "application"} - {fails}
    assert f"{other} tests: taken over from {made[0]}" in gate.recorded(
        more[0])


def test_no_result_for_what_ran_in_a_damaged_checkout(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # The process test writes over one of the application's tests, which was
    # moved aside. Without it, src/app would pass.
    made, done = gate.attempt({
        "src/app": "bad", "tests/process/writes": "echo true > tests/app"})
    assert gate.calls == ran("1.0", groups=["process"])
    gate.refused(done)
    assert gate.recorded(made[0]) == ["process tests: fail"]


def test_a_process_test_that_mends_a_shared_file_gives_no_false_pass(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # Without the process test that mends it, the second commit is broken.
    made, done = gate.attempt(
        {"shared": "bad", "tests/shared": "grep -qx ok shared",
         "tests/process/mends": "echo ok > shared"},
        {"tests/process/mends": None})
    gate.refused(done)
    assert gate.recorded(made[0]) == ["process tests: fail"]
    assert gate.recorded(made[1]) == ["process tests: pass",
                                      "application tests: fail"]


def test_an_application_test_that_writes_where_a_path_was_fails(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made, done = gate.attempt({"tests/writes": "echo a > docs"})
    gate.refused(done)
    assert gate.recorded(made[0]) == ["process tests: pass",
                                      "application tests: fail"]


def test_a_result_that_a_later_test_prints_does_not_count(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made, done = gate.attempt({
        "scripts/tool": "bad",
        "tests/says": "echo 'check: process-tests: pass'"})
    gate.refused(done)
    assert "\ncheck: process-tests: pass\n" in done.stdout
    assert gate.recorded(made[0]) == ["process tests: fail",
                                      "application tests: pass"]
    assert "failed: process-tests" in gate.repo.note(made[0])


@pytest.mark.parametrize("group", ["process", "application"])
def test_a_newer_failed_run_outweighs_an_older_pass(gate, group):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    assert gate.attempt(APP)[1].returncode == 0
    gate.finish()
    _, done = gate.attempt({"docs/f": "1"}, CI_FULL="1", STAND_BROKEN=group)
    gate.refused(done)
    _, done = gate.attempt({"docs/f": "2"}, STAND_BROKEN=group)
    assert gate.calls == ran("3.0", groups=[group])
    gate.refused(done)


def test_a_failed_coverage_is_not_skipped_after_a_reword(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    _, done = gate.attempt({"src/app": "ok\nuncovered"})
    gate.refused(done)
    gate.repo.git("switch", "--quiet", "b1")
    gate.repo.git("commit", "--quiet", "--amend", "-m", "reworded")
    gate.repo.git("switch", "--quiet", "master")
    gate.start()
    done = gate.run()
    assert gate.calls == ["application reworded"]
    gate.refused(done)


def test_a_full_run_skips_nothing(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    _, done = gate.attempt(APP, {"docs/f": "1"}, CI_FULL="1")
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == ran("1.0", "1.1")


def test_the_other_checks_still_run_when_the_tests_are_skipped(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made, done = gate.attempt(APP, {"requirements/r": "bad"})
    assert gate.calls == ran("1.0")
    gate.refused(done)
    assert "failed: requirements" in gate.repo.note(made[1])
    assert gate.recorded(made[1]) == taken(made[0], made[0])


def test_another_platform_runs_the_tests_again(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    assert gate.attempt(APP)[1].returncode == 0
    gate.finish()
    _, done = gate.attempt({"docs/f": "1"}, STAND_UV="2")
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == ran("2.0")
