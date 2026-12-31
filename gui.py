"""TextLens - window version (CustomTkinter).   Run:  python gui.py

Home              : choose what to check
Check a document  : is it copied?  Both files are shown side by side
Check a class     : which students share work?  Click a pair to see both files
Search notes      : find a phrase and open the file at that place
Algorithms        : the same task with every algorithm, as graphs
"""
import re
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk
from PIL import ImageTk

from textlens import art
from textlens.analysis_module import THEORY, growth_check, growth_phrase, race_check, race_phrase
from textlens.charts import COLOURS, SHORT, ColumnGraph, LineGraph
from textlens.compare import CompareView
from textlens.core import AUTO, CHOICES, check_document, class_matrix, load_library, search_library
from textlens.input_module import folder_files, load_document, read_pages
from textlens.opener import open_at, open_plain
from textlens.output_module import colour_map, export_html, export_pdf, summary_text
from textlens.widgets import CARD, FAMILY, GREEN, LINE, MARKER, MUTED, PAGE, RED, SOFT, TEXT, \
    TITLE_FAMILY, WINDOWS, Files, Page, clear, fit_width, font, main_button, menu, mono, picture, \
    plain_button, reading_box, scale_of, scroll_area, short, tabs, text, title_font

DATA = Path(__file__).resolve().parent / "data"
K_VALUES = [str(i) for i in range(2, 13)]
IDEAS = {
    AUTO: "Picks the best one for each job",
    "Naive": "Tries every position",
    "KMP": "Never goes back in the text",
    "Boyer-Moore": "Reads from the right and jumps",
    "Rabin-Karp": "Compares hash numbers",
    "Multi-pattern Rabin-Karp": "Hashes all pieces, reads once",
}


def loaded(paths, drop=False):
    """Read the files.  Two files with the same name get their folder name in front."""
    documents = [load_document(p, drop) for p in paths]
    names = [d.name for d in documents]
    return [replace(d, name=f"{d.path.parent.name}/{d.name}") if names.count(d.name) > 1 else d
            for d in documents]


# ==================================================================== home
class HomePage(tk.Canvas):
    """A moving gradient, one clear question and four ways to go on."""
    LINES = ("in one assignment", "across a whole class", "against last year's work", "in code, even renamed")

    def __init__(self, app):
        super().__init__(app.body, highlightthickness=0, bg=art.BOARD[1])
        self.app, self.s = app, scale_of(app)
        self.shift, self.way, self.step, self.line, self.swipe, self.clock = 0, 1, 0, 0, 0.0, None
        s = self.s
        self.go = main_button(self, "Check a document", lambda: app.open("check"), width=210, height=54)
        self.go_class = ctk.CTkButton(self, text="Check a class", command=lambda: app.open("class"), width=180,
                                      height=54, font=font(17, True), corner_radius=10, fg_color="#ffffff",
                                      hover_color="#dfeae3", text_color=GREEN)
        self.small = [ctk.CTkButton(self, text=words, command=lambda k=key: app.open(k), width=190, height=40,
                                    font=font(15, True), corner_radius=8, fg_color="#0c2b23",
                                    hover_color="#081f19", text_color="white")
                      for key, words in (("search", "Search my notes"), ("race", "Compare algorithms"))]
        self.big = (TITLE_FAMILY, -round(62 * s), "bold")
        self.bind("<Configure>", lambda event: self.draw())
        self.bind("<Map>", lambda event: self.play())
        self.bind("<Unmap>", lambda event: self.pause())

    def draw(self):
        s, w, h = self.s, self.winfo_width(), self.winfo_height()
        if w < 50:
            return
        self.delete("all")
        self.extra = round(w * 0.5)                          # the picture is wider, so that it can slide
        image = art.gradient(w + self.extra, h, art.GLOW)
        self.wall = ImageTk.PhotoImage(image)
        self.shift = min(self.shift, self.extra)
        self.create_image(-self.shift, 0, image=self.wall, anchor="nw", tags="wall")
        tall = round(min(h * 0.72, w * 0.36))
        self.sheets = ImageTk.PhotoImage(art.two_sheets(tall))
        self.create_image(w - 36 * s, h * 0.47, image=self.sheets, anchor="e")

        self.lens = ImageTk.PhotoImage(art.icon("search", round(30 * s), MARKER))
        self.create_image(64 * s, 46 * s, image=self.lens, anchor="w")
        self.create_text(102 * s, 45 * s, text="TextLens", anchor="w", fill="white",
                         font=(TITLE_FAMILY, -round(27 * s), "bold"))
        x, y = 64 * s, h * 0.5 - 150 * s
        self.create_text(x, y, text="Check for", anchor="w", font=self.big, fill="white")
        y += 78 * s
        word = self.create_text(x, y, text="copying", anchor="w", font=self.big, fill=TEXT, tags="word")
        left, _, right, _ = self.bbox(word)
        self.mark = left - 10 * s, y - 34 * s, right + 12 * s, y + 38 * s
        self.create_text(x + 2 * s, y + 74 * s, text=self.LINES[self.line], anchor="w", fill="#e4f0e8",
                         font=(FAMILY, -round(25 * s)), tags="line")
        self.line_y = y + 74 * s
        y += 146 * s
        for button, place in ((self.go, x), (self.go_class, x + 224 * s)):
            wide = button.cget("width") * s
            button.configure(bg_color="#%02x%02x%02x" % image.getpixel((int(place + wide / 2 + self.shift), int(y))))
            self.create_window(place, y, window=button, anchor="w")
        y += 74 * s
        for n, button in enumerate(self.small):
            place = x + n * 204 * s
            button.configure(bg_color="#%02x%02x%02x" % image.getpixel((int(place + 95 * s + self.shift), int(y))))
            self.create_window(place, y, window=button, anchor="w")
        self.create_text(x, h - 26 * s, text="A match shows shared text. You decide what it means.", anchor="w",
                         fill="#bcd4c6", font=(FAMILY, -round(14 * s)))
        self.highlight()

    def highlight(self):
        """The yellow marker over the word 'copying'; self.swipe = how much is done (0..1)."""
        self.delete("marker")
        x1, y1, x2, y2 = self.mark
        end = x1 + (x2 - x1) * self.swipe
        if self.swipe > 0.02:
            slant = 7 * self.s
            self.create_polygon(x1 + slant, y1, end + slant / 2, y1 + slant / 3, end - slant / 2, y2, x1, y2 - slant / 3,
                                fill=MARKER, outline="", tags="marker")
        self.tag_raise("word")
        self.itemconfigure("word", fill=TEXT if self.swipe > 0.55 else "white")

    # ---- movement: only while the page is visible
    def play(self):
        self.pause()
        self.swipe = 0.0
        self.tick()

    def pause(self):
        if self.clock:
            self.after_cancel(self.clock)
            self.clock = None

    def tick(self):
        self.clock = self.after(40, self.tick)
        if not self.find_withtag("wall"):
            return
        self.step += 1
        if self.swipe < 1:                                   # the marker is drawn once
            self.swipe = min(1.0, self.swipe + 0.07)
            self.highlight()
        if self.step % 2 == 0:                               # the gradient slides slowly to and fro
            self.shift += self.way
            if self.shift >= self.extra or self.shift <= 0:
                self.way = -self.way
            self.coords("wall", -self.shift, 0)
        phase = self.step % 75                               # every 3 seconds the next line slides in
        if phase == 0:
            self.line = (self.line + 1) % len(self.LINES)
            self.itemconfigure("line", text=self.LINES[self.line])
        if phase <= 8:
            left = (1 - phase / 8) ** 2
            self.coords("line", 66 * self.s + 46 * self.s * left, self.line_y)
            self.itemconfigure("line", fill="#%02x%02x%02x" % art.mix(("#e4f0e8", "#1d6048"), left))


