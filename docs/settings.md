# Settings and extras

Your settings live in one file, `league/league.toml`. Open it in your copy on GitHub, choose the pencil button, make your
change and save it. Your site updates on its own a few minutes later.

[`league/league.example.toml`](../league/league.example.toml) shows every setting with an example, so you can copy a piece
and change it. If a section like `[colors]` is already in your file, add to it instead of starting a second one.

## Names

Names start out as first names on ESPN, or as usernames on Sleeper. To change one, add this with the team's
number. Your latest setup or update run in the **Actions** tab lists everyone's number under "Work out the stats".

```toml
[[managers]]
team = 3
name = "Sam"
```

If a team changed hands, add `through` for the old manager's last season and `from` for the new one's first:

```toml
[[managers]]
team = 3
name = "Sam"
through = 2023

[[managers]]
team = 3
name = "Alex & Jo"
from = 2024
```

## Colors and theme

```toml
[colors]
primary = "#12372a"
accent = "#f2b134"
theme = "league"
```

`primary` and `accent` are your league's colors. `theme` is what your site starts with: `"league"` for your own colors, or
the name of a theme from [`site/themes.toml`](../site/themes.toml). Without it, your site starts with your colors if you set
them, and Flexoki if you didn't.

The palette button on your site switches between all of them. Each visitor's choice is their own. Every manager gets a
color automatically and keeps it in every theme. To pick one yourself, add it under `[colors.managers]`.

The themes follow the colors of community themes for Obsidian: [Minimal](https://github.com/kepano/obsidian-minimal),
[Things](https://github.com/colineckert/obsidian-things), [Catppuccin](https://github.com/catppuccin/obsidian),
[Rosé Pine](https://github.com/sspaeti/obsidian_rose_pine), [Everforest](https://github.com/0xglitchbyte/obsidian_everforest),
[Flexoki](https://github.com/kepano/flexoki-obsidian) and [Tokyo Night](https://github.com/tcmmichaelb139/obsidian-tokyonight).
This project isn't connected with or endorsed by Obsidian.

## Photos

Upload one picture for each manager to `league/photos/`, named after them, like `Sam.jpg`. JPG, PNG, HEIC and WebP work.
[`league/README.md`](../league/README.md) has the details.

Sleeper leagues start with everyone's Sleeper profile picture. A photo you upload wins. To use team pictures instead, set
`pictures = "team"` under `[league]`, or `"none"` for initials.

## Rivalries

Without any, your site shows the pairs who've played the most. To pick your own:

```toml
[[rivalries]]
managers = ["Sam", "Alex & Jo"]
story = "It started with a bad trade."
```

## House rules

Give points your platform can't score, in any kind of league. This one is worth 100 points each time a starting
quarterback makes a tackle:

```toml
[[house_rules]]
position = "QB"
stat = "tackle"
points = 100
```

The points go into the scores, and wins, records and the title follow. A playoff game before the last round keeps its
result, because the team that moved on is the one that played the next game.

## Playoff spots by points

Some leagues save the last playoff spot for the team with the most points, whatever its record. With six playoff teams, this
gives the 6th seed to the highest scorer outside the top 5:

```toml
[playoffs]
points_spots = 1
```

The standings follow it during the regular season. After that your site uses your platform's own seeds, so set the bracket
there to match.

## Ties

To seed teams with the same record by the games they played against each other, then by points:

```toml
[standings]
tiebreaker = "head_to_head"
```

If more than two teams are tied, all their games against each other count together. On ESPN this only changes the current
regular season, because ESPN shares its real seeds after that. Sleeper doesn't, so there it also sets the seeds of past
seasons.

## Next draft order

The season page can follow the order of the next draft. Teams that missed the playoffs pick first, then the playoff teams
by finish, with the champion last:

```toml
[draft_order]
missed_playoffs = "max_points"
fifth_place_game = "winner_first"
```

`missed_playoffs` is how the teams that missed the playoffs are ordered, lowest first: `"record"`, `"points"` or
`"max_points"`, which is what a manager's best lineup would have scored each week. Leave out `fifth_place_game` if the loser
of that game picks before the winner. On Sleeper, the page also shows who holds each first-round pick after trades.

## Consolation bracket

```toml
[consolation]
seeding = "max_points"
prize = "Pick 2.11"
```

Season pages then show the bracket for teams that missed the playoffs, and the Playoffs page lists its winners. `seeding`
is `"record"`, `"points"` or `"max_points"`, highest first, and shows who would be in it before it starts. Add
`from = 2024` if your league started it later. If a winner is missing or wrong, type the right one:

```toml
[consolation.results]
2024 = "Sam"
```

## Winnings

This adds a page that ranks managers by the money they've won. **Anyone with your site's link can see it.**

```toml
[[winnings]]
payouts = [700, 200, 100]
dues = 100
```

`payouts` are for 1st place, 2nd place and so on. `dues` is what a season costs each manager, and you can leave it out. If
the amounts changed, add one `[[winnings]]` for each, with `from` and `through` seasons. For another currency, add
`currency = "€"`.

## Lore, last place and headlines

You can also add league stories and punishments, decide how last place works, reword the headlines, and hide pages you don't
want. The [example file](../league/league.example.toml) has all of them.

## Link previews

Messages, Sleeper and most other chats show a card with your league's name, your latest champion and everyone's finishes. It
redraws itself with each update. Links you already sent may keep the old picture.

## What's new

A small card in the sidebar tells visitors about new features, and the What's new page in the League wiki keeps the list
next to your league's latest headlines. Each browser remembers what it's seen, and a first visit announces nothing.

To turn it all off, add `"new"` to `hide` under `[pages]`. To leave out only the headlines, set `league_news = false` there.

## Updates

Each update first gets this project's latest release, then the new scores. The bottom of every page says which version
you have.

Your settings, stats, photos and `wrangler.jsonc` are never touched. Edits you make to any other file are replaced. To
change the code yourself, or to stay on the version you have, add `auto_update = false` under `[league]`.

## How the Elo ratings work

1500 is always your league's average. Someone rated 100 points higher has a 64% chance to win.

Each week compares a manager's score with the whole league's. Their own game counts for a quarter of it, so a lucky schedule
doesn't help much. Your site works out how many players stayed on their rosters between seasons, so ratings carry over more
in dynasty and keeper leagues than in redraft ones. Chopped leagues use the weekly scores alone.
[`scripts/elo.py`](../scripts/elo.py) has the details.

## How dynasty draft grades work

The draft room grades only the rookie drafts and leaves out the startup draft. It compares the order a player was drafted
at his position with where his value ranks today among the players drafted with him. Values come from real trades, by
[RosterAudit](https://rosteraudit.com), and each update gets new ones.

Sleeper says which leagues are dynasty leagues. On ESPN, set `dynasty = true` under `[league]`.

## Good to know about Sleeper

Leagues that also play the weekly median work. Sleeper sometimes rescores old games without updating its standings, so an
update may note small differences. Sleeper's data is free for non-commercial use only.
