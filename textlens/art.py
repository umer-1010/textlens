"""PICTURES of the window, drawn by code: gradients, icons, the home picture and the % ring."""
import math

from PIL import Image, ImageDraw, ImageFilter

BOARD = ("#0c2b23", "#14523f", "#2a7d5b")            # chalkboard green, dark to light
GLOW = ("#0c2b23", "#14523f", "#2a7d5b", "#6f9f45")    # home page: ends in a warm green
MARKER = "#ffd23f"


def rgb(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def mix(colours, t):
    """Colour at place t (0..1) of a gradient."""
    t = min(1, max(0, t)) * (len(colours) - 1)
    i = min(int(t), len(colours) - 2)
    a, b = rgb(colours[i]), rgb(colours[i + 1])
    return tuple(round(x + (y - x) * (t - i)) for x, y in zip(a, b))


def gradient(width, height, colours=BOARD, slope=0.35):
    """Diagonal gradient.  A small picture is computed and then stretched, which is fast."""
    small = Image.new("RGB", (96, 24))
    small.putdata([mix(colours, (x / 95 + slope * y / 23) / (1 + slope)) for y in range(24) for x in range(96)])
    return small.resize((max(1, width), max(1, height)), Image.BICUBIC)


def icon(name, size, colour):
    """Line icons on a 24 x 24 grid, drawn 4 times bigger and made smaller for smooth edges."""
    big = 4 * size
    u = big / 24
    picture = Image.new("RGBA", (big, big), rgb(colour) + (0,))
    d = ImageDraw.Draw(picture)
    pen, ink = round(1.9 * u), rgb(colour) + (255,)

    def line(*points):
        points = [(x * u, y * u) for x, y in points]
        d.line(points, fill=ink, width=pen, joint="curve")
        for x, y in (points[0], points[-1]):
            d.ellipse((x - pen / 2, y - pen / 2, x + pen / 2, y + pen / 2), fill=ink)

    def ring(x, y, r):
        d.ellipse(((x - r) * u, (y - r) * u, (x + r) * u, (y + r) * u), outline=ink, width=pen)

    def arc(x, y, r, start, end):
        d.arc(((x - r) * u, (y - r) * u, (x + r) * u, (y + r) * u), start, end, fill=ink, width=pen)
    if name == "home":
        line((3, 11.5), (12, 4), (21, 11.5))
        line((5.5, 10), (5.5, 20), (18.5, 20), (18.5, 10))
        line((12, 20), (12, 14.5))
    elif name == "page":
        line((14, 3), (5.5, 3), (5.5, 21), (18.5, 21), (18.5, 7.5), (14, 3), (14, 7.5), (18.5, 7.5))
        line((9, 12.5), (15, 12.5))
        line((9, 16.5), (13, 16.5))
    elif name == "pages":
        line((8.5, 6.5), (8.5, 2.8), (20.5, 2.8), (20.5, 17), (16.5, 17))
        line((3.5, 6.8), (15.5, 6.8), (15.5, 21), (3.5, 21), (3.5, 6.8))
        line((6.8, 12), (12.2, 12))
        line((6.8, 16), (12.2, 16))
    elif name == "people":
        ring(9, 8, 3.6)
        arc(9, 20.5, 6.5, 180, 360)
        arc(16, 8, 3.4, 270, 90)
        arc(15.5, 20.5, 6, 285, 360)
    elif name == "search":
        ring(10.5, 10.5, 6.5)
        line((15.4, 15.4), (20.5, 20.5))
    elif name == "chart":
        line((4, 3.5), (4, 20), (21, 20))
        for x, y in ((8.5, 12), (13, 8), (17.5, 5)):
            line((x, 16.5), (x, y))
    elif name == "question":
        line((5, 3.5), (19, 3.5), (19, 20.5), (5, 20.5), (5, 3.5))
        arc(12, 9.5, 2.8, 180, 80)
        line((12, 12.4), (12, 13.6))
        ring(12, 16.8, 0.5)
    return picture.resize((size, size), Image.LANCZOS)


def sheet(width, height, marks, colour):
    """One sheet of paper; marks = numbers of the lines that are highlighted."""
    paper = Image.new("RGBA", (width + 40, height + 40), (0, 0, 0, 0))
    shadow = ImageDraw.Draw(paper)
    shadow.rounded_rectangle((22, 28, width + 20, height + 28), 14, fill=(0, 0, 0, 95))
    paper = paper.filter(ImageFilter.GaussianBlur(9))
    d = ImageDraw.Draw(paper)
    d.rounded_rectangle((20, 18, width + 18, height + 18), 12, fill=colour)
    left, step = 20 + width * 0.12, height / 11
    d.rounded_rectangle((left, 18 + step * 0.9, left + width * 0.42, 18 + step * 1.45), step * 0.25,
                        fill=(20, 82, 63, 255))
    for n in range(8):
        y = 18 + step * (2.4 + n)
        wide = width * (0.76 if n % 3 != 2 else 0.5)
        if n in marks:
            d.rounded_rectangle((left - 7, y - step * 0.22, left + wide + 7, y + step * 0.56), 5, fill=MARKER)
        d.rounded_rectangle((left, y, left + wide, y + step * 0.32), step * 0.16,
                            fill=(60, 74, 66, 255) if n in marks else (199, 210, 203, 255))
    return paper


def two_sheets(height):
    """Two sheets with the same highlighted lines, joined: what the program does, in one picture."""
    k = 2                                               # drawn double size, then made smaller
    h = height * k
    w = round(h * 1.32)
    picture = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    wide, tall = round(h * 0.56), round(h * 0.74)
    back = sheet(wide, tall, (2, 3), "#eef4ef").rotate(-6, expand=True, resample=Image.BICUBIC)
    front = sheet(wide, tall, (4, 5), "#ffffff").rotate(5, expand=True, resample=Image.BICUBIC)
    picture.alpha_composite(back, (w - back.width - round(h * 0.01), round(h * 0.01)))
    picture.alpha_composite(front, (round(h * 0.01), h - front.height))
    return picture.resize((w // k, h // k), Image.LANCZOS)


def ring(size, share, colour, back="#dfe8e2"):
    """Ring that is filled for `share` (0..1)."""
    big = size * 4
    picture = Image.new("RGBA", (big, big), (255, 255, 255, 0))
    d = ImageDraw.Draw(picture)
    pen, box = round(big * 0.115), (big * 0.02, big * 0.02, big * 0.98, big * 0.98)
    d.arc(box, 0, 360, fill=back, width=pen)
    if share > 0:
        d.arc(box, -90, -90 + 360 * min(1, share), fill=colour, width=pen)
        r = big * 0.48 - pen / 2
        for angle in (-90, -90 + 360 * min(1, share)):
            x, y = big / 2 + r * math.cos(math.radians(angle)), big / 2 + r * math.sin(math.radians(angle))
            d.ellipse((x - pen / 2, y - pen / 2, x + pen / 2, y + pen / 2), fill=colour)
    return picture.resize((size, size), Image.LANCZOS)
