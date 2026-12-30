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
