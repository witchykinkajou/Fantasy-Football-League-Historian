# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow", "pillow-heif"]
# ///
"""Put the website together in dist/, the only folder that goes public.

uv run scripts/build.py

Takes the pages in site/, then adds the league's settings, stats.json and photos. Cloudflare runs this on
every deploy. Each photo is cropped, shrunk and rebuilt from its pixels only, so location and camera
details are left behind. Nothing is sent anywhere.
"""
import html
import json
import os
import re
import shutil
import sys
import tomllib
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageCms, ImageDraw, ImageFont, ImageOps

from league import ROOT, Problem, folder, settings

DIST = Path(os.environ.get("DIST_DIR") or ROOT / "dist")
PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp"}
PAGES = ["home", "season", "press", "years", "all", "chop", "wall", "swap", "goat", "radar", "playoffs", "draft", "waivers", "luck", "rivals", "deals", "managers", "lore"]
SOURCES = {"espn": "Records, scores and moves come from ESPN and are checked against its standings.",
           "sleeper": "Records, scores and moves come from Sleeper and are checked against its standings.",
           "demo": "This is a demo. Every person, player and score in it is made up."}


# Colors
def rgb(color):
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise Problem(f'"{color}" isn\'t a color. Use # and six characters, like "#12372a".')
    return tuple(int(color[i:i + 2], 16) for i in (1, 3, 5))


def light(color):
    parts = [c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in color]
    return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]


def contrast(a, b):
    a, b = sorted((light(a), light(b)))
    return (b + 0.05) / (a + 0.05)


def palette(colors):
    """Main and accent colors, plus the text color that reads best on the accent."""
    main, hot = rgb(colors.get("primary", "#12372a")), rgb(colors.get("accent", "#f2b134"))
    white = (255, 255, 255)
    if contrast(main, white) < 7:
        print("Note: the primary color is too light for white text, so the site uses a darker shade of it.")
        while contrast(main, white) < 7:
            main = tuple(int(c * 0.94) for c in main)
    return main, hot, max((main, white, (0, 0, 0)), key=lambda c: (contrast(c, hot) >= 4.5, c == main, contrast(c, hot)))


def manager_colors(chosen, managers):
    """The colors set for managers, darkened only if white text would be hard to read on them."""
    if not isinstance(chosen, dict):
        raise Problem('Put manager colors under [colors.managers], one line each, like Sam = "#1f4fb0".')
    out = {}
    for name, color in chosen.items():
        if name not in managers:
            raise Problem(f"[colors.managers] has a color for {name}, who isn't in the league. The names are: {', '.join(managers)}.")
        shade = rgb(color)
        if contrast(shade, (255, 255, 255)) < 5.5:
            print(f"Note: {name}'s color is too light for white text, so the site uses a darker shade of it.")
            while contrast(shade, (255, 255, 255)) < 5.5:
                shade = tuple(int(c * 0.96) for c in shade)
        out[name] = as_hex(shade)
    return out


def readable(color):
    """The accent, darkened only as far as big numbers on a white page need."""
    while contrast(color, (255, 255, 255)) < 2.95:
        color = tuple(int(c * 0.96) for c in color)
    return color


def nudge(color, toward, on, least):
    """Move a color toward another until it can be read on every one of these backgrounds."""
    for step in range(101):
        out = tuple(round(a + (b - a) * step / 100) for a, b in zip(color, toward))
        if min(contrast(out, x) for x in on) >= least:
            break
    return out


def themes(chosen):
    """The themes visitors can pick from: their CSS and names, after checking the one the site starts with."""
    found = tomllib.loads((ROOT / "site" / "themes.toml").read_text(encoding="utf-8"))
    names = {"league": "League colors", **{key: t["name"] for key, t in found.items()}}
    if chosen not in names:
        raise Problem(f'There is no theme called "{chosen}". Under [colors], theme can be: {", ".join(names)}.')
    white, black, css = (255, 255, 255), (0, 0, 0), []
    for key, t in found.items():
        sides = []
        for shades, end in ((t["light"], black), (t["dark"], white)):
            page, side, card, ink, soft, hot = map(rgb, shades)
            ink = nudge(ink, end, (page, side, card), 5.5)
            on_hot = max((ink, white, black), key=lambda c: (contrast(c, hot) >= 4.5, contrast(c, hot)))
            sides.append((page, side, card, ink, nudge(soft, end, (page, side, card), 4.6), hot, on_hot, nudge(hot, end, (page, card), 3)))
        css.append(f"[data-look={key}]{{--main:{as_hex(nudge(rgb(t['main']), black, (white,), 5))};" + "".join(
            f"--{name}:light-dark({as_hex(a)},{as_hex(b)});" for name, a, b in zip(("bg", "side", "card", "ink", "soft", "hot", "on-hot", "hot-ink"), *sides)) + "}")
    return "\n".join(css), names


def as_hex(color):
    return "#%02x%02x%02x" % color


