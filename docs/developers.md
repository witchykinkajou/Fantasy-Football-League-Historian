# For developers

## On your own computer

You need [uv](https://docs.astral.sh/uv/). This builds the demo league, which is made up, down to the players. Then open
`dist/index.html`.

```
uv run scripts/build.py
```

For your own league, copy `league/league.example.toml` to `league/league.toml` and fill it in. A private ESPN league also
needs `.env.example` copied to `.env`, with the two cookies from [step 2 of the setup](../README.md#step-2-add-your-espn-login-private-espn-leagues-only). Git ignores that file. Then:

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
| `docs/` | These pages, and the picture in the README |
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