# ==================================================================== 1. check a document
class CheckPage(Page):
    VIEWS = ["Side by side", "All matches", "How it was found"]

    def __init__(self, app):
        super().__init__(app, "Check a document", "Find copied text and see both files side by side.",
                         "Check for copying", "Checking...")
        row = self.cards(3)
        self.file_card(row, 0, "document", "page", "Document", "The work you want to check.", "Choose file")
        self.file_card(row, 1, "sources", "pages", "Compare with", "Old work, notes, articles.", "Add files",
                       many=True)
        self.file_card(row, 2, "sheet", "question", "Question sheet", "Optional. Its text is not counted.",
                       "Add file", many=True)
        self.action_row()
        box = self.settings()
        self.k = self.option(box, 0, "Shortest match", "Same words in a row that count as copied. "
                             "5 for essays, 8 for code.", lambda cell: menu(cell, K_VALUES, "5"))
        self.filler = self.option(
            box, 1, "Small words", "Adding a, the, is or of no longer hides copying.",
            lambda cell: ctk.CTkSwitch(cell, text="Ignore small words", font=font(14), text_color=TEXT,
                                       progress_color=GREEN, height=34))
        self.engine = self.option(box, 2, "Algorithm", "Auto is fastest. The result is always the same.",
                                  lambda cell: menu(cell, CHOICES, AUTO))

    def sample(self):
        files = self.app.files
        files.set("document", [DATA / "submission.txt"])
        files.set("sources", sorted((DATA / "sources").iterdir()))
        files.set("sheet", [DATA / "question_sheet.txt"])
        self.k.set("5")
        self.run()

    def run(self):
        files = self.app.files
        document, sources, sheet = files.get("document"), files.get("sources"), files.get("sheet")
        if not document:
            return self.say("Choose the document first.")
        if not sources:
            return self.say("Add at least one file to compare with.")
        k, drop, engine = int(self.k.get()), bool(self.filler.get()), self.engine.get()

        def work():
            others = loaded(sources, drop)
            return check_document(load_document(document[0], drop), others, k, engine, loaded(sheet, drop)), others
        self.start(work, lambda answer: self.show(*answer))

    def show(self, result, sources):
        self.checked, self.others = result, sources
        share = result.copied_percent
        colour = RED if share >= 25 else "#c77700" if share >= 10 else "#2a7d5b"
        top = ctk.CTkFrame(self.result, fg_color="transparent")
        top.pack(fill="x", padx=24, pady=(14, 8))
        holder = ctk.CTkLabel(top, text=f"{share:.0f}%", font=font(23, True), text_color=TEXT, compound="center",
                              image=ctk.CTkImage(art.ring(276, share / 100, colour, "#d3dfd7"), size=(92, 92)))
        holder.pack(side="left")
        words = ctk.CTkFrame(top, fg_color="transparent")
        words.pack(side="left", padx=18)
        title = {"High": "Most of it is copied", "Moderate": "A large part is copied",
                 "Some": "Some parts are copied", "Low": "Little or nothing is copied"}[result.verdict]
        text(words, title, font=title_font(25), height=34).pack(fill="x")
        detail = f"{result.copied_words:,} of {result.submission.size:,} words match ({share:.1f}%)." + \
                 (f" {result.cited_words:,} of them are quoted or cited." if result.cited_words else "")
        text(words, result.note or detail, 15, colour=MUTED).pack(fill="x", pady=(2, 0))
        plain_button(top, "Save web page", lambda: self.save(export_html, ".html"), width=130).pack(side="right")
        plain_button(top, "Save PDF", lambda: self.save(export_pdf, ".pdf"), width=100).pack(side="right", padx=8)
        self.view = tabs(self.result, self.VIEWS, self.open_view)
        self.view.pack(anchor="w", padx=24)
        self.area = ctk.CTkFrame(self.result, fg_color="transparent")
        self.area.pack(fill="both", expand=True, padx=24, pady=(10, 16))
        self.open_view(self.VIEWS[0])

    def open_view(self, name, match=None):
        clear(self.area)
        self.view.set(name)
        if name == self.VIEWS[0]:
            self.compare = CompareView(self.area, self, self.checked, self.others)
            self.compare.pack(fill="both", expand=True)
            if match is not None:
                self.compare.show(match)
        elif name == self.VIEWS[1]:
            self.matches(self.checked)
        else:
            self.method(self.checked)

    def matches(self, result):
        """A list of cards; each one opens its match side by side."""
        rows, colours = scroll_area(self.area), colour_map(result)
        rows.pack(fill="both", expand=True)
        if not result.passages:
            text(rows, "No matching text was found.", 17, True).pack(pady=20)
        for n, p in enumerate(result.passages[:200]):
            card = ctk.CTkFrame(rows, fg_color=CARD, corner_radius=12)
            card.pack(fill="x", padx=(0, 8), pady=5)
            head = ctk.CTkFrame(card, fg_color="transparent")
            head.pack(fill="x", padx=16, pady=(12, 2))
            ctk.CTkFrame(head, width=14, height=14, corner_radius=4, fg_color=colours[p.sources[0][0]]).pack(side="left")
            where = "  and  ".join(f"{short(file, 34)}, {place}" for file, place in p.sources)
            text(head, where + ("   (quoted or cited)" if p.cited else ""), 15, True).pack(side="left", padx=10)
            plain_button(head, "See both files", lambda n=n: self.open_view(self.VIEWS[0], n), width=120,
                         height=32).pack(side="right")
            words = " ".join(p.text.split())
            line = text(card, words if len(words) < 400 else words[:400] + " \u2026", 15, colour=MUTED)
            line.pack(fill="x", padx=16, pady=(2, 14))
            fit_width(line, card)

    def method(self, result):
        auto = result.algorithm == AUTO
        exact = [f"{name} ({count})" for name, count in result.routing.items() if name != CHOICES[-1]]
        steps = [("Cut", f"The document became pieces of {result.k} words."),
                 ("Search", "Rabin-Karp hashed all pieces and read every file once." if auto or
                  result.algorithm == CHOICES[-1] else f"{result.algorithm} searched every piece, one by one."),
                 ("Locate", ("Exact places found by " + ", ".join(exact) + ".") if auto and exact
                  else "The exact place of each match was found."),
                 ("Total", f"{result.comparisons:,} comparisons, {result.hash_updates:,} hash steps, "
                           f"{result.time_ms:.1f} ms.")]
        row = ctk.CTkFrame(self.area, fg_color="transparent")
        row.pack(fill="x")
        for i, (title, words) in enumerate(steps):
            row.grid_columnconfigure(i, weight=1, uniform="step")
            card = ctk.CTkFrame(row, fg_color=CARD, corner_radius=12)
            card.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0 if i == 3 else 6))
            text(card, f"{i + 1}. {title}", 17, True).pack(fill="x", padx=16, pady=(12, 0))
            line = text(card, words, 14, colour=MUTED)
            line.pack(fill="x", padx=16, pady=(2, 12))
            fit_width(line, card, 36)
        numbers = reading_box(self.area, summary_text(result), mono(13), corner_radius=12)
        numbers.configure(state="disabled", wrap="none")
        numbers.pack(fill="both", expand=True, pady=(12, 0))

    def save(self, exporter, extension):
        path = filedialog.asksaveasfilename(defaultextension=extension, initialfile="copy_report" + extension)
        if path:
            try:
                exporter(self.checked, path)
                self.banner.say(f"Saved {Path(path).name}")
            except OSError as error:
                self.banner.say(f"Could not save: {error}")


