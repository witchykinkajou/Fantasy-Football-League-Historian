// Two jobs: the home page, and the press box under /api/. Everything else on the site is a plain file.
import home from "../build/home.json";

// Chats only show a picture for a link if the page gives its full address, and each league's address is its own.
// So scripts/build.py leaves a stand-in, and this puts in whichever address the page was opened at.
function homePage(req) {
  const headers = { ...home.headers, "content-type": "text/html; charset=utf-8", "cache-control": "public, max-age=0, must-revalidate", etag: `W/"${home.version}"` };
  if (req.headers.get("if-none-match") === headers.etag) return new Response(null, { status: 304, headers });
  return new Response(home.html.replaceAll(home.site, "https://" + new URL(req.url).host), { headers });
}

// The press box: league posts. Anyone can send one in, and only the editor can put it live.
// It stays off until the ADMIN_KEY secret, the editor's passphrase, is set.
const TYPES = ["power", "recap", "draft", "wrap", "trade", "talk"];
const DAY = 86400e3;

class Stop extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
const reply = (data, status = 200, headers = {}) =>
  new Response(JSON.stringify(data), { status, headers: {
    "content-type": "application/json; charset=utf-8", "cache-control": "no-store",
    "x-content-type-options": "nosniff", "x-robots-tag": "noindex, nofollow", ...headers } });

