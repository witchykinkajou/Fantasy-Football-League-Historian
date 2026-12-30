# Changelog

Every version of the project, newest first. Each one is also on the
[releases page](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/releases).

## 1.4.0

Your league's own rules: tiebreakers, the draft order, the consolation bracket and winnings. Each one is off until you turn
it on in `league/league.toml`.

- **Head-to-head tiebreaker.** Teams with the same record can be seeded by their games against each other, then points.
- **Next draft order.** The season page follows who would pick where, by record, points or max points. On Sleeper it also
  shows who holds each first-round pick after trades.
- **Consolation bracket.** Season pages show who's in it, its games and its winner, and the Playoffs page lists every
  winner. Add the prize if there is one.
- **Winnings.** A new All time page ranks managers by the money they've won, and what's left after dues if you add them.

**If you already have a copy,** there's nothing you have to do unless you want one of these.
[Settings](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/blob/main/docs/settings.md#ties) shows what to add.

## 1.3.0

Playoff spots that go to the most points.

- Leagues that give their last playoff spots to the teams with the most points, whatever their record, can say so with
  `points_spots` under `[playoffs]` in `league/league.toml`. The seeds follow it all through the regular season, and the
  season page says who holds the spot.

**If you already have a copy,** there's nothing you have to do unless your league has this rule.
[Settings](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/blob/main/docs/settings.md#playoff-spots-by-points)
shows what to add.

## 1.2.0

An easier setup, with a new guide and any name you like.

- Name your copy whatever you want. The setup form gives your site the same name, so Cloudflare takes it without any
  extra steps. Copies that are already set up keep the name and address they have.
- The [setup guide](https://github.com/witchykinkajou/Fantasy-Football-League-Historian#set-up-your-league) is new, with a
  check at the end of every step and fixes for common problems.
- Settings, the press box and the developer notes have their own pages in `docs`.
- Setup and update runs list every team's number, which you need when you change a manager's name.

**If you already have a copy,** there's nothing you have to do. Run **2. Update my league** in its Actions tab, or wait for
the next scheduled update.

## 1.1.0

A new draft room, with a page for every draft your league has had.

**Dynasty leagues**

- The draft room now looks only at rookie drafts. The startup draft had the whole NFL in it, so it's left out.
- Picks are graded by what players are worth today instead of points scored: the order a player was drafted at his
  position, against where his value ranks among the players drafted with him.
- Every rookie pick is listed with its value, and managers are ranked by the value they gained.
- Values come from real trades, by [RosterAudit](https://rosteraudit.com), and each update gets new ones.
- Sleeper dynasty leagues are found on their own. On ESPN, set `dynasty = true` under `[league]` in `league/league.toml`.
  That hasn't been tried with a real ESPN league yet.

**Every league**

- Each season's draft has its own page, with its steals, busts and best drafter. Pick a year at the top of the draft room.
- Two-way players that Sleeper lists on defense now count at their offensive position.

**If you already have a copy,** run **2. Update my league** in its Actions tab, or wait for the next scheduled update.

## 1.0.0

The first official version. Turn an ESPN or Sleeper fantasy football league into its own history website, free, set up
entirely in your browser. Start with [Add your league](https://github.com/witchykinkajou/Fantasy-Football-League-Historian#add-your-league).

**Your league**

- ESPN and Sleeper leagues of any size. Sleeper brings in every season from one league ID. ESPN goes back to 2018.
- Redraft, keeper, dynasty and chopped (guillotine) leagues, plus leagues that also play the weekly median.
- House rules for points your platform can't score, like 100 for a quarterback's tackle. Scores, records and titles follow.
- New scores on their own every Tuesday and Thursday in the season.

**This season**

- Standings, power rankings, and win odds for the next games.
- A points race you can play week by week, and the points each manager left on the bench.
- Survival boards for chopped leagues.

**All time**

- Champions, all-time standings, playoffs, and a page for every season and every manager.
- Elo ratings that follow each manager's strength through every week played.
- A wall of every weekly score, schedule swaps, GOAT sliders, a skill radar, rivalries and luck.
- Draft steals and busts, waiver pickups and trades.

**Your own look**

- Your league's colors or seven themes, in light and dark. Each visitor can pick their own.
- A color and a picture for every manager.
- A picture card when you share the link in a group chat.
- Pages for league lore and, if you turn it on, a press box where members send in posts.
- A What's new page that tells visitors about new features and league headlines.

**Good to know**

- Your copy is your own. Keep it private on GitHub, because it holds your league's names. Anyone with the link can open the site.
- Real Sleeper leagues have been through it: redraft, dynasty and chopped. Keeper leagues and live downloads from ESPN have
  only been tried with made-up data, so please [open an issue](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/issues)
  if something looks off.

**If you already have a copy,** run **2. Update my league** in its Actions tab, or wait for the next scheduled update. The
bottom of every page then shows the version you're on.