# ==================================================================== 2. check a class
class ClassPage(Page):
    TITLE = "Check a class", "Find students who share the same work."

    def __init__(self, app):
        super().__init__(app, *self.TITLE, "Compare everyone", "Comparing...")
        row = self.cards(2)
        self.file_card(row, 0, "class", "people", "Class folder", "One file for each student.", "Choose folder",
                       folder=True)
        card = ctk.CTkFrame(row, fg_color=CARD, corner_radius=14)
        card.grid(row=0, column=1, sticky="nsew", padx=8, pady=6)
        picture(card, "pages", 44).pack(anchor="w", padx=24, pady=(28, 14))
        text(card, "How much is too much?", 19, True).pack(fill="x", padx=24)
        self.flag_label = text(card, "Show pairs that share 40% or more.", 14, colour=MUTED)
        self.flag_label.pack(fill="x", padx=24, pady=(4, 24))
        self.flag = ctk.CTkSlider(card, from_=10, to=90, number_of_steps=16, progress_color=GREEN, fg_color=SOFT,
                                  button_color=GREEN, button_hover_color="#0c2b23", height=20,
                                  command=lambda v: self.flag_label.configure(
                                      text=f"Show pairs that share {v:.0f}% or more."))
        self.flag.set(40)
        self.flag.pack(fill="x", padx=16)
        self.action_row()
        self.k = self.option(self.settings(), 0, "Shortest match", "Same words or code symbols in a row that count "
                             "as shared. 8 for code, 5 for essays.", lambda cell: menu(cell, K_VALUES, "8"))
        self.to_pairs = self.banner.button("Back to the class", self.show_pairs, 160)

    def sample(self):
        self.app.files.set("class", [DATA / "class"])
        self.run()

    def run(self):
        folder = self.app.files.get("class")
        if not folder:
            return self.say("Choose the class folder first.")
        k, flag = int(self.k.get()), self.flag.get()

        def work():
            paths, skipped = [], []
            for path in folder_files(folder[0]):
                try:                                       # one bad file must not stop the check
                    load_document(path)
                    paths.append(path)
                except Exception as error:
                    skipped.append(f"{path.name}: {error}")
            if len(paths) < 2:
                raise ValueError("The folder needs at least two readable files.")
            documents = loaded(paths)
            return class_matrix(documents, k, flag), documents, flag, k, skipped
        self.start(work, self.show)

    def show_setup(self):
        self.banner.rename(*self.TITLE)
        super().show_setup()

    def show(self, answer):
        self.answer = answer
        self.show_pairs()

    def show_pairs(self):
        result, documents, flag, _, skipped = self.answer
        clear(self.result)
        self.banner.rename(*self.TITLE)
        self.banner.show(self.to_setup)
        n = len(documents)
        self.all_pairs = sorted(((max(result.percent[i][j], result.percent[j][i]), i, j)
                                 for i in range(n) for j in range(i + 1, n)), reverse=True)
        marked = [p for p in self.all_pairs if p[0] >= flag]
        many = "1 pair shares" if len(marked) == 1 else f"{len(marked)} pairs share"
        top = ctk.CTkFrame(self.result, fg_color="transparent")
        top.pack(fill="x", padx=24, pady=(16, 8))
        text(top, f"{many} {flag:.0f}% or more" if marked else f"No pair shares {flag:.0f}% or more",
             font=title_font(25), height=34).pack(side="left")
        self.view = tabs(top, ["Pairs", "Full table"], self.open_view)
        self.view.pack(side="right")
        text(self.result, f"{n} students, {len(self.all_pairs)} pairs compared."
             + (f" {len(skipped)} file(s) could not be read." if skipped else ""), 15, colour=MUTED).pack(
                 fill="x", padx=24)
        self.area = ctk.CTkFrame(self.result, fg_color="transparent")
        self.area.pack(fill="both", expand=True, padx=20, pady=(10, 14))
        self.marked = marked or self.all_pairs[:3]
        self.open_view("Pairs")

    def open_view(self, name):
        clear(self.area)
        (self.pair_cards if name == "Pairs" else self.table)()

    def pair_cards(self):
        result, documents, flag, _, _ = self.answer
        rows = scroll_area(self.area)
        rows.pack(fill="both", expand=True)
        for value, i, j in self.marked[:60]:
            card = ctk.CTkFrame(rows, fg_color=CARD, corner_radius=14)
            card.pack(fill="x", padx=4, pady=6)
            colour = RED if value >= flag else "#2a7d5b"
            ctk.CTkLabel(card, text=f"{value:.0f}%", font=font(18, True), text_color=TEXT, compound="center",
                         image=ctk.CTkImage(art.ring(228, value / 100, colour), size=(76, 76))).pack(
                             side="left", padx=18, pady=14)
            names = ctk.CTkFrame(card, fg_color="transparent")
            names.pack(side="left", fill="x", expand=True)
            text(names, f"{short(result.names[i], 32)}   and   {short(result.names[j], 32)}", 18, True).pack(fill="x")
            text(names, "share the same work" if value >= flag else "below your limit", 14, colour=MUTED).pack(fill="x")
            main_button(card, "See both files", lambda a=i, b=j: self.open_pair(a, b), width=150, height=42,
                        font=font(15, True)).pack(side="right", padx=18)

    def open_pair(self, i, j):
        """The two files of a pair, side by side."""
        result, documents, _, k, _ = self.answer
        if result.percent[j][i] > result.percent[i][j]:
            i, j = j, i
        first, second = documents[i], documents[j]

        def done(checked):
            clear(self.result)
            self.banner.rename(f"{short(first.name, 30)}  and  {short(second.name, 30)}",
                               f"{result.percent[i][j]:.0f}% shared. {checked.copied_words:,} of "
                               f"{first.size:,} words of {first.name} are also in {second.name}.")
            self.banner.show(self.to_pairs)
            self.compare = CompareView(self.result, self, checked, [second])
            self.compare.pack(fill="both", expand=True, padx=24, pady=(14, 16))
        self.in_background(lambda: check_document(first, [second], k), done, self.banner.say)

    def table(self):
        result, _, flag, _, _ = self.answer
        s = scale_of(self)                                       # a plain canvas needs real pixels
        card = ctk.CTkFrame(self.area, fg_color=CARD, corner_radius=14)
        card.pack(fill="both", expand=True, padx=4)
        text(card, "Click a box to see both files. A number shows how much of the student on the left is also in "
             "the student on top.", 14, colour=MUTED).pack(fill="x", padx=18, pady=(12, 6))
        holder = tk.Frame(card, bg=CARD)
        holder.pack(fill="both", expand=True, padx=int(16 * s), pady=(0, int(14 * s)))
        canvas = tk.Canvas(holder, bg=CARD, highlightthickness=0)
        across = ctk.CTkScrollbar(holder, orientation="horizontal", command=canvas.xview, button_color="#c1d1c7")
        down = ctk.CTkScrollbar(holder, command=canvas.yview, button_color="#c1d1c7")
        canvas.configure(xscrollcommand=across.set, yscrollcommand=down.set)
        n, h, left, top = len(result.names), 46 * s, 130 * s, 34 * s
        w = max(96 * s, min(170 * s, (self.area.winfo_width() - left - 70 * s) / n))
        small, bold = (FAMILY, -int(14 * s)), (FAMILY, -int(15 * s), "bold")
        for i, name in enumerate(result.names):
            label = short(Path(name).stem, 15)
            canvas.create_text(left - 12 * s, top + (i + 0.5) * h, text=label, anchor="e", font=small, fill=TEXT)
            canvas.create_text(left + (i + 0.5) * w, top / 2, text=label, font=small, fill=TEXT)
            for j in range(n):
                v, x, y = result.percent[i][j], left + j * w, top + i * h
                over = i != j and v >= flag
                shade = "#eef3ef" if i == j else RED if over else "#%02x%02x%02x" % art.mix(("#f8fbf9", "#f0c8c0"), v / 60)
                box = canvas.create_rectangle(x + 2 * s, y + 2 * s, x + w - 2 * s, y + h - 2 * s, fill=shade, outline="")
                if i != j:
                    label = canvas.create_text(x + w / 2, y + h / 2, text=f"{v:.0f}%", font=bold if over else small,
                                               fill="white" if over else TEXT)
                    for item in (box, label):
                        canvas.tag_bind(item, "<Button-1>", lambda event, a=i, b=j: self.open_pair(a, b))
                        canvas.tag_bind(item, "<Enter>", lambda event: canvas.configure(cursor="hand2"))
                        canvas.tag_bind(item, "<Leave>", lambda event: canvas.configure(cursor=""))
        canvas.configure(scrollregion=(0, 0, left + n * w + 4, top + n * h + 4))
        self.update_idletasks()
        if top + n * h > holder.winfo_height():                  # scroll bars only when they are needed
            down.pack(side="right", fill="y")
        if left + n * w > holder.winfo_width():
            across.pack(side="bottom", fill="x")
        canvas.pack(fill="both", expand=True)


