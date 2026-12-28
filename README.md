# Fantasy Football League Historian

Turn your fantasy football league into its own history website: champions, all-time standings, every score week by
week, schedule swaps, GOAT sliders, a skill radar for every manager, draft steals and busts, waiver pickups, luck, rivalries, trades and career pages.

Each league runs its own copy, free, on its own Cloudflare account. Nobody else holds your league's data or logins.

> **Early version.** It works with ESPN and Sleeper leagues, and setup still uses the command line. A browser-only setup and
> automatic weekly updates are next.

## Try the demo

You need [uv](https://docs.astral.sh/uv/). The demo league is made up, down to the players.

```
uv run scripts/build.py
```

Then open `dist/index.html`.

## Add your league

1. Make your own **private** copy of this project.
2. Copy `league/league.example.toml` to `league/league.toml`, then fill in your league's name, platform and ID.
   ESPN leagues also need their seasons (2018 or later). Sleeper finds every season from one ID.
3. Sleeper leagues skip this step. If your ESPN league is private, copy `.env.example` to `.env` and paste in your `espn_s2` and `SWID` cookies from
   espn.com. Treat them like a password. They are only sent to ESPN, and git ignores the file.
4. Run these in order:

```
uv run scripts/pull.py      # download every season
uv run scripts/check.py     # compare the numbers with the platform's own standings
uv run scripts/stats.py     # work out the stats
uv run scripts/build.py     # put the site together in dist/
```

5. Open `dist/index.html` and check the names. Fix any under `[[managers]]`, then run the last two again.

Everything you can change is explained in `league/league.example.toml`.
That includes the site's two colors and a color for each manager, which their name, charts and page use.

**On Sleeper:** redraft, keeper, dynasty and chopped (guillotine) leagues work, including ones that also play the weekly
median. In a dynasty league, rookie drafts are judged against the other players drafted. A chopped league can add its own
house rules, such as 100 points when a quarterback makes a tackle. Names start out as Sleeper usernames, and managers get
their Sleeper profile pictures. Sleeper sometimes rescores old games without updating its standings, so `check.py` may
note small differences. Sleeper's data is free for non-commercial use only.

## Put it online

With a free Cloudflare account and [Node.js](https://nodejs.org):

```
npx wrangler deploy
```

The site asks search engines not to list it, but anyone with the link can open it.

### The press box

An optional page where anyone in the league can send in power rankings, recaps and trash talk, and an editor approves
them. To turn it on, set `press_box = true`, deploy, then run:

```
npx wrangler d1 migrations apply DB --remote
npx wrangler secret put ADMIN_KEY      # the editor's passphrase, 12 characters or more
```

## How it fits together

| Folder | What's in it |
| --- | --- |
| `league/` | Your settings, stats and photos. The only folder you change |
| `demo/` | The made-up league shown until yours is set up |
| `site/` | The pages |
| `scripts/` | Download, check, work out stats, build. `demo.py` makes up a league |
| `src/`, `migrations/` | The press box |
| `tests/` | Made-up leagues of many shapes, run through everything |

Run the tests with `uv run tests/test_leagues.py` and `uv run tests/test_sleeper.py`.

Not connected with or endorsed by ESPN or Sleeper.

## License

MIT
