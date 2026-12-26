"""scripts/setup-github, which gives the GitHub repository its settings
(Repository_Settings). A mistake in it could leave master unprotected, or
report settings as matching when they don't.

The script runs against a stand-in gh, alone on its PATH, which keeps the
repository's settings in a file, answers as GitHub does and logs each request.
The settings wanted are written out here, not taken from the script, to be
compared with docs/process/activity-diagrams.md, diagram 6. No network, and
with a HOME of its own the script can't reach the real login.
"""

import copy
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "setup-github"
REPO = "repos/carby/trlc-gui"

# The stand-in. It starts with -S and -I, which makes it quick to start.
GH = r'''
# Without pathlib, which would make each request noticeably slower.
import json, sys

HERE = __file__.rsplit("/", 2)[0]
REPO = "repos/carby/trlc-gui"
with open(HERE + "/state.json") as file:
    state = json.load(file)


def answer(status, body=None):
    head = f"HTTP/2.0 {status} Reason\nContent-Type: application/json\r\n\r\n"
    text = "" if body is None else json.dumps(body)
    sys.stdout.buffer.write((head + text).encode())
    if status >= 300:
        sys.stderr.write(f"gh: stand-in says no (HTTP {status})\n")
        sys.exit(1)
    sys.exit(0)


args = sys.argv[1:]
if args[:5] != ["api", "--hostname", "github.com", "-i", "-X"] or (
        args[7:] not in ([], ["--input", "-"])):
    sys.exit(f"stand-in: unexpected arguments {args}")
method, path = args[5], args[6]
body = json.loads(sys.stdin.read()) if args[7:] else None
with open(HERE + "/log", "a") as log:
    log.write(json.dumps([method, path, body]) + "\n")

if not state["logged_in"]:
    sys.stderr.write("To get started with GitHub CLI, please run:  "
                     "gh auth login\n")
    sys.exit(4)
# "GET rulesets": 500, or "network" for no answer at all. "after" holds it
# back until something has been written.
request = f"{method} {path.removeprefix(REPO).lstrip('/')}".strip()
fault = state["fail"].get(request)
with open(HERE + "/log") as log:
    written = any(json.loads(line)[0] != "GET" for line in log)
if fault and (written or not state["fail_after_write"]):
    if fault == "network":
        sys.stderr.write("error connecting to api.github.com\n")
        sys.exit(1)
    if fault == "garbage":
        sys.stdout.write("HTTP/2.0 200 OK\n\r\nnot JSON")
        sys.exit(0)
    answer(fault)


def save(status=204, reply=None):
    if request not in state["ignore"]:
        with open(HERE + "/state.json", "w") as file:
            json.dump(state, file)
    answer(status, reply)


def require(mapping, *keys):
    if any(key not in mapping for key in keys):
        answer(422, {"message": "Invalid request"})


def check_ruleset(ruleset):
    require(ruleset, "name", "enforcement")
    for rule in ruleset.get("rules", []):
        if rule["type"] == "pull_request":
            require(rule.get("parameters", {}),
                    "required_approving_review_count",
                    "dismiss_stale_reviews_on_push",
                    "require_code_owner_review",
                    "require_last_push_approval",
                    "required_review_thread_resolution")


assert path == REPO or path.startswith(REPO + "/"), path
what = path[len(REPO) + 1:]
rulesets = state["rulesets"]

if what == "":
    repository = state["repository"]
    if method == "PATCH":
        for name, value in body.pop("security_and_analysis", {}).items():
            repository["security_and_analysis"][name] = value
        repository.update(body)
        save(200, repository)
    answer(200, {**repository, "permissions": {"admin": state["admin"]}})
if what == "rulesets?includes_parents=false":
    answer(200, [{"id": r["id"], "name": r["name"]} for r in rulesets])
if what == "rulesets" and method == "POST":
    check_ruleset(body)
    rulesets.append({"id": 100, **body})
    save(201, rulesets[-1])
if what.startswith("rulesets/"):
    ruleset, = [r for r in rulesets if r["id"] == int(what.split("/")[1])]
    if method == "PUT":
        check_ruleset(body)
        ruleset.update(body)
        save(200, ruleset)
    answer(200, ruleset)
if what == "vulnerability-alerts":
    if method == "PUT":
        state["alerts"] = True
        if state["alerts_bring_fixes"]:
            state["fixes"] = True
        save()
    answer(204 if state["alerts"] else 404)
if what == "automated-security-fixes":
    if method == "PUT":
        if not state["alerts"]:
            answer(422, {"message": "Alerts must be on"})
        state["fixes"] = True
        save()
    if not (state["fixes"] or state["alerts"]):
        answer(404)
    answer(200, {"enabled": state["fixes"], "paused": False})
if what == "private-vulnerability-reporting":
    if method == "PUT":
        state["private"] = True
        save()
    answer(200, {"enabled": state["private"]})

key, required = {
    "actions/permissions/workflow": ("workflow", ()),
    "actions/permissions": ("actions", ("enabled",)),
    "actions/permissions/fork-pr-contributor-approval":
        ("forks", ("approval_policy",)),
}[what]
if method == "PUT":
    require(body, *required)
    state[key].update(body)
    save()
answer(200, state[key])
'''