# ==================================================================== 3. search my notes
class SearchPage(Page):
    def __init__(self, app):
        super().__init__(app, "Search my notes", "Find a phrase in every file. Click a result to open it there.",
                         "Search", "Searching...")
        self.setup.pack_forget()                     # this page keeps its search bar above the results
        self.keys = set()
        bar = ctk.CTkFrame(self, fg_color=CARD, corner_radius=14)
        bar.pack(fill="x", padx=24, pady=(16, 6))
        self.folder = plain_button(bar, "Choose folder", self.choose, width=190, height=46)
        self.folder.pack(side="left", padx=(12, 8), pady=12)
        self.run_button = main_button(bar, "Search", self.run, width=130, height=46)
        self.run_button.pack(side="right", padx=12)
        self.phrase = ctk.CTkEntry(bar, height=46, font=font(17), border_width=1, border_color=LINE, corner_radius=8,
                                   fg_color="#f6faf7", text_color=TEXT, placeholder_text="What are you looking for?")
        self.phrase.pack(side="left", fill="x", expand=True)
        self.phrase.bind("<Return>", lambda event: self.run())
        under = ctk.CTkFrame(self, fg_color="transparent")
        under.pack(fill="x", padx=24)
        self.message = text(under, "", 15, True, RED)
        self.message.pack(side="left", padx=4)
        self.try_button = plain_button(under, "Try with sample files", self.sample, fg_color="transparent", width=170)
        self.try_button.pack(side="right")
        self.engine = menu(under, CHOICES[:-1], AUTO, width=170, height=30, fg_color=PAGE)
        self.engine.pack(side="right", padx=8)
        text(under, "Algorithm", 14, colour=MUTED).pack(side="right")
        self.result.pack(fill="both", expand=True)
        app.files.listeners.append(lambda key: key == "notes" and self.name_folder())

    def show_setup(self):
        pass                                         # there is only one state

    def show_result(self):
        pass

    def choose(self):
        folder = filedialog.askdirectory()
        if folder:
            self.app.files.set("notes", [folder])

    def name_folder(self):
        folder = self.app.files.get("notes")
        self.folder.configure(text="Folder: " + short(Path(folder[0]).name, 16) if folder else "Choose folder")

    def sample(self):
        self.app.files.set("notes", [DATA / "notes"])
        self.phrase.delete(0, "end")
        self.phrase.insert(0, "failure function")
        self.run()

    def run(self):
        folder, phrase, engine = self.app.files.get("notes"), self.phrase.get().strip(), self.engine.get()
        if not folder:
            return self.say("Choose your notes folder first.")
        if not phrase:
            return self.say("Type a word or phrase.")

        def work():
            library, skipped = load_library(folder_files(folder[0]))
            report = search_library(library, phrase, engine)
            report.skipped, self.library = skipped, library
            return report
        self.start(work, self.show)

    def show(self, report):
        hits, files = report.hits, {}
        for hit in hits:
            files.setdefault(hit.path, []).append(hit)
        head = ctk.CTkFrame(self.result, fg_color="transparent")
        head.pack(fill="x", padx=28, pady=(4, 6))
        text(head, f"{len(hits):,} result{'s' * (len(hits) != 1)} in {len(files)} file{'s' * (len(files) != 1)}"
             if hits else "Nothing found", font=title_font(23), height=32).pack(side="left")
        share = 100 * report.comparisons / max(1, report.characters)
        text(head, f"{report.algorithm}: {report.comparisons:,} comparisons for {report.characters:,} letters "
             f"({share:.0f}%), {report.time_ms:.1f} ms", 13, colour=MUTED).pack(side="right")
        rows = scroll_area(self.result)
        rows.pack(fill="both", expand=True, padx=18, pady=(0, 12))
        if not hits:
            text(rows, "Try fewer words, or check the spelling.", 16, colour=MUTED).pack(anchor="w", padx=8)
        shown = 0
        for path, group in files.items():
            if shown >= 150:
                text(rows, f"+ {len(hits) - shown:,} more results", 15, True, MUTED).pack(anchor="w", padx=8, pady=8)
                break
            card = ctk.CTkFrame(rows, fg_color=CARD, corner_radius=14)
            card.pack(fill="x", padx=4, pady=6)
            top = ctk.CTkFrame(card, fg_color="transparent")
            top.pack(fill="x", padx=16, pady=(12, 0))
            text(top, short(path.name, 60), 17, True).pack(side="left")
            text(top, f"{len(group)} result{'s' * (len(group) != 1)}", 14, colour=MUTED).pack(side="right")
            group = group[:150 - shown]
            shown += len(group)
            self.lines(card, group)
        for problem in report.skipped[:20]:
            text(rows, "Not read:  " + short(problem, 110), 14, colour=MUTED).pack(anchor="w", padx=8)

    def lines(self, card, group):
        """One line for every hit: page number and the words around it."""
        for hit in group:
            row = ctk.CTkFrame(card, fg_color="transparent", corner_radius=8, height=36)
            row.pack(fill="x", padx=8, pady=1)
            where = "" if hit.where == "document" else hit.where
            page = text(row, where, 14, True, GREEN, width=76)
            page.pack(side="left", padx=(8, 6), pady=5)
            line = tk.Text(row, height=1, bd=0, highlightthickness=0, bg=CARD, fg=TEXT, wrap="none", cursor="hand2",
                           font=(FAMILY, -round(15 * scale_of(card))))
            line.insert("end", "\u2026" + hit.before)
            line.insert("end", hit.match, "hit")
            line.insert("end", hit.after + "\u2026")
            line.tag_config("hit", background=MARKER)
            line.configure(state="disabled")
            line.pack(side="left", fill="x", expand=True, padx=(0, 10))
            for widget in (row, page, line):
                widget.bind("<Button-1>", lambda event, h=hit: self.open_hit(h) or "break")
                widget.bind("<Enter>", lambda event, r=row, t=line: (r.configure(fg_color=SOFT), t.configure(bg=SOFT)))
                widget.bind("<Leave>", lambda event, r=row, t=line: (r.configure(fg_color="transparent"),
                                                                    t.configure(bg=CARD)))
        row.pack_configure(pady=(1, 12))

    def open_hit(self, hit):
        pages = [(label, words) for path, label, words in self.library if path == hit.path]
        self.open_file(lambda: open_at(hit, pages), short(hit.file, 40), lambda: ReadingWindow(self.app, hit))


