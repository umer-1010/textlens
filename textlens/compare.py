"""SIDE BY SIDE: the checked document and a source next to each other, same text highlighted in both."""
import customtkinter as ctk

from .core import shared_items
from .opener import open_document
from .output_module import colour_map
from .widgets import CARD, MUTED, SOFT, font, main_button, menu, mono, plain_button, reading_box, short, text

NOW = "#ffb04a"            # the match that is being looked at


def runs(items):
    """{3, 4, 5, 9} -> [(3, 6), (9, 10)]"""
    found = []
    for i in sorted(items):
        if found and found[-1][1] == i:
            found[-1][1] = i + 1
        else:
            found.append([i, i + 1])
    return found


class CompareView(ctk.CTkFrame):
    def __init__(self, parent, page, result, sources):
        super().__init__(parent, fg_color="transparent")
        self.page, self.result = page, result
        self.sources = {d.name: d for d in sources}
        self.colours, self.now, self.source = colour_map(result), None, None
        self.grid_columnconfigure((0, 1), weight=1, uniform="half")
        self.grid_rowconfigure(1, weight=1)

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))
        count = len(result.passages)
        self.count = text(bar, "", 15, True)
        self.count.pack(side="left", padx=(6, 12))
        if count:
            plain_button(bar, "\u2039  Previous", lambda: self.show(self.now - 1), width=110).pack(side="left")
            main_button(bar, "Next match  \u203a", lambda: self.show(self.now + 1), width=140, height=36,
                        font=font(14, True), corner_radius=8).pack(side="left", padx=8)
            text(bar, "Click any coloured text to see it in both files.", 14, colour=MUTED).pack(side="left", padx=8)

        document = result.submission
        self.left = self.pane(0, document, lambda head: text(head, short(document.name, 34), 16, True))
        names = [s.name for s in result.sources]
        self.titles = {f"{short(s.name, 26)}  ({s.copied_words} words)" if s.copied_words
                       else f"{short(s.name, 26)}  (no match)": s.name for s in result.sources}

        def chooser(head):
            if len(names) == 1:
                return text(head, short(names[0], 34), 16, True)
            self.choice = menu(head, list(self.titles), list(self.titles)[0], width=250, font=font(14, True),
                               command=lambda title: self.choose(self.titles[title]))
            return self.choice
        self.right = self.pane(1, None, chooser)

        for name, colour in self.colours.items():
            self.left.tag_config(name, background=colour)
        for n, passage in enumerate(result.passages):
            self.paint(self.left, document, passage.start, passage.end, passage.sources[0][0], n)
        self.left.tag_config("now", background=NOW)
        self.left.configure(state="disabled")
        if count:
            self.show(0)
        else:
            self.count.configure(text="No matching text was found")
            self.choose(names[0])

    # ---- the two panes
    def pane(self, column, document, title):
        card = ctk.CTkFrame(self, fg_color=CARD, corner_radius=12)
        card.grid(row=1, column=column, sticky="nsew", padx=(0, 6) if column == 0 else (6, 0))
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=12, pady=(10, 4))
        plain_button(head, "Open file", lambda: self.open(column), width=96, height=34).pack(side="right")
        title(head).pack(side="left")
        ctk.CTkFrame(card, fg_color=SOFT, height=2).pack(fill="x", padx=12)
        box = reading_box(card)
        box.pack(fill="both", expand=True, padx=8, pady=(4, 8))
        if document:
            self.fill(box, document)
        return box

    @staticmethod
    def fill(box, document):
        box.configure(state="normal", font=mono(14) if document.kind == "code" else font(15))
        box.delete("1.0", "end")
        box.insert("1.0", document.text)

    def paint(self, box, document, start, end, tag, match=None):
        first, last = document.spans[start][0], document.spans[end - 1][1]
        place = f"1.0+{first}c", f"1.0+{last}c"
        box.tag_add(tag, *place)
        if match is not None:
            box.tag_add(f"match{match}", *place)
            box.tag_bind(f"match{match}", "<Button-1>", lambda event: self.show(match))
            box.tag_bind(f"match{match}", "<Enter>", lambda event: box.configure(cursor="hand2"))
            box.tag_bind(f"match{match}", "<Leave>", lambda event: box.configure(cursor=""))
        return place

    def choose(self, name):
        """Show another source on the right, at its first match."""
        for n, passage in enumerate(self.result.passages):
            if name in passage.places:
                return self.show(n, name)
        self.load(name)
        for box in (self.left, self.right):
            box.tag_remove("now", "1.0", "end")

    def load(self, name):
        if name == self.source:
            return
        self.source, document = name, self.sources[name]
        if hasattr(self, "choice"):
            self.choice.set([t for t, n in self.titles.items() if n == name][0])
        box = self.right
        self.fill(box, document)
        for tag in box.tag_names():
            if tag != "sel":
                box.tag_delete(tag)
        box.tag_config("same", background=self.colours[name])
        copied = {i for i, names in self.result.owner.items() if name in names}
        for start, end in runs(shared_items(self.result.submission, document, self.result.k, copied)):
            self.paint(box, document, start, end, "same")
        for n, passage in enumerate(self.result.passages):
            if name in passage.places:
                self.paint(box, document, *passage.places[name], "same", n)
        box.tag_config("now", background=NOW)
        box.configure(state="disabled")

    # ---- moving between matches
    def show(self, number, name=None):
        passages = self.result.passages
        self.now = number % len(passages)
        passage = passages[self.now]
        if name is None:
            name = self.source if self.source in passage.places else passage.sources[0][0]
        self.load(name)
        self.count.configure(text=f"Match {self.now + 1} of {len(passages)}"
                                  + ("  (quoted or cited)" if passage.cited else ""))
        self.mark(self.left, self.result.submission, passage.start, passage.end)
        self.mark(self.right, self.sources[name], *passage.places[name])

    def mark(self, box, document, start, end):
        box.tag_remove("now", "1.0", "end")
        first, last = self.paint(box, document, start, end, "now")
        box.tag_raise("now")

        def reveal():
            if box.winfo_exists():
                line = int(box.index(first).split(".")[0])
                box.see(f"{max(1, line - 3)}.0")
                box.see(last)
                box.see(first)
        reveal()
        self.after(80, reveal)                    # again, when the window has its final size

    def open(self, column):
        passage = self.result.passages[self.now] if self.now is not None else None
        if column == 0:
            document, place = self.result.submission, (passage.start, passage.end) if passage else (0, 0)
        else:
            document = self.sources[self.source]
            place = passage.places.get(self.source, (0, 0)) if passage else (0, 0)
        self.page.open_file(lambda: open_document(document, *place), short(document.name, 40))
