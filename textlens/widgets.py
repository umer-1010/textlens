"""WINDOW PARTS used by gui.py: colours, fonts, gradient title bar, file cards and page layout."""
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import ImageTk

from . import art
from .input_module import SUPPORTED, folder_files

FILE_TYPES = [("Documents and code", " ".join("*" + s for s in SUPPORTED))]
WINDOWS = sys.platform == "win32"
FAMILY, MONO_FAMILY, TITLE_FAMILY = ("Segoe UI", "Consolas", "Georgia") if WINDOWS else \
    ("Open Sans", "DejaVu Sans Mono", "Gelasio")

PAGE, CARD, SOFT, LINE = "#e8efe9", "#ffffff", "#e0eae3", "#cddbd2"
TEXT, MUTED = "#15231c", "#52635a"
GREEN, RED, AMBER, MARKER = "#14523f", "#b3261e", "#8a5a00", art.MARKER


def font(size=14, bold=False):
    return ctk.CTkFont(FAMILY, size, "bold" if bold else "normal")


def title_font(size):
    """Page titles.  Headings with numbers use the normal font: Georgia draws uneven digits."""
    return ctk.CTkFont(FAMILY, size, "bold")


def mono(size=13):
    return ctk.CTkFont(MONO_FAMILY, size)


def scale_of(widget):
    return ctk.ScalingTracker.get_widget_scaling(widget)


def text(parent, words, size=14, bold=False, colour=TEXT, wrap=0, **options):
    options.setdefault("height", size + 8)
    options.setdefault("font", font(size, bold))
    return ctk.CTkLabel(parent, text=words, text_color=colour, anchor="w", justify="left", wraplength=wrap,
                        **options)


def scroll_area(parent, **options):
    """A scrolling frame whose scroll bar is hidden while everything fits."""
    options.setdefault("fg_color", "transparent")
    area = ctk.CTkScrollableFrame(parent, scrollbar_button_color="#c1d1c7",
                                  scrollbar_button_hover_color="#9ab3a4", **options)
    canvas, bar = area._parent_canvas, area._scrollbar

    def look():
        if canvas.winfo_exists():
            fits = area.winfo_reqheight() <= canvas.winfo_height()
            bar.configure(button_color=PAGE if fits else "#c1d1c7", button_hover_color=PAGE if fits else "#9ab3a4")
            if fits:
                canvas.yview_moveto(0)
    for widget in (canvas, area):
        widget.bind("<Configure>", lambda event: canvas.after_idle(look), add="+")
    return area


def plain_button(parent, words, command, **options):
    look = dict(fg_color=SOFT, hover_color="#d0dfd5", text_color=GREEN, font=font(14, True), height=36,
                corner_radius=8)
    return ctk.CTkButton(parent, text=words, command=command, **{**look, **options})


def main_button(parent, words, command, **options):
    look = dict(fg_color=MARKER, hover_color="#f2bf1d", text_color=TEXT, text_color_disabled="#6b5a1a",
                font=font(17, True), height=50, corner_radius=10)
    return ctk.CTkButton(parent, text=words, command=command, **{**look, **options})


def tabs(parent, names, command):
    """The row of buttons that switches between views of one result."""
    row = ctk.CTkSegmentedButton(parent, values=names, command=command, font=font(14, True), height=36,
                                 fg_color=SOFT, text_color=TEXT, selected_color=CARD, corner_radius=8,
                                 selected_hover_color=CARD, unselected_color=SOFT, unselected_hover_color="#d0dfd5")
    row.set(names[0])
    return row


def menu(parent, values, start, **options):
    look = dict(height=34, font=font(14), dropdown_font=font(14), fg_color=SOFT, button_color="#c5d6cb",
                button_hover_color="#afc6b8", text_color=TEXT, corner_radius=8)
    widget = ctk.CTkOptionMenu(parent, values=values, **{**look, **options})
    widget.set(start)
    return widget


def reading_box(parent, words="", family=None, **options):
    box = ctk.CTkTextbox(parent, wrap="word", font=family or font(15), fg_color=CARD, text_color=TEXT,
                         spacing3=5, scrollbar_button_color="#c1d1c7", scrollbar_button_hover_color="#9ab3a4",
                         **options)
    box.insert("1.0", words)
    return box


def fit_width(label, parent, margin=40):
    """Wrap a label at the real width of its parent, also after the window is resized."""
    def resize(event=None):
        if not label.winfo_exists():
            return
        width = event.width if event else parent.winfo_width()
        if width > 1:
            label.configure(wraplength=max(120, int(width / scale_of(parent)) - margin))
    parent.bind("<Configure>", resize, add="+")
    resize()


def clear(frame):
    for child in frame.winfo_children():
        child.destroy()


def picture(parent, name, size=26, colour=GREEN):
    """An icon as a label."""
    image = art.icon(name, size * 3, colour)
    label = ctk.CTkLabel(parent, text="", image=ctk.CTkImage(image, size=(size, size)), width=size, height=size)
    return label