class ReadingWindow(ctk.CTkToplevel):
    """The text of one file, scrolled to the found words.  Used for .txt and code files, and
    for other files when no installed program can open them at the right place."""

    def __init__(self, app, hit):
        super().__init__(app, fg_color=PAGE)
        self.title(hit.file)
        self.geometry("900x640")
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(14, 8))
        plain_button(head, "Open file", lambda: open_plain(hit.path), width=110).pack(side="right")
        text(head, short(hit.file, 60), font=title_font(20), height=28).pack(side="left")
        box = reading_box(self, corner_radius=12)
        box.pack(fill="both", expand=True, padx=18, pady=(0, 18))
        box.tag_config("page", foreground=GREEN, underline=True)
        box.tag_config("other", background="#fff0b3")
        box.tag_config("found", background="#ff9f1c")
        phrase = re.compile(r"\s+".join(map(re.escape, hit.match.split())), re.IGNORECASE)
        place = None
        for label, words in read_pages(hit.path):
            if label:
                box.insert("end", f"\n{label}\n", "page")
            start = box.index("end-1c")
            box.insert("end", words + "\n")
            for nth, match in enumerate(phrase.finditer(words), 1):
                first, last = f"{start}+{match.start()}c", f"{start}+{match.end()}c"
                here = (label or "document") == hit.where and nth == hit.nth
                box.tag_add("found" if here else "other", first, last)
                place = box.index(first) if here else place
        box.configure(state="disabled")
        self.box, self.place = box, place

        def reveal():
            self.lift()
            self.focus_force()
            if place:
                line = int(place.split(".")[0])
                box.see(f"{max(1, line - 6)}.0")
                box.see(place)
        self.after(250, reveal)


