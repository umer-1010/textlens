"""CHARTS: column and line graphs drawn on a canvas, with exact values under the mouse.

Every algorithm keeps the same colour in every graph.
"""
import tkinter as tk

from .widgets import CARD, FAMILY, LINE, MUTED, TEXT, scale_of

COLOURS = {"Auto (router)": "#257de0", "Naive": "#f47230", "KMP": "#00b894", "Boyer-Moore": "#f2a600",
           "Rabin-Karp": "#ee7fac", "Multi-pattern Rabin-Karp": "#008a17"}
SHORT = {"Auto (router)": "Auto", "Multi-pattern Rabin-Karp": "Multi RK"}
GRID = "#e6ece8"


def compact(value, digits=0):
    """12345678 -> 12.3M, so that a label always fits above its column."""
    for size, letter in ((1e9, "B"), (1e6, "M")):
        if value >= size:
            return f"{value / size:.1f}{letter}"
    if value >= 100_000:
        return f"{value / 1000:.0f}K"
    return f"{value:,.{digits}f}"


def round_step(top, parts=5):
    """A clean distance between grid lines: 1, 2 or 5 times a power of ten."""
    power = 1 if top >= parts else 0.01
    while True:
        for factor in (1, 2, 5):
            if factor * power * parts >= top:
                return factor * power
        power *= 10


class Graph(tk.Canvas):
    """A plot with a name on both axes.  big=True is the version that fills the window."""

    def __init__(self, parent, title, across, up, big=False):
        super().__init__(parent, bg=CARD, highlightthickness=0, width=10, height=10)
        self.title, self.across, self.up, self.big = title, across, up, big
        self.s = scale_of(parent) * (1.25 if big else 1)           # a canvas needs real pixels
        self.bind("<Configure>", lambda event: self.redraw())
        self.bind("<Motion>", lambda event: self.hover(event.x, event.y))
        self.bind("<Leave>", lambda event: self.delete("tip"))

    def font(self, size, bold=False):
        return (FAMILY, -round(size * self.s), "bold" if bold else "normal")

    def write(self, x, y, words, size=12, bold=False, colour=TEXT, anchor="center", **options):
        return self.create_text(x, y, text=words, font=self.font(size, bold), fill=colour,
                                anchor=anchor, **options)

    def redraw(self):
        self.delete("all")
        s, self.w, self.h = self.s, self.winfo_width(), self.winfo_height()
        if self.w < 80 * s or self.h < 80 * s:
            return
        if self.title:
            self.write(8 * s, 14 * s, self.title, 16, True, anchor="w")
        self.top = (52 if self.title else 34) * s
        self.base = self.h - (56 if self.big else 50) * s
        self.plot()

    def axes(self, left, right, most):
        """Grid lines with numbers, and the names of the two axes."""
        s, value, step = self.s, 0, round_step(most)
        while value <= most:
            y = self.base - (self.base - self.top) * value / most
            self.create_line(left, y, right, y, fill=GRID if value else "#b7c7bd")
            self.write(left - 7 * s, y, compact(value, 0 if step >= 1 else 2), 11, colour=MUTED, anchor="e")
            value += step
        self.write(9 * s, (self.top + self.base) / 2, self.up, 12, True, MUTED, angle=90)
        self.write((left + right) / 2, self.h - 9 * s, self.across, 12, True, MUTED)

    def tip(self, x, y, lines):
        """A small box with exact values; lines = [(colour or None, words)]."""
        self.delete("tip")
        s, high = self.s, 18 * self.s
        items = [self.write(0, 0, words, 12, colour is None, anchor="w", tags="tip") for colour, words in lines]
        wide = max(self.bbox(i)[2] - self.bbox(i)[0] for i in items) + 32 * s
        tall = high * len(lines) + 8 * s
        x = min(max(2, x + 12 * s), self.w - wide - 2) if x + 12 * s + wide < self.w else max(2, x - wide - 12 * s)
        y = min(max(2, y - tall / 2), self.h - tall - 2)
        box = self.create_rectangle(x, y, x + wide, y + tall, fill=CARD, outline=LINE, tags="tip")
        self.tag_raise(box)
        for n, (item, (colour, _)) in enumerate(zip(items, lines)):
            middle = y + 4 * s + high * (n + 0.5)
            self.coords(item, x + (24 if colour else 10) * s, middle)
            self.tag_raise(item)
            if colour:
                self.create_rectangle(x + 9 * s, middle - 4 * s, x + 17 * s, middle + 4 * s, fill=colour,
                                      outline="", tags="tip")


