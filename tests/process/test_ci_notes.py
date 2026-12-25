"""Skipping tests a commit can't affect (Skip_Unaffected_Tests), each group
of tests on its own (Skip_Tests_By_Group): which CI notes count, as
.githooks/ci-notes says, and what .githooks/ci-gate does with them. A mistake
here would be silent, letting an untested commit into master.

Each case builds a small repository in a temporary directory. The gate runs on
a stand-in scripts/check, which answers as the real one does, from the files of
the commit it is run on.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[2] / ".githooks"
HELPER = HOOKS / "ci-notes"
GATE = HOOKS / "ci-gate"
NOON = "2026-12-24T12:00:00+01:00"

# The files of a commit that give both groups a tests key.
KEYS = {"process-key": "p1", "application-key": "a1"}
KEY = {"process": "p1", "application": "a1"}
GROUPS = tuple(KEY)
ASK = "--tests-keys"
SKIP_PROCESS = "--gate --tests-passed-for p1"
SKIP_APPLICATION = "--gate --tests-passed-for a1"
SKIP_BOTH = "--gate --tests-passed-for p1 --tests-passed-for a1"

# The files of the commit say what happens: "process-key" and "application-key"
# are the tests keys, both or none, and "process", "application" and "coverage"
# hold each step's result, where "none" is a step that says nothing.
STUB = """#!/bin/sh
echo "$* | CI_FULL=${CI_FULL-unset} CI_FROM_MASTER=${CI_FROM_MASTER-unset}" \\
    >> "$STUB_LOG"
if [ "$1" = --tests-keys ]; then
    [ -f process-key ] && [ -f application-key ] || exit 2
    echo "process $(cat process-key)"
    echo "application $(cat application-key)"
    exit 0
fi
echo "check: platform: a stand-in"
[ $# -eq 0 ] || shift # --gate
failed=""
passed=" "
while [ "$1" = --tests-passed-for ]; do
    passed="$passed$2 "
    shift 2
done
status=0
# STUB_BROKEN is a machine whose tests fail, whatever the commit.
said() {
    if [ -n "$STUB_BROKEN" ]; then echo fail; return; fi
    cat "$1" 2>/dev/null || echo pass
}
# step NAME FILE GROUP
step() {
    result=$(said $2)
    if [ -f $3-key ] && [ ! -f no-skip ]; then
        case $passed in *" $(cat $3-key) "*) result="taken over" ;; esac
    fi
    [ "$result" = none ] && return
    echo "check: $1: $result"
    [ "$result" = fail ] && failed="$failed $1"
}
[ -f quoted ] && cat quoted
step process-tests process process
step application-tests application application
step coverage coverage application
if [ -f broken ]; then
    echo "check: requirements: fail"
    failed="$failed requirements"
fi
if [ -n "$failed" ]; then
    echo "check: FAILED:$failed"
    status=1
