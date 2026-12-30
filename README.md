# Fantasy Football League Historian

Turn your fantasy football league into its own history website: champions, all-time standings, Elo ratings and win odds,
every score week by week, a points race, points left on the bench, schedule swaps, GOAT sliders, a skill radar for every
manager, draft steals and busts, waiver pickups, luck, rivalries, trades and career pages.

Each league runs its own copy, free, on its own Cloudflare account. Nobody else holds your league's data or logins.

It works with ESPN and Sleeper leagues, and setup happens in your browser. What's in each version is on the
[releases page](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/releases).

## Add your league

You need a free [GitHub](https://github.com/signup) account and a free [Cloudflare](https://dash.cloudflare.com/sign-up)
account. Everything happens in your browser.

**1. Make your copy.** At the top of this page, choose **Use this template**, then **Create a new repository**. Name it
whatever you like, in lowercase letters, numbers and dashes, because the name becomes part of your site's address. Choose
**Private**, because it will hold your league's names.

**2. Private ESPN leagues only: add your login.** Skip this for Sleeper, or if anyone can view your ESPN league.
On a computer, sign in at espn.com and find the cookies named `espn_s2` and `SWID`. In Chrome, right-click the page and
choose Inspect, then Application, Cookies, `https://www.espn.com`. In your copy on GitHub, open **Settings**, **Secrets
and variables**, **Actions**, and add two repository secrets named `ESPN_S2` and `SWID`. Treat them like a password.
GitHub keeps them hidden, and they are only sent to ESPN.

**3. Fill in the form.** In your copy, open the **Actions** tab, choose **1. Set up my league**, then **Run workflow**.
Pick your platform and paste your league's ID or web address. It takes a few minutes. Open the finished run to see what it
found. ❌ means nothing was saved, and it says why.

**4. Put it online.** In [Cloudflare](https://dash.cloudflare.com/?to=/:account/workers-and-pages), choose **Create
application**, then **GitHub**, and pick your copy. Check that the project name matches your copy's name, leave the other boxes
as they are, and choose **Save and Deploy**. You get an address ending in `workers.dev` to share with your league.

The site asks search engines not to list it, but anyone with the link can open it.

### After that

- **New scores show up on their own** every Tuesday and Thursday from September to January. A new season is added once your
  league starts playing it. To update right away, run **2. Update my league** in the Actions tab.
- **New pages and fixes arrive the same way.** Each update first gets this project's latest release, and the bottom of
  every page says which one you have. Your settings, stats, photos and `wrangler.jsonc` are never touched, but edits you
  make to any other file are replaced. To change the code yourself, or to stay on the version you have, add `auto_update = false` under `[league]` in `league/league.toml`.
- **Visitors hear about it.** A small card in the sidebar announces what's new, a mark shows where it is, and the What's new
  page in the League wiki keeps the list, next to the league's own headlines from the latest weeks. Each browser remembers
  what it has seen, and a first visit announces nothing. To turn it off, add `"new"` to `hide` under `[pages]`, or set
  `league_news = false` there to leave out only the headlines.
- **Change names, colors, rivalries and more** by editing `league/league.toml` on GitHub with the pencil button. Saving it
  updates the site. `league/league.example.toml` explains every setting.
- **Pick a theme.** The palette button on the site switches between your league's colors and seven themes, and each visitor's
  choice is their own. Sites start with Flexoki, or with your league's colors once you set them. To choose another, set `theme`
  under `[colors]`. Managers keep their colors in all of them.
- **Add your own house rules** in the same file. Any league can have them, such as 100 points when a quarterback makes a
  tackle. The points go into the scores, and wins, records and the title follow. A playoff game before the last round keeps
  its result, because the team that moved on is the one that played the next game.
- **Add photos** by uploading them to `league/photos/`. `league/README.md` says how to name them.
- **Share the link in your group chat.** Messages, Sleeper and most other chats show a card with the league's name,
  your latest champion and everyone's finishes. It redraws itself with each update. Links you already sent may keep the
  old picture.
- **If an update fails,** GitHub emails you and the site stays as it was. For a private ESPN league, the usual reason is an
  expired login, so repeat step 2.
- **If you made your copy public,** GitHub turns off the weekly updates after 60 days without a change. Turn them back on
  in the Actions tab.

**About the Elo ratings:** 1500 is always your league's average, and someone rated 100 points higher has a 64% chance to win.
Each week compares a manager's score with the whole league's, and their own game counts for a quarter of it, so a lucky schedule
doesn't help much. The site works out how many players stayed on their rosters between seasons, so ratings carry over more in
dynasty and keeper leagues than in redraft ones. Chopped leagues use the weekly scores alone. `scripts/elo.py` has the details.

**On Sleeper:** redraft, keeper, dynasty and chopped (guillotine) leagues work, including ones that also play the weekly
median. Names start out as Sleeper usernames, and managers get their Sleeper profile pictures. Sleeper sometimes rescores old games without updating its
standings, so `check.py` may note small differences. Sleeper's data is free for non-commercial use only.

**In dynasty leagues,** the draft room grades only the rookie drafts, not the startup draft. It compares the order a player
was drafted at his position with where his value ranks today among the players drafted with him. Values come from real
trades, by [RosterAudit](https://rosteraudit.com), and each update gets new ones. Sleeper says which leagues are dynasty
leagues. On ESPN, set `dynasty = true` under `[league]` in `league/league.toml`.

### The press box

An optional page where anyone in the league can send in power rankings, recaps and trash talk, and an editor approves
them. To turn it on:

1. In Cloudflare, under **Storage & databases**, open **D1** and create a database named `league-history-posts`. In its
   **Console**, paste in everything from `migrations/0001_posts.sql` and run it. Copy the database's ID.
2. In your copy on GitHub, edit `wrangler.jsonc`: take the slashes off the last two lines and paste in the ID.
3. In `league/league.toml`, add `[pages]` on its own line at the end, then `press_box = true` below it.
4. In Cloudflare, open the project's **Settings**, then **Variables and Secrets**, and add a secret named `ADMIN_KEY`. It's
   the editor's passphrase, so use 12 characters or more.

## On your own computer

You need [uv](https://docs.astral.sh/uv/). This builds the demo league, which is made up, down to the players. Then open
`dist/index.html`.

```
uv run scripts/build.py
```

For your own league, copy `league/league.example.toml` to `league/league.toml` and fill it in. A private ESPN league also
needs `.env.example` copied to `.env`, with the two cookies from step 2. Git ignores that file. Then:

```
uv run scripts/update.py    # download, check, work out the stats and build
npx wrangler deploy         # put it online, with Node.js installed
```

`update.py` runs `pull.py`, `check.py`, `stats.py` and `build.py` in order, and each also runs alone.

## How it fits together

| Folder | What's in it |
| --- | --- |
| `league/` | Your settings, stats and photos. The only folder you change |
| `demo/` | The made-up league shown until yours is set up |
| `site/` | The pages |
| `scripts/` | Download, check, work out stats, build. `demo.py` makes up a league |
| `src/`, `migrations/` | Sends the home page with its link preview, and runs the press box |
| `.github/workflows/` | The setup form, the weekly update, and this project's own tests |
| `tests/` | Made-up leagues of many shapes, run through everything |

Run the tests with `uv run tests/test_leagues.py`, `uv run tests/test_sleeper.py`, `uv run tests/test_setup.py`,
`uv run tests/test_latest.py` and `uv run tests/test_elo.py`.

When you add something league members would notice, give it an entry at the top of `site/new.js`, in the same change.

### Versions and releases

Copies only get released versions. Changes merged to `main` wait there until the next one.

- **With each change,** add a line under `## Next` at the top of the versions in `CHANGELOG.md`. Start that section if it
  isn't there.
- **To release,** rename `## Next` to the new number and put the same number in `scripts/version.txt`. Once that's on `main`
  and passes every test, GitHub makes the release with those notes and moves the `release` branch, where copies get their
  updates.
- **Picking the number:** the last one goes up for fixes (1.0.1), the middle one for anything new (1.1.0), and the first one
  when people with a copy have to do something themselves (2.0.0).

The themes in `site/themes.toml` follow the colors of community themes for Obsidian: [Minimal](https://github.com/kepano/obsidian-minimal),
[Things](https://github.com/colineckert/obsidian-things), [Catppuccin](https://github.com/catppuccin/obsidian),
[Rosé Pine](https://github.com/sspaeti/obsidian_rose_pine), [Everforest](https://github.com/0xglitchbyte/obsidian_everforest),
[Flexoki](https://github.com/kepano/flexoki-obsidian) and [Tokyo Night](https://github.com/tcmmichaelb139/obsidian-tokyonight).

Not connected with or endorsed by ESPN, Sleeper or Obsidian.

## License

MIT