class ColumnGraph(Graph):
    """One column for each algorithm; values = [(algorithm, number)]."""

    def __init__(self, parent, title, values, unit, up, digits=0, big=False):
        super().__init__(parent, title, "Algorithm", up, big)
        self.values, self.unit, self.digits = values, unit, digits

    def plot(self):
        s, n, base = self.s, len(self.values), self.base
        left, right = 62 * s, self.w - 8 * s
        self.slot, self.left = (right - left) / n, left
        most, least = max(v for _, v in self.values) or 1, min(v for _, v in self.values)
        self.axes(left, right, most)
        half = min((22 if self.big else 13) * s, self.slot * 0.35)
        for i, (name, value) in enumerate(self.values):
            middle, y = left + (i + 0.5) * self.slot, base - (base - self.top) * value / most
            if value:
                self.column(middle - half, min(y, base - 2 * s), middle + half, base, COLOURS[name])
            self.write(middle, min(y, base - 2 * s) - 9 * s, compact(value, self.digits), 12, value == least)
            words = SHORT.get(name, name)
            self.write(middle, base + 5 * s, words if self.slot > 74 * s else words.replace("-", "-\n"), 11, colour=TEXT,
                       anchor="n", justify="center")

    def column(self, x1, y1, x2, y2, colour):
        """Square at the bottom, rounded at the top."""
        r = min(4 * self.s, (y2 - y1) / 2)
        self.create_rectangle(x1, y1 + r, x2, y2, fill=colour, outline="")
        self.create_rectangle(x1 + r, y1, x2 - r, y1 + r + 1, fill=colour, outline="")
        for x in (x1, x2 - 2 * r):
            self.create_oval(x, y1, x + 2 * r, y1 + 2 * r, fill=colour, outline="")

    def hover(self, x, y):
        i = int((x - self.left) // self.slot)
        if not 0 <= i < len(self.values) or y < self.top - 24 * self.s:
            return self.delete("tip")
        name, value = self.values[i]
        self.tip(x, y, [(None, name), (COLOURS[name], f"{value:,.{self.digits}f} {self.unit}")])


class LineGraph(Graph):
    """Work against size; lines = {algorithm: [numbers]}."""

    def __init__(self, parent, title, sizes, lines, unit, across, up, big=False):
        super().__init__(parent, title, across, up, big)
        self.sizes, self.lines, self.unit = sizes, lines, unit

    def plot(self):
        s, top, base = self.s, self.top, self.base
        most = max(max(ys) for ys in self.lines.values()) or 1
        left, right = 62 * s, self.w - 100 * s
        self.box = left, right, top, base
        self.px = lambda x: left + (right - left) * x / self.sizes[-1]
        self.py = lambda y: base - (base - top) * y / most
        self.axes(left, right, most)
        for x in self.sizes:
            self.write(self.px(x), base + 12 * s, f"{x:,}", 11, colour=MUTED)

        for name, ys in self.lines.items():
            points = [c for x, y in zip(self.sizes, ys) for c in (self.px(x), self.py(y))]
            self.create_line(left, base, *points, fill=COLOURS[name], width=2 * s, capstyle="round",
                             joinstyle="round")
        r = 4 * s
        for name, ys in self.lines.items():
            for x, y in zip(self.sizes, ys):
                self.create_oval(self.px(x) - r, self.py(y) - r, self.px(x) + r, self.py(y) + r,
                                 fill=COLOURS[name], outline=CARD, width=1.5 * s)
        # names at the line ends, moved apart, with a thin line back to their own end
        gap = 14 * s
        order = sorted(self.lines, key=lambda name: self.lines[name][-1], reverse=True)
        places = [self.py(self.lines[name][-1]) for name in order]
        for i in range(1, len(places)):
            places[i] = max(places[i], places[i - 1] + gap)
        lowest = base + 4 * s
        for i in reversed(range(len(places))):
            places[i] = min(places[i], lowest)
            lowest = places[i] - gap
        for name, y in zip(order, places):
            self.create_line(right + r + 1, self.py(self.lines[name][-1]), right + 16 * s, y, fill="#aeb6c2")
            self.create_rectangle(right + 17 * s, y - 4 * s, right + 25 * s, y + 4 * s, fill=COLOURS[name],
                                  outline="")
            self.write(right + 29 * s, y, SHORT.get(name, name), 11, anchor="w")

    def hover(self, x, y):
        left, right, top, base = self.box
        if not left - 10 <= x <= right + 14 * self.s or not top - 10 <= y <= base + 10:
            return self.delete("tip")
        i = min(range(len(self.sizes)), key=lambda n: abs(self.px(self.sizes[n]) - x))
        order = sorted(self.lines, key=lambda name: self.lines[name][i], reverse=True)
        self.tip(self.px(self.sizes[i]), y, [(None, f"{self.sizes[i]:,} {self.unit}")] + [
            (COLOURS[name], f"{self.lines[name][i]:,}  {name}") for name in order])
        line = self.create_line(self.px(self.sizes[i]), top, self.px(self.sizes[i]), base, fill="#aeb6c2",
                                tags="tip")
        self.tag_lower(line)
