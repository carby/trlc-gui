# TRLC GUI package diagrams

These diagrams show the Python packages and distributions that make up
trlc-gui, and the import dependencies between them. Section 4 shows the
TRLC packages of its requirements. The diagrams complement
[`component-diagrams.md`](component-diagrams.md), which shows the same
modules as components with interfaces and threads. They follow these
constraints: `Python_Project`, `Minimal_Dependencies`, `Command_Line_Launch`,
`Tkinter_GUI`, `Python_With_Tk` and `Use_TRLC_API`.

Mermaid has no package diagram type, so these use flowcharts with UML
conventions:

| Symbol | Meaning |
|---|---|
| box marked `«distribution»` | something pip or uv installs: a wheel |
| box marked `«package»` | a Python package: a directory with `__init__.py` |
| box marked `«module»` | a single `.py` file |
| dashed arrow marked `«import»` | the source imports the target |
| solid arrow marked `requires` | a dependency declared in package metadata |

## 1. Distributions and packages

```mermaid
flowchart TB
    subgraph dist ["«distribution» trlc-gui"]
        subgraph tg ["«package» trlc_gui"]
            cli["«module» cli"]
            subgraph ui ["«package» trlc_gui.ui"]
                uimods["app · record_tree · details_pane ·<br/>diagnostics_pane · search_bar · banners ·<br/>text_size"]
            end
            subgraph model ["«package» trlc_gui.model"]
                mmods["project · discovery · loader ·<br/>background · watcher"]
            end
        end
    end

    subgraph tests ["«package» tests: not in the wheel"]
        tmodel["model tests: no display"]
        tui["ui tests: need a display"]
        trules["import-rule test"]
    end

    subgraph third ["Third-party distributions"]
        trlc["«distribution» trlc 4.x"]
        pyvcg["«distribution» PyVCG, with its api extra"]
        cvc5["«distribution» cvc5: native solver, about 42 MB"]
    end

    subgraph std ["Python standard library"]
        tkinter["«package» tkinter, tkinter.ttk"]
        stdmods["os · threading · queue · dataclasses · types · re<br/>argparse · logging · faulthandler · importlib.metadata · ast"]
    end

    dist -- "requires" --> trlc
    trlc -- "requires PyVCG[api]" --> pyvcg
    pyvcg -- "api extra requires" --> cvc5
    trlc -. "«import» when trlc.trlc loads" .-> cvc5

    cli -. "«import», late" .-> ui
    cli -. "«import», late" .-> model
    cli -. "«import», late" .-> tkinter
    ui -. "«import»" .-> model
    ui -. "«import»" .-> tkinter
    model -. "«import», loader only" .-> trlc
    tg -. "«import»" .-> stdmods
    tests -. "«import»" .-> tg
```

- **One runtime requirement.** `trlc-gui` declares only `trlc`. trlc
  requires `PyVCG[api]`, and that extra requires `cvc5`, a native SMT
  solver of about 42 MB. `Minimal_Dependencies` allows both, since trlc
  requires them.
- **cvc5 is imported even though the GUI never uses it.** trlc only needs
  cvc5 for `--verify`, but `trlc.trlc`, the module that holds
  `Source_Manager`, tries `import cvc5` when it loads. So every load thread
  runs with cvc5's native library in the process. That adds to the startup
  time, and it's one more native library that could crash
  (`Fatal_Crash_Trace`). The GUI can't avoid it without patching trlc, so
  it's on the [upstream wish list](../trlc-upstream-wishlist.md).
- **tkinter comes with the Python** (`Python_With_Tk`). It is part of
  Python's standard library, so it isn't a declared dependency, and none
  can bring it. uv's own builds include it; Debian and Ubuntu ship theirs
  as the system package python3-tk. `.python-version` says `3.13`, and
  `python-preference = "only-managed"` keeps to uv's builds, so the
  project's own environment, where the tests and the CI run happen, is on
  one known Python. A user's can be another (`Install_From_PyPI`).
  `required-version = ">=0.14.0"` stops an older uv, whose builds have a Tk
  without Xft. It can't stop such a build that is already on the machine:
  scripts/check refuses that. These three settings and the tests that hold
  them change in one commit: with only some of them changed, uv and the
  tests disagree on the Python. A developer updates uv, and its Python
  3.13, before that commit is merged. `UV_PYTHON` and `UV_PYTHON_PREFERENCE`
  override the project's settings, so scripts/check unsets them. The
  script's own option, `--python`, is the one way to run the checks on
  another Python.
- **Tests aren't shipped.** `tests/` sits next to `src/`, outside the
  wheel. The model tests run without a display. The UI tests need one:
  run by hand without a display they are skipped, but the CI run gives
  them one with Xvfb and never skips them. See the
  [test plan](../test-plan.md).

## 2. Import dependencies between modules

All arrows are `«import»`. The graph has no cycles: each module only
imports modules below it.

