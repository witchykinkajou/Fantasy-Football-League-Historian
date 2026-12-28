"""The picture people see when someone shares the site's link in a chat.

build.py draws it again on every deploy, so it always has the newest champion. Chats show it about as wide as a
phone, so it keeps to a few big words, the champion's face and the shape of the league's history.
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = Path(__file__).parent / "fonts" / "Figtree.ttf"  # its license is next to it
WIDE, HIGH, EDGE = 1200, 630, 64
TAGLINE = "Stats and league history"
SHARP = 2  # drawn this many times larger, then shrunk, so curves come out smooth


def font(size, weight=800):
    f = ImageFont.truetype(FONT, round(size * SHARP))
    f.set_variation_by_axes([weight])
    return f


def plain(text):
    """The text without anything the font can't draw, such as emoji."""
    f = ImageFont.truetype(FONT, 40)
    missing = bytes(f.getmask("\uffff"))
    return " ".join("".join(c for c in str(text) if c.isspace() or c.isprintable() and bytes(f.getmask(c)) != missing).split())


def fit(text, width, largest, smallest, rows=1):
    """(font, lines, size) for the largest size that fits. Text too long even for the smallest ends in dots."""
    for size in range(largest, smallest - 1, -2):
        f, lines = font(size), [""]
        for word in text.split():
            longer = f"{lines[-1]} {word}".strip()
            if f.getlength(longer) <= width * SHARP or not lines[-1]:
                lines[-1] = longer
            else:
                lines.append(word)
        if len(lines) <= rows and all(f.getlength(x) <= width * SHARP for x in lines):
            return f, lines, size
    lines = [*lines[:rows - 1], " ".join(lines[rows - 1:])]
    for i, line in enumerate(lines):
        if f.getlength(line) > width * SHARP:
            while line and f.getlength(line.rstrip() + "…") > width * SHARP:
                line = line[:-1]
            lines[i] = line.rstrip() + "…"
    return f, lines, size


def automatic(place):
    """The color the site gives a manager who has none set: paint() in site/index.html, oklch(.44 .14 hue)."""
    hue = math.radians(math.floor(262 + place * 137.5 + 0.5) % 360)
    a, b = 0.14 * math.cos(hue), 0.14 * math.sin(hue)
    l, m, s = ((0.44 + x * a + y * b) ** 3 for x, y in ((0.3963377774, 0.2158037573), (-0.1055613458, -0.0638541728), (-0.0894841775, -1.291485548)))
    parts = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
             -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s)
    return tuple(round(255 * min(1, max(0, 12.92 * p if p <= 0.0031308 else 1.055 * p ** (1 / 2.4) - 0.055))) for p in parts)


def mix(a, b, part):
    return tuple(round(x + (y - x) * part) for x, y in zip(a, b))


