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
import hashlib
import html
import json
import os
import re
import shutil
import sys
import tomllib
from io import BytesIO
from itertools import takewhile
from pathlib import Path

from PIL import Image, ImageCms, ImageDraw, ImageFont, ImageOps

import card
from league import ROOT, Problem, folder, settings, version as project_version

DIST = Path(os.environ.get("DIST_DIR") or ROOT / "dist")
WORKER = DIST.with_name("build")  # what src/worker.js needs. Not public.
SITE = "https://this-site.invalid"  # the worker puts the real address here
PHOTO_TYPES = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp"}
PAGES = ["home", "season", "press", "years", "all", "elo", "chop", "wall", "swap", "goat", "radar", "playoffs", "winnings", "draft", "waivers", "luck", "rivals", "deals", "managers", "lore", "new"]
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


def share_look(start, main, hot):
    """Page, text, quieter text and highlight for the share card, from the colors the site starts with."""
    white = (255, 255, 255)
    if start == "league":
        return main, white, tuple((c + 510) // 3 for c in main), nudge(hot, white, (main,), 3)
    page, _, _, ink, soft, hot = map(rgb, tomllib.loads((ROOT / "site" / "themes.toml").read_text(encoding="utf-8"))[start]["light"])
    return page, nudge(ink, (0, 0, 0), (page,), 5.5), nudge(soft, (0, 0, 0), (page,), 4.6), hot


def share_tags(site, alt, version):
    """What chats read to show the card. They need a full address, and a new version so they don't show an old picture."""
    e = html.escape
    picture = f"{e(site)}/card.png?v={version}"
    return (f'<meta property="og:url" content="{e(site)}/"><meta property="og:image" content="{picture}">'
            f'<meta property="og:image:type" content="image/png"><meta property="og:image:width" content="{card.WIDE}">'
            f'<meta property="og:image:height" content="{card.HIGH}"><meta property="og:image:alt" content="{e(alt)}">'
            f'<meta name="twitter:image" content="{picture}">')


def headers():
    """The headers site/_headers gives every file. Cloudflare doesn't add them to a page the worker sends."""
    lines = (ROOT / "site" / "_headers").read_text(encoding="utf-8").partition("/*\n")[2].splitlines()
    return dict(re.split(r":\s*", x.strip(), maxsplit=1) for x in takewhile(lambda x: x.startswith(" "), lines))


def icon(name, main, hot):
    img = Image.new("RGB", (256, 256), main)
    draw = ImageDraw.Draw(img)
    words = [w for w in name.split() if w.lower() not in ("the", "of", "and", "&")] or [name]
    draw.text((128, 122), "".join(w[0] for w in words[:2]).upper(), "white", ImageFont.load_default(140), anchor="mm", stroke_width=4, stroke_fill="white")
    draw.rectangle((0, 226, 256, 256), hot)
    img.save(DIST / "icon.png")


def prizes(config, seasons):
    """{season: what each finish pays and what a season costs}, from [[winnings]]. A later entry wins over an earlier one."""
    entries, out = config.get("winnings", []), {}
    number = lambda n: type(n) in (int, float) and n >= 0
    for entry in [entries] if isinstance(entries, dict) else entries:
        pay, dues = entry.get("payouts"), entry.get("dues", 0)
        if not isinstance(pay, list) or not pay or not all(map(number, pay)) or not number(dues):
            raise Problem("Each [[winnings]] needs payouts, as numbers for 1st place, 2nd place and so on, like [700, 200, 100]. Dues are one number.")
        for y in seasons:
            if entry.get("from", 0) <= y <= entry.get("through", 9999):
                out[y] = {"pay": pay, "dues": dues, "sign": str(entry.get("currency", "$"))}
    return out


# Settings the page needs, with a plain default for everything
def page_settings(config, managers, seasons):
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
    winnings = prizes(config, seasons)
    if not winnings:
        hide.append("winnings")
    loser = f"{title[0].lower()}{title[1:]} loser" if "name" in last else "last-place finisher"
    return {"rivalries": rivalries, "hide": hide, "winnings": winnings, "commissioner": config["league"].get("commissioner", ""),
            "last": {"name": title, "title": f"{title} loser" if "name" in last else title, "loser": loser, "icon": last.get("icon", "🚽")},
            "news": pages.get("league_news", True) is not False, "headlines": config.get("headlines", {}), "intros": config.get("intros", {}),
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
    page = page_settings(config, managers, [s["y"] for s in stats["seasons"]])
    main_color, hot, on_hot = palette(config.get("colors", {}))
    colors = config.get("colors", {})
    # A league that picked its own two colors sees them first. The rest start with Flexoki.
    start = colors.get("theme", "league" if "primary" in colors or "accent" in colors else "flexoki")
    theme_css, looks = themes(start)
    tagline = league.get("tagline", "League stats and history.")
    e = html.escape

    shutil.rmtree(DIST, ignore_errors=True)
    DIST.mkdir()
    for file in ("press.js", "new.js"):
        shutil.copy(ROOT / "site" / file, DIST)
    shutil.copy(ROOT / "site" / "_headers", DIST)
    (DIST / "league.js").write_text(script("LEAGUE", page), encoding="utf-8")
    (DIST / "stats.js").write_text(script("STATS", stats), encoding="utf-8")
    have = faces(managers, league.get("pictures") != "none")
    (DIST / "faces.js").write_text(script("FACES", have), encoding="utf-8")
    card.draw(DIST / "card.png", league["name"], stats, {m: DIST / "faces" / f for m, f in have.items()},
              {m: rgb(c) for m, c in page["colors"].items()}, share_look(start, main_color, hot))
    icon(league["name"], main_color, hot)

    url = league.get("url", "").rstrip("/")
    fill = {
        "name": e(league["name"]), "tagline": e(tagline), "subtitle": e(f"Est. {league.get('established', first)}. {tagline}"),
        "footer": e(league.get("footer", "")), "version": e(project_version()), "source": SOURCES.get(league.get("platform"), ""),
        "main": as_hex(main_color), "themes": theme_css, "look": start, "looks": json.dumps(list(looks)),
        "cards": "".join(f'<button type="button" class="look" value="{key}"><span data-look="{key}"><span><i></i><i></i><i></i></span>'
                         f'<span><i class="a"></i><i class="b"></i><i class="c"></i><i class="d"></i></span></span>{e(name)}</button>' for key, name in looks.items()),
        "colors": f"--main:{as_hex(main_color)};--hot:{as_hex(hot)};--on-hot:{as_hex(on_hot)};--hot-ink:light-dark({as_hex(readable(hot))},{as_hex(hot)});",
    }
    text = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    champ = next((s for s in reversed(stats["seasons"]) if s["champ"]), None)
    alt = f"{league['name']}. {card.TAGLINE}." + (f" {champ['y']} champ: {champ['champ']}." if champ else "")
    version = hashlib.sha256((DIST / "card.png").read_bytes()).hexdigest()[:10]
    with_card = lambda site: re.sub(r"\{\{(\w+)\}\}", lambda m: {**fill, "card": share_tags(site, alt, version) if site else ""}[m[1]], text)

    # Online, the worker sends the home page, because only it knows the site's address. Cloudflare sends any file
    # it finds without asking the worker, so index.html is left out there and only made for your own computer.
    WORKER.mkdir(exist_ok=True)
    home = with_card(url or SITE)
    (WORKER / "home.json").write_text(json.dumps({"html": home, "site": SITE, "headers": headers(),
                                                 "version": hashlib.sha256(home.encode()).hexdigest()[:16]}), encoding="utf-8")
    if not (os.environ.get("WRANGLER_COMMAND") or os.environ.get("WORKERS_CI")):
        (DIST / "index.html").write_text(with_card(url), encoding="utf-8")
    print(f"Built {league['name']} in {DIST}: {len(managers)} managers, {len(have)} photos")


if __name__ == "__main__":
    try:
        main()
    except Problem as problem:
        sys.exit(f"STOPPED: {problem}")