```mermaid
flowchart TB
    cli["«module» trlc_gui.cli"]

    subgraph ui ["«package» trlc_gui.ui"]
        app["«module» app"]
        views["«module» record_tree · details_pane ·<br/>diagnostics_pane · search_bar · banners"]
        text_size["«module» text_size"]
    end

    subgraph model ["«package» trlc_gui.model"]
        background["«module» background"]
        watcher["«module» watcher"]
        loader["«module» loader"]
        discovery["«module» discovery"]
        project["«module» project"]
    end

    trlc["«distribution» trlc"]
    tkinter["«package» tkinter"]

    cli -. late .-> app
    cli -. late .-> background
    cli -. late .-> watcher
    cli -. late .-> tkinter
    app -.-> views
    app -.-> text_size
    app -.-> background
    app -.-> watcher
    app -.-> project
    views -.-> project
    views -.-> tkinter
    views -.-> text_size
    text_size -.-> tkinter
    app -.-> tkinter
    background -.-> loader
    background -.-> project
    loader -.-> discovery
    loader -.-> project
    loader -.-> trlc
    watcher -.-> discovery
```

- **`cli` creates the loader and the watcher it passes to `App`** (class
  diagrams, `cli.main()`), so it imports them as well as `app`, all inside
  `main()` after the arguments are parsed, so `--help` and `--version`
  load neither Tkinter nor trlc. The `BackgroundLoader` makes its own
  `ProjectLoader`, so `cli` doesn't import `loader`. Found in
  default-to-current-directory: this diagram
  showed only `cli` to `app`, which left no way to create the loader that
  the class diagrams have `cli` create.
- **`project` and `discovery` import nothing from trlc-gui.** They are the
  base the rest builds on, and can be tested alone.
- **Views never import each other, or `model` beyond `project`.** From `ui`
  they import only `text_size`, for measuring text. They only
  display `Project` objects and report events to `App` through callbacks
  (class diagrams, "Structure").
- **`text_size` is no view: it imports only tkinter, and `App` and the
  views may import it.** `App` alone creates the `TextSize` and tells the
  views the factor; the two lists use only what measures columns: `fit()`,
  `style_font()` and `CELL_PADDING` (`Zoom_Text`).
- **The import-rule test** from the component diagrams also fails on a
  cycle and on any arrow not drawn here.

## 3. Source tree and packaging

```text
trlc-gui/
├── LICENSE                  GPLv3, in the wheel and the sdist too
├── pyproject.toml
├── uv.lock
├── .python-version
├── requirements/            TRLC requirements: gui.trlc and process.trlc (section 4)
├── docs/                    test plan and trlc upstream wish list
│   ├── gui/                 diagrams of the application
│   └── process/             diagrams of the build and check process
├── roadmap/                 one Markdown file per roadmap item
├── lobster/                 LOBSTER configuration for the traceability report
├── scripts/                 check (the CI run), merge, hosted-gate, setup-github, github_api.py, traceability.py
├── .github/                 the check pipeline, the merge gate and the delivery, as workflows
├── src/
│   └── trlc_gui/
│       ├── __init__.py      __version__ from importlib.metadata
│       ├── cli.py
│       ├── model/
│       │   ├── __init__.py
│       │   ├── project.py
│       │   ├── discovery.py
│       │   ├── loader.py
│       │   ├── background.py
│       │   └── watcher.py
│       └── ui/
│           ├── __init__.py
│           ├── app.py
│           ├── record_tree.py
│           ├── details_pane.py
│           ├── diagnostics_pane.py
│           ├── search_bar.py
│           ├── banners.py
│           └── text_size.py
└── tests/
    ├── conftest.py          the project fixture: a copy that must not change
    ├── projects/            test data: one small TRLC project per situation
    ├── model/               discovery, loader and unreadable files
    ├── ui/                  needs a display
    ├── system/              installs the application as a user does
    ├── process/             what isn't the application: scripts/, .github/,
    │                        README.md, pyproject.toml and conftest.py
    ├── test_cli.py
    ├── test_imports.py      the import rules above
    ├── test_dependencies.py
    ├── test_platform.py
    └── test_read_only.py
```

`pyproject.toml` has a build backend, and gets a console script with
`cli.py` (`Command_Line_Launch`):

```toml
[project.scripts]
trlc-gui = "trlc_gui.cli:main"

[build-system]
requires = ["uv_build>=0.11,<0.15"]
build-backend = "uv_build"
```

- **The `[build-system]` makes uv install the project itself**, not only
  its dependencies. Without one, uv would treat it as a virtual project,
  and there would be no `trlc-gui` command.
- **`uv_build`** is uv's own build backend. It expects the `src/` layout
  above, needs no configuration, and is used only to build, so it adds no
  runtime dependency (`Python_Project`, `Minimal_Dependencies`). The range
  takes in uv 0.14, the lowest the project works with, so uv uses the
  backend it has built in and needs no download for it.
- **The `src/` layout** means tests import the installed package, never the
  source directory by accident. So a test also catches a module missing
  from the wheel.