fi
# Its parent is the shell that writes its status down.
[ -f kill-shell ] && kill -9 $PPID
[ -f exit-status ] && status=$(cat exit-status)
exit $status
"""


def environment(**more):
    """Without git's variables, which the merge gate's hooks export, the
    gate's own, and the machine's git configuration."""
    env = {name: value for name, value in os.environ.items()
           if not name.startswith("GIT_")
           and name not in ("CI_FULL", "CI_FROM_MASTER")}
    env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="A", GIT_AUTHOR_EMAIL="a@example.invalid",
               GIT_COMMITTER_NAME="A", GIT_COMMITTER_EMAIL="a@example.invalid")
    env.update(more)
    return env


def failing_git(where, command):
    """A PATH on which the given git command fails."""
    where.mkdir()
    (where / "git").write_text(
        "#!/bin/sh\n"
        f'[ "$1" = {command} ] && exit 128\n'
        f'[ "$1" = -C ] && [ "$3" = {command} ] && exit 128\n'
        f'exec "{shutil.which("git")}" "$@"\n')
    (where / "git").chmod(0o755)
    return f"{where}{os.pathsep}{os.environ['PATH']}"


class Repository:
    def __init__(self, where):
        self.where = where
        where.mkdir()
        self.git("init", "--quiet", "--initial-branch=master")
        self.git("commit", "--quiet", "--allow-empty", "-m", "base")

    def git(self, *args, stdin=None):
        return subprocess.run(
            ["git", *args], cwd=self.where, env=environment(), check=True,
            capture_output=True, text=True, input=stdin).stdout.strip()

    def tree(self, commit):
        return self.git("rev-parse", f"{commit}^{{tree}}")

    def note(self, commit):
        return self.git("notes", "--ref=ci", "show", commit).splitlines()

    def annotate(self, commit, *lines):
        self.git("notes", "--ref=ci", "add", "-f", "-F", "-", commit,
                 stdin="".join(f"{line}\n" for line in lines))


@pytest.fixture
def repo(tmp_path):
    return Repository(tmp_path / "repo")


# ci-notes alone.


def commit(repo, subject="a commit"):
    return repo.git("commit-tree", repo.tree("HEAD"), "-m", subject)


def group_lines(group, result="pass", key=None, at=NOON):
    """The lines of a note about a run of a group of tests."""
    return [f"{group} tests key: {key or KEY[group]}",
            f"{group} tests: {result}, run at {at}"]


def run_note(repo, commit, process="pass", application="pass", at=NOON):
    """The lines of the note of a real run of both groups."""
    result = "fail" if "fail" in (process, application) else "pass"
    return [f"result: {result}", f"tree: {repo.tree(commit)}",
            *group_lines("process", process, at=at),
            *group_lines("application", application, at=at),
            "platform: a stand-in", f"checked: {at}"]


def noted(repo, subject="a commit", **run):
    made = commit(repo, subject)
    repo.annotate(made, *run_note(repo, made, **run))
    return made


def ask(repo, *args, **env):
    done = subprocess.run(
        [str(HELPER), *args], cwd=repo.where, env=environment(**env),
        capture_output=True, text=True, timeout=30)
    return done.returncode, done.stdout


def test_the_helper_is_executable():
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    assert os.access(HELPER, os.X_OK)


def test_a_note_for_the_commits_tree_is_shown(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    made = noted(repo)
    assert ask(repo, "show", made) == (
        0, "".join(f"{line}\n" for line in run_note(repo, made)))


def test_a_commit_without_a_note_has_none(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    assert ask(repo, "show", commit(repo)) == (1, "")


@pytest.mark.parametrize("lines", [
    ["tree: TREE"],
    ["result: pass"],
    ["result: pass", "tree: " + "0" * 40],
    ["result: pass", "tree: TREE and more"],
    ["result: pass", "tree: TREE", "tree: TREE"],
    ["result: pass", "tree: TREE", "result: fail"],
    ["result: unchecked", "tree: TREE"],
    ["written by hand", "result: fail", "tree: TREE"],
], ids=["no-result", "no-tree", "other-tree", "part-of-a-line", "two-trees",
        "two-results", "no-such-result", "result-not-first"])
def test_a_note_that_does_not_count_is_not_shown(repo, lines):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = commit(repo)
    repo.annotate(made, *(line.replace("TREE", repo.tree(made))
                          for line in lines))
    assert ask(repo, "show", made) == (1, "")


@pytest.mark.parametrize("group", GROUPS)
@pytest.mark.parametrize("result", ["pass", "fail"])
def test_the_run_with_the_key_is_found(repo, group, result):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made = noted(repo, **{group: result})
    other = commit(repo, "another")
    repo.annotate(other, "result: pass", f"tree: {repo.tree(other)}",
                  *group_lines(group, key="k2"))
    assert ask(repo, "run", group, KEY[group]) == (0, f"{result} {made}\n")


def test_without_any_note_no_run_is_found(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    assert ask(repo, "run", "process", "p1") == (1, "")


@pytest.mark.parametrize("key", ["p", "p11", "p."])
def test_only_the_whole_key_is_found(repo, key):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    noted(repo)
    assert ask(repo, "run", "process", key) == (1, "")


def test_a_key_is_found_for_its_own_group_only(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    noted(repo)
    assert ask(repo, "run", "process", "a1") == (1, "")
    assert ask(repo, "run", "application", "p1") == (1, "")


@pytest.mark.parametrize("group", GROUPS)
@pytest.mark.parametrize("newer", ["pass", "fail"])
def test_the_newest_run_of_the_group_decides(repo, group, newer):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    older = "fail" if newer == "pass" else "pass"
    # As text the older time sorts last, since its offset differs. It is in
    # the note that was checked last: the group's own time counts.
    first = commit(repo, "older")
    repo.annotate(first, "result: pass", f"tree: {repo.tree(first)}",
                  *group_lines(group, older, at="2026-12-24T13:00:00+02:00"),
                  "checked: 2026-12-25T00:00:00+00:00")
    second = commit(repo, "newer")
    repo.annotate(second, "result: pass", f"tree: {repo.tree(second)}",
                  *group_lines(group, newer, at="2026-12-24T11:30:00+00:00"),
                  f"checked: {NOON}")
    assert ask(repo, "run", group, KEY[group]) == (0, f"{newer} {second}\n")


@pytest.mark.parametrize("group", GROUPS)
@pytest.mark.parametrize("order", [("pass", "fail"), ("fail", "pass")])
def test_on_a_tie_the_failure_decides(repo, group, order):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = {result: noted(repo, result, **{group: result}) for result in order}
    assert ask(repo, "run", group, KEY[group]) == (0, f"fail {made['fail']}\n")


def changed(old, new):
    return lambda lines: [line.replace(old, new) for line in lines]


def without(start):
    return lambda lines: [x for x in lines if not x.startswith(start)]


@pytest.mark.parametrize("change", [
    lambda lines: lines + ["taken from: " + "0" * 40],
    lambda lines: lines + lines,
    lambda lines: lines + [f"process tests: fail, run at {NOON}"],
    lambda lines: lines + ["process tests: taken over from " + "0" * 40],
    lambda lines: lines + ["process tests key: k2"],
    without("process tests:"),
    without("process tests key:"),
    without("tree:"),
    changed("process tests: pass", "process tests: pass?"),
    changed(f"process tests: pass, run at {NOON}", "process tests: pass"),
    changed(f"process tests: pass, run at {NOON}",
            "process tests: taken over from " + "0" * 40),
    changed(f"process tests: pass, run at {NOON}", "process tests: not run"),
    changed(f"run at {NOON}", "run at tomorrow"),
    changed(f"run at {NOON}", f"run at {NOON} or so"),
    changed("tree: ", "tree: 0"),
], ids=["taken-from", "joined", "two-results-of-tests", "also-taken-over",
        "two-keys", "no-tests-line", "no-key-line", "no-tree",
        "no-such-result", "no-time", "taken-over", "not-run", "no-such-time",
        "more-than-a-time", "other-tree"])
def test_a_note_that_tells_of_no_run_of_its_own_counts_for_nothing(
        repo, change):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made = commit(repo)
    repo.annotate(made, *change(run_note(repo, made)))
    assert ask(repo, "run", "process", "p1") == (1, "")


def test_what_a_note_says_of_the_other_group_does_not_matter(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made = commit(repo)
    repo.annotate(
        made, "result: fail", f"tree: {repo.tree(made)}",
        "process tests key: p1",
        "process tests: taken over from " + "0" * 40,
        *group_lines("application"))
    assert ask(repo, "run", "application", "a1") == (0, f"pass {made}\n")
    assert ask(repo, "run", "process", "p1") == (1, "")


def old_note(repo, commit):
    """A note from before the tests were split into groups."""
    return ["result: pass", f"tree: {repo.tree(commit)}", "tests key: p1",
            "tests: pass", "platform: a stand-in", f"checked: {NOON}"]


@pytest.mark.parametrize("group", GROUPS)
def test_a_note_from_before_the_groups_is_a_run_of_neither(repo, group):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made = commit(repo)
    repo.annotate(made, *old_note(repo, made))
    assert ask(repo, "run", group, "p1") == (1, "")


def raw_notes(repo, commit, lines, fanout):
    """A notes ref holding one note, under the path git would give it in a
    large notes tree, or for an object that needn't exist."""
    blob = repo.git("hash-object", "-w", "--stdin",
                    stdin="".join(f"{line}\n" for line in lines))
    name = commit[2:] if fanout else commit
    tree = repo.git("mktree", stdin=f"100644 blob {blob}\t{name}\n")
    if fanout:
        tree = repo.git("mktree", stdin=f"040000 tree {tree}\t{commit[:2]}\n")
    repo.git("update-ref", "refs/notes/ci",
             repo.git("commit-tree", tree, "-m", "notes"))


