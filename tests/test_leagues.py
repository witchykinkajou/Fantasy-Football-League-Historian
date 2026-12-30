# /// script
# requires-python = ">=3.11"
# dependencies = ["pillow", "pillow-heif", "playwright==1.56.0"]
# ///
"""Make up leagues of many shapes, run each through every script, then open every page.

uv run tests/test_leagues.py
Needs a browser: uv run --with playwright==1.56.0 playwright install chromium, or set CHROMIUM to one you have.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image
from playwright.sync_api import Error, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
LEAGUES = {
    "the demo this project comes with": None,
    "standard, ten teams": [],
    "first season, week 1 done": ["--first", "2026", "--through", "1"],
    "first season, finished": ["--first", "2026", "--through", "99"],
    "two seasons": ["--first", "2025"],
    "between seasons": ["--first", "2023", "--through", "99"],
    "four teams": ["--teams", "4", "--first", "2023"],
    "nine teams, weekly byes": ["--teams", "9", "--first", "2023"],
    "twenty teams, six in the playoffs": ["--teams", "20", "--first", "2024", "--playoffs", "6"],
    "matchups, with house rules": ["--first", "2024"],
    "nine teams, house rules, finished": ["--teams", "9", "--first", "2024", "--through", "99"],
    "playoff spots by points": ["--teams", "12", "--first", "2025", "--playoffs", "6", "--through", "9"],
    "league rules, regular season": ["--teams", "12", "--first", "2025", "--playoffs", "6", "--through", "9"],
    "league rules, in the playoffs": ["--teams", "10", "--first", "2024", "--playoffs", "6", "--through", "15"],
    "league rules, finished, long usernames": ["--teams", "12", "--first", "2024", "--playoffs", "6", "--through", "99", "--usernames"],
    "superflex": ["--teams", "12", "--shape", "superflex", "--first", "2023"],
    "every page hidden, everything else set": ["--first", "2024"],
    "chopped, nine weeks in": ["--first", "2024", "--teams", "16", "--chopped", "--through", "9"],
    "chopped, with house rules": ["--first", "2025", "--teams", "12", "--chopped", "--through", "9"],
    "chopped, finished": ["--first", "2024", "--teams", "16", "--chopped", "--through", "99"],
    "chopped, first season, week 1 done": ["--first", "2026", "--teams", "12", "--chopped", "--through", "1"],
    "chopped this year only": ["--first", "2023", "--teams", "12", "--through", "6", "--chopped", "2026"],
    "chopped once, long ago": ["--first", "2022", "--teams", "12", "--chopped", "2023"],
    "long usernames": ["--first", "2023", "--teams", "14", "--usernames"],
    "long usernames, chopped": ["--first", "2025", "--teams", "18", "--chopped", "--through", "99", "--usernames"],
    "dynasty": ["--first", "2023", "--teams", "12", "--shape", "superflex", "--dynasty"],
    "dynasty, first season": ["--first", "2026", "--dynasty"],
    "dynasty, no values": ["--first", "2024", "--dynasty"],
    "defensive players": ["--teams", "12", "--shape", "defense", "--first", "2023", "--playoffs", "6"],
}
SETTINGS = '[league]\nname = "Test </script> & League"\nplatform = "demo"\ntagline = "\\"Quotes\\" & <b>tags</b>"\n'
FULL = """commissioner = "Avery"
[colors]
primary = "#ffe14d"
accent = "#1b1b1b"
[colors.managers]
Avery = "#ffffff"
"Casey & Sam" = "#000000"
[last_place]
name = "Sacko"
rule = "none"
results = {2024 = "Blake"}
[[managers]]
team = 3
name = "Casey & Sam"
from = 2025
nicknames = ["Case"]
[[rivalries]]
managers = ["Avery", "Blake"]
called = "Ave"
story = "Bad trade."
[headlines]
champion = "{name} has the belt"
[pages]
press_box = true
league_news = false
hide = ["season", "years", "all", "elo", "chop", "wall", "swap", "goat", "radar", "playoffs", "draft", "waivers", "luck", "rivals", "deals", "managers", "new"]
[lore]
text = "Once upon a time."
punishments = {2024 = "Wore the hat"}
sections = [{title = "Draft night", text = "Somewhere"}]
"""
HOUSE = '[[house_rules]]\nposition = "QB"\nstat = "pass_touchdown"\npoints = 10\ncalled = "Bonus <b>"\n'
RULES = """[standings]
tiebreaker = "head_to_head"
[playoffs]
points_spots = 1
[draft_order]
missed_playoffs = "max_points"
fifth_place_game = "winner_first"
[consolation]
seeding = "max_points"
prize = "Pick <b>"
[[winnings]]
payouts = [500, 100]
[[winnings]]
payouts = [700, 200.5, 100]
dues = 100
from = 2025
"""
BROKEN = ["undefined", "NaN", "Infinity", "[object", "{{"]


def run(script, env, *args):
    r = subprocess.run([sys.executable, ROOT / "scripts" / script, *args], env=env, capture_output=True, text=True)
    if r.returncode:
        raise AssertionError(f"{script} failed:\n{r.stdout[-1500:]}{r.stderr[-1500:]}")


def try_wall(page, width):
    """Every story on the Weekly page needs a headline, a total for each manager and a game that adds up."""
    problems, tiles = [], page.locator("#tiles [data-i]").count()
    if tiles != page.evaluate("2 * window.STATS.games.filter(g => g.k === 'regular').length"):
        problems.append(f"the wall has {tiles} tiles, not one per score")
    for button in page.locator("#wpick button").all():
        button.click()
        story, text = button.inner_text(), page.inner_text("#s-wall")
        problems += [f"{story} at {width} wide shows {b}" for b in BROKEN if b in text]
        if not page.inner_text("#wsay") or not all(page.locator("#tiles .wr:not(.wh) > em").all_inner_texts()):
            problems.append(f"{story} at {width} wide is missing its headline or a total")
    marked = page.evaluate("""() => { const weeks = {};
        for (const g of window.STATS.games) if (g.k === "regular") (weeks[g.y + "-" + g.w] ??= []).push(g.pa, g.pb);
        const count = pick => Object.values(weeks).reduce((t, v) => t + v.filter(p => p === pick(...v)).length, 0), shown = c => document.querySelectorAll("#tiles ." + c).length;
        return shown("w0") === count(Math.max) && shown("w5") === count(Math.min) }""")
    if not marked:
        problems.append(f"the wall at {width} wide doesn't mark each week's highest and lowest score")
    page.focus("#tiles")
    for arrow in ("ArrowLeft", "ArrowDown", "ArrowRight", "ArrowUp"):
        page.keyboard.press(arrow)
    if page.locator("#tiles .on").count() != 2:
        problems.append(f"the wall at {width} wide doesn't mark both sides of a game")
    seen = page.evaluate("""() => { const w = document.querySelector("#tiles"), b = w.getBoundingClientRect(),
        n = w.querySelector(".wr:not(.wh) > b").getBoundingClientRect(), t = w.querySelector(".wr:not(.wh) > em").getBoundingClientRect();
        return b.right <= innerWidth && n.left >= b.left - 1 && t.right <= b.right + 1 && t.left - n.right > 30 }""")
    if not seen:
        problems.append(f"the wall at {width} wide hides the names or totals")
    return problems


def try_extras(page, tab, width):
    """The pages with something to press."""
    problems = []
    if tab == "#home" and width > 900:
        before, cut = page.inner_text("#extra"), page.evaluate("() => { const e = document.querySelector('#extra'); return e.scrollHeight > e.clientHeight + 1 }")
        if cut:
            problems.append("the sidebar cuts something off")
        for height in (1300, 700, 850):  # every manager has a readable name, in full when the window is tall enough
            page.set_viewport_size({"width": width, "height": height})
            page.wait_for_timeout(60)
            names = page.eval_on_selector_all("#pins a:not([hidden] *)", """all => all.map(a => { const s = a.lastElementChild;
                return [s.textContent, s.clientWidth, s.scrollWidth, a.title] })""")
            if any(text != title or (need > room + 1 and room < 60) or (height == 1300 and need > room + 1) for text, room, need, title in names):
                problems.append(f"the sidebar hides managers' names in a window {height} tall")
        if page.locator("#extra button").count() and page.locator("#extra button").is_visible():
            page.click("#extra button")
            if page.inner_text("#extra") == before:
                problems.append("the sidebar has no other story to tell")
    if page.locator("section.on .chopped").count():
        # One tile for every score, and the arrow keys read them
        page.wait_for_selector("section.on .chopped rect")  # drawn a frame after the page opens, once it knows its width
        tiles = page.evaluate("""() => { const c = window.STATS.seasons.find(s => s.y === (+location.hash.split("/")[1] || window.STATS.seasons.at(-1).y)).chop;
            return Object.values(c.scores).flat().filter(p => p !== null).length }""")
        if page.locator("section.on .chopped rect").count() != tiles:
            problems.append(f"{tab} doesn't have one tile per score")
        if page.evaluate("window.STATS.seasons.at(-1).extra.length") and tab == "#season" and "’s Bonus <b>" not in page.inner_text("section.on .tell"):
            problems.append("a score with house rule points doesn't say so")
        page.mouse.move(0, 0)  # resting on a tile would pick it
        before = page.inner_text("section.on .tell")
        page.locator("section.on .chopped").press("ArrowUp")
        if page.inner_text("section.on .tell") == before:
            problems.append(f"{tab} doesn't answer the arrow keys")
    if page.evaluate("window.STATS.games.length === 0") and "0-0" in page.inner_text("main"):
        problems.append(f"{tab} at {width} wide shows a 0-0 record in a league without games")
    if tab.startswith("#years/"):
        extra, turned = page.evaluate("""() => { const y = +location.hash.split("/")[1];
            return [window.STATS.seasons.find(s => s.y === y).extra.length, window.STATS.games.filter(g => g.y === y && g.changed).length] }""")
        text = page.inner_text("section.on")
        if bool(extra) != ("House rule points" in text) or (extra and f"All {extra}" not in text):
            problems.append(f"{tab} doesn't list its {extra} house rule extras")
        if bool(turned) != ("These points changed" in text) or (turned > 1 and f"changed {turned} results" not in text):
            problems.append(f"{tab} doesn't say {turned} results changed")
    if tab == "#season" or tab.startswith("#years/"):
        # The race ends on everyone's regular season points, and nobody's lineup beat their best one
        y = None if tab == "#season" else int(tab.split("/")[1])
        wrong = page.evaluate("""y => { y ??= window.STATS.seasons.at(-1).y; const box = document.querySelector("section.on .race"), rows = window.STATS.rows.filter(r => r.y === y);
            if (!box) return ["everyone"];
            const shown = Object.fromEntries([...box.querySelectorAll(".order button")].map(b => [b.dataset.m, +b.querySelector("b").textContent]));
            return rows.filter(r => !(Math.abs(shown[r.m] - r.rp) < .06) || window.STATS.seasons.find(s => s.y === y).weekly.left[r.m].some(x => x < 0)).map(r => r.m) }""", y)
        problems += [f"the points race in {tab} is wrong for {m}" for m in wrong]
        wild = page.evaluate("y => (y ? window.STATS.seasons.find(s => s.y === y) : window.STATS.seasons.at(-1)).wild", y)
        if bool(wild) != ("with the most points outside the top" in page.inner_text("section.on")):
            problems.append(f"{tab} is wrong about playoff spots by points")
        race = page.locator("section.on .race")
        # Playing starts the race over, and the slider stops it on a week
        weeks, finish = int(race.locator("input").get_attribute("max")), race.locator(".lanes").inner_text()
        race.locator(".go").click()
        page.wait_for_timeout(150)
        if weeks > 1 and (race.locator(".go").inner_text() != "Pause" or race.locator(".lanes").inner_text() == finish):
            problems.append(f"the points race in {tab} doesn't play")
        race.locator("input").fill(str(weeks))
        race.locator("input").dispatch_event("input")
        if race.locator(".go").inner_text() != "Play" or race.locator(".lanes").inner_text() != finish:
            problems.append(f"the points race in {tab} doesn't stop where the slider is")
        led = page.evaluate("[...document.querySelectorAll('section.on .reign > div > span')].reduce((t, e) => t + +e.style.flexGrow, 0)")
        if led != weeks:
            problems.append(f"the points race in {tab} has a leader for {led} of {weeks} weeks")
        race.locator("[data-v=gap]").click()
        race.locator(".order button").last.click()
        before = race.locator(".wk").inner_text()
        race.locator("svg").press("ArrowLeft")
        if before != "After week 1" and race.locator(".wk").inner_text() == before:
            problems.append(f"the points race in {tab} doesn't answer the arrow keys")
        if "Management" not in page.inner_text("section.on"):
            problems.append(f"{tab} has no management table")
    if tab == "#elo":
        # 1500 is the average every week, and the arrow keys read the chart
        off = page.evaluate("""() => window.STATS.seasons.flatMap(s => s.elo.w.map((w, i) => { const v = Object.values(s.elo.r).map(a => a[i]);
            return [s.y, w, v.reduce((a, b) => a + b) / v.length] })).filter(x => !(Math.abs(x[2] - 1500) <= .5)).map(x => x.join(" "))""")
        problems += [f"ratings don't average 1500 in {x}" for x in off[:3]]
        page.mouse.move(0, 0)
        page.wait_for_selector(".elo svg circle")
        for name in (page.locator("#em option").first.inner_text(), page.locator("#em option").last.inner_text()):
            page.select_option("#em", name)
            before = page.inner_text(".elo .read")
            page.locator(".elo svg").press("ArrowLeft")
            if name not in before or page.inner_text(".elo .read") == before:
                problems.append(f"the ratings chart at {width} wide doesn't show {name} or answer the arrow keys")
        # The leaderboard starts on current ratings, highest first, and every column sorts both ways
        rows = lambda: page.evaluate("""() => { const t = document.querySelector("#etab table"), k = [...t.tHead.rows[0].cells].findIndex(c => c.ariaSort);
            const end = window.STATS.seasons.at(-1).y, on = m => window.STATS.rows.some(r => r.m === m && r.y === end);
            return [k, t.tHead.rows[0].cells[k].ariaSort, [...t.tBodies[0].rows].filter(r => k !== 1 || !/ in \\d{4}|\\nin/.test(r.cells[1].innerText)).map(r => k ? parseInt(r.cells[k].innerText) || 0 : r.cells[0].innerText.trim().toLowerCase()), t.tBodies[0].rows.length] }""")
        k, way, _, count = rows()
        if (k, way) != (1, "descending"):
            problems.append("the Elo leaderboard doesn't start on current ratings, highest first")
        for col in (1, 2, 3, 4, 0):
            seen = []
            for _ in range(2):
                if not (col == 1 and not seen):  # it starts on this one
                    page.locator(f"#etab [data-k='{col}']").click()
                k, way, values, n = rows()
                seen.append(way)
                if k != col or n != count or (col and values != sorted(values, reverse=way == "descending")):
                    problems.append(f"column {col} of the Elo leaderboard at {width} wide doesn't sort {way}")
            if len(set(seen)) != 2:
                problems.append(f"column {col} of the Elo leaderboard only sorts one way")
        page.locator("#etab [data-k='1']").click()
    if tab == "#season":
        shown = page.evaluate("""() => { const s = window.STATS.seasons.at(-1), h = [...document.querySelectorAll("section.on h3")].map(e => e.textContent);
            return [h.includes("Power rankings"), !!s.next === h.some(t => t.endsWith(" odds")), document.querySelectorAll(".odds li").length === (s.next?.games.length || 0)] }""")
        if not all(shown):
            problems.append(f"the season page at {width} wide is missing its power rankings or the next games' odds")
    if tab == "#season" or tab.startswith("#years/"):
        text, want = page.inner_text("section.on"), page.evaluate("""() => { const s = window.STATS.seasons.find(s => s.y === (+location.hash.split("/")[1] || window.STATS.seasons.at(-1).y));
            return [!!s.draft, !!s.consol, !!s.ties, s.draft?.picks.length, s.size] }""")
        for on, heading in zip(want, ("Next draft order", "Consolation bracket", "games against each other, then points")):
            if on != (heading in text):
                problems.append(f"{tab} at {width} wide {'is missing' if on else 'shows'}: {heading}")
        if want[0] and want[3] != want[4]:
            problems.append(f"the next draft has {want[3]} picks for {want[4]} teams")
    if tab == "#winnings":
        # Every dollar the settings pay out is on the page once
        paid, due = page.evaluate("""() => [[...document.querySelector("section.on table").tBodies[0].rows].reduce((t, r) => t + +r.cells[1].innerText.replace(/[$,]/g, ""), 0),
            window.STATS.seasons.filter(s => !s.live).reduce((t, s) => t + window.LEAGUE.winnings[s.y].pay.reduce((a, b) => a + b), 0)]""")
        if abs(paid - due) > .01:
            problems.append(f"the winnings page adds up to {paid}, not {due}")
    if tab.startswith("#draft"):
        dynasty, first, valued, picks, text = page.evaluate("""() => { const S = window.STATS, V = S.rookie, y = S.seasons.at(-1).y;
            return [!!S.dynasty, S.seasons.length === 1, !!V, V ? V.picks.filter(p => p.y === y).length : 0, document.querySelector("section.on").innerText] }""")
        wanted = [] if not dynasty else ["No rookie draft"] if first else ["rookie draft", *(["Every pick", "In all of dynasty", "Made-up values"] if valued and tab.endswith("/now") else [])]
        problems += [f"{tab} at {width} wide doesn't say {w}" for w in wanted if w.lower() not in text.lower()]
        if dynasty and first is False and str(page.evaluate("window.STATS.seasons[0].y")) in text:
            problems.append(f"{tab} counts the startup draft")
        if valued and picks and tab.endswith("/now") and page.locator("section.on [data-pane=now] tbody tr").count() != picks:
            problems.append(f"{tab} at {width} wide doesn't list all {picks} picks")
    if tab == "#draft":
        # Every past draft has a full page of its own
        drafts = page.evaluate("""() => { const S = window.STATS; return S.seasons.filter(s => S.yearly && (!S.dynasty || s.rookies)).map(s => [s.y,
            S.yearly[s.y].steals[0]?.p, S.rookie ? S.rookie.picks.filter(p => p.y === s.y).length : 0]) }""")
        links = page.locator("section.on .which a:visible")
        if links.count() != (len(drafts) + 1 if len(drafts) > 1 else 0):
            problems.append(f"the draft room at {width} wide links to {links.count()} drafts, not {len(drafts)}")
        for year, best, picks in drafts if len(drafts) > 1 else []:
            page.locator(f"section.on .which a[href='#draft/{year}']:visible").click()
            page.wait_for_function("y => document.querySelector('.which:not([hidden] *) [aria-current]')?.textContent === y", arg=str(year))
            text = page.inner_text("section.on")
            if (best and best not in text) or f"Best drafter in {year}" not in text and (picks or not dynasty):
                problems.append(f"the {year} draft at {width} wide is missing its results")
            if picks and page.locator("section.on [data-pane=year] tbody tr").count() != picks:
                problems.append(f"the {year} draft at {width} wide doesn't list all {picks} picks")
            problems += [f"the {year} draft at {width} wide shows {b}" for b in BROKEN if b in page.inner_text("body")]
            if page.evaluate("document.documentElement.scrollWidth > innerWidth + 1"):
                problems.append(f"the {year} draft is wider than a {width} screen")
        page.evaluate("location.hash = '#draft'")
        page.wait_for_selector("section.on [data-pane=all]")
    if tab == "#swap":
        # With their own schedule, everyone keeps the record their head-to-head games gave them
        wrong = page.evaluate("""() => { const y = +document.querySelector("#sy").value, won = {};
            for (const g of window.STATS.games) if (g.y === y && g.k === "regular" && g.win) won[g.win] = (won[g.win] || 0) + 1;
            return [...document.querySelectorAll("#sgrid button")].filter(b => b.dataset.a === b.dataset.b
                && +b.textContent.split("-")[0] !== (won[b.dataset.a] || 0)).map(b => b.dataset.a) }""")
        problems += [f"the swap page changes {m}'s real record" for m in wrong]
        page.locator("#sgrid button").last.click()
    if tab == "#goat":
        before = page.inner_text("#ranks")
        for dial in page.locator(".dials input").all():
            dial.fill("0")
        if "Turn something up" not in page.inner_text("#gsay"):
            problems.append("the GOAT page has a winner with every slider at zero")
        page.locator(".dials input").nth(2).fill("10")
        if not page.url.endswith("#goat/0-0-10-0-0"):
            problems.append("the GOAT link doesn't keep the settings")
        page.click("#gback")
        if page.inner_text("#ranks") != before:
            problems.append("starting over doesn't bring back the first ranking")
    if tab == "#home" and page.locator("#bump [role=button]").count() and page.locator("#bump").is_visible():
        page.locator("#bump [role=button]").first.press("Enter")
        if not page.locator("#s-home .zoom").first.is_visible() or "Week" not in page.inner_text("#s-home .tell"):
            problems.append("a finish doesn't open its season")
    text = page.inner_text("body")
    return problems + [f"{tab} at {width} wide shows {b} after pressing things" for b in BROKEN if b in text]


def try_mode(page, width):
    """Light and dark stick after a reload, and auto goes back to following the device."""
    problems, back = [], lambda: page.evaluate("getComputedStyle(document.querySelector('#page')).backgroundColor")
    shades = {}
    for choice in ("dark", "light", "auto"):
        page.click(f"#mode [data-v={choice}]")
        page.reload(timeout=30000)
        shades[choice] = back()
        if page.get_attribute(f"#mode [data-v={choice}]", "aria-pressed") != "true":
            problems.append(f"{choice} mode at {width} wide is forgotten after a reload")
    page.emulate_media(color_scheme="dark")
    if shades["light"] == shades["dark"] or shades["auto"] != shades["light"] or back() != shades["dark"]:
        problems.append(f"light and dark at {width} wide don't show the right colors: {shades}")
    page.emulate_media(color_scheme="light")
    return problems


def try_themes(page, width):
    """Every theme changes the page right away, reads well in light and dark, and stays after a reload."""
    problems, seen = [], set()
    names = page.eval_on_selector_all(".look", "all => all.map(b => b.value)")
    for scheme in ("light", "dark"):
        page.emulate_media(color_scheme=scheme)
        page.click("#palette")
        for name in names:
            page.click(f".look[value={name}]")
            shades, weak = page.evaluate("""() => {
                const paint = document.createElement("canvas").getContext("2d", {willReadFrequently: true});
                const rgb = c => { paint.clearRect(0, 0, 1, 1); paint.fillStyle = c; paint.fillRect(0, 0, 1, 1); return [...paint.getImageData(0, 0, 1, 1).data] };
                const lum = c => rgb(c).slice(0, 3).map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4).reduce((t, v, i) => t + v * [.2126, .7152, .0722][i], 0);
                const probe = document.body.appendChild(document.createElement("i")), of = v => { probe.style.color = `var(--${v})`; return getComputedStyle(probe).color };
                const ratio = (a, b) => { const [x, y] = [lum(of(a)), lum(of(b))].sort((p, q) => q - p); return (x + .05) / (y + .05) };
                const weak = [["ink", "bg"], ["ink", "card"], ["soft", "bg"], ["soft", "card"], ["fi", "frame"], ["fsi", "fs"], ["on-hot", "hot"], ["fi", "panel"], ["fm", "panel"]].filter(([a, b]) => ratio(a, b) < 4.4).map(p => p.join(" on "));
                probe.className = "wkey";
                const apart = (a, b) => Math.hypot(...rgb(of(a)).map((v, i) => v - rgb(of(b))[i]));
                // A league's own two colors can be anything, even near black, so only the themes promise this
                if (document.documentElement.dataset.look !== "league") ["hot", "w1", "w2", "w3", "w4", "w5", "bg"].forEach((a, i, all) => { for (const b of all.slice(i + 1)) if (apart(a, b) < 25) weak.push(`${a} beside ${b} on the wall`) });
                const all = ["frame", "bg", "card", "ink", "hot"].map(of).join(); probe.remove(); return [all, weak] }""")
            if weak:
                problems.append(f"the {name} theme in {scheme} at {width} wide is hard to read: {', '.join(weak)}")
            seen.add(shades)
        page.click("#looks form button")
    if len(seen) != 2 * len(names):
        problems.append(f"{2 * len(names) - len(seen)} of the themes at {width} wide look the same as another")
    page.reload(timeout=30000)
    if page.get_attribute("html", "data-look") != names[-1]:
        problems.append(f"the theme at {width} wide is forgotten after a reload")
    page.evaluate("localStorage.removeItem('look')")
    page.emulate_media(color_scheme="light")
    page.reload(timeout=30000)
    return problems


def try_new(page, width):
    """A first visit announces nothing. After that: one card, marks that go once something is opened, and each week's news once."""
    problems, card = [], page.locator("#card")
    def back_with(known):
        page.evaluate("k => { localStorage.news = JSON.stringify(k); location.hash = '' }", known)
        page.reload(timeout=30000)
    if card.is_visible() or page.locator(".flagged").count():
        problems.append(f"a first visit at {width} wide gets an announcement")
    if page.evaluate("window.LEAGUE.hide.includes('new')"):
        back_with({"seen": [], "told": [], "week": ""})
        return problems + (["What's new is hidden but still announced"] if card.is_visible() or page.locator(".flagged").count() else [])
    entries = page.eval_on_selector_all("#s-new [data-new]", "all => all.map(e => [e.dataset.new, e.querySelector('a.btn')?.getAttribute('href')])")
    # Every entry leads to something that is there, and opening it clears its mark
    for name, link in entries:
        back_with({"seen": [n for n, _ in entries if n != name], "told": [], "week": ""})
        if not card.is_visible() or card.locator(".nw").inner_text() != "New":
            problems.append(f"{name} isn't announced at {width} wide")
            continue
        if link and not page.locator(".flagged:visible").count():
            problems.append(f"nothing at {width} wide is marked for {name}")
        card.locator("a, .opener").click()
        try:
            page.wait_for_function("n => JSON.parse(localStorage.news).seen.includes(n)", arg=name)
        except Error:
            problems.append(f"the card for {name} at {width} wide leads nowhere")
        if card.is_visible() or page.locator(".flagged").count():
            problems.append(f"{name} is still marked at {width} wide after opening it")
        if link and "/" in link and not page.evaluate("[...document.querySelectorAll('section.on h3')].some(h => h.querySelector('.nw') && h.getBoundingClientRect().top >= 0 && h.getBoundingClientRect().top < innerHeight)"):
            problems.append(f"{link} at {width} wide doesn't open at its heading")
        page.keyboard.press("Escape")
    # Closing the card closes older ones too, then the week's news gets one turn
    back_with({"seen": [], "told": [], "week": ""})
    if entries:
        card.locator(".shut").click()
        page.reload(timeout=30000)
    news = page.evaluate("window.LEAGUE.news")
    if card.is_visible() != news or (news and " is in" not in card.inner_text()):
        problems.append(f"the week's news at {width} wide {'is missing' if news else 'shows, though it is off'}")
    if news and card.is_visible():
        card.locator(".shut").click()
        page.reload(timeout=30000)
        if card.is_visible():
            problems.append(f"the week's news at {width} wide comes back after closing it")
    if ("Week" in page.locator("#s-new .cols").text_content()) != news:
        problems.append("the What's new page doesn't follow league_news")
    back_with({"seen": [n for n, _ in entries], "told": [], "week": "none"})
    page.evaluate("localStorage.removeItem('news')")
    page.reload(timeout=30000)
    return problems