class Files:
    """The chosen files.  Pages share one list, so a file is picked only once."""

    def __init__(self):
        self.paths, self.listeners = {}, []

    def get(self, key):
        return list(self.paths.get(key, []))

    def set(self, key, paths):
        paths = list(dict.fromkeys(str(p) for p in paths))               # no duplicates
        if paths == self.paths.get(key, []):
            return
        self.paths[key] = paths
        for listener in self.listeners:
            listener(key)


class FileCard(ctk.CTkFrame):
    """A card to choose files: icon, name, one line, button, and the chosen files."""

    def __init__(self, parent, files, key, icon, title, why, button, many=False, folder=False):
        super().__init__(parent, fg_color=CARD, corner_radius=14)
        self.files, self.key, self.many, self.folder = files, key, many, folder
        picture(self, icon, 44).pack(anchor="w", padx=24, pady=(28, 14))
        text(self, title, 19, True).pack(fill="x", padx=24)
        line = text(self, why, 15, colour=MUTED)
        line.pack(fill="x", padx=24, pady=(4, 16))
        fit_width(line, self)
        plain_button(self, button, self.choose, height=46).pack(fill="x", padx=24)
        self.names = ctk.CTkFrame(self, fg_color="transparent", height=20)
        self.names.pack(fill="x", padx=24, pady=(12, 24))
        files.listeners.append(lambda changed: changed == key and self.refresh())
        self.refresh()

    def choose(self):
        if self.folder:
            folder = filedialog.askdirectory()
            chosen = [folder] if folder else []
        elif self.many:
            chosen = list(filedialog.askopenfilenames(filetypes=FILE_TYPES))
            chosen = self.files.get(self.key) + chosen if chosen else []
        else:
            path = filedialog.askopenfilename(filetypes=FILE_TYPES)
            chosen = [path] if path else []
        if chosen:
            self.files.set(self.key, chosen)

    def refresh(self):
        clear(self.names)
        paths = self.files.get(self.key)
        ctk.CTkFrame(self.names, fg_color="transparent", height=1).pack()       # keeps the space
        for path in paths[:4]:
            row = ctk.CTkFrame(self.names, fg_color="transparent")
            row.pack(fill="x", pady=1)
            ctk.CTkButton(row, text="\u2715", width=26, height=24, font=font(13), fg_color="transparent",
                          hover_color=SOFT, text_color=MUTED, command=lambda p=path: self.files.set(
                              self.key, [q for q in self.files.get(self.key) if q != p])).pack(side="right")
            name = Path(path).name
            if self.folder:
                name += f"  ({len(folder_files(path))} files)"
            text(row, short(name, 30), 14, True, GREEN).pack(side="left")
        if len(paths) > 4:
            text(self.names, f"+ {len(paths) - 4} more", 14, colour=MUTED).pack(fill="x")


def short(name, size):
    return name if len(name) <= size else name[:size - 12] + "\u2026" + name[-11:]


