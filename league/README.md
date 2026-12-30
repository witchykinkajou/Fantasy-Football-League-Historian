# Your league's folder

Everything that belongs to your league goes here, and nothing else in the project needs to change. Updates never touch your
files here:

- `league.toml`: your settings. The setup form makes it, and `league.example.toml` explains everything you can add.
- `stats.json`: your league's numbers, written by `scripts/stats.py`.
- `values.json`: dynasty leagues only. What players are worth in trades, from [RosterAudit](https://rosteraudit.com), saved
  by the scripts.
- `photos/`: one picture per manager, named after them, like `Sam.jpg` or `Sam and Alex.heic`. Capital letters don't
  matter. JPG, PNG, HEIC and WebP work. A manager without a photo gets their initials.
- `photos/sleeper/`: Sleeper leagues only. The pictures managers use on Sleeper, saved by the scripts. A photo you add
  above wins. Set `pictures` in `league.toml` to use team pictures instead, or none.

Until `league.toml` exists, the site shows the demo league.

**Keep your copy of this project private.** This folder holds your league's names and original photos. The photos on the
site are small copies with location details removed, but the originals here still have them.