def look(browser, dist, least):
    problems = []
    for width in (1300, 390):
        page = browser.new_page(viewport={"width": width, "height": 850})
        page.on("pageerror", lambda e: problems.append(f"page error: {e.message}"))
        page.route("https://**", lambda r: r.abort())  # fonts aren't needed here
        page.goto((dist / "index.html").as_uri())
        page.set_default_timeout(5000)
        if problems:
            return problems
        links = lambda where: page.eval_on_selector_all(where, "a => a.map(x => x.getAttribute('href'))")
        pages = []
        for tab in links("#tabs a"):
            page.evaluate("h => { location.hash = h }", tab)
            page.wait_for_function("h => document.querySelector('#tabs [aria-current]')?.hash === h", arg=tab)
            pages += links("#sub a") if page.locator("#sub").is_visible() else [tab]
        problems += try_new(page, width)
        problems += try_mode(page, width)
        problems += try_themes(page, width)
        if len(pages) < least:
            problems.append(f"only {len(pages)} pages")
        # Every page, then the first and last manager and season
        extra = [links(f"{where} a") for where in ("#pins", "#yearbar") if page.locator(where).get_attribute("hidden") is None]
        for tab in pages + [x for some in extra for x in dict.fromkeys((some[0], some[-1]))]:
            page.evaluate("h => new Promise(done => { if (location.hash === h) return done(); addEventListener('hashchange', done, { once: true }); location.hash = h })", tab)
            page.wait_for_selector(f"#s-{tab[1:].split('/')[0]}.on")
            text = page.inner_text("body")
            problems += [f"{tab} at {width} wide shows {b}" for b in BROKEN if b in text]
            # The browser jumps to anything whose id matches the address, so links would open partway down
            if page.locator(f"[id='{tab[1:].split('/')[0]}']").count():
                problems.append(f"something on the page is named {tab[1:]}, like its address")
            problems += try_wall(page, width) if tab == "#wall" else try_extras(page, tab, width)
            broken = page.evaluate("""() => [...document.querySelectorAll("section.on :is(.foe b, .face b, .hello h2, .radar h3)")].filter(e => {
                const box = document.createRange(); box.selectNodeContents(e);
                return e.parentElement.getClientRects().length && !/\\s/.test(e.textContent) && new Set([...box.getClientRects()].map(r => Math.round(r.top))).size !== 1 || e.textContent.length > 9 && box.getBoundingClientRect().right > e.parentElement.getBoundingClientRect().right + 2 }).map(e => e.textContent)""")
            broken += page.evaluate("""() => [...document.querySelectorAll("section.on .face:has(> strong) b")].filter(e => {
                const box = document.createRange(); box.selectNodeContents(e);
                const a = box.getBoundingClientRect(), b = e.closest(".face").querySelector(":scope > strong").getBoundingClientRect();
                return a.width && a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top }).map(e => e.textContent)""")
            if broken:
                problems.append(f"{tab} at {width} wide hides, breaks up or covers the names {', '.join(broken[:3])}")
            if page.evaluate("document.documentElement.scrollWidth > innerWidth + 1"):
                problems.append(f"{tab} is wider than a {width} screen")
        page.close()
    return problems


