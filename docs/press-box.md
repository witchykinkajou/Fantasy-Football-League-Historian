# The press box

An optional page where anyone in your league can send in power rankings, recaps and trash talk. An editor approves each post
before it shows up. Set up your site first, then turn this on:

1. In Cloudflare, under **Storage & databases**, open **D1** and create a database named `league-history-posts`.
2. Open the database's **Console**, paste in everything from
   [`migrations/0001_posts.sql`](../migrations/0001_posts.sql) and run it. Then copy the database's ID.
3. In your copy on GitHub, edit `wrangler.jsonc`. Take the slashes off the last two lines that start with them, and paste
   in the ID.
4. In `league/league.toml`, set `press_box = true` under `[pages]`. If there's no `[pages]` yet, add it on its own line at the
   end, with `press_box = true` below it.
5. In Cloudflare, open your project's **Settings**, then **Variables and Secrets**, and add a secret named `ADMIN_KEY`. It's
   the editor's passphrase, so use 12 characters or more.