class Banner(tk.Canvas):
    """The gradient bar with the page title.  It also shows short messages."""

    def __init__(self, parent, title, line):
        self.s = scale_of(parent)
        super().__init__(parent, height=round(84 * self.s), highlightthickness=0, bg=art.BOARD[1])
        self.title = self.first = title
        self.line, self.message, self.right = line, "", []
        self.bind("<Configure>", lambda event: self.draw())

    def draw(self):
        s, w, h = self.s, self.winfo_width(), self.winfo_height()
        if w < 10:
            return
        self.delete("all")
        image = art.gradient(w, h)
        self.image = ImageTk.PhotoImage(image)
        self.create_image(0, 0, image=self.image, anchor="nw")
        self.create_text(30 * s, 31 * s, text=self.title, anchor="w", fill="white",
                         font=(TITLE_FAMILY if self.title == self.first else FAMILY, -round(25 * s), "bold"))
        self.create_text(30 * s, 61 * s, text=self.message or self.line, anchor="w",
                         fill=MARKER if self.message else "#d3e6db", font=(FAMILY, -round(15 * s)))
        x = w - 26 * s
        for button in self.right:
            wide = button.cget("width") * s
            under = image.getpixel((max(0, round(x - wide / 2)), h // 2))
            button.configure(bg_color="#%02x%02x%02x" % under)
            self.create_window(x, h / 2, window=button, anchor="e")
            x -= wide + 10 * s

    def button(self, words, command, width=130):
        return ctk.CTkButton(self, text=words, command=command, width=width, height=38, font=font(14, True),
                             fg_color="#0c2b23", hover_color="#0a231c", text_color="white", corner_radius=8)

    def show(self, *buttons):
        self.right = list(buttons)
        self.draw()

    def rename(self, title, line):
        self.title, self.line = title, line
        self.draw()

    def say(self, words, stay=6000):
        self.message = words
        self.draw()
        if words and stay:
            self.after(stay, lambda: self.message == words and self.say(""))


class Page(ctk.CTkFrame):
    """Gradient title on top; below it first the setup (choose files), then the result."""

    def __init__(self, app, title, line, action="", busy="Working..."):
        super().__init__(app.body, fg_color=PAGE, corner_radius=0)
        self.app, self.action, self.busy = app, action, busy
        self.keys, self.has_result = set(), False
        self.banner = Banner(self, title, line)
        self.banner.pack(fill="x")
        self.setup = scroll_area(self)
        self.sheet = ctk.CTkFrame(self.setup, fg_color="transparent")
        self.sheet.pack(fill="x", padx=20, pady=(22, 10))
        self.result = ctk.CTkFrame(self, fg_color="transparent")
        self.to_setup = self.banner.button("Change files", self.show_setup)
        self.to_result = self.banner.button("Back to result", self.show_result)
        app.files.listeners.append(self.files_changed)
        self.setup.pack(fill="both", expand=True)

    # ---- the two states of a page
    def show_setup(self):
        self.result.pack_forget()
        self.setup.pack(fill="both", expand=True)
        self.banner.show(*([self.to_result] if self.has_result else []))

    def show_result(self):
        self.setup.pack_forget()
        self.result.pack(fill="both", expand=True)
        self.banner.show(self.to_setup)

    def files_changed(self, key):
        if key in self.keys:
            self.say("")                                    # "choose a file" is no longer true
        if self.has_result and key in self.keys:           # the result on screen is now old
            self.has_result = False
            self.show_setup()

    # ---- building the setup
    def cards(self, count):
        """A row with `count` equal places for cards."""
        row = ctk.CTkFrame(self.sheet, fg_color="transparent")
        row.pack(fill="x")
        row.grid_columnconfigure(tuple(range(count)), weight=1, uniform="card")
        row.grid_rowconfigure(0, weight=1)
        return row

    def file_card(self, row, column, key, *words, **options):
        self.keys.add(key)
        card = FileCard(row, self.app.files, key, *words, **options)
        card.grid(row=0, column=column, sticky="nsew", padx=8, pady=6)
        return card

    def action_row(self):
        row = ctk.CTkFrame(self.sheet, fg_color="transparent")
        row.pack(fill="x", padx=8, pady=(18, 4))
        self.run_button = main_button(row, self.action, self.run, width=250)
        self.run_button.pack(side="left")
        plain_button(row, "Try with sample files", self.sample, height=50, width=190, corner_radius=10,
                     fg_color="transparent", border_width=1, border_color="#9ab3a4").pack(side="left", padx=12)
        self.message = text(row, "", 15, True, RED)
        self.message.pack(side="left", padx=6)

    def settings(self):
        """Settings that most people never need: closed until they are asked for."""
        self.settings_button = plain_button(self.sheet, "Settings  \u25be", self.toggle_settings, width=120,
                                            fg_color="transparent")
        self.settings_button.pack(anchor="w", padx=8, pady=(8, 0))
        self.settings_box = ctk.CTkFrame(self.sheet, fg_color=CARD, corner_radius=14)
        return self.settings_box

    def toggle_settings(self):
        if self.settings_box.winfo_manager():
            self.settings_box.pack_forget()
            self.settings_button.configure(text="Settings  \u25be")
        else:
            self.settings_box.pack(fill="x", padx=8, pady=6)
            self.settings_button.configure(text="Settings  \u25b4")

    @staticmethod
    def option(parent, column, title, why, build):
        """A setting always has one sentence that says what it changes."""
        parent.grid_columnconfigure(column, weight=1, uniform="option")
        cell = ctk.CTkFrame(parent, fg_color="transparent")
        cell.grid(row=0, column=column, sticky="nsew", padx=18, pady=14)
        text(cell, title, 15, True).pack(fill="x", pady=(0, 4))
        widget = build(cell)
        widget.pack(fill="x")
        line = text(cell, why, 13, colour=MUTED)
        line.pack(fill="x", pady=(4, 0))
        fit_width(line, cell, 4)
        return widget

    # ---- running
    def say(self, words, colour=RED):
        self.message.configure(text=words, text_color=colour)

    def start(self, work, done):
        """Run an algorithm; `done(value)` fills self.result."""
        def good(value):
            self.run_button.configure(state="normal", text=self.action)
            clear(self.result)
            self.has_result = True
            self.show_result()
            done(value)

        def bad(message):
            self.run_button.configure(state="normal", text=self.action)
            self.show_setup()
            self.say(message)
        self.say("")
        self.run_button.configure(state="disabled", text=self.busy)
        self.in_background(work, good, bad)

    def in_background(self, work, done, failed):
        """Do slow work in a thread so that the window never freezes."""
        answers = queue.Queue()

        def job():
            try:
                answers.put((True, work()))
            except Exception as error:                    # shown to the user in plain words
                answers.put((False, str(error)))

        def wait():
            if answers.empty():
                self.after(60, wait)
                return
            good, value = answers.get()
            (done if good else failed)(value)
        threading.Thread(target=job, daemon=True).start()
        self.after(60, wait)

    def open_file(self, work, name, otherwise=None):
        """Open a real file without freezing the window; messages appear in the title bar.

        `otherwise` runs when no program could open it (the work returned an empty message)."""
        if getattr(self, "opening", False):
            return                                        # ignore a double click
        self.opening = True
        self.banner.say(f"Opening {name} \u2026", 0)

        def finish(message):
            self.opening = False
            self.banner.say(message)
            if not message and otherwise:
                otherwise()
        self.in_background(work, finish, finish)
