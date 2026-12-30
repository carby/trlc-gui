# trlc upstream wish list

Gaps in the trlc package that the GUI works around. Each one could become an
upstream change to [trlc](https://github.com/bmw-software-engineering/trlc),
and would let the GUI drop its workaround. This is a list to collect them, not
a plan: nothing here is proposed upstream yet.

| Gap in trlc | GUI workaround | Where |
|---|---|---|
| A record has only a start location: the line of its name. There's no end location or closing-brace position. | `ClosingBraces` lexes each `.trlc` file again with trlc's lexer to find the record's closing brace. Where the braces don't match, and in `.trlc.md` files, the range ends at the last field value trlc kept, so an error after it shows as "no record". | Class diagrams, "Building the snapshot"; activity diagram 3 |
| Diagnostics carry a file and line, never the record they're about. | `TrackingSourceManager` copies trlc's `perform_checks()` loop to tag check diagnostics with `current_record`. A unit test pins the copy to the trlc version. | Class diagrams, "Checks phase" |
| `process()` returns `None` for any error, and doesn't say whether the checks ran, or whether they stopped partway. | `TrackingSourceManager` sets `checks_started` and `checks_finished` itself. | Class diagrams, "Checks phase"; activity diagram 2 |
| `Message_Handler.ice_loc()` ends with `sys.exit(1)`. | `CollectingMessageHandler.ice_loc()` raises `TrlcInternalError` instead. | `Contain_TRLC_Failures` |
| Internal errors are also `assert` statements. | Every trlc call is guarded with `except BaseException`. | `Contain_TRLC_Failures` |
| `register_directory()` asserts that the directory exists, and opens files outside any `try`, so one unreadable file stops the whole load. | `discover_files()` finds the files, and `register_file()` is called once per file. | `Unreadable_Files`, `Discover_Files` |
| Which files a directory load includes (`.rsl`, `.trlc`, `.trlc.md`, sorted walk, no symlinked directories, `bazel-*` skipped) is fixed inside `register_directory()` and the command-line tool, not offered as a function. | `discover_files()` copies these rules, and the `FileWatcher` uses the same function. | `Discover_Files` |
| trlc requires `PyVCG[api]`, which brings in `cvc5` (about 42 MB of native code). `trlc.trlc` imports cvc5 at load time, though only `--verify` uses it. | None. The GUI installs and imports cvc5 without using it. An optional extra and a lazy import would make the install smaller and startup faster. | Package diagrams, section 1 |
| The parse tree is cyclic: `Source_Reference.lexer` points back at the lexer, `Token.ast_link` at the AST, and AST nodes, scopes and symbol tables at each other. Once the GUI has converted it, about 125,000 objects for 5,000 records are left for Python's cyclic collector. | `CollectorPause` pauses the collector during loads and collects once at the end, a wait of about 55 to 85 ms that remains. Weak references for those back links, or a teardown call, would let refcounting free the tree. | Class diagrams, "Background loading" |
| No machine-readable output: `--debug-api-dump` gives values only, without types, sections, locations or diagnostics. | The GUI uses the Python API directly. | `Use_TRLC_API` |