const bytes = s => new TextEncoder().encode(s);
async function sign(key, text) {
  const k = await crypto.subtle.importKey("raw", bytes(key), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return [...new Uint8Array(await crypto.subtle.sign("HMAC", k, bytes(text)))].map(b => b.toString(16).padStart(2, "0")).join("");
}
// Compares signatures of both values, so timing says nothing about the real one.
async function same(key, a, b) {
  const [x, y] = await Promise.all([sign(key, a), sign(key, b)]);
  let d = 0;
  for (let i = 0; i < x.length; i++) d |= x.charCodeAt(i) ^ y.charCodeAt(i);
  return d === 0;
}
const ready = env => !!env.DB && typeof env.ADMIN_KEY === "string" && env.ADMIN_KEY.length >= 12;

async function isEditor(req, env) {
  if (!ready(env)) return false;
  const m = /(?:^|;\s*)__Host-desk=(\d+)\.([0-9a-f]{64})(?:;|$)/.exec(req.headers.get("cookie") || "");
  return !!m && +m[1] > Date.now() && same(env.ADMIN_KEY, m[2], await sign(env.ADMIN_KEY, "desk:" + m[1]));
}

async function body(req) {
  if (!(req.headers.get("content-type") || "").startsWith("application/json")) throw new Stop(415, "Send JSON.");
  if (+req.headers.get("content-length") > 40000) throw new Stop(413, "That post is too long.");
  const text = await req.text();
  if (text.length > 40000) throw new Stop(413, "That post is too long.");
  try { const v = JSON.parse(text); if (v && typeof v === "object") return v; } catch {}
  throw new Stop(400, "That didn't come through right.");
}

// Keep only known fields, as plain text, within limits. The page escapes them when it draws them.
function clean(d) {
  if (!d || typeof d !== "object" || !TYPES.includes(d.type)) throw new Stop(400, "Pick a format first.");
  const str = (v, max) => typeof v === "string" ? v.replace(/[\u0000-\u0009\u000b-\u001f\u007f]/g, "").trim().slice(0, max) : "";
  const int = (v, lo, hi) => Number.isInteger(v) && v >= lo && v <= hi ? v : 0;
  const out = { type: d.type, title: str(d.title, 100), by: str(d.by, 30), y: int(d.y, 2000, 2100), w: int(d.w, 1, 18),
    intro: str(d.intro, 3000), outro: str(d.outro, 1500),
    items: (Array.isArray(d.items) ? d.items : []).slice(0, 20).map(i => ({ k: str(i?.k, 80), g: str(i?.g, 200), t: str(i?.t, 800) })) };
  if (!out.title) throw new Stop(400, "Give it a headline.");
  if (!out.by) throw new Stop(400, "Pick your name first.");
  if (!out.intro && !out.outro && !out.items.some(i => i.t || i.g)) throw new Stop(400, "There's nothing in it yet.");
  return out;
}
const row = r => ({ id: r.id, status: r.status, created: r.created, live_at: r.live_at, ...JSON.parse(r.doc) });

async function handle(req, env) {
  const url = new URL(req.url), path = url.pathname, db = env.DB, now = Date.now(), M = req.method;
  if (M !== "GET" && req.headers.get("origin") !== url.origin) throw new Stop(403, "Send it from the site.");
  const editor = await isEditor(req, env);
  const onlyEditor = () => { if (!editor) throw new Stop(401, "Only the editor can do that."); };

  if (path === "/api/posts" && !ready(env)) throw new Stop(503, "The press box isn't set up yet.");
  if (path === "/api/posts" && M === "GET") {
    const { results } = await db.prepare("SELECT * FROM posts WHERE status = 'live' ORDER BY live_at DESC LIMIT 200").all();
    return reply({ posts: results.map(row) });
  }
  if (path === "/api/me" && M === "GET") return reply({ editor, ready: ready(env) });
  if (path === "/api/desk" && M === "GET") {
    onlyEditor();
    const { results } = await db.prepare("SELECT * FROM posts ORDER BY status = 'live', COALESCE(live_at, created) DESC LIMIT 400").all();
    return reply({ posts: results.map(row) });
  }
  if (path === "/api/posts" && M === "POST") {
    const b = await body(req), doc = clean(b.doc), live = editor && b.live === true;
    if (!editor) {
      const n = await db.prepare("SELECT COUNT(*) AS total, COALESCE(SUM(created > ?), 0) AS recent FROM posts WHERE status = 'waiting'").bind(now - 600e3).first();
      if (n.recent >= 15 || n.total >= 100) throw new Stop(429, "Too many posts are waiting on the editor. Try again later.");
    }
    const id = crypto.randomUUID().slice(0, 8);
    await db.prepare("INSERT INTO posts (id, status, doc, created, live_at) VALUES (?, ?, ?, ?, ?)")
      .bind(id, live ? "live" : "waiting", JSON.stringify(doc), now, live ? now : null).run();
    return reply({ id, status: live ? "live" : "waiting" }, 201);
  }
  const one = /^\/api\/posts\/([0-9a-f]{8})$/.exec(path);
  if (one && (M === "PUT" || M === "DELETE")) {
    onlyEditor();
    const old = await db.prepare("SELECT * FROM posts WHERE id = ?").bind(one[1]).first();
    if (!old) throw new Stop(404, "That post is gone.");
    if (M === "DELETE") {
      await db.prepare("DELETE FROM posts WHERE id = ?").bind(old.id).run();
      return reply({ ok: true });
    }
    const b = await body(req), status = ["live", "waiting"].includes(b.status) ? b.status : old.status;
    await db.prepare("UPDATE posts SET status = ?, doc = ?, live_at = ? WHERE id = ?")
      .bind(status, b.doc ? JSON.stringify(clean(b.doc)) : old.doc, status === "live" ? old.live_at || now : old.live_at, old.id).run();
    return reply({ id: old.id, status });
  }
  if (path === "/api/login" && M === "POST") {
    if (!ready(env)) throw new Stop(503, "The editor's passphrase isn't set up yet. It needs at least 12 characters.");
    const { key } = await body(req);
    const { n } = await db.prepare("SELECT COUNT(*) AS n FROM misses WHERE at > ?").bind(now - 900e3).first();
    if (n >= 10) throw new Stop(429, "Too many wrong tries. Wait 15 minutes.");
    if (typeof key !== "string" || !(await same(env.ADMIN_KEY, key, env.ADMIN_KEY))) {
      await db.batch([db.prepare("DELETE FROM misses WHERE at < ?").bind(now - DAY), db.prepare("INSERT INTO misses (at) VALUES (?)").bind(now)]);
      throw new Stop(401, "That's not it.");
    }
    const until = now + 90 * DAY;
    return reply({ editor: true }, 200, { "set-cookie":
      `__Host-desk=${until}.${await sign(env.ADMIN_KEY, "desk:" + until)}; Path=/; Max-Age=${90 * 86400}; HttpOnly; Secure; SameSite=Strict` });
  }
  if (path === "/api/logout" && M === "POST")
    return reply({ editor: false }, 200, { "set-cookie": "__Host-desk=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Strict" });
  throw new Stop(404, "Nothing here.");
}

export default {
  async fetch(req, env) {
    if (["GET", "HEAD"].includes(req.method) && ["/", "/index.html"].includes(new URL(req.url).pathname)) return homePage(req);
    try { return await handle(req, env); }
    catch (e) {
      if (e instanceof Stop) return reply({ error: e.message }, e.status);
      console.error(e);
      return reply({ error: "Something broke. Try again in a minute." }, 500);
    }
  },
};