def try_card(dist):
    """The link preview: a picture that isn't blank, and a page for the worker that says where it is."""
    problems, home = [], json.loads((dist.parent / "build" / "home.json").read_text(encoding="utf-8"))
    with Image.open(dist / "card.png") as img:
        if img.size != (1200, 630) or len(img.getcolors(1 << 20) or range(99)) < 20:
            problems.append("the share card is blank or the wrong size")
    if (dist / "card.png").stat().st_size > 600_000:
        problems.append("the share card is too heavy for chats")
    if f'property="og:image" content="{home["site"]}/card.png?v=' not in home["html"] or "{{" in home["html"].partition("<style>")[0]:
        problems.append("the page doesn't say where the share card is")
    if len(home["html"].encode()) > 1_000_000:
        problems.append("the page is over Apple's 1 MB limit for link previews")
    return problems


def try_worker(tmp):
    """The worker has to put in the address each request came to, and leave everything but the home page alone."""
    home = {"html": '<meta content="https://x.invalid/card.png">', "site": "https://x.invalid", "headers": {"X-Robots-Tag": "noindex"}, "version": "v1"}
    source = (ROOT / "src" / "worker.js").read_text(encoding="utf-8")
    line = 'import home from "../build/home.json";'
    (tmp / "worker.mjs").write_text(source.replace(line, f"const home = {json.dumps(home)};"), encoding="utf-8")
    (tmp / "ask.mjs").write_text("""import worker from "./worker.mjs";
const ask = async (path, init) => { const r = await worker.fetch(new Request("https://a.b.workers.dev" + path, init), {}); return [r.status, r.headers.get("x-robots-tag"), await r.text()] };
console.log(JSON.stringify([await ask("/"), await ask("/?from=chat"), await ask("/", { headers: { "if-none-match": 'W/"v1"' } }), await ask("/api/posts"), await ask("/nope")]));""")
    r = subprocess.run(["node", tmp / "ask.mjs"], capture_output=True, text=True)
    if line not in source or r.returncode:
        return [f"the worker didn't run: {r.stderr[-500:]}"]
    page, query, again, posts, nope = json.loads(r.stdout)
    right = [200, "noindex", '<meta content="https://a.b.workers.dev/card.png">']
    return [f"the worker answered {got}" for got, ok in ((page, page == right), (query, query == right), (again, again[0] == 304),
                                                         (posts, posts[0] == 503), (nope, nope[0] == 404)) if not ok]