# ==================================================================== 4. compare algorithms
class RacePage(Page):
    DOCUMENT, PHRASE = "Whole document", "One phrase"

    def __init__(self, app):
        super().__init__(app, "Compare algorithms", "The same task with every algorithm: work, time, memory, growth.",
                         "Start the race", "Racing...")
        top = ctk.CTkFrame(self.sheet, fg_color="transparent")
        top.pack(fill="x", padx=8, pady=(0, 4))
        self.mode = tabs(top, [self.DOCUMENT, self.PHRASE], self.change_mode)
        self.mode.pack(side="left")
        self.mode_line = text(top, "", 15, colour=MUTED)
        self.mode_line.pack(side="left", padx=14)
        row = self.cards(2)
        self.file_card(row, 0, "document", "page", "Document", "The text used in the race.", "Choose file")
        self.sources = self.file_card(row, 1, "sources", "pages", "Compare with", "Small files are quicker.",
                                      "Add files", many=True)
        self.phrase_card = ctk.CTkFrame(row, fg_color=CARD, corner_radius=14)
        picture(self.phrase_card, "search", 44).pack(anchor="w", padx=24, pady=(28, 14))
        text(self.phrase_card, "Phrase", 19, True).pack(fill="x", padx=24)
        text(self.phrase_card, "Longer phrases help Boyer-Moore.", 14, colour=MUTED).pack(fill="x", padx=24, pady=(4, 16))
        self.phrase = ctk.CTkEntry(self.phrase_card, height=46, font=font(15), border_width=1, border_color=LINE,
                                   fg_color="#f6faf7", text_color=TEXT, placeholder_text="type a phrase")
        self.phrase.pack(fill="x", padx=24)
        self.action_row()
        self.change_mode(self.DOCUMENT)

    def change_mode(self, mode):
        whole = mode == self.DOCUMENT
        old, new = (self.phrase_card, self.sources) if whole else (self.sources, self.phrase_card)
        old.grid_forget()
        new.grid(row=0, column=1, sticky="nsew", padx=8, pady=6)
        self.mode_line.configure(text="The full copy check: hundreds of small searches." if whole
                                 else "One single search in the text.")

    def sample(self):
        files = self.app.files
        files.set("document", [DATA / "submission.txt"])
        files.set("sources", sorted((DATA / "sources").iterdir()))
        files.set("sheet", [DATA / "question_sheet.txt"])
        if self.mode.get() == self.PHRASE and not self.phrase.get():
            self.phrase.insert(0, "can skip large parts of text after mismatch")
        self.run()

    def run(self):
        files = self.app.files
        document, sources, sheet = files.get("document"), files.get("sources"), files.get("sheet")
        if not document:
            return self.say("Choose a document first.")
        if self.mode.get() == self.PHRASE:
            phrase = " ".join(self.phrase.get().lower().split())
            if not phrase:
                return self.say("Type a phrase first.")

            def work():
                words = " ".join(load_document(document[0]).text.lower().split())
                return race_phrase(words, phrase), growth_phrase(words, phrase), "letters", len(words)
        else:
            if not sources:
                return self.say("Add at least one file.")
            k = int(self.app.pages["check"].k.get())

            def work():
                data = load_document(document[0]), loaded(sources), k, loaded(sheet)
                return race_check(*data), growth_check(*data), "words", data[0].size
        self.start(work, self.show)

    @staticmethod
    def effort(row):
        return row["comparisons"] + row["hash_updates"]

    def show(self, answer):
        self.rows, (self.sizes, self.lines), self.unit, full = answer
        self.shortened = self.sizes[0] < full
        least = min(self.rows, key=self.effort)
        naive = [r for r in self.rows if r["algorithm"] == "Naive"][0]
        times = self.effort(naive) / max(1, self.effort(least))
        top = ctk.CTkFrame(self.result, fg_color="transparent")
        top.pack(fill="x", padx=24, pady=(14, 6))
        words = ctk.CTkFrame(top, fg_color="transparent")
        words.pack(side="left")
        winner = SHORT.get(least["algorithm"], least["algorithm"])
        text(words, f"{winner} did the least work" + (f", {times:,.0f} times less than Naive" if times >= 1.5 else ""),
             font=title_font(23), height=32).pack(fill="x")
        same = len({r["found"] for r in self.rows}) == 1
        text(words, "All of them found the same answer. Click a graph to make it big." if same
             else "Warning: the answers are not the same.", 15, colour=MUTED if same else RED).pack(fill="x")
        self.view = tabs(top, ["Graphs", "Numbers and theory"], self.open_view)
        self.view.pack(side="right")
        self.area = ctk.CTkFrame(self.result, fg_color="transparent")
        self.area.pack(fill="both", expand=True, padx=18, pady=(2, 12))
        self.open_view("Graphs")

    def open_view(self, name):
        clear(self.area)
        (self.graphs if name == "Graphs" else self.numbers)()

    # ---- graphs
    GRAPHS = [
        ("Work done", "How many steps each algorithm needed. One step is one comparison or one hash calculation.",
         "A short column is better: less work for the same answer."),
        ("Time taken", "How long each algorithm really took on this computer, in milliseconds.",
         "A short column is better. Python adds its own cost, so less work is not always less time."),
        ("Extra memory", "How many letters, words or table entries an algorithm must remember while it searches.",
         "A short column is better. Auto and Multi RK remember every piece: they use memory to save work."),
        ("Growth", "What happens to the work when the text gets longer. Every file is made 2, 3 and 4 times longer "
                   "and the race is run again.",
         "A line that bends up becomes very slow on big files. A flat line stays fast."),
    ]

    def graph(self, parent, number, big=False):
        def values(key):
            return [(r["algorithm"], key(r)) for r in self.rows]
        title = "" if big else self.GRAPHS[number][0]
        if number == 0:
            return ColumnGraph(parent, title, values(self.effort), "steps", "Steps", big=big)
        if number == 1:
            return ColumnGraph(parent, title, values(lambda r: r["time_ms"]), "ms", "Milliseconds", 2, big)
        if number == 2:
            return ColumnGraph(parent, title, values(lambda r: r["memory"]), "items", "Items remembered", big=big)
        where = "document" if self.unit == "words" else "text"
        return LineGraph(parent, title, self.sizes, self.lines, self.unit,
                         f"Length of the {where} ({self.unit})", "Steps", big)

    def graphs(self):
        area = self.area
        area.grid_columnconfigure((0, 1), weight=1, uniform="graph")
        area.grid_rowconfigure((0, 1), weight=1, uniform="graph")
        for n in range(4):
            card = ctk.CTkFrame(area, fg_color=CARD, corner_radius=14)
            card.grid(row=n // 2, column=n % 2, sticky="nsew", padx=6, pady=6)
            graph = self.graph(card, n)
            graph.pack(fill="both", expand=True, padx=round(12 * graph.s), pady=round(10 * graph.s))
            graph.configure(cursor="hand2")
            graph.bind("<Button-1>", lambda event, n=n: BigGraph(self, n))

    # ---- numbers and theory
    GRADES = {"best": ("#cdebd6", "#0f4d2c"), "good": ("#e3f1d2", "#3c5212"), "fair": ("#ffeebb", "#6b4e00"),
              "bad": ("#f8d3cc", "#8c1d14"), "none": (SOFT, MUTED)}

    @classmethod
    def grade(cls, words):
        if words.startswith("O(1)") or "n/m" in words or "sub" in words:
            return cls.GRADES["best"]
        if "nm" in words:
            return cls.GRADES["bad"]
        if words == "\u0398(um)":
            return cls.GRADES["fair"]
        return cls.GRADES["good" if "\u0398" in words else "none"]

    def numbers(self):
        rows = scroll_area(self.area)
        rows.pack(fill="both", expand=True)
        sizes = (230, 80, 90, 70, 105, 110, 95, 90)
        heads = ("", "Steps", "Time", "Items", "Best", "Average", "Worst", "Memory")

        def place(parent, words):
            for c, (widget, wide) in enumerate(zip(words, sizes)):
                parent.grid_columnconfigure(c, weight=sizes[c], uniform="table")
                widget.grid(row=0, column=c, sticky="ew", padx=5, pady=7)
        head = ctk.CTkFrame(rows, fg_color="transparent")
        head.pack(fill="x", padx=(6, 14))
        place(head, [text(head, h, 14, True, MUTED, width=sizes[i])
                     for i, h in enumerate(heads)])
        for row in self.rows:
            name = row["algorithm"]
            card = ctk.CTkFrame(rows, fg_color=CARD, corner_radius=12)
            card.pack(fill="x", padx=(6, 14), pady=4)
            label = ctk.CTkFrame(card, fg_color="transparent", width=sizes[0])
            ctk.CTkFrame(label, width=12, height=36, corner_radius=4, fg_color=COLOURS[name]).pack(
                side="left", padx=(8, 10), pady=4)
            both = ctk.CTkFrame(label, fg_color="transparent")
            both.pack(side="left")
            text(both, SHORT.get(name, name), 16, True).pack(fill="x")
            text(both, IDEAS[name], 13, colour=MUTED).pack(fill="x")
            cells = [label] + [text(card, words, 15, True, width=sizes[i]) for i, words in enumerate(
                (f"{self.effort(row):,}", f"{row['time_ms']:.2f} ms", f"{row['memory']:,}"), 1)]
            for i, key in enumerate(("best", "average", "worst", "space"), 4):
                words = THEORY[name][key].replace("Theta", "\u0398").replace(" on text", "").replace(
                    "depends on engine", "depends")
                back, ink = self.grade(words)
                cells.append(ctk.CTkLabel(card, text=words, fg_color=back, text_color=ink, corner_radius=7,
                                          height=32, width=sizes[i], font=font(14, True)))
            place(card, cells)
        key = ctk.CTkFrame(rows, fg_color="transparent")
        key.pack(fill="x", padx=10, pady=(8, 0))
        for grade, words in (("best", "very good"), ("good", "grows slowly"), ("fair", "uses more memory"),
                             ("bad", "slow in the worst case")):
            ctk.CTkFrame(key, width=16, height=16, corner_radius=4, fg_color=self.GRADES[grade][0]).pack(side="left")
            text(key, words, 14, colour=MUTED).pack(side="left", padx=(6, 18))
        text(rows, "n = text length     m = pattern length     u = number of patterns", 14, colour=MUTED).pack(
            fill="x", padx=10, pady=(4, 6))


class BigGraph(ctk.CTkFrame):
    """One graph that fills the whole window.  Escape or the button closes it."""

    def __init__(self, race, number):
        super().__init__(race.app, fg_color=PAGE, corner_radius=0)
        self.race = race
        self.place(x=0, y=0, relwidth=1, relheight=1)
        race.app.bind("<Escape>", lambda event: self.close())
        race.app.bind("<Left>", lambda event: self.show(self.number - 1))
        race.app.bind("<Right>", lambda event: self.show(self.number + 1))
        self.show(number)

    def close(self):
        for key in ("<Escape>", "<Left>", "<Right>"):
            self.race.app.unbind(key)
        self.destroy()

    def show(self, number):
        clear(self)
        self.number = number % 4
        title, what, read = self.race.GRAPHS[self.number]
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=30, pady=(18, 4))
        main_button(head, "Close", self.close, width=100, height=42, font=font(15, True)).pack(side="right")
        plain_button(head, "Next  \u203a", lambda: self.show(self.number + 1), width=100, height=42).pack(side="right", padx=8)
        plain_button(head, "\u2039  Previous", lambda: self.show(self.number - 1), width=110, height=42).pack(side="right")
        text(head, title, font=title_font(30), height=42).pack(side="left")
        for words, bold in ((what, False), (read, True)):
            line = text(self, words, 16, bold, TEXT if bold else MUTED)
            line.pack(fill="x", padx=30)
            fit_width(line, self, 70)
        if self.number == 3:
            self.doubling()
        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16)
        card.pack(fill="both", expand=True, padx=26, pady=(12, 20))
        graph = self.race.graph(card, self.number, True)
        graph.pack(fill="both", expand=True, padx=round(14 * graph.s), pady=round(12 * graph.s))

    def doubling(self):
        """What the growth means in numbers: text twice as long, work ... times as much."""
        race = self.race
        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=16)
        card.pack(side="bottom", fill="x", padx=26, pady=(0, 20))
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(12, 0))
        text(row, "Text 2 times longer.\nWork becomes:", 15, True, height=44).grid(row=0, column=0, rowspan=2, padx=(0, 20))
        for i, (name, ys) in enumerate(race.lines.items(), 1):
            row.grid_columnconfigure(i, weight=1, uniform="times")
            times = ys[3] / ys[1] if ys[1] else 0
            back, ink = race.GRADES["best" if times < 2.6 else "fair" if times < 3.5 else "bad"]
            ctk.CTkLabel(row, text=f"\u00d7 {times:.1f}", font=font(18, True), fg_color=back, text_color=ink,
                         corner_radius=8, height=34).grid(row=0, column=i, sticky="ew", padx=5)
            text(row, SHORT.get(name, name), 14, colour=MUTED).grid(row=1, column=i)
        rule = "\u00d7 2 is linear, \u0398(n).   \u00d7 4 is quadratic, \u0398(n\u00b2)."
        if race.unit == "words":
            rule += "   Between them: one pass over the text, plus one more search for each copied part."
        if race.shortened:
            rule += "   (Big files: only the first part is used.)"
        line = text(card, rule, 14, colour=MUTED)
        line.pack(fill="x", padx=18, pady=(4, 12))
        fit_width(line, card)


