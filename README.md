# Fantasy Football League Historian

Turn your ESPN or Sleeper fantasy football league into its own history website.

![The home page of a made-up league: this year's final, how everyone finished each season, and the latest scores](https://raw.githubusercontent.com/witchykinkajou/Fantasy-Football-League-Historian/main/docs/home.png)

- **It's free.** You need a free GitHub account and a free Cloudflare account.
- **There's no coding.** You set it up in your browser with a short form.
- **It's yours.** Your league runs its own private copy. Nobody else holds your data or logins.

**[Set up your league](#set-up-your-league)** or **[see everything your site shows and does](#what-your-site-shows-and-does)**.

## Before you start

Have these three things ready:

1. **A [GitHub account](https://github.com/signup).** It holds your copy and keeps it updated.
2. **A [Cloudflare account](https://dash.cloudflare.com/sign-up).** It puts your site online.
3. **Your league ID.** Here's where to find it:

| Where you play | Where the ID is |
| --- | --- |
| Sleeper app | Open your league, then **League Settings**, then **General League Settings**. **Copy League ID** is at the bottom. |
| Sleeper on the web | Open your league. It's the long number in the address. |
| ESPN app | Open your league, then the **League** tab, then **League Info**. |
| ESPN on the web | Open your league. It's the number after `leagueId=` in the address. |

**Which leagues work:** redraft, keeper, dynasty and chopped (guillotine). Sleeper brings in every season on its own. ESPN
goes back to 2018. A brand new league has to play its first game before you set it up.

<a name="add-your-league"></a>

## Set up your league

Sleeper and public ESPN leagues take three steps. Private ESPN leagues have one more, and it needs a computer.

### Step 1. Make your copy on GitHub

1. At the top of [this project's page](https://github.com/witchykinkajou/Fantasy-Football-League-Historian), choose
   **Use this template**, then **Create a new repository**.
2. Name it whatever you want, in lowercase letters, numbers and dashes, like `sunday-legends`. The name becomes part of
   your site's address.
3. Choose **Private**, because your copy will hold your league's names. Leave **Include all branches** off.
4. Choose **Create repository**.

✅ **It worked if** you're looking at your own copy, with your username at the top of the page.

### Step 2. Add your ESPN login (private ESPN leagues only)

**On Sleeper, or in an ESPN league anyone can view? Skip to step 3.**

ESPN only shows a private league to its members, so your copy needs two cookies from your ESPN login. Do this part on a
computer, in Chrome:

1. Sign in at [espn.com](https://www.espn.com).
2. Right-click the page and choose **Inspect**.
3. Open the **Application** tab. If you don't see it, it's behind the **»** arrows.
4. On the left, open **Cookies**, then `https://www.espn.com`.
5. Find `espn_s2` and `SWID`. You'll copy the value of each one.

Then save both in your copy on GitHub:

1. Open **Settings**, then **Secrets and variables**, then **Actions**.
2. Choose **New repository secret**. Name it `ESPN_S2`, paste in the value of `espn_s2`, and save it.
3. Do it again for the second one. Name it `SWID` and paste in the value of `SWID`.

Treat these like a password. GitHub keeps them hidden, and they're only sent to ESPN.

✅ **It worked if** `ESPN_S2` and `SWID` are both in the list of secrets.

### Step 3. Tell it about your league

1. In your copy, open the **Actions** tab.
2. Choose **1. Set up my league** on the left, then **Run workflow**.
3. Fill in the form. Most people only need the first two boxes:

| Box | What to put in it |
| --- | --- |
| Where is your league? | Sleeper or ESPN |
| League ID | The number you found earlier, or your league's web address |
| League name | Leave it empty to use the name on Sleeper or ESPN |
| First season | ESPN only. Leave it empty to get every season back to 2018 |
| Your site's address | Leave it empty |
| My copy is public | Leave it unticked if you chose Private in step 1 |

4. Choose the green **Run workflow** button. It takes a few minutes.

✅ **It worked if** the run has a green check mark. Open it to see what it found. If you see ❌, the run says why.
Fix that and run it again.

### Step 4. Put it online with Cloudflare

1. In Cloudflare, open [Workers & Pages](https://dash.cloudflare.com/?to=/:account/workers-and-pages) and choose
   **Create application**.
2. Choose **GitHub**, sign in if it asks, and pick your copy.
3. Check that the project name matches your copy's name. Step 3 already set up your copy to expect it. Leave the other
   boxes as they are.
4. Choose **Save and Deploy**.

✅ **It worked if** your new address, ending in `workers.dev`, opens and shows your league.

## Share it and make it yours

Send the link to your group chat. Most chats show a card with your league's name, your latest champion and everyone's
finishes. Anyone with the link can open your site, but it asks search engines not to list it.

Most changes happen in one file. In your copy on GitHub, open `league/league.toml`, choose the pencil button, make your
change and save it. Your site updates on its own a few minutes later.

These are the four things to change first:

- **[Names](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/blob/main/docs/settings.md#names):**
  swap usernames for real ones, or show when a team changed hands.
- **[Colors and theme](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/blob/main/docs/settings.md#colors-and-theme):**
  use your league's colors or one of seven themes.
- **[Photos](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/blob/main/docs/settings.md#photos):**
  upload one for each manager.
- **[Rivalries](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/blob/main/docs/settings.md#rivalries):**
  pick the pairs and tell the story.

## What happens after setup

- **New scores show up on their own** every Tuesday and Thursday, September to January. A new season gets added once your
  league starts playing it.
- **New features and fixes arrive the same way.** Your settings, stats and photos stay as they are.
- **To update right now,** open the **Actions** tab in your copy, choose **2. Update my league**, then **Run workflow**.

## If something goes wrong

| What you see | How to fix it |
| --- | --- |
| The setup run shows ❌ | Open the run. It says what to fix. The usual reasons are a wrong league ID, or a private ESPN league without step 2. |
| Your site shows a league you don't know | That's the made-up demo league. Run step 3 again, and wait for the green check mark. |
| Cloudflare's build fails because of the name | Open `wrangler.jsonc` in your copy and set `name` to the project name you see in Cloudflare. |
| GitHub emails you that an update failed | Your site stays as it was. Open the run to see why. On a private ESPN league it's usually an expired login, so get new cookies and update both secrets from step 2. |
| Updates stopped, and your copy is public | GitHub turns off scheduled updates on public copies after 60 days without a change. Turn them back on in the **Actions** tab. |

Still stuck? [Open an issue](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/issues) and say which step
you're on. Issues are public, so leave out names and logins.

## More

- **[Settings and extras](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/blob/main/docs/settings.md):**
  house rules, themes, how the Elo ratings and dynasty draft grades work, and how to turn off updates.
- **[The press box](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/blob/main/docs/press-box.md):**
  an optional page where your league sends in posts.
- **[For developers](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/blob/main/docs/developers.md):**
  run it on your own computer, see how it fits together, and make a release.
- **[Releases](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/releases):** what's new in each version.

## What your site shows and does

**What it shows**

- **This season:** standings, power rankings, win odds for the next games, a points race you can play week by week, and
  the points each manager left on the bench. Chopped leagues get survival boards.
- **All time:** champions, all-time standings, playoffs, Elo ratings, and a page for every season.
- **Every weekly score:** a wall of all of them, plus schedule swaps that show how you'd have done with someone else's
  schedule.
- **Managers:** a career page and a skill radar for each one, rivalries, luck, and GOAT sliders to settle who's the best
  ever.
- **Moves:** draft steals and busts, waiver pickups and trades. Dynasty leagues get rookie draft grades based on what
  players are worth today.
- **League lore:** your own stories and punishments, and an optional press box for posts from members.

**What it does**

- Updates scores on its own every Tuesday and Thursday in the season.
- Counts your house rules, like 100 points for a quarterback's tackle, in scores, records and titles.
- Shows a picture card when you share the link in a group chat.
- Lets each visitor pick a theme, in light or dark.
- Tells visitors what's new, with headlines from your league.
- Works on phones and computers.

---

Not connected with or endorsed by ESPN, Sleeper or Obsidian. Sleeper's data is free for non-commercial use only. Dynasty
player values come from [RosterAudit](https://rosteraudit.com). Theme credits are in
[Settings and extras](https://github.com/witchykinkajou/Fantasy-Football-League-Historian/blob/main/docs/settings.md#colors-and-theme).
MIT license.
