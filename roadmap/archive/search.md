+++
id = "search"
title = "Implement and test Search"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Search` passes in CI"
depends_on = ["record-list"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch search"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Search` (Could):

> The application shall filter the record list to records whose name or field values contain text the user types, ignoring case, and shall keep showing the details of the selected record when the filter hides it.

Why: Useful once a project has more than a few dozen records. Refining a search should not make the user lose the record they are reading.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Unit (`project`), UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Search` passes in CI.

**2026-12-15: shipped in branch search.** Project.search(text) casefolds the text and each piece of a record: its full name (which holds the short name, and finds a name pasted from a reference or a whole package) and each field-value piece on its own (text, markup, reference target, list items, tuple parts; null has no text). A SearchBar (labelled ttk.Entry, first in the tab order) calls App.on_search() through a StringVar trace on every change; it lists only the matches, dropping empty packages and sections, and rebuilds only when the matches or the project (by identity) change. The record in the details stays when the search hides it, with no row selected, and is selected again when listed (state diagram 3). show_record(fqn) now selects the row when listed; its clear_search parameter comes with jump-to-diagnostic and follow-references. swap_in() lists a new project through the search text until fresh-state-on-open clears it for another directory. Ctrl+F and Escape stay with standard-shortcuts. Architecture review: no must-fix; all should-fixes applied (full-name matching, no unbound Alt+S underline); tree caching left until a real project is measured as slow. The review's skip-if-unchanged suggestion first compared projects by equality, which kept a reload's old selection; caught by an existing test and fixed by identity. Seen to fail on 2026-12-15: case kept, lower() for casefold(), name or full name ignored, references, lists, tuples or markup ignored, empty groups kept, nested matches dropped, a hidden record keeping its selection, no scroll, no reselect, swap_in ignoring the search, show_record not selecting, no guard before a project, rebuilding always, by equality, or ignoring the matches.