PULL_REQUEST = {
    "required_approving_review_count": 1,
    "dismiss_stale_reviews_on_push": True,
    "require_last_push_approval": True,
    "require_code_owner_review": False,
    "required_review_thread_resolution": False,
    "allowed_merge_methods": ["merge"],
}
OWNER = {"actor_id": 5, "actor_type": "RepositoryRole",
         "bypass_mode": "always"}
RULESET = {
    "name": "master",
    "target": "branch",
    "enforcement": "active",
    "conditions": {"ref_name": {"include": ["refs/heads/master"],
                                "exclude": []}},
    "bypass_actors": [OWNER],
    "rules": [{"type": "deletion"}, {"type": "non_fast_forward"},
              {"type": "pull_request", "parameters": PULL_REQUEST}],
}
ENABLED = {"status": "enabled"}
DISABLED = {"status": "disabled"}

# A repository with every setting as wanted.
WANTED = {
    "logged_in": True,
    "admin": True,
    "fail": {},
    "fail_after_write": False,
    "ignore": [],
    "alerts_bring_fixes": False,
    "repository": {
        "default_branch": "master",
        "allow_merge_commit": True,
        "allow_squash_merge": False,
        "allow_rebase_merge": False,
        "allow_update_branch": False,
        "allow_auto_merge": False,
        "delete_branch_on_merge": True,
        "has_issues": True,
        "has_wiki": False,
        "has_projects": False,
        "security_and_analysis": {
            "secret_scanning": ENABLED,
            "secret_scanning_push_protection": ENABLED,
        },
    },
    "rulesets": [{"id": 7, "source_type": "Repository", **RULESET}],
    "alerts": True,
    "fixes": True,
    "private": True,
    "workflow": {"default_workflow_permissions": "read",
                 "can_approve_pull_request_reviews": False},
    "actions": {"enabled": True, "allowed_actions": "all",
                "sha_pinning_required": True},
    "forks": {"approval_policy": "all_external_contributors"},
}


def github_defaults():
    """A new public repository of a user's, as GitHub made it on
    2026-12-26."""
    state = copy.deepcopy(WANTED)
    state["repository"].update(
        allow_squash_merge=True, allow_rebase_merge=True,
        delete_branch_on_merge=False, has_wiki=True, has_projects=True)
    state.update(rulesets=[], alerts=False, fixes=False, private=False)
    state["actions"]["sha_pinning_required"] = False
    state["forks"]["approval_policy"] = "first_time_contributors"
    return state


class GitHub:
    """The stand-in gh and the repository it keeps, in a directory."""

    def __init__(self, where, state):
        self.where = where
        (where / "bin").mkdir()
        gh = where / "bin" / "gh"
        gh.write_text(f"#!{sys.executable} -SI\n{GH}")
        gh.chmod(0o755)
        self.save(state)

    def save(self, state):
        (self.where / "state.json").write_text(json.dumps(state))

    @property
    def state(self):
        return json.loads((self.where / "state.json").read_text())

    def run(self, *args, path=None):
        """The script's exit status and output, and the writes it tried."""
        log = self.where / "log"
        log.unlink(missing_ok=True)
        done = subprocess.run(
            [sys.executable, str(SCRIPT), *args], cwd=self.where,
            env={"PATH": str(path or self.where / "bin"),
                 "HOME": str(self.where)},
            capture_output=True, text=True, timeout=60)
        requests = [json.loads(line) for line in
                    log.read_text().splitlines()] if log.exists() else []
        done.writes = [(method, path, body)
                       for method, path, body in requests if method != "GET"]
        return done


