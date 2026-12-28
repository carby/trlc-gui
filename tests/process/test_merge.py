"""scripts/merge, which starts the merge gate for a pull request and says how
it went (Owner_Starts_Gate). A mistake in it could tell the owner that
something is on master when it isn't, or start the gate twice.

As in test_hosted_gate.py, the script runs against a stand-in gh, alone on its
PATH, with a HOME of its own, so it can't reach the network or the real login.
Time passes only when the script sleeps.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "merge"
HEAD = "b" * 40
MERGED = "d" * 40
TRIAL = "e" * 40        # GitHub's trial merge, before the merge
RUN = 999
SITE = "https://github.com/carby/trlc-gui/actions"
LINK = f"{SITE}/runs/{RUN}"
NAME = f"gate pull request 5 at {HEAD}"
BOT = "github-actions[bot]"
DISPATCH = "actions/workflows/gate.yml/dispatches"

# Starts the script with a clock that only its own sleeps move. SLOW is what
# else passes with each, as if gh took that long to answer.
RUNNER = r'''
import os, runpy, signal, sys, time
where, script = sys.argv[1], sys.argv[2]
real_sleep, real_clock = time.sleep, time.monotonic
now = 0

def ours():
    return sys._getframe(2).f_code.co_filename == script

def sleep(seconds):
    global now
    if not ours():
        return real_sleep(seconds)
    now += seconds + int(os.environ.get("SLOW", 0))
    with open(where + "/sleeps", "a") as file:
        file.write(f"{seconds}\n")
    if os.environ.get("INTERRUPT"):
        os.kill(os.getpid(), signal.SIGINT)
        real_sleep(5)

time.sleep = sleep
time.monotonic = lambda: now if ours() else real_clock()
# A test run in the background may have SIGINT ignored.
signal.signal(signal.SIGINT, signal.default_int_handler)
sys.stdout.reconfigure(encoding=os.environ.get("ENCODING", "utf-8"))
sys.path.insert(0, script.rsplit("/", 1)[0])
sys.argv = [script, *sys.argv[3:]]
runpy.run_path(script, run_name="__main__")
'''

GH = r'''
import json, os, signal, sys, time

HERE = __file__.rsplit("/", 2)[0]
with open(HERE + "/state.json") as file:
    state = json.load(file)


def save():
    with open(HERE + "/state.json", "w") as file:
        json.dump(state, file)


def answer(status, body=None, link=None):
    save()
    head = f"HTTP/2.0 {status} Reason\nContent-Type: application/json\n"
    if link:
        head += f'Link: <https://api.github.com/{link}>; rel="next"\n'
    text = "" if body is None else json.dumps(body)
    sys.stdout.write(head + "\r\n" + text)
    if status >= 300:
        sys.stderr.write(f"gh: stand-in says no (HTTP {status})\n")
        sys.exit(1)
    sys.exit(0)


def no_answer():
    save()
    sys.stderr.write("error connecting to api.github.com\n")
    sys.exit(1)


args = sys.argv[1:]
method, path = args[5], args[6]
body = json.loads(sys.stdin.read()) if args[7:] else None
with open(HERE + "/log", "a") as log:
    log.write(json.dumps([method, path, body]) + "\n")

assert path.startswith("repos/carby/trlc-gui/"), path
what, _, query = path.removeprefix("repos/carby/trlc-gui/").partition("?")
query = dict(pair.split("=", 1) for pair in query.split("&") if pair)

fault = state["fail"].get(f"{method} {what}")
if isinstance(fault, list):  # one for each request, then none
    fault = fault.pop(0) if fault else None
if fault == "network":
    no_answer()
if fault:
    answer(fault)

if method == "GET" and what == "pulls/5":
    if state["pull"] is None:
        answer(404)
    if state["pull"]["merged"] and state["late"]:
        state["late"] -= 1
        answer(200, {**state["pull"], "merged": False})
    answer(200, state["pull"])
if method == "GET" and what == "actions/workflows/check.yml/runs":
    assert query["head_sha"] == state["pull"]["head"]["sha"], query
    answer(200, {"workflow_runs": state["check_runs"]})
if method == "GET" and what == "actions/workflows/gate.yml/runs":
    answer(200, {"workflow_runs": state["gate_runs"]})
if method == "POST" and what == "actions/workflows/gate.yml/dispatches":
    how = state["dispatch"]
    if how == "interrupted":
        os.kill(os.getppid(), signal.SIGINT)
        time.sleep(5)
    if how in ("ok", "lost", "empty"):
        state["gate_runs"] = state["new_runs"] + state["gate_runs"]
    if how == "ok":
        answer(200, {"workflow_run_id": 999, "html_url": "elsewhere"})
    if how == "empty":
        answer(204)
    no_answer()
if method == "GET" and what == "actions/runs/999":
    if state["polls"]:
        state["polls"] -= 1
        answer(200, {"status": "in_progress", "conclusion": None})
    if state["odd"] is not False:
        odd, state["odd"] = state["odd"], False
        answer(200, odd)
    if state["merges"]:
        state["pull"].update(state["also"])
        state["pull"].update(merged=True, state="closed",
                             merge_commit_sha=state["merged_sha"])
    answer(200, {"status": "completed", "conclusion": state["conclusion"]})
if method == "GET" and what == f"git/commits/{'b' * 40}":
    answer(200, {"message": state["commit"]})
if method == "GET" and what == "issues/5/comments":
    size, page = int(query["per_page"]), int(query.get("page", 1))
    link = None
    if page * size < len(state["comments"]):
        link = f"repos/carby/trlc-gui/{what}?per_page={size}&page={page + 1}"
    answer(200, state["comments"][(page - 1) * size:page * size], link)
sys.exit(f"stand-in: no such request {method} {path}")
'''


def comment(text, run=LINK, by=BOT):
    return {"body": f"Merge gate: {text}\n\n[The run]({run}).",
            "user": {"login": by}}


def check_run(conclusion="success", status="completed", event="push", n=1):
    return {"event": event, "status": status, "conclusion": conclusion,
            "html_url": f"{SITE}/runs/{n}"}


def gate_run(number, id, title=NAME, branch="master", by="carby"):
    return {"id": id, "run_number": number, "display_title": title,
            "head_branch": branch, "actor": {"login": by}}


def pull(**changes):
    return {"number": 5, "state": "open", "merged": False,
            "merge_commit_sha": TRIAL, "title": "Add a thing",
            "body": "Because.\r\n\r\n- one", "user": {"login": "carby"},
            "head": {"sha": HEAD, "repo": {"full_name": "carby/trlc-gui"}},
            **changes}


class Done:
    def __init__(self, process, requests, sleeps):
        self.status = process.returncode
        self.printed = process.stdout
        self.errors = process.stderr
        self.requests = requests
        self.sleeps = sleeps
        self.starts = [body for method, _, body in requests
                       if method == "POST"]


@pytest.fixture
def merge(tmp_path):
    """Run scripts/merge against a repository where, unless the changes say
    otherwise, pull request 5 gets merged."""
    (tmp_path / "bin").mkdir()
    gh = tmp_path / "bin" / "gh"
    gh.write_text(f"#!{sys.executable} -SI\n{GH}")
    gh.chmod(0o755)

    def run(*args, env=None, may_crash=False, **changes):
        state = {
            "fail": {}, "pull": pull(), "check_runs": [check_run()],
            "gate_runs": [gate_run(7, 700)],
            "new_runs": [gate_run(8, RUN)], "dispatch": "ok", "polls": 2,
            "conclusion": "success", "merges": True, "merged_sha": MERGED,
            "late": 0, "odd": False, "also": {},
            "commit": "Add a thing\n\nBecause.",
            "comments": [comment(f"merged as {MERGED}.")], **changes}
        (tmp_path / "state.json").write_text(json.dumps(state))
        process = subprocess.run(
            [sys.executable, "-SI", "-c", RUNNER, str(tmp_path), str(SCRIPT),
             *(args or ("5",))],
            cwd=tmp_path, capture_output=True, text=True, timeout=60,
            env={"PATH": str(tmp_path / "bin"), "HOME": str(tmp_path),
                 **(env or {})})

        def lines(name):
            path = tmp_path / name
            return path.read_text().splitlines() if path.exists() else []

        assert may_crash or "Traceback" not in process.stderr, process.stderr
        return Done(process, [json.loads(line) for line in lines("log")],
                    [int(line) for line in lines("sleeps")])

    return run


def test_a_merge(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge()
    assert done.status == 0, done.printed
    assert done.starts == [{
        "ref": "master", "return_run_details": True,
        "inputs": {"pr": "5", "sha": HEAD}}]
    assert [method for method, _, _ in done.requests].count("POST") == 1
    assert (f"Pull request #5 by carby, newest commit {HEAD}\n"
            "It becomes this commit on master:\n\n"
            "    Add a thing\n    \n    Because.\n    \n    - one\n    \n"
            "    Pull-request: #5\n"
            ) in done.printed
    assert "The check pipeline passed" in done.printed
    assert "Warning" not in done.printed
    # One line when it starts and one when it's done, however long it takes.
    assert done.printed.count(LINK) == 2  # that line, and the comment's
    assert done.printed.count("run has started") == 1
    assert done.printed.count("The run is done: success.") == 1
    assert done.sleeps == [10, 10]
    assert f"Merged as {MERGED}." in done.printed
    assert done.printed.endswith(
        "Now: git switch master && git pull --ff-only\n")
    assert os.access(SCRIPT, os.X_OK)


@pytest.mark.parametrize("conclusion, said", [
    ("success", "refused. The branch is behind master."),
    ("failure", "not merged: the checks failed."),
    ("cancelled", "not merged: the checks were stopped or timed out."),
])
def test_not_merged(merge, conclusion, said):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(merges=False, conclusion=conclusion,
                 comments=[comment(said)])
    assert done.status == 1, done.printed
    assert f"    Merge gate: {said}\n" in done.printed
    assert "Not merged." in done.printed
    assert "git pull" not in done.printed and TRIAL not in done.printed


def test_merged_though_the_run_failed(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(conclusion="failure",
                 comments=[comment("merged, but master may not be right")])
    assert done.status == 2, done.printed
    assert "master may not be right" in done.printed
    assert f"Merged as {MERGED}." in done.printed
    assert "look at master" in done.printed
    assert "git pull" not in done.printed


def test_the_reason_is_the_gates_comment_about_this_run(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    other = f"{SITE}/runs/9999"
    noise = [comment("about another run", run=other)] * 100
    done = merge(merges=False, comments=noise + [
        comment(f"started for `{HEAD[:12]}`."),
        comment("an older answer."),
        comment("the right reason."),
        comment(f"started for `{HEAD[:12]}`."),
        comment(f"refused. The gate is busy with [another run]({LINK}).",
                run=other),
        comment("forged.", by="mallory"),
        {"body": "from a user who is gone", "user": None}])
    assert done.status == 1
    assert "the right reason." in done.printed
    for wrong in ("older", "busy", "forged", "another run"):
        assert wrong not in done.printed
    # From the start of this run: shown while waiting, not as its outcome.
    after = done.printed.split("The run is done")[1]
    assert "started for" not in after
    assert done.printed.count("started for") == 1


def test_no_comment_about_the_run(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(merges=False, comments=[comment("started for it.")])
    assert done.status == 1
    assert f"Found no comment of the gate's about this run: {LINK}" \
        in done.printed


def test_comments_that_cannot_be_read_do_not_change_the_outcome(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(fail={"GET issues/5/comments": 500})
    assert done.status == 0, done.printed
    assert "Couldn't read the comments" in done.printed


PR_RUN = check_run("failure", event="pull_request", n=2)
FORK = {"sha": HEAD, "repo": {"full_name": "mallory/trlc-gui"}}


@pytest.mark.parametrize("runs, head, said", [
    ([check_run("failure")], None, f"failed for this commit: {SITE}/runs/1"),
    ([check_run(None, "in_progress")], None, "isn't done"),
    ([check_run(None, "queued")], None, "isn't done"),
    ([check_run("cancelled")], None, "was cancelled"),
    ([check_run("action_required")], None, "waits for approval"),
    ([check_run("timed_out")], None, "ended as timed_out"),
    ([], None, "has no run for this commit"),
    ([check_run("skipped")], None, "has no run for this commit"),
    ([check_run("skipped"), check_run("failure")], None, "failed"),
    ([check_run(), check_run("failure")], None, "passed"),
    ([PR_RUN, check_run()], None, "passed"),
    ([check_run(), PR_RUN], FORK, f"failed for this commit: {SITE}/runs/2"),
    ([check_run()], FORK, "has no run"),
    ([check_run()], {"sha": HEAD, "repo": None}, "has no run"),
])
def test_the_check_pipeline_is_only_advice(merge, runs, head, said):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    changes = {"check_runs": runs}
    if head:
        changes["pull"] = pull(head=head)
    done = merge(**changes)
    assert said in done.printed
    assert ("Warning" in done.printed) == (said != "passed")
    assert done.status == 0 and len(done.starts) == 1


def test_a_check_pipeline_that_cannot_be_read_only_warns(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(fail={"GET actions/workflows/check.yml/runs": "network"})
    assert done.status == 0, done.printed
    assert "Warning: couldn't read the check pipeline's runs" in done.printed


@pytest.mark.parametrize("how", ["lost", "empty"])
def test_a_start_without_an_answer_finds_its_run(merge, how):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(dispatch=how, new_runs=[
        gate_run(13, 1300),
        gate_run(12, RUN),
        gate_run(11, 1100, by="mallory"),
        gate_run(10, 1000, branch="topic"),
        gate_run(9, 900, title=f"gate pull request 6 at {HEAD}")])
    assert done.status == 0, done.printed
    assert len(done.starts) == 1
    assert f"waiting for it: {LINK}\n" in done.printed


@pytest.mark.parametrize("how", ["lost", "gone"])
def test_a_start_without_an_answer_or_a_run_is_not_sent_again(merge, how):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    # The run of the same name from before isn't taken for this one.
    done = merge(dispatch=how, new_runs=[])
    assert done.status == 2, done.printed
    assert len(done.starts) == 1
    assert f"{SITE}/workflows/gate.yml\n" in done.printed
    assert done.sleeps == [2, 3, 5, 10, 10]
    assert not any("actions/runs/" in path for _, path, _ in done.requests)


def test_the_look_for_the_run_goes_on_after_a_failed_read(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(dispatch="lost", fail={
        "GET actions/workflows/gate.yml/runs": [None, "network"]})
    assert done.status == 0, done.printed
    assert len(done.starts) == 1


def test_a_refused_start_is_not_sent_again(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(fail={f"POST {DISPATCH}": 422})
    assert done.status == 2
    assert "422" in done.printed and len(done.starts) == 1
    assert "The gate wasn't started." in done.printed
    assert "may" not in done.printed and done.sleeps == []


def test_a_start_that_github_fails_at_may_have_worked(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(fail={f"POST {DISPATCH}": 502})
    assert done.status == 2, done.printed
    assert "it may still start" in done.printed and len(done.starts) == 1


def test_a_merge_that_github_shows_late(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(late=3)
    assert done.status == 0, done.printed
    assert "Not merged" not in done.printed
    assert merge(late=3, comments=[]).status == 0


def test_a_merge_that_github_never_shows_is_not_known(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(late=99)
    assert done.status == 2, done.printed
    assert "The outcome isn't known" in done.printed
    assert "Not merged" not in done.printed


def test_merged_with_another_commit_than_the_one_shown(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(also={"head": {"sha": "f" * 40, "repo": None}})
    assert done.status == 2, done.printed
    assert "not the commit shown above" in done.printed


@pytest.mark.parametrize("odd", [None, [], {}])
def test_an_odd_answer_while_waiting_is_a_failed_read(merge, odd):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(odd=odd)
    assert done.status == 0, done.printed
    assert "trying again" in done.printed


def test_an_unexpected_error_does_not_say_not_merged(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(also={"merge_commit_sha": None, "head": None},
                 may_crash=True)
    assert done.status == 2
    assert f"The outcome isn't known: {LINK}" in done.errors


ADDS = "The gate adds a line `Release: <part>`"
IN_COMMIT = "Warning: the commit's message has a Release line"


@pytest.mark.parametrize("title, body, commit, said, unsaid", [
    ("T", "Because.", "T", [ADDS], ["Warning"]),
    ("T", "Release: minor", "T\n\nRelease: minor",
     ["asks for: minor"], [ADDS, "Warning"]),
    ("Release: patch", "Because.", "T", ["asks for: patch"],
     [ADDS, "Warning"]),
    ("T", "release: minor", "T",
     ["Warning: the gate will refuse this: `release: minor`"], [ADDS]),
    ("T", "Because.", "T\n\nRelease: major", [ADDS, IN_COMMIT], []),
    ("T", "Because.", "T\n\nrelease: x", [ADDS, IN_COMMIT], []),
])
def test_what_is_said_about_the_release_lines(merge, title, body, commit,
                                              said, unsaid):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    done = merge(pull=pull(title=title, body=body), commit=commit)
    # Only advice: the gate is started all the same, and decides.
    assert done.status == 0 and len(done.starts) == 1, done.printed
    for words in said:
        assert words in done.printed
    for words in unsaid:
        assert words not in done.printed


def test_a_commit_message_that_cannot_be_read_only_warns(merge):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    done = merge(fail={f"GET git/commits/{HEAD}": 500})
    assert done.status == 0, done.printed
    assert "Warning: couldn't read the commit's message" in done.printed


def test_the_part_is_shown_while_the_gate_runs(merge):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    other = f"{SITE}/runs/9999"
    done = merge(polls=4, comments=[
        comment("started for another run.", run=other),
        comment("started, forged.", by="mallory"),
        comment("started for it.\n\nRaises the next release by a "
                "**minor** version."),
        comment(f"merged as {MERGED}.")])
    assert done.status == 0, done.printed
    assert done.printed.count("Raises the next release by a **minor**") == 1
    assert done.printed.index("Raises") < done.printed.index("The run is done")
    assert "    Merge gate: started for it.\n" in done.printed
    assert "another run" not in done.printed and "forged" not in done.printed
    # Once it is shown, it isn't read again until the run is done.
    reads = [path for _, path, _ in done.requests if "comments" in path]
    assert len(reads) == 2


@pytest.mark.parametrize("fault", ["network", 500])
def test_a_start_comment_that_cannot_be_read_stops_nothing(merge, fault):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    done = merge(fail={"GET issues/5/comments": [fault]}, comments=[
        comment("started for it."), comment(f"merged as {MERGED}.")])
    assert done.status == 0, done.printed
    assert done.printed.count("Merge gate: started for it.") == 1
    assert "Couldn't read" not in done.printed


def test_a_terminal_without_unicode(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(pull=pull(title="A \u2014 b"),
                 env={"ENCODING": "ascii"})
    assert done.status == 0, done.printed
    assert "A ? b" in done.printed


@pytest.mark.parametrize("request_", [
    "GET pulls/5", "GET actions/runs/999", "GET issues/5/comments"])
def test_reads_that_fail_for_a_while(merge, request_):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(fail={request_: ["network", 502, "network"]})
    assert done.status == 0, done.printed
    assert done.printed.count("trying again") == (
        1 if request_ == "GET actions/runs/999" else 0)


@pytest.mark.parametrize("request_", [
    "GET pulls/5", "GET actions/workflows/gate.yml/runs"])
def test_reads_that_fail_for_good_before_the_start(merge, request_):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(fail={request_: 500})
    assert done.status == 2, done.printed
    assert "The gate wasn't started." in done.printed
    assert done.starts == []


def test_a_pull_request_that_cannot_be_read_after_the_run(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(fail={"GET pulls/5": [None] + ["network"] * 4})
    assert done.status == 2, done.printed
    assert f"The outcome isn't known: {LINK}" in done.printed
    assert "Not merged" not in done.printed


@pytest.mark.parametrize("changes", [
    {"polls": 10**6}, {"fail": {"GET actions/runs/999": "network"}}])
def test_the_time_limit(merge, changes):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(env={"SLOW": "80"}, **changes)
    assert done.status == 2, done.printed
    # 45 minutes by the clock, the time that gh takes included.
    assert done.sleeps == [10] * 30
    assert f"isn't done after 45 minutes, and may still merge: {LINK}" \
        in done.printed


def test_ctrl_c_while_waiting(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(env={"INTERRUPT": "1"})
    assert done.status == 2, done.printed
    assert f"the gate goes on: {LINK}\n" in done.printed
    assert f"gh run cancel {RUN} --repo carby/trlc-gui\n" in done.printed


def test_ctrl_c_during_the_start(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(dispatch="interrupted")
    assert done.status == 2, done.printed
    assert "may have started" in done.printed
    assert len(done.starts) == 1


def test_ctrl_c_before_the_start(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(env={"INTERRUPT": "1"},
                 fail={"GET pulls/5": ["network"]})
    assert done.status == 2, done.printed
    assert "The gate wasn't started." in done.printed
    assert done.starts == []


@pytest.mark.parametrize("found, said", [
    (None, "There is no pull request #5."),
    (pull(state="closed"), "Pull request #5 is closed already."),
    (pull(state="closed", merged=True), "Pull request #5 is merged already."),
])
def test_a_pull_request_that_is_not_open(merge, found, said):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(pull=found)
    assert done.status == 1
    assert done.printed == said + "\n"
    assert done.starts == []


@pytest.mark.parametrize("args", [
    ("",), ("0",), ("-1",), ("five",), ("5", "6"), ("\u00b2",),
    ("--force", "5")])
def test_wrong_arguments(merge, args):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(*args)
    assert done.status == 2
    assert "usage: scripts/merge" in done.errors
    assert done.requests == []


def test_text_from_github_cannot_steer_the_terminal(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    hostile = "\x1b[2J\x1b]0;x\x07\r\b\x9b\x7f\u202e\ud800"
    done = merge(
        pull=pull(title=f"T{hostile}\nMerged as nothing",
                  body=f"B{hostile}\nNot merged.\tx",
                  user={"login": f"u{hostile}"}),
        check_runs=[{**check_run("failure"), "html_url": f"h{hostile}"}],
        comments=[comment(f"started {hostile}"), comment(f"C{hostile}")])
    assert done.status == 0, done.printed
    assert {c for c in done.printed + done.errors
            if not c.isprintable()} == {"\n"}
    # The pull request's lines are set apart from the script's.
    assert "\n    T[2J]0;x Merged as nothing\n" in done.printed
    assert "\n    Not merged. x\n" in done.printed
    assert "    Merge gate: C[2J]0;x\n" in done.printed


def test_a_pull_request_with_no_description_or_author(merge):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = merge(pull=pull(body=None, user=None))
    assert done.status == 0, done.printed
    assert "by a user who is gone," in done.printed