def try_league(name, league, options):
    full = name.startswith("every page hidden")
    (league / "league.toml").write_text(SETTINGS + (FULL if full else HOUSE if "house rules" in name else '[pages]\nleague_news = false\n' if name == "four teams"
                                                    else RULES if name.startswith("league rules") else '[playoffs]\npoints_spots = 1\n' if name == "playoff spots by points" else ""))
    env = {**os.environ, "LEAGUE_DIR": str(league), "RAW_DIR": str(league / "raw"), "DIST_DIR": str(league / "dist")}
    try:
        if options is None:  # its saved stats have to keep working when the pages change
            shutil.copy(ROOT / "demo" / "stats.json", league)
            run("build.py", env)
        else:
            run("demo.py", env, *options)
            if name == "dynasty, no values":
                (league / "values.json").unlink()
            for script in ("check.py", "stats.py", "build.py"):
                run(script, env)
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
            return try_card(league / "dist") + look(browser, league / "dist", 3 if full else 12 if "--chopped" in (options or []) else 20)
    except (AssertionError, Error) as e:
        return [str(e)]


def main():
    failed = 0
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(os.cpu_count()) as pool:
        folders = [Path(tempfile.mkdtemp(dir=tmp)) for _ in LEAGUES]
        for name, problems in zip(LEAGUES, pool.map(try_league, LEAGUES, folders, LEAGUES.values())):
            failed += bool(problems)
            print(f"{'FAIL' if problems else 'ok  '} {name}")
            for x in dict.fromkeys(problems):
                print("     " + x)
        worker = try_worker(Path(tempfile.mkdtemp(dir=tmp)))
    print(f"{'FAIL' if worker else 'ok  '} the worker sends the home page", *worker, sep="\n     " if worker else "")
    print(f"{len(LEAGUES) - failed} of {len(LEAGUES)} leagues passed")
    failed += bool(worker)
    return failed


if __name__ == "__main__":
    sys.exit(bool(main()))