@pytest.fixture
def github(tmp_path):
    return GitHub(tmp_path, copy.deepcopy(WANTED))


def test_the_script_can_be_run_as_a_command():
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    assert os.access(SCRIPT, os.X_OK)
    assert SCRIPT.read_text().startswith("#!/usr/bin/env python3\n")


@pytest.mark.parametrize("args", [[], ["--check"]])
def test_nothing_is_written_when_everything_matches(github, args):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    done = github.run(*args)
    assert (done.returncode, done.stdout, done.stderr) == (
        0, "All settings match.\n", "")
    assert done.writes == []


def patch(**fields):
    return [("PATCH", REPO, fields)]


def put(path, body=None):
    return [("PUT", f"{REPO}/{path}", body)]


PUT_RULESET = put("rulesets/7", RULESET)


def in_repository(**fields):
    return lambda state: state["repository"].update(fields)


def in_ruleset(**fields):
    return lambda state: state["rulesets"][0].update(fields)


def in_rule(name, value):
    def change(state):
        rules = copy.deepcopy(state["rulesets"][0]["rules"])
        rules[2]["parameters"][name] = value
        state["rulesets"][0]["rules"] = rules
    return change


def in_analysis(name):
    return lambda state: state["repository"]["security_and_analysis"].update(
        {name: DISABLED})


def under(key, **fields):
    return lambda state: state[key].update(fields)


def switched_off(name):
    return lambda state: state.update({name: False})


def merge_methods():
    return patch(allow_merge_commit=True, allow_squash_merge=False,
                 allow_rebase_merge=False)


def new_ruleset():
    return [("POST", f"{REPO}/rulesets", RULESET)]


# One setting each: how it differs, its name, and what puts it right.
CASES = {
    "no ruleset": (
        lambda state: state.update(rulesets=[]),
        "ruleset master", new_ruleset()),
    "target": (
        in_ruleset(target="tag"), "ruleset master, target", PUT_RULESET),
    "disabled": (
        in_ruleset(enforcement="disabled"),
        "ruleset master, enforcement", PUT_RULESET),
    "exclude pattern": (
        in_ruleset(conditions={"ref_name": {
            "include": ["refs/heads/master"],
            "exclude": ["refs/heads/master"]}}),
        "ruleset master, conditions", PUT_RULESET),
    "no branch included": (
        in_ruleset(conditions={"ref_name": {"include": [], "exclude": []}}),
        "ruleset master, conditions", PUT_RULESET),
    "another branch included": (
        in_ruleset(conditions={"ref_name": {
            "include": ["refs/heads/main"], "exclude": []}}),
        "ruleset master, conditions", PUT_RULESET),
    "no bypass actor": (
        in_ruleset(bypass_actors=[]),
        "ruleset master, bypass_actors", PUT_RULESET),
    "force pushes allowed": (
        in_ruleset(rules=[rule for rule in RULESET["rules"]
                          if rule["type"] != "non_fast_forward"]),
        "ruleset master, rules", PUT_RULESET),
    "deletion allowed": (
        in_ruleset(rules=[rule for rule in RULESET["rules"]
                          if rule["type"] != "deletion"]),
        "ruleset master, rules", PUT_RULESET),
    "extra bypass actor": (
        in_ruleset(bypass_actors=[OWNER, {**OWNER, "actor_id": 4}]),
        "ruleset master, bypass_actors", PUT_RULESET),
    "extra rule": (
        in_ruleset(rules=RULESET["rules"] + [{"type": "creation"}]),
        "ruleset master, rules", PUT_RULESET),
    **{name: (in_rule(name, value), f"ruleset master, {name}", PUT_RULESET)
       for name, value in {
           "required_approving_review_count": 0,
           "dismiss_stale_reviews_on_push": False,
           "require_last_push_approval": False,
           "require_code_owner_review": True,
           "required_review_thread_resolution": True,
           "allowed_merge_methods": ["merge", "squash"]}.items()},
    "default branch": (
        in_repository(default_branch="main"), "default_branch",
        patch(default_branch="master")),
    "merge commits": (
        in_repository(allow_merge_commit=False), "allow_merge_commit",
        merge_methods()),
    "squash": (
        in_repository(allow_squash_merge=True), "allow_squash_merge",
        merge_methods()),
    "rebase": (
        in_repository(allow_rebase_merge=True), "allow_rebase_merge",
        merge_methods()),
    **{name: (in_repository(**{name: not wanted}), name,
              patch(**{name: wanted}))
       for name, wanted in {
           "allow_update_branch": False, "allow_auto_merge": False,
           "delete_branch_on_merge": True, "has_issues": True,
           "has_wiki": False, "has_projects": False}.items()},
    **{name: (in_analysis(name), name,
              patch(security_and_analysis={name: ENABLED}))
       for name in ("secret_scanning", "secret_scanning_push_protection")},
    "alerts": (
        switched_off("alerts"), "Dependabot alerts",
        put("vulnerability-alerts")),
    "security updates": (
        switched_off("fixes"), "Dependabot security updates",
        put("automated-security-fixes")),
    "private reports": (
        switched_off("private"), "private vulnerability reporting",
        put("private-vulnerability-reporting")),
    "token writes": (
        under("workflow", default_workflow_permissions="write"),
        "workflow token permissions",
        put("actions/permissions/workflow", {
            "default_workflow_permissions": "read",
            "can_approve_pull_request_reviews": False})),
    "workflows approve": (
        under("workflow", can_approve_pull_request_reviews=True),
        "workflows can approve pull requests",
        put("actions/permissions/workflow", {
            "default_workflow_permissions": "read",
            "can_approve_pull_request_reviews": False})),
    "pinning": (
        under("actions", sha_pinning_required=False),
        "actions pinned to a commit hash",
        put("actions/permissions", {
            "enabled": True, "allowed_actions": "all",
            "sha_pinning_required": True})),
    "forks": (
        under("forks", approval_policy="first_time_contributors"),
        "approval of workflows from forks",
        put("actions/permissions/fork-pr-contributor-approval",
            {"approval_policy": "all_external_contributors"})),
}


