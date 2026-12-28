-- status: 'waiting' (sent in, only the editor sees it) or 'live'
CREATE TABLE posts (id TEXT PRIMARY KEY, status TEXT NOT NULL, doc TEXT NOT NULL, created INTEGER NOT NULL, live_at INTEGER);
CREATE INDEX posts_status ON posts (status, live_at);
-- Wrong passphrase tries, to slow down guessing. Only the time is kept.
CREATE TABLE misses (at INTEGER NOT NULL);