def test_a_note_in_a_subfolder_of_the_notes_is_found(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = commit(repo)
    raw_notes(repo, made, run_note(repo, made), fanout=True)
    assert ask(repo, "run", "process", "p1") == (0, f"pass {made}\n")


def test_a_note_on_a_commit_that_is_gone_counts_for_nothing(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    raw_notes(repo, "1" * 40, run_note(repo, "HEAD"), fanout=False)
    assert ask(repo, "run", "process", "p1") == (1, "")


@pytest.mark.parametrize("command", [
    "rev-parse", "grep", "cat-file", "notes"])
def test_a_git_command_that_fails_never_finds_a_pass(repo, tmp_path, command):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = noted(repo)
    path = failing_git(tmp_path / "stubs", command)
    assert ask(repo, "run", "process", "p1", PATH=path) == (2, "")
    if command in ("rev-parse", "notes"):
        assert ask(repo, "show", made, PATH=path) == (2, "")


@pytest.mark.parametrize("args", [
    [], ["run"], ["run", "process"], ["run", "p1"], ["run", "process", ""],
    ["run", "", "p1"], ["run", "tests", "p1"], ["run", "proc.*", "p1"],
    ["run", "process", "p1", "more"], ["show"], ["other", "p1"]])
def test_bad_arguments_find_nothing(repo, args):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    noted(repo)
    assert ask(repo, *args) == (2, "")


# ci-gate, with the stand-in for the check command.


class Gate:
    """A repository whose branches are merged into master through ci-gate."""

    def __init__(self, repo, tmp_path):
        self.repo = repo
        self.tmp = tmp_path
        self.master_files = tmp_path / "from-master"
        (self.master_files / "scripts").mkdir(parents=True)
        check = self.master_files / "scripts" / "check"
        check.write_text(STUB)
        check.chmod(0o755)
        self.log = tmp_path / "stub-log"
        self.branches = 0

    def branch(self, *commits):
        """A branch off master with one commit for each dict of files, where
        None removes a file. Returns the commits."""
        self.branches += 1
        self.repo.git("switch", "--quiet", "-c", f"b{self.branches}", "master")
        made = []
        for number, files in enumerate(commits):
            for name, content in files.items():
                if content is None:
                    (self.repo.where / name).unlink()
                else:
                    (self.repo.where / name).write_text(f"{content}\n")
            self.repo.git("add", "--all")
            self.repo.git("commit", "--quiet", "--allow-empty",
                          "-m", f"commit {self.branches}.{number}")
            made.append(self.repo.git("rev-parse", "HEAD"))
        self.repo.git("switch", "--quiet", "master")
        return made

    def start(self):
        self.repo.git("merge", "--quiet", "--no-ff", "--no-commit",
                      f"b{self.branches}")

    def run(self, hooked=True, **env):
        """Runs the gate on the merge in progress; what it printed is in the
        result, and the stand-in's calls are in self.calls."""
        self.log.write_text("")
        if hooked:
            env["CI_FROM_MASTER"] = str(self.master_files)
        done = subprocess.run(
            [str(GATE)], cwd=self.repo.where, capture_output=True, text=True,
            timeout=60, env=environment(
                STUB_LOG=str(self.log), TMPDIR=str(self.tmp), **env))
        self.calls = [line.split(" | ")[0]
                      for line in self.log.read_text().splitlines()]
        return done

    def finish(self):
        """Makes the merge commit and notes it, as git and its post hook do."""
        self.repo.git("commit", "--quiet", "--no-edit")
        subprocess.run(
            [str(HOOKS / "ci-note-merge")], cwd=self.repo.where,
            env=environment(), check=True, capture_output=True)
        return self.repo.git("rev-parse", "HEAD")

    def merge(self, *commits, **env):
        made = self.branch(*commits)
        self.start()
        done = self.run(**env)
        assert done.returncode == 0, done.stdout + done.stderr
        return made

    def recorded(self, commit):
        """What the note says each group's tests did, without the time."""
        return [re.sub(", run at .*", "", line)
                for line in self.repo.note(commit)
                if re.match("(process|application) tests: ", line)]


@pytest.fixture
def gate(repo, tmp_path):
    return Gate(repo, tmp_path)


def both(result):
    return [f"{group} tests: {result}" for group in GROUPS]


def each(process, application):
    return [f"process tests: {process}", f"application tests: {application}"]


def taken(process, application):
    return each(f"taken over from {process}",
                f"taken over from {application}")


def test_a_first_run_records_the_keys_and_the_tests(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    made, = gate.branch(KEYS)
    gate.start()
    done = gate.run()
    assert done.returncode == 0
    assert gate.calls == [ASK, "--gate"]
    assert ("Process tests run: no passed run has their tests key."
            in done.stdout)
    assert ("Application's tests run: no passed run has their tests key."
            in done.stdout)
    assert "CI_FULL" not in done.stdout
    master = gate.repo.git("rev-parse", "--short", "master")
    note = gate.repo.note(made)
    at = note[-1].removeprefix("checked: ")
    assert note == [
        "result: pass", f"tree: {gate.repo.tree(made)}",
        *group_lines("process", at=at), *group_lines("application", at=at),
        "platform: a stand-in", f"check command: master's, at {master}",
        f"checked: {at}"]


def test_the_gates_variables_are_hidden_from_the_check_command(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.merge(KEYS, CI_FULL="1")
    lines = gate.log.read_text().splitlines()
    assert len(lines) == 2
    assert all(line.endswith("| CI_FULL=unset CI_FROM_MASTER=unset")
               for line in lines)


def test_a_chain_of_commits_names_the_one_that_was_tested(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made = gate.branch(KEYS, {"a": "1"}, {"a": "2"})
    gate.start()
    done = gate.run()
    assert done.returncode == 0
    assert gate.calls == [ASK, "--gate", ASK, SKIP_BOTH, ASK, SKIP_BOTH]
    assert [gate.recorded(commit) for commit in made] == [
        both("pass"), taken(made[0], made[0]), taken(made[0], made[0])]
    short = gate.repo.git("rev-parse", "--short", made[0])
    for tests in ("Process tests", "Application's tests"):
        assert (f"{tests} skipped: they passed on {short} commit 1.0, with "
                "the same tests key.\n" in done.stdout)
    assert (f"commit 1.2: pass, process tests not run: taken over from {short}"
            f", application's tests not run: taken over from {short}\n"
            in done.stdout)


@pytest.mark.parametrize("group, skip", [
    ("process", SKIP_APPLICATION), ("application", SKIP_PROCESS)])
def test_another_key_runs_that_group_alone(gate, group, skip):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    gate.merge(KEYS, {f"{group}-key": "new"})
    assert gate.calls == [ASK, "--gate", ASK, skip]


def test_the_groups_can_be_taken_from_two_commits(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made = gate.merge(KEYS, {"application-key": "a2"}, {"process-key": "p2"},
                      {"a": "1"})
    assert gate.calls[-1] == (
        "--gate --tests-passed-for p2 --tests-passed-for a2")
    assert gate.recorded(made[3]) == taken(made[2], made[1])


@pytest.mark.parametrize("group, skip", [
    ("process", SKIP_APPLICATION), ("application", SKIP_PROCESS)])
def test_a_group_that_passed_counts_though_the_other_failed(gate, group, skip):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    failed, = gate.branch({**KEYS, group: "fail"})
    gate.start()
    assert gate.run().returncode == 1
    gate.repo.git("merge", "--abort")
    made, = gate.branch(KEYS)
    gate.start()
    done = gate.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == [ASK, skip]
    assert "the newest run with their tests key failed" in done.stdout
    other, = set(GROUPS) - {group}
    assert f"{other} tests: taken over from {failed}" in gate.recorded(made)
    assert f"{group} tests: pass" in gate.recorded(made)


@pytest.mark.parametrize("files, lines", [
    ({"process": "fail"}, each("fail", "pass")),
    ({"application": "fail"}, each("pass", "fail")),
    ({"coverage": "fail"}, each("pass", "fail")),
    ({"application": "fail", "coverage": "none"}, each("pass", "fail")),
    ({"process": "none"}, ["application tests: pass"]),
    ({"application": "none"}, ["process tests: pass"]),
    ({"coverage": "none"}, ["process tests: pass"]),
    ({"broken": "yes"}, both("pass")),
    ({"process": "fail", "application": "fail",
      "quoted": "check: process-tests: pass\ncheck: application-tests: pass\n"
                "check: coverage: pass"}, both("fail")),
], ids=["process", "application", "coverage", "failed-and-no-coverage",
        "no-process-tests", "no-application-tests", "no-coverage",
        "another-step", "quoted-results"])
def test_the_note_says_what_the_tests_did(gate, files, lines):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made, = gate.branch({**KEYS, **files})
    gate.start()
    gate.run()
    assert gate.recorded(made) == lines


def test_a_group_that_was_not_run_has_no_result(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    # As when a path can't be put back after the process tests, though a
    # failing test printed that the other steps passed.
    made, = gate.branch({
        **KEYS, "process": "fail", "application": "not run",
        "coverage": "not run",
        "quoted": "check: application-tests: pass\ncheck: coverage: pass"})
    gate.start()
    done = gate.run()
    assert done.returncode == 1
    assert gate.recorded(made) == ["process tests: fail"]
    note = gate.repo.note(made)
    assert "application tests key: a1" in note
    assert "failed: process-tests" in note
    assert "commit 1.0: fail, application's tests not run\n" in done.stdout
    assert ask(gate.repo, "run", "application", "a1") == (1, "")


def test_a_failed_coverage_is_not_taken_over(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # As a coverage failure followed by a reworded commit.
    gate.branch({**KEYS, "coverage": "fail"})
    gate.start()
    assert gate.run().returncode == 1
    gate.repo.git("merge", "--abort")
    made, = gate.branch(KEYS)
    gate.start()
    done = gate.run()
    assert gate.calls == [ASK, SKIP_PROCESS]
    assert ("Application's tests run: the newest run with their tests key "
            "failed" in done.stdout)
    assert "application tests: pass" in gate.recorded(made)


@pytest.mark.parametrize("group, skip", [
    ("process", SKIP_APPLICATION), ("application", SKIP_PROCESS)])
def test_a_newer_failure_outweighs_an_older_pass(gate, group, skip):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.merge(KEYS)
    gate.finish()
    failed = commit(gate.repo, "failed since")
    gate.repo.annotate(
        failed, "result: fail", f"tree: {gate.repo.tree(failed)}",
        *group_lines(group, "fail", at="2999-01-01T00:00:00+00:00"))
    gate.merge({"a": "1"})
    assert gate.calls == [ASK, skip]


def test_an_old_failed_note_is_still_a_failure(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    gate.branch({**KEYS, "process": "fail"})
    gate.start()
    assert gate.run().returncode == 1
    done = gate.run()
    assert done.returncode == 1
    assert gate.calls == []
    assert "Already checked" in done.stdout


def test_a_copied_result_is_not_a_run(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    other = commit(gate.repo, "copied")
    gate.repo.annotate(other, *run_note(gate.repo, other),
                       f"taken from: {other}")
    gate.merge(KEYS)
    assert gate.calls == [ASK, "--gate"]


def test_after_a_note_from_before_the_groups_both_run(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    other = commit(gate.repo, "old")
    gate.repo.annotate(other, *old_note(gate.repo, other))
    gate.merge(KEYS)
    assert gate.calls == [ASK, "--gate"]


@pytest.mark.parametrize("tree", [None, "0" * 40], ids=["none", "other"])
def test_a_note_not_made_for_the_commits_tree_is_run_again(gate, tree):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    made, = gate.branch(KEYS)
    master = gate.repo.git("rev-parse", "--short", "master")
    gate.repo.annotate(
        made, "result: pass", *([f"tree: {tree}"] if tree else []),
        *group_lines("process"), *group_lines("application"),
        f"check command: master's, at {master}", f"checked: {NOON}")
    gate.start()
    assert gate.run().returncode == 0
    assert gate.calls == [ASK, "--gate"]
    assert f"tree: {gate.repo.tree(made)}" in gate.repo.note(made)


def test_without_keys_the_tests_run(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.merge(KEYS)
    gate.finish()
    made, = gate.branch({"application-key": None})
    gate.start()
    done = gate.run()
    assert gate.calls == [ASK, "--gate"]
    for tests in ("Process tests", "Application's tests"):
        assert (f"{tests} run: the check command gave no tests key"
                in done.stdout)
    assert not any("tests key:" in line for line in gate.repo.note(made))


def test_without_masters_hooks_no_option_is_given(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.merge(KEYS)
    gate.finish()
    # Its own scripts/check: the gate copies none in.
    scripts = gate.repo.where / "scripts"
    scripts.mkdir()
    shutil.copy(gate.master_files / "scripts" / "check", scripts / "check")
    made, = gate.branch({"a": "1"})
    gate.start()
    done = gate.run(hooked=False)
    assert done.returncode == 0, done.stdout + done.stderr
    # Without its line in the notes, the merge result is run as well.
    assert gate.calls == ["", ""]
    for tests in ("Process tests", "Application's tests"):
        assert f"{tests} run: the hooks don't run from master" in done.stdout
    assert not any("tests key:" in line for line in gate.repo.note(made))


def test_when_git_cannot_search_the_notes_the_tests_run(gate, tmp_path):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.merge(KEYS)
    gate.finish()
    gate.branch({"a": "1"})
    gate.start()
    done = gate.run(PATH=failing_git(tmp_path / "stubs", "grep"))
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == [ASK, "--gate"]
    for tests in ("Process tests", "Application's tests"):
        assert f"{tests} run: the CI notes couldn't be searched" in done.stdout


def test_a_full_run_ignores_the_notes(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = gate.branch(KEYS, {"a": "1"})
    gate.start()
    assert gate.run().returncode == 0
    done = gate.run(CI_FULL="1")
    assert done.returncode == 0
    assert gate.calls == [ASK, "--gate"] * 2
    assert done.stdout.count("CI_FULL is set") == 1
    for tests in ("Process tests", "Application's tests"):
        assert f"{tests} run: this is a full run." in done.stdout
    assert "Already checked" not in done.stdout
    assert gate.recorded(made[1]) == both("pass")
    # The merge result still takes over the note of the head just run.
    assert "No CI run of the merge result" in done.stdout
    head = gate.finish()
    assert f"taken from: {made[1]}" in gate.repo.note(head)


def test_an_empty_ci_full_is_off(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.branch(KEYS)
    gate.start()
    gate.run()
    done = gate.run(CI_FULL="")
    assert gate.calls == []
    assert "CI_FULL" not in done.stdout


@pytest.mark.parametrize("name, call, recorded", [
    ("a", SKIP_BOTH, ["taken over", "taken over"]),
    ("process-key", SKIP_APPLICATION, ["pass", "taken over"]),
], ids=["same-keys", "another-key"])
def test_a_merge_result_of_its_own_is_checked_as_a_commit_is(
        gate, name, call, recorded):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Merge_Gate
    made, = gate.branch(KEYS)
    gate.start()
    (gate.repo.where / name).write_text("p2\n")
    gate.repo.git("add", "--all")
    done = gate.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls[2:] == [ASK, call]
    head = gate.finish()
    assert f"tree: {gate.repo.tree(head)}" in gate.repo.note(head)
    assert gate.recorded(head) == each(*(
        f"taken over from {made}" if result == "taken over" else result
        for result in recorded))


def test_tests_that_ran_after_all_are_recorded_as_run(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # The check command runs them if the keys it works out are others.
    made = gate.merge(KEYS, {"no-skip": "yes"})
    assert gate.calls[-1] == SKIP_BOTH
    assert gate.recorded(made[1]) == both("pass")


@pytest.mark.parametrize("status", ["2", "130", "137"])
def test_a_check_that_cannot_run_or_is_killed_records_nothing(gate, status):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    made, = gate.branch({**KEYS, "exit-status": status})
    gate.start()
    done = gate.run()
    assert done.returncode == 1
    assert f"(exit status {status}, see above)" in done.stderr
    assert gate.repo.git("notes", "--ref=ci", "list") == ""


def test_a_check_whose_shell_is_killed_is_not_the_last_commits_pass(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Merge_Gate
    # The shell that writes the check's exit status down is killed with it.
    first, second = gate.branch(KEYS, {"process-key": "p2",
                                       "kill-shell": "yes"})
    gate.start()
    done = gate.run()
    assert done.returncode == 1, done.stdout + done.stderr
    assert "(exit status none, see above)" in done.stderr
    assert gate.recorded(first) == both("pass")
    assert second not in gate.repo.git("notes", "--ref=ci", "list")


def test_a_killed_check_leaves_an_earlier_note_as_it_was(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made, = gate.branch({**KEYS, "exit-status": "137"})
    # From an older master, so the commit is checked again.
    earlier = run_note(gate.repo, made, process="fail", application="fail")
    gate.repo.annotate(made, *earlier)
    gate.start()
    assert gate.run().returncode == 1
    assert gate.calls == [ASK, "--gate"]
    assert gate.repo.note(made) == earlier


@pytest.mark.parametrize("group, skip", [
    ("process", SKIP_PROCESS), ("application", SKIP_APPLICATION)])
def test_a_commit_that_finds_its_own_run_keeps_the_record(gate, group, skip):
    # lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group
    made, = gate.branch(KEYS)
    # No check command of this master's, so the commit is checked again. Only
    # one group has a run, so the other runs anew.
    gate.repo.annotate(
        made, "result: pass", f"tree: {gate.repo.tree(made)}",
        *group_lines(group), f"checked: {NOON}")
    gate.start()
    done = gate.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == [ASK, skip]
    note = gate.repo.note(made)
    other, = set(GROUPS) - {group}
    assert f"{group} tests: pass, run at {NOON}" in note
    assert f"{other} tests: pass" in gate.recorded(made)
    assert not any(line.endswith(NOON) for line in note
                   if line.startswith((f"{other} tests:", "checked:")))


def test_a_failure_that_was_not_the_commits_fault_can_be_run_again(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Merge_Gate
    made, = gate.branch(KEYS)
    gate.start()
    done = gate.run(STUB_BROKEN="1")
    assert done.returncode == 1
    assert "CI_FULL=1 git commit" in done.stderr
    assert gate.repo.note(made)[0] == "result: fail"
    # As the developer does it, with the merge still in progress.
    hook = gate.repo.where / ".git" / "hooks" / "prepare-commit-msg"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\nexec '{GATE}'\n")
    hook.chmod(0o755)
    subprocess.run(
        ["git", "commit", "--quiet", "--no-edit"], cwd=gate.repo.where,
        check=True, capture_output=True, timeout=60, env=environment(
            CI_FULL="1", CI_FROM_MASTER=str(gate.master_files),
            STUB_LOG=str(gate.log), TMPDIR=str(gate.tmp)))
    assert gate.repo.note(made)[0] == "result: pass"
    assert gate.repo.git("rev-parse", "HEAD^2") == made


def test_the_merge_result_runs_if_the_heads_note_does_not_count(
        gate, tmp_path):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Merge_Gate
    made, = gate.branch(KEYS)
    master = gate.repo.git("rev-parse", "--short", "master")
    gate.repo.annotate(
        made, "result: pass", "tree: " + "0" * 40,
        f"check command: master's, at {master}")
    # The gate would replace such a note, so its writing is swallowed here.
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    (stubs / "git").write_text(
        "#!/bin/sh\n"
        '[ "$3 $5" = "notes add" ] && exit 0\n'
        f'exec "{shutil.which("git")}" "$@"\n')
    (stubs / "git").chmod(0o755)
    gate.start()
    done = gate.run(PATH=f"{stubs}{os.pathsep}{os.environ['PATH']}")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "CI run of the merge result" in done.stdout
    assert "No CI run of the merge result" not in done.stdout