def check_apply_and_apply_again(where, change):
    where.mkdir()
    github = GitHub(where, copy.deepcopy(WANTED))
    state = github.state
    change(state)
    github.save(state)
    return github.run("--check"), github.run(), github.run()


@pytest.fixture(scope="module")
def case_runs(tmp_path_factory):
    """Each case's three runs. All are run side by side, since one after the
    other they take most of a minute."""
    where = tmp_path_factory.mktemp("cases")
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        futures = {
            case: pool.submit(check_apply_and_apply_again, where / str(number),
                              CASES[case][0])
            for number, case in enumerate(CASES)}
        return {case: future.result() for case, future in futures.items()}


@pytest.mark.parametrize("case", CASES)
def test_a_setting_that_differs_is_named_and_put_right(case_runs, case):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    _, name, writes = CASES[case]
    checked, done, again = case_runs[case]

    assert checked.returncode == 1, checked.stdout + checked.stderr
    line, = checked.stdout.splitlines()
    assert line.startswith(f"{name}: is ") and ", should be " in line
    assert checked.writes == []

    assert done.returncode == 0, done.stdout + done.stderr
    assert done.writes == writes
    assert f"changed: {name}\n" in done.stdout

    assert (again.returncode, again.writes) == (0, [])


def test_a_new_repository_is_set_up_with_the_ruleset_first(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save(github_defaults())
    done = github.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert [(method, path.removeprefix(REPO))
            for method, path, _ in done.writes] == [
        ("POST", "/rulesets"),
        ("PATCH", ""),
        ("PUT", "/vulnerability-alerts"),
        ("PUT", "/automated-security-fixes"),
        ("PUT", "/private-vulnerability-reporting"),
        ("PUT", "/actions/permissions"),
        ("PUT", "/actions/permissions/fork-pr-contributor-approval"),
    ]
    assert done.writes[0][2] == RULESET
    assert github.state["repository"] == WANTED["repository"]
    assert github.run("--check").returncode == 0


def test_security_updates_that_alerts_turned_on_are_left_alone(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github.state, "alerts": False, "fixes": False,
                 "alerts_bring_fixes": True})
    done = github.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.writes == put("vulnerability-alerts")