class Card:
    def __init__(self, stats, faces, colors, look):
        self.stats, self.faces, self.colors = stats, faces, colors
        self.page, self.ink, self.soft, self.hot = look
        self.img = Image.new("RGB", (WIDE * SHARP, HIGH * SHARP), self.page)
        self.draw = ImageDraw.Draw(self.img)

    def color(self, manager):
        return self.colors.get(manager) or automatic(self.stats["managers"].index(manager))

    def face(self, manager, x, y, size, ring=0):
        """A manager's picture, or their initials on their color, like everywhere on the site."""
        px, r = round(size * SHARP), round(size * 0.27 * SHARP)
        at = (round(x * SHARP), round(y * SHARP))
        if ring:
            g = ring * SHARP
            self.draw.rounded_rectangle((at[0] - g, at[1] - g, at[0] + px + g, at[1] + px + g), r + g, self.hot)
        if manager in self.faces:
            tile = Image.open(self.faces[manager]).convert("RGB").resize((px, px), Image.Resampling.LANCZOS)
        else:
            tile = Image.new("RGB", (px, px), self.color(manager))
            short = plain("&".join(p[0] for p in manager.split(" & ") if p) if "&" in manager else manager[:2])
            ImageDraw.Draw(tile).text((px / 2, px / 2), short, "white", font(size * (0.28 if "&" in short else 0.4)), anchor="mm")
        mask = Image.new("L", (px, px), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, px - 1, px - 1), r, 255)
        self.img.paste(tile, at, mask)

    def crown(self, x, y, wide):
        shape = [(0, .2), (.26, .5), (.5, 0), (.74, .5), (1, .2), (.9, .84), (.1, .84)]
        points = [((x + a * wide) * SHARP, (y + b * wide * 0.8) * SHARP) for a, b in shape]
        # The outline in the page's color keeps it apart from the picture behind it
        self.draw.line([*points, points[0], points[1]], self.page, round(wide * 0.16 * SHARP), joint="curve")
        self.draw.polygon(points, self.hot)
        self.draw.line([*points, points[0], points[1]], self.hot, round(wide * 0.05 * SHARP), joint="curve")

    def words(self, text, x, top, width, largest, smallest, color, rows=1, anchor="la"):
        """Draw text and return where the next line can start."""
        f, lines, size = fit(text, width, largest, smallest, rows)
        for line in lines:
            self.draw.text((x * SHARP, top * SHARP), line, color, f, anchor)
            top += size * 1.08
        return top

    def history(self, champ, top, bottom):
        """Everyone's finish, season by season, with the champion's line on top."""
        seasons = self.stats["seasons"]
        across = {s["y"]: WIDE * i / (len(seasons) - 1) for i, s in enumerate(seasons)}
        most = max(max(s["size"] for s in seasons) - 1, 1)
        rows = sorted((r for r in self.stats["rows"] if r["y"] in across), key=lambda r: r["y"])
        spots = {}
        for r in rows:
            spots.setdefault(r["m"], []).append((across[r["y"]], top + (bottom - top) * ((r["fin"] or r["seed"]) - 1) / most, r["y"]))
        for m in sorted(spots, key=lambda m: m == champ):
            wide, color = (17, self.hot) if m == champ else (5, mix(self.page, self.ink, 0.2))
            for (x0, y0, a), (x1, y1, b) in zip(spots[m], spots[m][1:]):
                if b != a + 1:  # sat out a season
                    continue
                line = [((x0 + (x1 - x0) * t) * SHARP, (y0 + (y1 - y0) * (3 * t * t - 2 * t ** 3)) * SHARP) for t in (i / 60 for i in range(61))]
                self.draw.line(line, color, wide * SHARP, joint="curve")
                for x, y in (line[0], line[-1]):
                    self.draw.ellipse([v + d * wide * SHARP / 2 for d in (-1, 1) for v in (x, y)], color)

    def everyone(self, managers, top):
        """A row of faces, for leagues without enough seasons for lines."""
        gap = 18
        size = min(130, (WIDE - 2 * EDGE + gap) / len(managers) - gap)
        for i, m in enumerate(managers):
            self.face(m, EDGE + i * (size + gap), top + (130 - size) / 2, size)


def draw(path, name, stats, faces, colors, look):
    """Save the card. faces has {manager: picture file}, colors has the ones set in league.toml, look has four colors."""
    card, seasons = Card(stats, faces, colors, look), stats["seasons"]
    done = next((s for s in reversed(seasons) if s["champ"]), None)
    side, size = 330, 230  # the champion's column on the right, and their picture
    room = WIDE - 2 * EDGE - (side + 40 if done else 0)
    # The league's name, as large as three lines allow, with what the link is under it. Both sit in the middle of the space above the lines.
    name = plain(name) or "Our league"
    largest = 124 if len(fit(name, room, 124, 60, rows=3)[1]) < 3 else 96  # three lines any larger would run into the faces below
    _, rows, big = fit(name, room, largest, 60, rows=3)
    tall = len(rows) * big * 1.08
    below = card.words(name, EDGE - big * 0.04, max(30, (400 - tall - 66) / 2), room, largest, 60, card.ink, rows=3)
    card.words(TAGLINE, EDGE, below + 14, room, 50, 40, card.soft)
    if done:
        middle = WIDE - EDGE - side / 2
        card.face(done["champ"], middle - size / 2, 82, size, ring=8)
        card.crown(middle - 62, 18, 124)
        card.words(f"{done['y']} champ", middle, 326, side, 38, 30, card.soft, anchor="ma")
        card.words(plain(done["champ"]), middle, 366, side, 54, 32, card.ink, anchor="ma")
    if len(seasons) > 1:
        card.history(done and done["champ"], 464, 590)
    else:
        rows = [r for r in stats["rows"] if r["y"] == seasons[-1]["y"]]
        card.everyone([r["m"] for r in sorted(rows, key=lambda r: r["fin"] or r["seed"])], 458)
    card.img.resize((WIDE, HIGH), Image.Resampling.LANCZOS).save(path, optimize=True)