# ==================================================================== window
class Rail(tk.Canvas):
    """The green bar on the left with one icon for every page."""
    WIDE, STEP = 104, 78

    def __init__(self, parent, items, command):
        self.s = scale_of(parent)
        super().__init__(parent, width=round(self.WIDE * self.s), highlightthickness=0, bg=art.BOARD[0], cursor="hand2")
        self.items, self.command, self.now, self.over = items, command, items[0][0], None
        size = round(27 * self.s)
        self.icons = {key: [ImageTk.PhotoImage(art.icon(icon, size, colour)) for colour in ("#cfe3d7", "#15231c")]
                      for key, _, icon in items}
        self.bind("<Configure>", lambda event: self.draw())
        self.bind("<Button-1>", lambda event: self.command(self.at(event.y)) if self.at(event.y) else None)
        self.bind("<Motion>", lambda event: self.hover(self.at(event.y)))
        self.bind("<Leave>", lambda event: self.hover(None))

    def at(self, y):
        n = int((y - 26 * self.s) // (self.STEP * self.s))
        return self.items[n][0] if 0 <= n < len(self.items) else None

    def hover(self, key):
        if key != self.over:
            self.over = key
            self.draw()

    def choose(self, key):
        self.now = key
        self.draw()

    def draw(self):
        s, w, h = self.s, self.winfo_width(), self.winfo_height()
        if h < 20:
            return
        self.delete("all")
        self.wall = ImageTk.PhotoImage(art.gradient(h, w, ("#0a241d", "#0f3b2f", "#1a6049"), 0).rotate(-90, expand=True))
        self.create_image(0, 0, image=self.wall, anchor="nw")
        for n, (key, words, _) in enumerate(self.items):
            y = 26 * s + n * self.STEP * s
            chosen = key == self.now
            if chosen or key == self.over:
                self.box(10 * s, y, w - 10 * s, y + 70 * s, 14 * s, MARKER if chosen else "#1c5a46")
            self.create_image(w / 2, y + 26 * s, image=self.icons[key][chosen])
            self.create_text(w / 2, y + 54 * s, text=words, fill=TEXT if chosen else "#dbeae1",
                             font=(FAMILY, -round(13 * s), "bold" if chosen else "normal"))

    def box(self, x1, y1, x2, y2, r, colour):
        for x in (x1, x2 - 2 * r):
            for y in (y1, y2 - 2 * r):
                self.create_oval(x, y, x + 2 * r, y + 2 * r, fill=colour, outline="")
        self.create_rectangle(x1 + r, y1, x2 - r, y2, fill=colour, outline="")
        self.create_rectangle(x1, y1 + r, x2, y2 - r, fill=colour, outline="")


class App(ctk.CTk):
    MENU = [("home", "Home", "home", HomePage), ("check", "Document", "page", CheckPage),
            ("class", "Class", "people", ClassPage), ("search", "Notes", "search", SearchPage),
            ("race", "Algorithms", "chart", RacePage)]

    def __init__(self):
        super().__init__(fg_color=PAGE)
        ctk.set_appearance_mode("light")
        self.title("TextLens")
        self.geometry("1240x720")
        self.minsize(1100, 660)
        self.files = Files()
        self.rail = Rail(self, [item[:3] for item in self.MENU], self.open)
        self.rail.pack(side="left", fill="y")
        self.body = ctk.CTkFrame(self, fg_color=PAGE, corner_radius=0)
        self.body.pack(side="left", fill="both", expand=True)
        self.pages = {key: page(self) for key, _, _, page in self.MENU}
        self.open("home")
        if WINDOWS:
            self.after(50, lambda: self.state("zoomed"))        # start in full size

    def open(self, key):
        self.rail.choose(key)
        for name, page in self.pages.items():
            if name != key:
                page.pack_forget()
        self.pages[key].pack(fill="both", expand=True)


if __name__ == "__main__":
    App().mainloop()