def test_a_parameter_the_script_does_not_know_is_kept(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    state = github.state
    in_rule("required_reviewers", [])(state)
    github.save(state)
    assert github.run("--check").returncode == 0

    in_rule("require_last_push_approval", False)(state)
    github.save(state)
    done = github.run()
    assert done.returncode == 0, done.stdout + done.stderr
    (_, _, body), = done.writes
    assert body["rules"][2]["parameters"] == {
        **PULL_REQUEST, "required_reviewers": []}


def test_another_ruleset_is_left_alone(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    other = {"id": 3, "name": "tags", "target": "tag",
             "enforcement": "disabled", "rules": []}
    github.save({**github.state, "rulesets": [other]})
    done = github.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.writes == new_ruleset()
    assert github.state["rulesets"][0] == other


@pytest.mark.parametrize("actions", [
    {"enabled": True, "allowed_actions": "selected"},
    {"enabled": False},
])
def test_whether_and_which_actions_run_is_sent_back(github, actions):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github.state, "actions": {
        **actions, "sha_pinning_required": False}})
    done = github.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.writes == put(
        "actions/permissions", {**actions, "sha_pinning_required": True})


def nothing_changed(done, *words):
    assert done.returncode == 2, done.stdout + done.stderr
    assert done.writes == []
    for word in words:
        assert word in done.stderr


@pytest.mark.parametrize("args", [[], ["--check"]])
def test_without_gh_nothing_is_done(github, tmp_path, args):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    (tmp_path / "empty").mkdir()
    nothing_changed(github.run(*args, path=tmp_path / "empty"),
                    "isn't installed")


@pytest.mark.parametrize("args", [[], ["--check"]])
@pytest.mark.parametrize("change, words", [
    ({"logged_in": False}, "gh auth login"),
    ({"admin": False}, "admin of repos/carby/trlc-gui"),
])
def test_a_login_that_cannot_do_it_stops_the_script(
        github, change, words, args):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github_defaults(), **change})
    nothing_changed(github.run(*args), words)


@pytest.mark.parametrize("args", [["--chek"], ["--che"], ["now"]])
def test_wrong_usage_stops_the_script(github, args):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save(github_defaults())
    nothing_changed(github.run(*args), "usage: scripts/setup-github")


def test_help_names_the_option(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    done = github.run("--help")
    assert (done.returncode, done.writes) == (0, [])
    assert "--check" in done.stdout


@pytest.mark.parametrize("request_, fault, words", [
    ("GET", 500, "GET repos/carby/trlc-gui failed with status 500"),
    ("GET rulesets?includes_parents=false", 403, "status 403"),
    ("GET rulesets/7", 404, "status 404"),
    ("GET vulnerability-alerts", "network", "error connecting"),
    ("GET automated-security-fixes", 500, "status 500"),
    ("GET private-vulnerability-reporting", 404, "status 404"),
    ("GET actions/permissions", "garbage", "JSONDecodeError"),
])
def test_a_read_that_fails_is_not_a_difference(github, request_, fault, words):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github.state, "fail": {request_: fault}})
    nothing_changed(github.run("--check"), words)
    nothing_changed(github.run(), words)


def test_a_write_that_fails_stops_the_script(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github_defaults(), "fail": {"PATCH": 422}})
    done = github.run()
    assert done.returncode == 1
    assert "PATCH repos/carby/trlc-gui failed with status 422" in done.stderr
    assert "may have taken effect" in done.stderr
    assert [method for method, _, _ in done.writes] == ["POST", "PATCH"]
    assert "changed: ruleset master\n" in done.stdout
    assert "changed: has_wiki" not in done.stdout


def test_a_first_write_without_an_answer_may_have_changed_something(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github_defaults(), "fail": {"POST rulesets": "network"}})
    done = github.run()
    assert done.returncode == 1
    assert "POST repos/carby/trlc-gui/rulesets failed" in done.stderr
    assert "may have taken effect" in done.stderr
    assert "changed:" not in done.stdout


@pytest.mark.parametrize("request_", [
    "GET automated-security-fixes", "GET private-vulnerability-reporting"])
def test_a_read_that_fails_after_a_write_exits_1(github, request_):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github_defaults(), "fail": {request_: 500},
                 "fail_after_write": True})
    done = github.run()
    assert done.returncode == 1
    assert f"{request_.split()[1]} failed with status 500" in done.stderr
    assert "may have taken effect" in done.stderr


def test_a_write_that_does_not_stick_is_reported(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github.state, "private": False,
                 "ignore": ["PUT private-vulnerability-reporting"]})
    done = github.run()
    assert done.returncode == 1
    assert ("still differs: private vulnerability reporting: is false, "
            "should be true\n") in done.stdout
    assert "All settings match" not in done.stdout
