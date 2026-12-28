# The delivery pipeline

How external services are brought up to date from master. It covers the
section "Delivery" of [`requirements/process.trlc`](../../requirements/process.trlc).
The notation is that of [`activity-diagrams.md`](activity-diagrams.md).

`delivery.yml` does two things: a release after a merge, by itself, and a trial
on TestPyPI, started by hand. Which part of the version a change raises is
decided earlier, by the merge gate
([`merge-gate.md`](merge-gate.md#3-which-part-of-the-version-a-change-raises)).

## 1. A release after a merge

Each push to master starts it, and only the merge gate pushes there.

**Not all of it is there yet** (2026-12-28): `plan` and `build` run, and publish
nothing. The jobs `tag`, `pypi` and `github` and the placeholder version come with
the last pull request of the roadmap item `delivery-pipeline`.

```mermaid
flowchart TD
    start((" ")):::initial --> plan{"plan: does master's newest commit<br/>differ, in what users install,<br/>from the highest version tag?"}
    plan -->|"[yes, or there is no tag]"| new("a new version,<br/>of that commit")
    plan -->|"[no]"| there{"does that tag have a<br/>published GitHub release?"}
    there -->|"[yes]"| e0((("nothing<br/>to release"))):::final
    there -->|"[no]"| old("the tag's version and commit,<br/>to be completed")
    new --> build("build: the wheel and the sdist<br/>of that commit and version")
    old --> build
    build --> tag{"tag: is the version's tag there,<br/>or a higher one?"}
    tag -->|"[no]"| push("push it")
    tag -->|"[yes, on this commit]"| pypi
    tag -->|"[a higher one, or this one<br/>on another commit]"| stale((("failed: run<br/>all jobs again"))):::final
    push --> pypi("pypi: upload the files<br/>that PyPI doesn't have yet")
    pypi --> github("github: make the GitHub release,<br/>with the same files")
    github --> e1(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final stroke-width:3px
```

A job that fails ends the run as failed, which GitHub shows on the commit.

| Job | Runs | May |
|---|---|---|
| `plan` | `scripts/release plan` | read the repository |
| `build` | `uv version --frozen` and `uv build` | read the repository |
| `tag` | `git push` of one tag | use the key that makes version tags, from the environment `pypi` |
| `pypi` | `uv publish`, on the files of `build` | prove who it is (`id-token: write`), in the environment `pypi` |
| `github` | `gh release create`, on the same files | write contents, which can't change master or a version's tag |

- **The highest tag `vX.Y.Z` on master is the latest version**, and all that the
  pipeline remembers. The project's version in pyproject.toml is `0.0.0`, a
  placeholder that never changes. `build` sets the real one in its own checkout.
- **What users install** is `src/`, `LICENSE`, and in pyproject.toml the tables
  `project` and `build-system` and the settings of the build backend. They are
  compared as values, so a comment there makes no release
  (`Release_On_Package_Change`).
- **The next version** raises the highest part that a `Release` line asks for in
  the commits on master since the tag; a commit without one counts as a patch
  (`Semantic_Version`). The lines are found by the gate's own function, in
  `scripts/version_rules.py`. One that isn't valid, which only a repair by hand can
  have put on master, gives a warning and counts as a patch: it must not stop
  every later release. With no tag the version is 0.1.0.
- **It delivers master's newest commit, not the one that started it.** Releases
  wait for each other, all of them (`queue: max`; GitHub would otherwise drop all
  but the newest), and trials don't wait with them. So several merges in a short
  time can get one release, and the runs after it find nothing to do.
- **"Re-run failed jobs" keeps what `plan` said before**, and in the meantime
  another run may have used that version, or a higher one. So `tag` looks again, and
  fails rather than go on with older code. "Re-run all jobs" plans anew.
- **Every step can be done again.** This completes a delivery that stopped:

  | Stopped after | "Re-run failed jobs", or the next merge |
  |---|---|
  | nothing, as the build failed | builds again; no version is used up |
  | the tag | uploads both files |
  | one file on PyPI | uploads the other |
  | PyPI | makes the GitHub release |

  The next merge builds the files again. They come out the same with the same
  uv: two builds of 0.1.0 on 2026-12-28 were identical. If they didn't, uv would
  refuse the upload rather than mix two builds.
- **A version that can't be completed doesn't block the next.** If the next merge
  changes the package, that gets a new version, counted from the tag, and the
  unfinished one stays unfinished: without a GitHub release, and perhaps not on
  PyPI. PyPI accepts no file twice, so a number is never used again.
- **The build comes before the tag**, so that a commit that doesn't build uses up
  no number.
- **The notes of the GitHub release** are GitHub's own list of the pull requests
  since the last one. Once published, its files and tag can't be changed any more
  (immutable releases, a setting). A draft that an interrupted run left behind
  doesn't count as a release. Finishing a version that has been overtaken doesn't
  make it the "latest".
- **A merge can't skip its delivery by accident.** GitHub starts no workflow for a
  commit whose message has `[skip ci]` or one of its like, and shows nothing. The
  merge gate refuses such a title or description.
- **It doesn't run the checks**, and doesn't go to TestPyPI first. The merge gate
  has checked the commit, and approving the merge approves the release.

## 2. A trial on TestPyPI

Started by hand, on GitHub or with
`gh workflow run delivery.yml --ref master`, the workflow uploads the package of
master's newest commit to TestPyPI, which is PyPI's place for trying things
out, with accounts and projects of its own. Nothing gets to PyPI.

```mermaid
flowchart TD
    start((" ")):::initial --> build("build-trial: set the trial version 0.1.0.devN<br/>in the job's own checkout, and build<br/>the wheel and the sdist")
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
| `build-trial` | `uv version --frozen` and `uv build`, on the commit the run is for | read the repository |
| `testpypi` | `uv publish`, on the files of `build-trial` | prove who it is (`id-token: write`), in the environment `testpypi` |

- **No password or token is stored.** This is trusted publishing: GitHub signs
  a statement of which repository, workflow and environment a job belongs to,
  and TestPyPI gives a login of some minutes to the one the owner has
  registered there: `carby/trlc-gui`, `delivery.yml`, `testpypi`. A renamed
  workflow or environment is refused.
- **The job that can log in builds nothing**, and checks nothing out. Building
  runs code, the build backend's, which could use the login. This protects the
  login, not the contents: what the build makes is what is uploaded. The same
  goes for `build` and `pypi` in part 1.
- **What runs beside the login is kept small.** Any action in that job could
  ask for it, so there are two, GitHub's own that fetches the files and uv's,
  pinned to a commit, with uv's version named and no cache. Only that job and
  `pypi` have `id-token: write`.
- **The upload fails if the login does**: `uv publish --trusted-publishing
  always`, since by default uv goes on without one. It names TestPyPI with
  `--publish-url` and `--check-url`, as there is no pyproject.toml to read.
- **Only master may use the environment**, by the same policy as `gate`, so a
  workflow changed on another branch gets no login. It needs no secret.
- **N is the number of the run**, so each trial has a version of its own, which
  TestPyPI demands. TestPyPI has nothing but trials.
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

## 3. Settings

`scripts/setup-github` holds the environments `testpypi` and `pypi` to master,
as in diagram 6 of
[`activity-diagrams.md`](activity-diagrams.md#6-apply-the-github-settings).

**Only the pipeline can make a version's tag.** A ruleset refuses every new,
moved or deleted tag `v*`, also the owner's, except with a deploy key. GitHub
allows any deploy key or none, so the script holds the repository to exactly
one. Its private half is the secret `RELEASE_KEY` in the environment `pypi`,
and a process test lets only the job `tag` read it. Without this, anyone with
write access could release a version of their choice by pushing a tag, 1.0.0
included (`Version_Override`). The key can't change master, whose ruleset has
no exception for it, so the App's key stays with the merge gate alone
(`Gate_Isolation`). It is made once, by hand; the script says if it is missing.
The owner can still suspend the ruleset, and a workflow that is merged to
master can do what `tag` does, so the review of a pull request has to look for
that.

`gh secret set` drops the newline at the end of the key, without which OpenSSH may
refuse it, so `tag` has to write the key to its file with one.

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
| 1. A release after a merge | `Delivery_Pipeline`, `Release_On_Package_Change`, `Semantic_Version` |
| 2. A trial on TestPyPI | `Delivery_Pipeline` |
| 3. Settings | `Repository_Settings`, `Version_Override` |

## Decisions made while drawing

| Question | Decision |
|---|---|
| Upload with uv or with PyPI's own action? | uv, which the build uses already. PyPI's action also adds attestations, signed proof of where the files come from; uv has them only as a preview feature. So the first releases have none; they can be added to later ones. |
| Trial versions from the run's number, or given by the person who starts it? | The number: it is never used twice, and there is nothing to type wrong. |
| May the upload move to a workflow that others call? | No. PyPI doesn't support that for trusted publishing, so the job for the real PyPI joins `delivery.yml` too. |
| Tag before the upload, or after it? | Before. The tag ties the number to a commit, so a run that finishes the upload later builds the same code. |
| Which login makes the tag? | A deploy key. The workflow's own token could be used from any branch, and the App's could change master. |
| Finish an unfinished version first, or go on to the next? | Go on. If it can't be finished, waiting for it would block every later release. |
| Keep the trial? | Yes. It is the way to try a change to the package's metadata or the upload where nothing is lost. |
| Install the trial in the workflow? | No. It is seen by a person once or twice, and a new upload takes a while to show in the index. |
