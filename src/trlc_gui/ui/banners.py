"""The banners above the panes: each says something about the whole
project, and shows only while it has something to say.

ChecksBanner says when trlc didn't run the user-defined checks, or didn't
finish them, and names the error that caused it (Checks_Not_Run). Without
it, a project with no check messages would look as if every record
passed.

StaleBanner says the files on disk changed since the project on screen
was loaded, with a Reload button (Prompt_Reload_On_Change). It has no
close button: only a reload whose files match takes it away, so a stale
view always looks stale. It always sits above ChecksBanner.

StatusBar, below the panes, says while a load runs and when one failed
(Responsive_While_Loading); the project on screen stays meanwhile.
"""

import tkinter.ttk as ttk
from pathlib import Path

from trlc_gui.model.project import ChecksStatus

# Fixed colours, not the theme's: a banner must stand out in every theme,
# light or dark, and this pair is readable on its own.
BACKGROUND = "#fff4ce"
FOREGROUND = "#3b2f00"

HEADLINES = {
    ChecksStatus.NOT_RUN: "Checks were not run",
    ChecksStatus.STOPPED: "Not all checks were run",
}


class ChecksBanner:
    def __init__(self, parent, on_click=None):
        """on_click() is called when the user clicks the banner: App shows
        the error it names in the diagnostics, where a message too long
        for the banner's one line can be read in full."""
        style = ttk.Style(parent)
        style.configure("Banner.TFrame", background=BACKGROUND)
        style.configure("Banner.TLabel", background=BACKGROUND,
                        foreground=FOREGROUND)
        self.frame = ttk.Frame(parent, style="Banner.TFrame", padding=(8, 4))
        # Starts with a line of text, so the window's minimum counts the
        # banner at its height before it is ever shown.
        # width=1: a long message is cut at the window's edge, rather than
        # making the window ask to be wider.
        # The keyboard's way to the error (Keyboard_Navigation): Tab
        # reaches it after the diagnostics, and Space presses it. Always
        # packed, so the window's minimum counts it; disabled, which also
        # takes it out of the tab order, while no error is named.
        self.button = ttk.Button(self.frame, text="Show error",
                                 command=on_click or (lambda: None))
        self.button.pack(side="right")
        self.label = ttk.Label(self.frame, style="Banner.TLabel",
                               text=HEADLINES[ChecksStatus.NOT_RUN],
                               anchor="w", width=1, cursor="hand2")
        self.label.pack(side="left", fill="x", expand=True)
        self.on_click = on_click
        if on_click is not None:
            for widget in (self.frame, self.label):
                widget.bind("<Button-1>", lambda event: on_click())

    def show(self, status, cause, directory):
        """Say that the checks didn't run or didn't finish, and why;
        hide the banner when they completed."""
        if status is ChecksStatus.COMPLETE:
            self.hide()
            return
        self.label.configure(text=text(status, cause, directory))
        self.button.state(["!disabled"] if cause is not None
                          and self.on_click is not None else ["disabled"])
        if not self.frame.winfo_manager():
            # Last: StaleBanner puts itself first, so the two keep the
            # same order whichever showed first.
            self.frame.pack(fill="x")

    def hide(self):
        self.frame.pack_forget()


class StaleBanner:
    def __init__(self, parent, on_reload):
        """on_reload() is called by the Reload button: App reloads."""
        style = ttk.Style(parent)
        style.configure("Banner.TFrame", background=BACKGROUND)
        style.configure("Banner.TLabel", background=BACKGROUND,
                        foreground=FOREGROUND)
        self.frame = ttk.Frame(parent, style="Banner.TFrame", padding=(8, 4))
        self.button = ttk.Button(self.frame, text="Reload",
                                 command=on_reload)
        self.button.pack(side="right")
        # width=1: never makes the window ask to be wider.
        self.label = ttk.Label(
            self.frame, style="Banner.TLabel", anchor="w", width=1,
            text="Files changed on disk since this project was loaded.")
        self.label.pack(side="left", fill="x", expand=True)

    def show(self):
        if self.frame.winfo_manager():
            return
        # First in the banners frame, whatever else shows there.
        shown = self.frame.master.pack_slaves()
        if shown:
            self.frame.pack(fill="x", before=shown[0])
        else:
            self.frame.pack(fill="x")

    def hide(self):
        self.frame.pack_forget()


def text(status, cause, directory):
    """The banner's text: the headline, then the error that caused it, on
    one line, as the diagnostics list it."""
    if cause is None:
        return f"{HEADLINES[status]}."
    message = " ".join(cause.message.splitlines())
    if Path(cause.file) == Path(directory):
        # About the whole project, such as a missing directory or trlc
        # failing with no location: the message says which.
        where = ""
    else:
        file = cause.shown_file(directory)
        where = file if cause.line is None else f"{file}:{cause.line}"
        where += ": "
    return f"{HEADLINES[status]}, because of this {cause.kind.value}: " \
        f"{where}{message}"


class StatusBar:
    """One line at the bottom of the window, always there, so the window
    doesn't change its layout when a load starts or ends."""

    def __init__(self, parent):
        self.frame = ttk.Frame(parent, padding=(6, 2))
        # width=1: a long path is cut at the window's edge, rather than
        # making the window ask to be wider. A space, not "", so the bar
        # has a line's height from the start.
        self.label = ttk.Label(self.frame, text=" ", anchor="w", width=1)
        self.label.pack(fill="x")

    def show_loading(self, directory):
        self.label.configure(text=f"Loading {directory}…")

    def show_error(self, message):
        """The stack trace is on stderr (Errors_To_Stderr): only say so,
        with the error's one line."""
        message = " ".join(str(message).splitlines())
        self.label.configure(
            text=f"Loading failed, see the terminal: {message}")

    def clear(self):
        self.label.configure(text=" ")

    def text(self):
        return self.label.cget("text").strip()
