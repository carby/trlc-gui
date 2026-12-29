"""The GitHub workflows (docs/process/merge-gate.md and delivery.md).

They decide what may change master, what is uploaded and who holds which
login, and only GitHub runs them, so what matters in them is held here, as
read from the YAML. Much of it is held exactly: a change to the gate or to
the delivery should have to change a test too.
"""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
GITHUB = ROOT / ".github"
WORKFLOWS = GITHUB / "workflows"

NAMES = ("check-commit.yml", "check.yml", "delivery.yml", "gate.yml")
CHECK_COMMIT = "./.github/workflows/check-commit.yml"

CHECKOUT = "actions/checkout"
APP_TOKEN = "actions/create-github-app-token"
SETUP_UV = "astral-sh/setup-uv"
UPLOAD = "actions/upload-artifact"
DOWNLOAD = "actions/download-artifact"


class Loader(yaml.SafeLoader):
    """SafeLoader, but `on` stays a string, and a key can't be given twice.

    PyYAML otherwise reads the key `on` as True, and silently keeps the last
    of two equal keys.
    """


_BOOL = "tag:yaml.org,2002:bool"
Loader.yaml_implicit_resolvers = {
    first: [(tag, pattern) for tag, pattern in resolvers if tag != _BOOL]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
Loader.add_implicit_resolver(_BOOL, re.compile("^(?:true|false)$"), list("tf"))


def _mapping(loader, node):
    keys = [loader.construct_object(key, deep=True) for key, _ in node.value]
    if len(set(keys)) != len(keys):
        raise yaml.constructor.ConstructorError(
            None, None, f"a key is given twice: {keys}", node.start_mark)
    return loader.construct_mapping(node, deep=True)


Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG,
                       _mapping)


def load(text):
    return yaml.load(text, Loader=Loader)


def workflow(name):
    return load((WORKFLOWS / name).read_text(encoding="utf-8"))


def all_jobs():
    return {(name, job): body for name in NAMES
            for job, body in workflow(name)["jobs"].items()}


def all_steps():
    return [step for body in all_jobs().values()
            for step in body.get("steps", [])]


def action(step):
    """The action a step uses, without its version, or None."""
    return step["uses"].split("@")[0] if "uses" in step else None


