# The delivery pipeline

How external services are brought up to date from master. It covers the
section "Delivery" of [`requirements/process.trlc`](../../requirements/process.trlc).
The notation is that of [`activity-diagrams.md`](activity-diagrams.md).

It is built in three steps (roadmap item `delivery-pipeline`): the trial,
below, then the calculated version, then a release by itself after a merge.
Only the first is described here so far.

## 1. A trial on TestPyPI

`delivery.yml` is started by hand, on GitHub or with
`gh workflow run delivery.yml --ref master`. It uploads the package of
master's newest commit to TestPyPI, which is PyPI's place for trying things
out, with accounts and projects of its own. Nothing gets to PyPI.

```mermaid
flowchart TD
    start((" ")):::initial --> build("build: set the trial version 0.1.0.devN<br/>in the job's own checkout, and build<br/>the wheel and the sdist")
    build -->|"[failed]"| fail((("failed run"))):::final
    build --> keep("keep both files as the run's artifact")
    keep --> env{"testpypi: is the run<br/>on the branch master?"}
    env -->|"[no]"| fail
    env -->|"[yes]"| login("prove to TestPyPI which workflow this is,<br/>and get a login for some minutes")
    login -->|"[refused]"| fail
    login --> up("upload the files that<br/>TestPyPI doesn't have yet")
    up -->|"[failed]"| fail
    up --> look("a person looks at the project's page<br/>and installs the trial version")
    look --> e1(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final stroke-width:3px
```

| Job | Runs | May |
|---|---|---|
| `build` | `uv version --frozen` and `uv build`, on the commit the run is for | read the repository |
| `testpypi` | `uv publish`, on the files of `build` | prove who it is (`id-token: write`), in the environment `testpypi` |

- **No password or token is stored.** This is trusted publishing: GitHub signs
  a statement of which repository, workflow and environment a job belongs to,
  and TestPyPI gives a login of some minutes to the one the owner has
  registered there: `carby/trlc-gui`, `delivery.yml`, `testpypi`. A renamed
  workflow or environment is refused.
- **The job that can log in builds nothing**, and checks nothing out. Building
  runs code, the build backend's, which could use the login. This protects the
  login, not the contents: what `build` makes is what is uploaded.
- **What runs beside the login is kept small.** Any action in that job could
  ask for it, so there are two, GitHub's own that fetches the files and uv's,
  pinned to a commit, with uv's version named and no cache. Only that job has
  `id-token: write`.
- **The upload fails if the login does**: `uv publish --trusted-publishing
  always`, since by default uv goes on without one. It names TestPyPI with
  `--publish-url` and `--check-url`, as there is no pyproject.toml to read.
- **Only master may use the environment**, by the same policy as `gate`, so a
  workflow changed on another branch gets no login. It needs no secret.
- **N is the number of the run**, so each trial has a version of its own, which
  TestPyPI demands. `.dev` marks a version before 0.1.0. Once there is a final
  release, pip and uv prefer that; until then they take the newest trial.
- **"Re-run failed jobs" completes a failed upload**, for 30 days. The run keeps
  its number and its files, and `uv publish --check-url` leaves out a file that
  is already there. After a failed build, or later, start a new run.
- **It is listed as a deployment on GitHub**, to `testpypi`, with a link to the
  project's page, unlike a merge: something is delivered here.
- **It doesn't run the checks.** The commit is on master, so the merge gate has
  run them.
- **Installing the trial takes two steps**, in a virtual environment: first
  trlc from PyPI, then the trial from TestPyPI without its dependencies:

  ```bash
  uv pip install "trlc>=4.0.0,<5"
  uv pip install --no-deps --index-url https://test.pypi.org/simple/ trlc-gui==0.1.0.devN
  ```

  Anyone can upload any name to TestPyPI, and there is a `trlc` there already
  (seen on 2026-12-28), so no dependency may come from it.

## 2. Settings

`scripts/setup-github` holds the environments `testpypi` and `pypi` to master,
as in diagram 6 of
[`activity-diagrams.md`](activity-diagrams.md#6-apply-the-github-settings).
`pypi` is for the releases to come; no workflow uses it yet.

**An environment has to be there before its publisher is registered.** A
workflow that names an environment that is missing makes GitHub create it, open
to every branch, so a workflow on any branch could upload. Both environments
were made on 2026-12-28, by hand.

The owner registers the publishers on TestPyPI and PyPI by hand; the script
can't see them. Both were registered on 2026-12-28, for `delivery.yml` in
`carby/trlc-gui`, each with its own environment. The environment has to be
named there too: without it, PyPI accepts the workflow from any branch.

## Traceability

| Part | Requirements |
|---|---|
| 1. A trial on TestPyPI | `Delivery_Pipeline`, as preparation |
| 2. Settings | `Repository_Settings` |

## Decisions made while drawing

| Question | Decision |
|---|---|
| Upload with uv or with PyPI's own action? | uv, which the build uses already. PyPI's action also adds attestations, signed proof of where the files come from; uv has them only as a preview feature. To be looked at again before the first real release. |
| Trial versions from the run's number, or given by the person who starts it? | The number: it is never used twice, and there is nothing to type wrong. |
| May the upload move to a workflow that others call? | No. PyPI doesn't support that for trusted publishing, so the job for the real PyPI joins `delivery.yml` too. |
| Install the trial in the workflow? | No. It is seen by a person once or twice, and a new upload takes a while to show in the index. |