- **The wheel holds the application and nothing else** (`Package_Contents`):
  the modules in `src/trlc_gui`, the `trlc-gui` entry point, `LICENSE` and the
  metadata. The sdist adds `pyproject.toml` and `README.md`, which building
  that wheel needs, and what `uv_build` adds itself. `uv_build` does both without configuration.
- **PyPI's page comes from `[project]`** (`Package_Contents`): `description`,
  `readme = "README.md"`, the project URLs, and a classifier for Linux and for
  each Python version in `Python_Project`. `requires-python` stays `>=3.11`,
  with no upper bound: uv ignores one when it picks a Python, as tried on
  2026-12-28. PyPI has none of the repository's other files, so README.md's
  links to them are full URLs; links within the README work there as they are.
- **Which Python it is installed on is the user's choice** (`Python_With_Tk`,
  `Install_From_PyPI`). Neither `[tool.uv]` nor `.python-version` is in the
  wheel's metadata, and uv's tool commands don't read them. The environment
  that trlc-gui is installed into sees the tkinter of the Python it is made
  from. Installed from a clone, for developers, the command names uv's 3.13,
  the Python that the checks run on (`Local_Build_And_Install`).

## 4. Requirements packages

trlc-gui's own requirements are in two TRLC packages, one per `.trlc` file.
These are TRLC's packages, not Python's: here a box is a TRLC package with the
files that declare it, and an arrow is TRLC's `import`.

```mermaid
flowchart LR
    process["«TRLC package» TRLC_GUI_Process<br/>process.trlc: how trlc-gui is<br/>built, tested and installed"]
    gui["«TRLC package» TRLC_GUI<br/>gui.trlc: what the application does<br/>model.rsl: the Requirement type and its checks"]

    process -. "«import»" .-> gui
```

- **One package per `.trlc` file**, so the record list, which groups by
  package and then section (`Record_List`), shows the application's
  requirements and the development process's as two top-level nodes.
- **The process depends on the product, never the other way.** Some
  process requirements are derived from the application's, such as
  `Local_Build_And_Install` from `TRLC_GUI.Python_With_Tk`; `gui.trlc`
  refers to no process requirement. That is a convention: trlc accepts
  two `.trlc` files that import each other's packages.
- **The type and its enumerations stay in `TRLC_GUI`.** `process.trlc`
  imports it anyway, for those references, so a third package for
  `model.rsl` would only add an import to both files.
- **The packages are siblings.** TRLC packages don't nest: a dotted name
  such as `TRLC_GUI.Process` is only a name, and would suggest a hierarchy
  that isn't there.
- **A trace tag names the record's package**, such as
  `TRLC_GUI_Process.Run_CI_Locally`. `lobster/trlc.yaml` names the package
  of the *type*, so its one rule, for `TRLC_GUI.Requirement`, takes in the
  records of both packages (`Requirements_Traceability`).
- **The documents name requirements without the package**, such as
  `Hosted_Merge_Gate`, so a name is used in only one of the two. That is a
  convention too: nothing checks it.

## Traceability

| Requirement | Where it shows |
|---|---|
| `Python_Project` | `pyproject.toml`, `uv.lock`, `.python-version`, `uv_build` |
| `Minimal_Dependencies` | Only `trlc` is declared. `PyVCG` and `cvc5` come with it |
| `Package_Contents` | `[project]` and `uv_build`: what the wheel, the sdist and their metadata hold |
| `Command_Line_Launch` | `[project.scripts]` and `[build-system]` in `pyproject.toml`; `uv tool install`, pip and `uv pip` |
| `Tkinter_GUI` | `tkinter` from the standard library, imported only by `cli` and `ui`. A widget ttk has comes from ttk, and no module imports another standard library UI, such as `curses` or `turtle`. The import-rule test checks all three |
| `Python_With_Tk` | A user may install on any Python it allows. The project's own: `.python-version`, `python-preference = "only-managed"` and `required-version`. Tests check all three, and that the tests run on the Python they give, unless `scripts/check --python` names another, with a Tk built with Xft |
| `Use_TRLC_API` | Only `trlc_gui.model.loader` imports `trlc` |
| `Requirements_Traceability` | The requirements' two packages, and the one rule in `lobster/trlc.yaml` that takes in both |

## Decisions made while drawing

| Question | Decision |
|---|---|
| Source layout? | `src/trlc_gui`, with `tests/` outside the wheel. |
| Build backend? | `uv_build`, uv's own backend. `pyproject.toml` lacked one, so `trlc-gui` couldn't be installed as a command yet. |
| trlc's `cvc5`? | It's installed and imported, because trlc requires `PyVCG[api]` and imports cvc5 eagerly. Accepted, and added to the upstream wish list. |
| One TRLC package for all requirements, or one per `.trlc` file? | One per file. In one package, `process.trlc`'s sections were listed among the application's, as if the file wasn't loaded. |
| Test framework? | Not decided here. See the [test plan](../test-plan.md). |