def strings(node):
    """Every key and value in node, as strings."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from strings(key)
            yield from strings(value)
    elif isinstance(node, list):
        for value in node:
            yield from strings(value)
    else:
        yield str(node)


def expression(text):
    return "${{ " + text + " }}"


def delivery_job(name):
    return workflow("delivery.yml")["jobs"][name]


def whole_steps(job):
    """A delivery job's steps, each uses without its version.

    The general test holds the hash, so that Dependabot's updates pass.
    """
    return [step | {"uses": action(step)} if "uses" in step else step
            for step in delivery_job(job)["steps"]]


def gate_job(name):
    return workflow("gate.yml")["jobs"][name]


def gate_step(job):
    """The one step of a job of the gate that runs a command."""
    [step] = [s for s in gate_job(job)["steps"] if "run" in s]
    return step


def test_the_loader_keeps_on_and_refuses_a_key_given_twice():
    # lobster-exclude: checks the reader that the other tests here rely on
    assert load("on: push\nyes: off\nb: true") == {
        "on": "push", "yes": "off", "b": True}
    with pytest.raises(yaml.constructor.ConstructorError):
        load("permissions: {}\npermissions: write-all\n")


def test_there_is_no_other_workflow():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    assert sorted(p.name for p in WORKFLOWS.iterdir()) == sorted(NAMES)


def test_the_workflows_have_only_the_expected_keys_and_jobs():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    # No env or defaults for all jobs, which could change what each runs.
    assert set(workflow("check-commit.yml")) == {
        "name", "on", "permissions", "jobs"}
    assert set(workflow("check.yml")) == {
        "name", "run-name", "on", "permissions", "concurrency", "jobs"}
    assert set(workflow("delivery.yml")) == {
        "name", "run-name", "on", "permissions", "concurrency", "jobs"}
    assert set(workflow("gate.yml")) == {
        "name", "run-name", "on", "permissions", "jobs"}
    assert set(workflow("check-commit.yml")["jobs"]) == {"check"}
    assert set(workflow("check.yml")["jobs"]) == {"check"}
    assert set(workflow("delivery.yml")["jobs"]) == {
        "plan", "build", "tag", "pypi", "github", "build-trial", "testpypi"}
    assert set(workflow("gate.yml")["jobs"]) == {
        "admit", "check", "merge", "report"}


def test_the_jobs_have_only_the_expected_keys():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    # So no continue-on-error, which would let a failed check pass, no
    # secrets for a called workflow, and no container or strategy.
    runs = {"runs-on", "timeout-minutes", "steps"}
    assert {key: set(body) for key, body in all_jobs().items()} == {
        ("check-commit.yml", "check"): runs | {"name"},
        ("check.yml", "check"): {"name", "if", "uses", "with"},
        ("delivery.yml", "plan"): runs | {"if", "permissions", "outputs"},
        ("delivery.yml", "build"): runs | {"needs", "if", "permissions"},
        ("delivery.yml", "tag"): runs | {
            "needs", "environment", "permissions"},
        ("delivery.yml", "pypi"): runs | {
            "needs", "environment", "permissions"},
        ("delivery.yml", "github"): runs | {"needs", "permissions"},
        ("delivery.yml", "build-trial"): runs | {"if", "permissions"},
        ("delivery.yml", "testpypi"): runs | {
            "needs", "if", "environment", "permissions"},
        ("gate.yml", "admit"): runs | {"permissions", "outputs"},
        ("gate.yml", "check"): {
            "name", "needs", "if", "permissions", "uses", "with"},
        ("gate.yml", "merge"): runs | {
            "needs", "environment", "concurrency", "permissions", "outputs"},
        ("gate.yml", "report"): runs | {"needs", "if", "permissions"},
    }
    for step in all_steps():
        assert set(step) <= {"id", "if", "uses", "with", "env", "run"}, step
    for (name, job), body in all_jobs().items():
        assert body.get("runs-on", "ubuntu-24.04") == "ubuntu-24.04", job


def test_the_check_pipeline_runs_on_branches_and_pull_requests():
    # lobster-trace: TRLC_GUI_Process.Check_Pipeline
    assert workflow("check.yml")["on"] == {
        "push": {"branches-ignore": ["master"]},
        "pull_request": {"types": ["opened", "synchronize", "reopened"]},
    }


def test_the_names_tell_the_two_checks_apart():
    # lobster-trace: TRLC_GUI_Process.Check_Pipeline
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    assert workflow("check.yml")["name"] == "pull request check"
    assert {key: body["name"] for key, body in all_jobs().items()
            if "name" in body} == {
        ("check.yml", "check"): "pull request check",
        ("gate.yml", "check"): "gate check",
        ("check-commit.yml", "check"): "run",
    }
    # Of the two runs for a branch with a pull request, the one that is
    # skipped says so.
    assert workflow("check.yml")["run-name"] == expression(
        "github.event_name == 'pull_request' && "
        "github.event.pull_request.head.repo.full_name == github.repository "
        "&& 'nothing to do, checked when pushed' || ''")


def test_the_gate_is_only_started_by_hand():
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    # No pull_request_target, or anything else that a pull request starts.
    text = {"required": True, "type": "string"}
    on = workflow("gate.yml")["on"]
    assert set(on) == {"workflow_dispatch"}
    inputs = on["workflow_dispatch"]["inputs"]
    assert set(on["workflow_dispatch"]) == {"inputs"}
    assert {name: {k: v for k, v in spec.items() if k != "description"}
            for name, spec in inputs.items()} == {"pr": text, "sha": text}
    run_name = workflow("gate.yml")["run-name"]
    # scripts/merge looks for this name.
    assert run_name == (f"gate pull request {expression('inputs.pr')} at "
                        f"{expression('inputs.sha')}")


def test_the_checks_of_a_commit_are_only_called_by_a_workflow():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    on = workflow("check-commit.yml")["on"]
    assert set(on) == {"workflow_call"}
    assert set(on["workflow_call"]) == {"inputs"}
    inputs = on["workflow_call"]["inputs"]
    assert {name: {k: v for k, v in spec.items() if k != "description"}
            for name, spec in inputs.items()} == {
        "commit": {"required": True, "type": "string"},
        "since": {"required": True, "type": "string"},
        "masters-check": {"type": "boolean", "default": False},
    }


def test_every_job_has_exactly_its_permissions():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    read = {"contents": "read"}
    workflows = {name: workflow(name)["permissions"] for name in NAMES}
    assert workflows == {
        "check-commit.yml": read, "check.yml": read, "delivery.yml": {},
        "gate.yml": {}}
    # None: the workflow's own, above.
    assert {key: body.get("permissions")
            for key, body in all_jobs().items()} == {
        ("check-commit.yml", "check"): None,
        ("check.yml", "check"): None,
        ("delivery.yml", "plan"): read,
        ("delivery.yml", "build"): read,
        ("delivery.yml", "tag"): read,
        ("delivery.yml", "pypi"): {"id-token": "write"},
        ("delivery.yml", "github"): {"contents": "write"},
        ("delivery.yml", "build-trial"): read,
        ("delivery.yml", "testpypi"): {"id-token": "write"},
        ("gate.yml", "admit"): {
            "contents": "read", "actions": "read", "pull-requests": "write"},
        ("gate.yml", "check"): read,
        ("gate.yml", "merge"): {
            "contents": "read", "pull-requests": "read"},
        ("gate.yml", "report"): {
            "contents": "read", "pull-requests": "write"},
    }


def test_only_the_job_that_releases_on_github_can_write_contents():
    # lobster-trace: TRLC_GUI_Process.Delivery_Pipeline
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    assert [key for key, body in all_jobs().items()
            if body.get("permissions", {}).get("contents") == "write"] == [
        ("delivery.yml", "github")]


def test_only_the_job_that_merges_can_get_the_key():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    environments = [key for key, body in all_jobs().items()
                    if "environment" in body]
    # testpypi's has no secret, and pypi's has the one for version tags.
    assert environments == [
        ("delivery.yml", "tag"), ("delivery.yml", "pypi"),
        ("delivery.yml", "testpypi"), ("gate.yml", "merge")]
    assert gate_job("merge")["environment"] == {
        "name": "gate", "deployment": False}
    # Named once in all the workflows, in the step that signs in as the App.
    named = [text for name in NAMES for text in strings(workflow(name))
             if re.search(r"\bsecrets\b", text)]
    assert named == [expression("secrets.RELEASE_KEY"),
                     expression("secrets.GATE_APP_KEY")]
    [app] = [s for s in gate_job("merge")["steps"] if action(s) == APP_TOKEN]
    assert app["with"] == {
        "client-id": "Iv23li2S2HklxFHR9BvN",
        "private-key": expression("secrets.GATE_APP_KEY"),
        "permission-contents": "write",
        "permission-pull-requests": "write",
        "permission-workflows": "write",
    }
    assert app["id"] == "app"
    assert [s for s in all_steps() if action(s) == APP_TOKEN] == [app]


def test_only_the_step_that_merges_gets_the_apps_token():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    used = [text for name in NAMES for text in strings(workflow(name))
            if "steps.app." in text]
    assert used == [expression("steps.app.outputs.token")]
    assert gate_step("merge")["env"]["APP_TOKEN"] == used[0]


def test_the_commits_code_runs_with_a_token_that_only_reads():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    check = gate_job("check")
    assert check["uses"] == CHECK_COMMIT
    assert check["permissions"] == {"contents": "read"}
    # Neither the token nor a secret is given to a step of those checks.
    for text in strings(workflow("check-commit.yml")["jobs"]):
        assert "token" not in text.lower() and "secrets" not in text, text


def test_no_checkout_leaves_git_a_login():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    checkouts = [s for s in all_steps() if action(s) == CHECKOUT]
    assert len(checkouts) == 9
    # All of the history only where the release is planned and tagged.
    whole = [s for job in ("plan", "tag") for s in delivery_job(job)["steps"]
             if action(s) == CHECKOUT]
    for step in checkouts:
        assert step["with"]["persist-credentials"] is False, step
        assert set(step["with"]) <= {
            "ref", "path", "fetch-depth", "persist-credentials"}, step
        depth = 0 if step in whole else 1
        assert step["with"].get("fetch-depth", 1) == depth, step


def test_the_jobs_that_decide_run_only_what_is_on_master():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    # github.sha is master's commit, since the gate is started from master.
    for job in ("admit", "merge", "report"):
        steps = gate_job(job)["steps"]
        assert [action(s) for s in steps] == (
            [CHECKOUT, APP_TOKEN, None] if job == "merge"
            else [CHECKOUT, None]), job
        assert steps[0]["with"] == {
            "ref": expression("github.sha"), "persist-credentials": False}
        assert all("if" not in step for step in steps), job
        assert gate_step(job)["run"] == f"scripts/hosted-gate {job}"


def test_nothing_is_cached():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    # What a gate run caches could be read by every later run, and uv's
    # action has a cache on by default.
    setups = [s for s in all_steps() if action(s) == SETUP_UV]
    assert len(setups) == 5
    for setup in setups:
        assert setup["with"]["enable-cache"] is False, setup
        assert set(setup["with"]) == {"version", "enable-cache"}, setup
    for name in NAMES:
        for text in strings(workflow(name)):
            assert "actions/cache" not in text, name
    for step in all_steps():
        assert not {"cache", "restore-cache", "save-cache",
                    "cache-python"} & set(step.get("with", {})), step


def test_actions_of_others_are_pinned_to_a_commit():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    used = [body["uses"] for body in all_jobs().values() if "uses" in body]
    used += [step["uses"] for step in all_steps() if "uses" in step]
    others = [uses for uses in used if not uses.startswith("./")]
    assert {uses.split("@")[0] for uses in others} == {
        CHECKOUT, APP_TOKEN, SETUP_UV, UPLOAD, DOWNLOAD}
    # What passes files between jobs is for the delivery alone.
    assert {name for (name, _), body in all_jobs().items()
            for step in body.get("steps", [])
            if action(step) in (UPLOAD, DOWNLOAD)} == {"delivery.yml"}
    for uses in others:
        assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", uses), uses
    assert set(used) - set(others) == {CHECK_COMMIT}
    # Each says which version the commit is.
    lines = [line for name in NAMES for line in
             (WORKFLOWS / name).read_text(encoding="utf-8").splitlines()
             if re.search(r"\buses: [^.]", line)]
    assert len(lines) == len(others)
    for line in lines:
        assert re.search(r"@[0-9a-f]{40} # v\d+\.\d+\.\d+$", line), line


def test_new_versions_of_actions_are_asked_for_and_nothing_else():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    assert load((GITHUB / "dependabot.yml").read_text(encoding="utf-8")) == {
        "version": 2,
        "updates": [{"package-ecosystem": "github-actions", "directory": "/",
                     "schedule": {"interval": "monthly"}}],
    }


def test_no_script_has_an_expression_in_it():
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    # What a pull request says would become part of the command.
    for step in all_steps():
        assert "${{" not in step.get("run", ""), step


def test_the_pipeline_and_the_gate_run_the_same_checks():
    # lobster-trace: TRLC_GUI_Process.Check_Pipeline
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    pipeline = workflow("check.yml")["jobs"]["check"]
    assert pipeline["uses"] == CHECK_COMMIT
    assert gate_job("check")["uses"] == CHECK_COMMIT
    # The gate with master's scripts/check, the pipeline with the commit's.
    # Each compares with master's tip. In a push, github.sha is the pushed
    # commit, so only the gate, started from master, may give it.
    assert gate_job("check")["with"] == {
        "commit": expression("inputs.sha"),
        "since": expression("github.sha"), "masters-check": True}
    assert pipeline["with"] == {
        "commit": expression(
            "github.event.pull_request.head.sha || github.sha"),
        "since": "refs/heads/master"}


def test_the_pipeline_checks_a_pull_request_only_from_a_fork():
    # lobster-trace: TRLC_GUI_Process.Check_Pipeline
    assert workflow("check.yml")["jobs"]["check"]["if"] == (
        "github.event_name != 'pull_request' || "
        "github.event.pull_request.head.repo.full_name != github.repository")


def test_a_new_push_stops_the_run_before_it_of_the_same_kind():
    # lobster-trace: TRLC_GUI_Process.Check_Pipeline
    concurrency = workflow("check.yml")["concurrency"]
    assert concurrency["cancel-in-progress"] is True
    for part in ("github.workflow", "github.event_name",
                 "github.event.pull_request.head.repo.full_name",
                 "github.head_ref || github.ref"):
        assert part in concurrency["group"]


def test_the_checks_are_scripts_check_and_what_it_needs():
    # lobster-trace: TRLC_GUI_Process.Check_Pipeline
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # Every step, in order: master's scripts/check is in place before the
    # first thing of the commit's runs, and scripts/check is all that is run
    # of the project's.
    steps = workflow("check-commit.yml")["jobs"]["check"]["steps"]
    masters = "inputs.masters-check"
    shown = [(step.get("if"), action(step) or step["run"].strip())
             for step in steps]
    assert shown == [
        (None, CHECKOUT),
        (None, 'git fetch --depth=1 --no-tags origin "$SINCE"'),
        (masters, "rm -rf build"),
        (masters, CHECKOUT),
        (masters, "rm -f scripts/check && "
                  "cp build/master/scripts/check scripts/check"),
        (None, SETUP_UV),
        (None, "uv python install"),
        (None, "if ! command -v xvfb-run >/dev/null || "
               "! command -v fc-match >/dev/null\n"
               "then\n"
               "    sudo apt-get update\n"
               "    sudo apt-get install --yes xvfb fontconfig\n"
               "fi"),
        (None, "exec scripts/check --since FETCH_HEAD"),
    ]
    # Only the fetch gets env, and only the name of what to fetch.
    fetch = steps[1]
    assert fetch["env"] == {"SINCE": expression("inputs.since")}
    assert set(fetch) == {"env", "run"}
    assert all("env" not in step for step in steps if step is not fetch)
    assert steps[0]["with"]["ref"] == expression("inputs.commit")
    assert "path" not in steps[0]["with"]
    assert steps[3]["with"]["ref"] == expression("github.sha")
    assert steps[3]["with"]["path"] == "build/master"


def test_uv_is_one_named_version_that_the_project_accepts():
    # lobster-trace: TRLC_GUI_Process.Check_Pipeline
    [version] = {s["with"]["version"] for s in all_steps()
                 if action(s) == SETUP_UV}
    assert re.fullmatch(r"\d+\.\d+\.\d+", version)
    assert tuple(map(int, version.split("."))) >= (0, 14, 0)


def test_the_gate_checks_only_what_it_admitted():
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    check = gate_job("check")
    assert check["needs"] == "admit"
    assert check["if"] == "needs.admit.outputs.admitted == 'true'"


def test_the_gate_merges_only_after_the_checks_passed():
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    # Without a condition, and so without always() or !cancelled(), GitHub
    # starts it only if the jobs it needs, and those they need, passed.
    merge = gate_job("merge")
    assert merge["needs"] == ["admit", "check"]
    assert "if" not in merge


def test_the_gate_never_merges_twice_at_once():
    # lobster-trace: TRLC_GUI_Process.One_Merge_At_A_Time
    assert gate_job("merge")["concurrency"] == {
        "group": "gate-merge", "cancel-in-progress": False}
    # Nothing else waits its turn: a second attempt is refused, not queued.
    assert "concurrency" not in workflow("gate.yml")
    assert [name for name, body in workflow("gate.yml")["jobs"].items()
            if "concurrency" in body] == ["merge"]


def test_the_gate_reports_whatever_happened():
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    report = gate_job("report")
    assert report["if"] == "always()"
    assert report["needs"] == ["admit", "check", "merge"]
    assert "environment" not in report


def test_every_job_has_a_time_limit():
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    # A job that calls a workflow can't have one: the called job's counts.
    limits = {key: body.get("timeout-minutes")
              for key, body in all_jobs().items() if "uses" not in body}
    assert limits == {
        ("check-commit.yml", "check"): 20,
        ("delivery.yml", "plan"): 5,
        ("delivery.yml", "build"): 10,
        ("delivery.yml", "tag"): 5,
        ("delivery.yml", "pypi"): 10,
        ("delivery.yml", "github"): 5,
        ("delivery.yml", "build-trial"): 10,
        ("delivery.yml", "testpypi"): 10,
        ("gate.yml", "admit"): 5,
        ("gate.yml", "merge"): 5,
        ("gate.yml", "report"): 5,
    }


BY_HAND = "github.event_name == 'workflow_dispatch'"


def test_a_delivery_starts_after_a_merge_or_by_hand():
    # lobster-trace: TRLC_GUI_Process.Delivery_Pipeline
    # With no input, so there is nothing to type wrong.
    assert workflow("delivery.yml")["on"] == {
        "push": {"branches": ["master"]}, "workflow_dispatch": None}
    assert workflow("delivery.yml")["run-name"] == expression(
        "github.event_name == 'push' && "
        "format('release after {0}', github.sha) || "
        "format('trial delivery {0}', github.run_number)")


def test_each_job_of_the_delivery_runs_only_for_its_start():
    # lobster-trace: TRLC_GUI_Process.Delivery_Pipeline
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    assert {name: body.get("if")
            for name, body in workflow("delivery.yml")["jobs"].items()} == {
        "plan": "github.event_name == 'push'",
        # Skipped with plan, when the run is by hand.
        "build": "needs.plan.outputs.version != ''",
        # Without one, and so without always(), skipped with build.
        "tag": None,
        "pypi": None,
        "github": None,
        "build-trial": BY_HAND,
        "testpypi": BY_HAND,
    }
    assert delivery_job("build")["needs"] == "plan"


def test_releases_wait_for_each_other_and_none_is_dropped():
    # lobster-trace: TRLC_GUI_Process.Delivery_Pipeline
    # The event in the group keeps trials out of the releases' queue.
    assert workflow("delivery.yml")["concurrency"] == {
        "group": "delivery-" + expression("github.event_name"),
        "cancel-in-progress": False,
        "queue": "max",
    }


def test_a_release_is_built_then_tagged_then_uploaded_then_announced():
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    assert {name: delivery_job(name)["needs"]
            for name in ("build", "tag", "pypi", "github")} == {
        "build": "plan",
        "tag": ["plan", "build"],
        "pypi": "tag",
        "github": ["plan", "pypi"],
    }


def test_the_key_for_version_tags_is_given_to_one_step():
    # lobster-trace: TRLC_GUI_Process.Version_Override
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    # Its job's steps whole: the checkout doesn't get the key.
    assert whole_steps("tag") == [
        {"uses": CHECKOUT, "with": {
            "ref": "refs/heads/master", "fetch-depth": 0,
            "persist-credentials": False}},
        {"run": "scripts/release tag", "env": {
            "VERSION": expression("needs.plan.outputs.version"),
            "COMMIT": expression("needs.plan.outputs.commit"),
            "RELEASE_KEY": expression("secrets.RELEASE_KEY")}},
    ]
    assert [text for name in NAMES for text in strings(workflow(name))
            if "secrets.RELEASE_KEY" in text] == [
        expression("secrets.RELEASE_KEY")]
    assert delivery_job("tag")["environment"] == {
        "name": "pypi", "deployment": False}


def test_the_upload_to_pypi_only_fetches_and_uploads():
    # lobster-trace: TRLC_GUI_Process.Delivery_Pipeline
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    assert whole_steps("pypi") == [
        {"uses": DOWNLOAD, "with": {"name": "release", "path": "dist"}},
        {"uses": SETUP_UV,
         "with": {"version": "0.14.0", "enable-cache": False}},
        {"run": "uv publish --trusted-publishing always "
                "--publish-url https://upload.pypi.org/legacy/ "
                "--check-url https://pypi.org/simple/ "
                "dist/*"},
    ]
    assert delivery_job("pypi")["environment"] == {
        "name": "pypi", "url": "https://pypi.org/project/trlc-gui/"}


def test_the_github_release_has_the_same_files_and_an_existing_tag():
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    assert whole_steps("github") == [
        {"uses": DOWNLOAD, "with": {"name": "release", "path": "dist"}},
        {"run": 'gh release create "v$VERSION" dist/* '
                '--repo "$GITHUB_REPOSITORY" --verify-tag '
                '--title "$VERSION" --generate-notes',
         "env": {"GH_TOKEN": expression("github.token"),
                 "VERSION": expression("needs.plan.outputs.version")}},
    ]


def test_the_plan_is_made_from_masters_newest_commit():
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    assert whole_steps("plan") == [
        {"uses": CHECKOUT, "with": {
            "ref": "refs/heads/master", "fetch-depth": 0,
            "persist-credentials": False}},
        {"id": "plan", "run": "scripts/release plan",
         "env": {"GH_TOKEN": expression("github.token")}},
    ]
    assert delivery_job("plan")["outputs"] == {
        name: expression(f"steps.plan.outputs.{name}")
        for name in ("version", "commit")}


def test_the_release_is_built_from_the_planned_commit_and_version():
    # lobster-trace: TRLC_GUI_Process.Release_On_Package_Change
    assert whole_steps("build") == [
        {"uses": CHECKOUT, "with": {
            "ref": expression("needs.plan.outputs.commit"),
            "persist-credentials": False}},
        {"uses": SETUP_UV,
         "with": {"version": "0.14.0", "enable-cache": False}},
        {"run": 'uv version --frozen "$VERSION"',
         "env": {"VERSION": expression("needs.plan.outputs.version")}},
        {"run": "uv build"},
        {"uses": UPLOAD, "with": {
            "name": "release",
            "path": "dist/*.whl\ndist/*.tar.gz\n",
            "if-no-files-found": "error",
            "retention-days": 30}},
    ]


def test_only_the_jobs_that_upload_can_log_in():
    # lobster-trace: TRLC_GUI_Process.Delivery_Pipeline
    # Each publisher accepts this workflow in its own environment.
    job = ("delivery.yml", "testpypi")
    assert [key for key, body in all_jobs().items()
            if "id-token" in body.get("permissions", {})] == [
        ("delivery.yml", "pypi"), job]
    names = {key: body["environment"]["name"]
             for key, body in all_jobs().items() if "environment" in body}
    assert [key for key, name in names.items() if name == "testpypi"] == [job]
    assert delivery_job("testpypi")["environment"] == {
        "name": "testpypi",
        "url": "https://test.pypi.org/project/trlc-gui/",
    }


def test_the_job_that_can_log_in_only_fetches_and_uploads():
    # lobster-trace: TRLC_GUI_Process.Delivery_Pipeline
    # The steps whole: no if, env or id, and no further input, such as one
    # that has files fetched from another run or repository.
    assert whole_steps("testpypi") == [
        {"uses": DOWNLOAD, "with": {"name": "dist", "path": "dist"}},
        {"uses": SETUP_UV,
         "with": {"version": "0.14.0", "enable-cache": False}},
        {"run": "uv publish --trusted-publishing always "
                "--publish-url https://test.pypi.org/legacy/ "
                "--check-url https://test.pypi.org/simple/ "
                "dist/*"},
    ]


def test_the_upload_waits_for_the_build():
    # lobster-trace: TRLC_GUI_Process.Delivery_Pipeline
    assert delivery_job("testpypi")["needs"] == "build-trial"


def test_the_trial_is_built_from_the_commit_with_the_runs_number():
    # lobster-trace: TRLC_GUI_Process.Delivery_Pipeline
    assert whole_steps("build-trial") == [
        {"uses": CHECKOUT, "with": {
            "ref": expression("github.sha"), "persist-credentials": False}},
        {"uses": SETUP_UV,
         "with": {"version": "0.14.0", "enable-cache": False}},
        {"run": 'uv version --frozen "0.1.0.dev$GITHUB_RUN_NUMBER"'},
        {"run": "uv build"},
        {"uses": UPLOAD, "with": {
            "name": "dist",
            "path": "dist/*.whl\ndist/*.tar.gz\n",
            "if-no-files-found": "error",
            "retention-days": 30}},
    ]


# Between scripts/hosted-gate and gate.yml: what each command gets
# besides GitHub's own variables.
ENVIRONMENT = {
    "admit": {
        "GH_TOKEN": "github.token",
        "PR": "inputs.pr",
        "SHA": "inputs.sha",
    },
    "merge": {
        "GH_TOKEN": "github.token",
        "APP_TOKEN": "steps.app.outputs.token",
        "PR": "inputs.pr",
        "SHA": "inputs.sha",
        "TITLE": "needs.admit.outputs.title",
        "MESSAGE": "needs.admit.outputs.message",
        "RELEASE": "needs.admit.outputs.release",
    },
    "report": {
        "GH_TOKEN": "github.token",
        "PR": "inputs.pr",
        "SHA": "inputs.sha",
        "ADMIT_RESULT": "needs.admit.result",
        "ADMITTED": "needs.admit.outputs.admitted",
        "REASON": "needs.admit.outputs.reason",
        "CHECK_RESULT": "needs.check.result",
        "MERGE_RESULT": "needs.merge.result",
        "MERGED": "needs.merge.outputs.merged",
        "MERGE_REASON": "needs.merge.outputs.reason",
    },
}
OUTPUTS = {
    "admit": ("admitted", "title", "message", "release", "reason"),
    "merge": ("merged", "reason"),
    "report": (),
}


@pytest.mark.parametrize("command", ENVIRONMENT)
def test_the_gate_gives_each_command_its_environment(command):
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    assert gate_step(command)["env"] == {
        name: expression(value)
        for name, value in ENVIRONMENT[command].items()}


@pytest.mark.parametrize("command", OUTPUTS)
def test_the_gate_passes_on_each_commands_outputs(command):
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    job = gate_job(command)
    step = gate_step(command).get("id")
    assert job.get("outputs", {}) == {
        name: expression(f"steps.{step}.outputs.{name}")
        for name in OUTPUTS[command]}