# Pictures
def key(name):
    """'Sam & Alex', 'sam-and-alex' and 'SamAlex' all come out the same."""
    return re.sub(r"[\W_]", "", re.sub(r"\band\b", "", re.sub(r"[-_&]", " ", name.lower())))


def square(path, size=320):
    img = Image.open(path)
    profile = img.info.get("icc_profile")
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        img = Image.alpha_composite(Image.new("RGBA", img.size, "white"), img)
    img = img.convert("RGB")
    if profile:
        try:
            img = ImageCms.profileToProfile(img, ImageCms.ImageCmsProfile(BytesIO(profile)), ImageCms.createProfile("sRGB"))
        except ImageCms.PyCMSError:
            pass
    # Heads sit above the middle in most tall photos
    img = ImageOps.fit(img, (size, size), Image.Resampling.LANCZOS, centering=(0.5, 0.35))
    clean = Image.new("RGB", img.size)
    clean.paste(img)
    return clean


def faces(managers, from_platform):
    from pillow_heif import register_heif_opener
    register_heif_opener()
    names, have, photos = {key(m): m for m in managers}, {}, folder() / "photos"
    for path in sorted(photos.iterdir()) if photos.is_dir() else []:
        if path.name.startswith(".") or path.suffix.lower() == ".md" or path.is_dir():
            continue
        name = names.get(key(path.stem))
        if not name:
            print(f"Skipped {path.name}: no manager by that name")
        elif path.suffix.lower() not in PHOTO_TYPES:
            print(f"Skipped {path.name}: use JPG, PNG, HEIC or WebP")
        elif name in have:
            print(f"Skipped {path.name}: {name} already has a photo")
        else:
            add_face(have, managers, name, path)
    # Pictures from Sleeper fill in for anyone without a photo of their own
    listed = photos / "sleeper" / "names.json"
    for name, file in json.loads(listed.read_text(encoding="utf-8")).items() if from_platform and listed.is_file() else ():
        if name in managers and name not in have:
            add_face(have, managers, name, listed.parent / Path(file).name)
    return have


def add_face(have, managers, name, path):
    try:
        out = f"{managers.index(name)}.jpg"
        (DIST / "faces").mkdir(exist_ok=True)
        square(path).save(DIST / "faces" / out, quality=84, optimize=True)
        have[name] = out
    except Exception as error:
        print(f"Skipped the picture for {name}: couldn't read it ({type(error).__name__})")


def card(name, tagline, stats, main, hot):
    """The picture shown when someone shares the link: the league's name over every finish."""
    img = Image.new("RGB", (1200, 630), main)
    draw = ImageDraw.Draw(img)
    size, lines = 130, []
    while size > 40:
        font, lines = ImageFont.load_default(size), [""]
        for word in name.split():
            longer = (lines[-1] + " " + word).strip()
            if draw.textlength(longer, font) <= 1080 or not lines[-1]:
                lines[-1] = longer
            else:
                lines.append(word)
        if len(lines) <= 2 and all(draw.textlength(x, font) <= 1080 for x in lines):
            break
        size -= 6
    y = 50
    for line in lines[:3]:
        draw.text((60, y), line, "white", font, stroke_width=round(size / 45), stroke_fill="white")
        y += size * 1.12
    draw.text((62, y + 12), tagline, tuple((c + 510) // 3 for c in main), ImageFont.load_default(38))
    years, teams = [s["y"] for s in stats["seasons"]], max(s["size"] for s in stats["seasons"])
    champ = next((s["champ"] for s in reversed(stats["seasons"]) if s["champ"]), None)
    if len(years) > 1:
        for m in sorted(stats["managers"], key=lambda m: m == champ):
            spots = [(1200 * years.index(r["y"]) / (len(years) - 1), 410 + 190 * ((r["fin"] or r["seed"]) - 1) / max(teams - 1, 1))
                     for r in stats["rows"] if r["m"] == m]
            if len(spots) > 1:
                line = []
                for (x0, y0), (x1, y1) in zip(spots, spots[1:]):
                    line += [(x0 + (x1 - x0) * i / 40, y0 + (y1 - y0) * (3 * (i / 40) ** 2 - 2 * (i / 40) ** 3)) for i in range(41)]
                draw.line(line, hot if m == champ else tuple((c + 255) // 2 for c in main), 12 if m == champ else 4, joint="curve")
    img.save(DIST / "card.png")


def icon(name, main, hot):
    img = Image.new("RGB", (256, 256), main)
    draw = ImageDraw.Draw(img)
    words = [w for w in name.split() if w.lower() not in ("the", "of", "and", "&")] or [name]
    draw.text((128, 122), "".join(w[0] for w in words[:2]).upper(), "white", ImageFont.load_default(140), anchor="mm", stroke_width=4, stroke_fill="white")
    draw.rectangle((0, 226, 256, 256), hot)
    img.save(DIST / "icon.png")


# Settings the page needs, with a plain default for everything
def page_settings(config, managers):
    last, lore, pages = config.get("last_place", {}), config.get("lore", {}), config.get("pages", {})
    title = last.get("name", "Last place")
    known, rivalries = set(managers), []
    for r in config.get("rivalries", []):
        pair = r.get("managers", [])
        if len(pair) != 2 or not set(pair) <= known:
            raise Problem(f"Rivalry {pair} doesn't match two manager names. The names are: {', '.join(managers)}.")
        rivalries.append([*pair, r.get("called", ""), r.get("story", "")])
    hide = [str(p) for p in pages.get("hide", [])]
    wrong = set(hide) - set(PAGES)
    if wrong or "home" in hide:
        raise Problem(f"Can't hide {', '.join(sorted(wrong) or ['home'])}. Pages you can hide: {', '.join(PAGES[1:])}.")
    text = [p.strip() for p in lore.get("text", "").split("\n\n") if p.strip()]
    punishments = {str(k): v for k, v in lore.get("punishments", {}).items()}
    if not (text or punishments or lore.get("sections")):
        hide.append("lore")
    if not pages.get("press_box", False):
        hide.append("press")
    loser = f"{title[0].lower()}{title[1:]} loser" if "name" in last else "last-place finisher"
    return {"rivalries": rivalries, "hide": hide, "commissioner": config["league"].get("commissioner", ""),
            "last": {"name": title, "title": f"{title} loser" if "name" in last else title, "loser": loser, "icon": last.get("icon", "🚽")},
            "headlines": config.get("headlines", {}), "intros": config.get("intros", {}),
            "colors": manager_colors(config.get("colors", {}).get("managers", {}), managers),
            "lore": {"text": text, "punishments": punishments, "sections": lore.get("sections", [])},
            "nicknames": {m["name"]: m["nicknames"] for m in config.get("managers", []) if m.get("nicknames")}}


def script(variable, data):
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return f"window.{variable} = {text};\n"


def main():
    config = settings()
    league = config.get("league", {})
    if not league.get("name"):
        raise Problem("Give your league a name in league.toml, under [league].")
    try:
        stats = json.loads((folder() / "stats.json").read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise Problem(f"There is no stats.json in {folder()}. Run pull.py, check.py and stats.py first.") from None
    managers, first = stats["managers"], stats["seasons"][0]["y"]
    page = page_settings(config, managers)
    main_color, hot, on_hot = palette(config.get("colors", {}))
    colors = config.get("colors", {})
    # A league that picked its own two colors sees them first. The rest start with Flexoki.
    start = colors.get("theme", "league" if "primary" in colors or "accent" in colors else "flexoki")
    theme_css, looks = themes(start)
    tagline = league.get("tagline", "League stats and history.")
    e = html.escape

    shutil.rmtree(DIST, ignore_errors=True)
    DIST.mkdir()
    shutil.copy(ROOT / "site" / "press.js", DIST)
    shutil.copy(ROOT / "site" / "_headers", DIST)
    (DIST / "league.js").write_text(script("LEAGUE", page), encoding="utf-8")
    (DIST / "stats.js").write_text(script("STATS", stats), encoding="utf-8")
    have = faces(managers, league.get("pictures") != "none")
    (DIST / "faces.js").write_text(script("FACES", have), encoding="utf-8")
    card(league["name"], tagline, stats, main_color, hot)
    icon(league["name"], main_color, hot)

    url = league.get("url", "").rstrip("/")
    fill = {
        "name": e(league["name"]), "tagline": e(tagline), "subtitle": e(f"Est. {league.get('established', first)}. {tagline}"),
        "footer": e(league.get("footer", "")), "source": SOURCES.get(league.get("platform"), ""),
        "main": as_hex(main_color), "themes": theme_css, "look": start, "looks": json.dumps(list(looks)),
        "cards": "".join(f'<button type="button" class="look" value="{key}"><span data-look="{key}"><span><i></i><i></i><i></i></span>'
                         f'<span><i class="a"></i><i class="b"></i><i class="c"></i><i class="d"></i></span></span>{e(name)}</button>' for key, name in looks.items()),
        "colors": f"--main:{as_hex(main_color)};--hot:{as_hex(hot)};--on-hot:{as_hex(on_hot)};--hot-ink:light-dark({as_hex(readable(hot))},{as_hex(hot)});",
        # Link previews need a full address, so there is no picture until url is set
        "card": f'<meta property="og:url" content="{e(url)}/"><meta property="og:image" content="{e(url)}/card.png">'
                f'<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">'
                f'<meta property="og:image:alt" content="{e(league["name"])}">' if url else "",
    }
    text = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: fill[m[1]], text)
    (DIST / "index.html").write_text(text, encoding="utf-8")
    print(f"Built {league['name']} in {DIST}: {len(managers)} managers, {len(have)} photos")


if __name__ == "__main__":
    try:
        main()
    except Problem as problem:
        sys.exit(f"STOPPED: {problem}")
