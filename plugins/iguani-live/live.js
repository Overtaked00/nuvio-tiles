// iGuani Live — on-TV link maker for live sports and TV channels (Nuvio plugin, runs in the app's QuickJS).
//
// Why it runs on the TV: most live-sport sites (Flussonic servers behind la18hd, streamtp, streamxhd, ...) sign each
// link with the IP address of whoever opened their player page. A link made anywhere else is refused (403). So the TV
// opens the player page itself, takes the fresh link, checks it really plays, and only then lists it.
//
// Flow: getStreams("sports:<game>" | "sports:ch:<channel>")
//   1. ask the iGuani Sports addon (Cloudflare Worker) for the game's links and the player page each came from
//   2. links the addon has already seen working are listed as they are (✅)
//   3. every other link: open its player page here, find the playlist address, check it, list it (✅) or drop it
// Requests run one at a time in this runtime, so the whole run has a time budget and each request a short limit.
//
// Recipes for la18hd / streamtp / streamxhd come from the open-source Kino plugin "futbol-libre"
// (github.com/xuper-plugin/kino-plugin-futbol-libre); the packer unpacker is the usual Dean Edwards one.

var WORKER = "https://nuvio-sports.nuvio-cw.workers.dev";
var UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36";
// The commentary to look for first: Spanish when the app is in Spanish (it says so in the plugin settings), else English.
var SPANISH = (typeof SCRAPER_SETTINGS === "object" && SCRAPER_SETTINGS && SCRAPER_SETTINGS.iguani_language) === "es";
var WANT = SPANISH ? "Spanish" : "English";
var BUDGET_MS = 25000;      // the stream screen waits up to 45 s for plugins; links should show well before that
var PAGE_MS = 5000;         // one player page
var CHECK_MS = 4500;        // one playlist check (a dead channel's server can hold ~10 s before saying 404)
var MAX_RESOLVE = 10;       // pages opened per run at most
var MAX_SLOW = 2;
var MAX_PER = 3;           // working links kept per channel (backups for auto-fallback)
// Player sites whose page this plugin knows how to read (fresh, own-IP links): opened first.
var KNOWN = /(^|\.)(la18hd\.su|streamtp[a-z0-9.-]*|streamx[a-z0-9.-]*|streamxhd[a-z0-9.-]*|tvf90\.com)$/i;

// Cheapest and most likely first: already-checked links (free), then known player sites, other pages, plain
// links, and relay copies last (a relay is a second road to a channel that usually has a direct one).
function order(l) {
  if (l.checked === "good" || l.checked === "short") return 0;
  if (/relay\s*$/.test(l.detail || "")) return 4;
  if (l.page && KNOWN.test(hostOf(l.page))) return 1;
  return l.page ? 2 : 3;
}

function originOf(u) {
  var m = /^(https?:\/\/[^/?#]+)/i.exec(u || "");
  return m ? m[1] : "";
}
function hostOf(u) {
  var m = /^https?:\/\/([^/:?#]+)/i.exec(u || "");
  return m ? m[1].toLowerCase() : "";
}
function unslash(s) {
  return String(s).replace(/\\\//g, "/").replace(/\\u0026/g, "&").replace(/&amp;/g, "&");
}
function abs(u, base) {
  if (/^https?:\/\//i.test(u)) return u;
  if (/^\/\//.test(u)) return "https:" + u;
  var o = originOf(base);
  if (u.charAt(0) === "/") return o + u;
  return base.replace(/[^/]*$/, "") + u;
}

async function get(url, headers, ms) {
  var h = { "User-Agent": UA };
  for (var k in headers || {}) if (headers[k]) h[k] = headers[k];
  try {
    var r = await fetch(url, { headers: h, timeout: ms });
    var text = await r.text();
    return { ok: !!r.ok, status: r.status, url: r.url || url, text: text || "" };
  } catch (e) {
    return { ok: false, status: 0, url: url, text: "" };
  }
}

var CHANNELS = /\b(espn ?2|espnu|espn|abc|cbs sports|cbs|nbc sports|nbc|fox sports ?1|fs1|fox one|fox|tnt|tbs|truTV|nfl network|nba tv|nhl network|mlb network|sky sports[a-z ]*|bt sport|tnt sports|dazn|tsn ?\d?|sportsnet|rtl|bein[a-z ]*|movistar[a-z ]*|eurosport|supersport|willow|star sports|peacock|prime video)\b/i;
function offChannel(label, nets) {
  if (!nets.length) return false;                                   // network unknown: can't judge
  var name = String(label || "").replace(/\s*\(backup\)$/, "");
  var m = CHANNELS.exec(name);
  if (!m) return false;                                             // a game feed, not a channel
  var ch = m[1].toLowerCase().replace(/\s+/g, " ");
  return !nets.some(function (n) { return n.indexOf(ch) >= 0 || ch.indexOf(n) >= 0 ||
    (ch === "fs1" && /fox sports 1|fs1/.test(n)) || (/^fox sports/.test(ch) && n === "fs1"); });
}

// ---------- finding the playlist address in a player page ----------

var CDNPEER_SRC = /cdnpeer\.clappr\([^,]+,\s*\{[^}]*?"src"\s*:\s*"([^"]+)"/;
var PLAYBACK = /playbackURL\s*=\s*"([^"]+)"/;
var LA18_SRC = /"src"\s*:\s*"(https?:[^"]+)"/;
var SOURCE_KEYS = /(?:source|src|file|hls|url|stream)\s*[:=]\s*["'](https?:[^"']+?\.m3u8[^"']*)["']/i;
var ANY_M3U8 = /(https?:\\?\/\\?\/[^"'\s<>()]+?\.m3u8[^"'\s<>()]*)/i;

// streamxhd: the address is split into [index, base64] pairs; each decodes to a number minus a key k = f() + g().
function streamxhdPuzzle(html) {
  var arr = /var playbackURL="",(\w+)=\[\][^;]*;\s*\1=(\[\[[\s\S]*?\]\]);/.exec(html);
  var keyFns = /var k=(\w+)\(\)\+(\w+)\(\);/.exec(html);
  if (!arr || !keyFns) return "";
  function fn(name) {
    var f = new RegExp("function " + name + "\\(\\)\\{return (\\d+);\\}").exec(html);
    return f ? parseInt(f[1], 10) : NaN;
  }
  var k = fn(keyFns[1]) + fn(keyFns[2]);
  var pairs = [], re = /\[(\d+),"([A-Za-z0-9+/=]+)"\]/g, m;
  while ((m = re.exec(arr[2]))) pairs.push([parseInt(m[1], 10), m[2]]);
  if (!pairs.length || !isFinite(k)) return "";
  pairs.sort(function (a, b) { return a[0] - b[0]; });
  var out = "";
  for (var i = 0; i < pairs.length; i++) {
    try { out += String.fromCharCode(parseInt(atob(pairs[i][1]).replace(/\D/g, ""), 10) - k); } catch (e) { return ""; }
  }
  return /^https?:\/\//.test(out) ? out : "";
}

// Dean Edwards packer: eval(function(p,a,c,k,e,d){...}('payload',base,count,'w1|w2|...'.split('|'),0,{}))
function unpackAll(html) {
  var out = [], re = /eval\(function\(p,a,c,k,e,(?:d|r)\)\{[\s\S]*?\}\('([\s\S]*?)',\s*(\d+),\s*(\d+),\s*'([\s\S]*?)'\.split\('\|'\)/g, m;
  while ((m = re.exec(html))) {
    try {
      var p = m[1].replace(/\\'/g, "'"), a = parseInt(m[2], 10), c = parseInt(m[3], 10), k = m[4].split("|");
      var enc = function (n) {
        return (n < a ? "" : enc(Math.floor(n / a))) + ((n = n % a) > 35 ? String.fromCharCode(n + 29) : n.toString(36));
      };
      var dict = {};
      while (c--) dict[enc(c)] = k[c] || enc(c);
      out.push(p.replace(/\b\w+\b/g, function (w) { return dict[w] !== undefined ? dict[w] : w; }));
    } catch (e) { /* skip a broken block */ }
  }
  return out;
}

// atob("aHR0cHM6Ly...") strings that decode to a playlist address
function base64Links(html) {
  var out = [], re = /["']([A-Za-z0-9+/]{40,}={0,2})["']/g, m, n = 0;
  while ((m = re.exec(html)) && n < 40) {
    n++;
    try {
      var d = atob(m[1]);
      if (/^https?:\/\/.+m3u8/i.test(d)) out.push(d);
    } catch (e) { /* not base64 */ }
  }
  return out;
}

function addressIn(html, base) {
  var m;
  if ((m = CDNPEER_SRC.exec(html)) || (m = PLAYBACK.exec(html))) {
    var pb = unslash(m[1]);
    if (/^https?:/.test(pb)) return pb;
  }
  var sx = streamxhdPuzzle(html);
  if (sx) return sx;
  if ((m = LA18_SRC.exec(html)) && /m3u8|mono|index|playlist/i.test(m[1])) return unslash(m[1]);
  if ((m = SOURCE_KEYS.exec(html))) return unslash(m[1]);
  var unpacked = unpackAll(html);
  for (var i = 0; i < unpacked.length; i++) {
    var u = addressIn(unpacked[i], base);
    if (u) return u;
  }
  var b = base64Links(html);
  if (b.length) return b[0];
  if ((m = ANY_M3U8.exec(html))) return unslash(m[1]);
  return "";
}

function iframesIn(html, base) {
  var out = [], re = /<iframe[^>]+src\s*=\s*["']([^"']+)["']/gi, m;
  while ((m = re.exec(html))) {
    var u = abs(unslash(m[1]), base);
    if (/^https?:/.test(u) && !/google|facebook|twitter|disqus|ads?\./i.test(u)) out.push(u);
  }
  return out;
}

// The player page -> a fresh playlist address (made for this TV's connection) and the page it came from.
async function resolvePage(page, deadline) {
  var referer = originOf(page) + "/";
  var r = await get(page, { Referer: referer, "Sec-Fetch-Dest": "iframe" }, Math.min(PAGE_MS, deadline - Date.now()));
  if (!r.ok || !r.text) return null;
  var url = addressIn(r.text, r.url);
  if (url) return { url: url, page: r.url };
  var frames = iframesIn(r.text, r.url);
  for (var i = 0; i < frames.length && i < 2; i++) {
    if (Date.now() > deadline - 1500) break;
    var r2 = await get(frames[i], { Referer: r.url, "Sec-Fetch-Dest": "iframe" }, Math.min(PAGE_MS, deadline - Date.now()));
    if (!r2.ok) continue;
    var u2 = addressIn(r2.text, r2.url);
    if (u2) return { url: u2, page: r2.url };
  }
  return null;
}

// Is it a live playlist this TV can play? Fetch it the way the player will (same Referer / Origin).
async function check(url, page, deadline, ua) {
  var ms = Math.min(CHECK_MS, deadline - Date.now());
  if (ms < 800) return "slow";
  var hh = page ? { Referer: page, Origin: originOf(page) } : {};
  if (ua) hh["User-Agent"] = ua;
  var r = await get(url, hh, ms);
  if (r.status === 0) return "slow";
  if (!r.ok) return "dead";
  if (!/^\s*#EXTM3U/.test(r.text)) return "dead";
  var hs = [], m, re = /RESOLUTION=\d+x(\d+)/g;
  while ((m = re.exec(r.text))) hs.push(+m[1]);
  LAST_HEIGHT[url] = hs.length ? Math.max.apply(null, hs) : 0;
  return "good";
}
var LAST_HEIGHT = {};
// One check per address per lookup; lets a channel start all its direct-link checks at once.
var CHECKS = {};
function checkOnce(url, page, deadline, ua) {
  var k = url + "|" + (page || "");
  if (!CHECKS[k]) CHECKS[k] = check(url, page, deadline, ua);
  return CHECKS[k];
}

// Speed test on THIS TV's connection: download one recent video segment and compare how long it took with how
// much video it holds. A link whose segment downloads in under ~40% of its play time keeps up comfortably; over
// ~80% it will buffer. (STRMGATE answered fine but its server was too slow to play smoothly.)
async function speed(url, page, ua, ms) {
  var hh = page ? { Referer: page, Origin: originOf(page) } : {};
  if (ua) hh["User-Agent"] = ua;
  var t0 = Date.now(), until = t0 + ms;
  var pl = await get(url, hh, Math.max(800, until - Date.now()));
  if (!pl.ok) return null;
  var text = pl.text, base = pl.url || url;
  if (/#EXT-X-STREAM-INF/.test(text)) {                       // master playlist: take the best variant
    var lines = text.split(/\r?\n/), best = null, bh = -1;
    for (var i = 0; i < lines.length; i++) {
      if (!/^#EXT-X-STREAM-INF/.test(lines[i])) continue;
      var h = +((/RESOLUTION=\d+x(\d+)/.exec(lines[i]) || [0, 0])[1]);
      var u = (lines[i + 1] || "").trim();
      if (u && u.charAt(0) !== "#" && h >= bh) { bh = h; best = u; }
    }
    if (!best) return null;
    base = abs(best, base);
    pl = await get(base, hh, Math.max(800, until - Date.now()));
    if (!pl.ok) return null;
    text = pl.text; base = pl.url || base;
  }
  var segs = [], durs = [], m, re = /#EXTINF:([\d.]+)[^\n]*\n\s*([^#\s][^\n]*)/g;
  while ((m = re.exec(text))) { durs.push(+m[1]); segs.push(m[2].trim()); }
  if (!segs.length) return null;
  var k = Math.max(0, segs.length - 2);                         // a recent one, not the very newest
  var t1 = Date.now();
  var seg = await getBytes(abs(segs[k], base), hh, Math.max(800, until - Date.now()));
  if (!seg) return null;
  var took = (Date.now() - t1) / 1000, dur = durs[k] || 6;
  var size = seg.buf ? tsVideoSize(seg.buf) : null;
  return { ratio: took / dur,                                   // < 0.4 smooth · 0.4–0.8 ok · > 0.8 will buffer
    mbps: seg.n && dur ? seg.n * 8 / dur / 1e6 : 0, h: size ? size[1] : 0 };
}

// A segment as bytes when the runtime allows (for its size and picture size); its length otherwise.
async function getBytes(url, headers, ms) {
  var h = { "User-Agent": UA };
  for (var k in headers || {}) if (headers[k]) h[k] = headers[k];
  try {
    var r = await fetch(url, { headers: h, timeout: ms });
    if (!r.ok) return null;
    var cl = 0;
    try { cl = +(r.headers && r.headers.get && r.headers.get("content-length")) || 0; } catch (e) { cl = 0; }
    if (typeof r.arrayBuffer === "function") {
      try { var b = new Uint8Array(await r.arrayBuffer()); if (b.length) return { n: cl || b.length, buf: b }; } catch (e) {}
    }
    var t = await r.text();
    return t && t.length ? { n: cl, buf: null } : null;       // text length of binary data is not its size: no Mbps then
  } catch (e) { return null; }
}

// ---------- picture size from an MPEG-TS segment (H.264 SPS / HEVC SPS), no decoder needed ----------
function Bits(b) { this.b = b; this.i = 0; }
Bits.prototype.u = function (n) { var v = 0; for (var j = 0; j < n; j++) { v = v * 2 + ((this.b[this.i >> 3] >> (7 - (this.i & 7))) & 1); this.i++; } return v; };
Bits.prototype.ue = function () { var z = 0; while (this.u(1) === 0) { if (++z > 31) throw new Error("eg"); } return Math.pow(2, z) - 1 + this.u(z); };
Bits.prototype.se = function () { var k = this.ue(); return k & 1 ? (k + 1) / 2 : -k / 2; };
function rbsp(a) {
  var o = [], z = 0;
  for (var i = 0; i < a.length; i++) { if (z >= 2 && a[i] === 3) { z = 0; continue; } o.push(a[i]); z = a[i] === 0 ? z + 1 : 0; }
  return o;
}
function h264Size(nal) {
  var r = new Bits(rbsp(nal.subarray(1, 300))), prof = r.u(8), chroma = 1;
  r.u(16); r.ue();
  if ([100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135].indexOf(prof) >= 0) {
    chroma = r.ue(); if (chroma === 3) r.u(1);
    r.ue(); r.ue(); r.u(1);
    if (r.u(1)) for (var i = 0; i < (chroma !== 3 ? 8 : 12); i++) if (r.u(1)) {
      var last = 8, next = 8;
      for (var j = 0; j < (i < 6 ? 16 : 64); j++) { if (next) next = (last + r.se() + 256) % 256; last = next || last; }
    }
  }
  r.ue();
  var poc = r.ue();
  if (poc === 0) r.ue();
  else if (poc === 1) { r.u(1); r.se(); r.se(); var n = r.ue(); for (var q = 0; q < n; q++) r.se(); }
  r.ue(); r.u(1);
  var w = r.ue() + 1, h = r.ue() + 1, fmo = r.u(1);
  if (!fmo) r.u(1);
  r.u(1);
  var cl = 0, cr = 0, ct = 0, cb = 0;
  if (r.u(1)) { cl = r.ue(); cr = r.ue(); ct = r.ue(); cb = r.ue(); }
  var cx = chroma === 0 || chroma === 3 ? 1 : 2, cy = (chroma === 1 ? 2 : 1) * (2 - fmo);
  return [w * 16 - (cl + cr) * cx, (2 - fmo) * h * 16 - (ct + cb) * cy];
}
function hevcSize(nal) {
  var r = new Bits(rbsp(nal.subarray(2, 300)));
  r.u(4); var msl = r.u(3); r.u(1);
  r.u(8); r.u(32); r.u(32); r.u(16); r.u(8);
  var sub = [];
  for (var i = 0; i < msl; i++) sub.push([r.u(1), r.u(1)]);
  if (msl) for (var k = msl; k < 8; k++) r.u(2);
  for (var j = 0; j < sub.length; j++) { if (sub[j][0]) { r.u(32); r.u(32); r.u(24); } if (sub[j][1]) r.u(8); }
  r.ue();
  var chroma = r.ue(); if (chroma === 3) r.u(1);
  var w = r.ue(), h = r.ue();
  if (r.u(1)) { var sx = chroma === 1 || chroma === 2 ? 2 : 1, sy = chroma === 1 ? 2 : 1;
    w -= sx * (r.ue() + r.ue()); h -= sy * (r.ue() + r.ue()); }
  return [w, h];
}
function tsVideoSize(d) {
  var pmt = -1, vpid = -1, vtype = 0, es = [];
  for (var i = 0; i + 188 <= d.length && es.length < 6000; i += 188) {
    if (d[i] !== 0x47) continue;
    var pid = ((d[i + 1] & 0x1f) << 8) | d[i + 2], afc = (d[i + 3] >> 4) & 3, start = d[i + 1] & 0x40;
    var off = i + 4 + (afc & 2 ? 1 + d[i + 4] : 0);
    if (!(afc & 1) || off >= i + 188) continue;
    if (pid === 0 && pmt < 0 && start) {
      var t = off + 1 + d[off], len = ((d[t + 1] & 0x0f) << 8) | d[t + 2];
      for (var j = t + 8; j < t + 3 + len - 4; j += 4) if ((d[j] << 8 | d[j + 1])) { pmt = ((d[j + 2] & 0x1f) << 8) | d[j + 3]; break; }
    } else if (pid === pmt && vpid < 0 && start) {
      var t2 = off + 1 + d[off], end = t2 + 3 + (((d[t2 + 1] & 0x0f) << 8) | d[t2 + 2]) - 4;
      var p = t2 + 12 + (((d[t2 + 10] & 0x0f) << 8) | d[t2 + 11]);
      while (p + 5 <= end) {
        var st = d[p], ep = ((d[p + 1] & 0x1f) << 8) | d[p + 2], il = ((d[p + 3] & 0x0f) << 8) | d[p + 4];
        if (st === 0x1b || st === 0x24) { vpid = ep; vtype = st; break; }
        p += 5 + il;
      }
    } else if (pid === vpid) {
      var q = off;
      if (start && d[q] === 0 && d[q + 1] === 0 && d[q + 2] === 1) q += 9 + d[q + 8];
      for (; q < i + 188; q++) es.push(d[q]);
    }
  }
  var e = new Uint8Array(es);
  for (var x = 0; x + 4 < e.length; x++) {
    if (e[x] !== 0 || e[x + 1] !== 0 || e[x + 2] !== 1) continue;
    try {
      if (vtype === 0x1b && (e[x + 3] & 0x1f) === 7) return h264Size(e.subarray(x + 3));
      if (vtype === 0x24 && ((e[x + 3] >> 1) & 0x3f) === 33) return hevcSize(e.subarray(x + 3));
    } catch (err) { /* keep looking */ }
  }
  return null;
}

// Specs line like the movie cards: real quality from the playlist, language from the channel's name
// Measured quality wins over names: { h: real picture height (from the video's SPS), mbps } per address, from this
// TV's speed test or the server's health check (guide sources carry h/mbps). "TNT 4K" that is really 720p says 720p.
var MEASURED = {};
function quality(url, detail) {
  var me = MEASURED[url] || {};
  var h = me.h || LAST_HEIGHT[url] || 0;
  if (h >= 2000) return "4K";
  if (h >= 1000) return "1080p";
  if (h >= 700) return "720p";
  if (h > 0) return "SD";
  var d = /1080|fhd/i.test(detail) ? "1080p" : /720/.test(detail) ? "720p" : /\bhd\b/i.test(detail) ? "HD" : "";
  return d;
}
function mbpsOf(url) {
  var me = MEASURED[url];
  return me && me.mbps ? me.mbps.toFixed(1) + " Mbps" : "";
}
var LANGS = { english: "English", spanish: "Spanish", "español": "Spanish", french: "French", dutch: "Dutch",
  portuguese: "Portuguese", polish: "Polish", german: "German", italian: "Italian", arabic: "Arabic", turkish: "Turkish",
  croatian: "Croatian", serbian: "Serbian", greek: "Greek", bulgarian: "Bulgarian", czech: "Czech", hebrew: "Hebrew",
  romanian: "Romanian", hungarian: "Hungarian", russian: "Russian", chinese: "Chinese" };
// Hosts that carry Chinese-commentary feeds (heard on 2026-11-30: Ak47live "CH 2" on rtmpcdn.com was a Chinese
// broadcast of Nuggets-Pistons; PlayZ/aisports "moviebox" is a Chinese sports app).
var CHINESE_HOSTS = /(^|\.)(rtmpcdn\.com|aisports\.mobi|migu\.cn|[a-z0-9-]+\.cn)$/i;
function language(label, detail, url) {
  try { var h = /^https?:\/\/([^\/:?#]+)/i.exec(String(url || "")); if (h && CHINESE_HOSTS.test(h[1])) return "Chinese"; } catch (e) {}
  // the channel name's own tag wins ("ESPN · Dutch"), then clues in the name and source text
  var tag = /·\s*([A-Za-zñ]+)\s*$/.exec(String(label || ""));
  if (tag && LANGS[tag[1].toLowerCase()]) return LANGS[tag[1].toLowerCase()];
  var t = (label + " " + detail).toLowerCase();
  if (/español|spanish|deportes|tudn|univision|telemundo|\bes\b|inglés/.test(t) && !/· english/.test(t)) return "Spanish";
  if (/french|français|\bfr\b|rmc|canal\+/.test(t)) return "French";
  if (/arabic|\bar\b|bein.*ar/.test(t)) return "Arabic";
  if (/portugu|\bbr\b|\bpt\b/.test(t)) return "Portuguese";
  if (SPANISH && /mexico|argentina|spain|chile|colombia|per[uú]\b|ecuador|uruguay|\bmx\b/.test(t)) return "Spanish";
  // foreign channels by country name (2026-12-02: "Sportklub 1 Croatia" was listed for Lakers-Pelicans)
  if (/croatia|serbia|sportklub|arena sport|greece|nova sports|bulgaria|czech|israel|romania|hungary|poland|turkey|italy|germany|spain|france|mexico|argentina|brazil/.test(t)) return "Not English";
  if (/english|usa?\b|\buk\b|\bca\b|tsn|espn|fox|nfl|nba tv|sky sports|cbs|nbc|abc|multi.?aud/.test(t)) return "English";   // US multi-audio feeds carry English
  return "";
}
function sourceOf(detail) {
  var m = /via ([^·\n]+)/.exec(detail || "");
  return m ? m[1].trim() : "";
}
function specs(url, label, detail, status) {
  var top = [quality(url, detail), mbpsOf(url), language(label, detail, url)].filter(Boolean).join(" · ");
  var src = sourceOf(detail);
  return [top, status, src ? "via " + src : ""].filter(Boolean).join("\n");
}

// ---------- Pluto TV (free, legal FAST channels) ----------
// The guide hands "pluto:<channelId>" links. The TV starts its own Pluto session (so the stream and its local
// channels match this TV's location) and builds the channel's playlist address from it.
var PLUTO = null;
function rid() { return "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, function (c) {
  var r = Math.random() * 16 | 0; return (c === "x" ? r : (r & 3 | 8)).toString(16); }); }
async function plutoSession(deadline) {
  if (PLUTO && Date.now() - PLUTO.at < 3 * 3600e3) return PLUTO;
  var q = "appName=web&appVersion=9.0.0&deviceVersion=132.0.0&deviceModel=web&deviceMake=chrome&deviceType=web" +
    "&clientModelNumber=1.0.0&serverSideAds=false&clientID=" + rid();
  var r = await get("https://boot.pluto.tv/v4/start?" + q, {}, Math.min(6000, deadline - Date.now()));
  try {
    var b = JSON.parse(r.text);
    PLUTO = { at: Date.now(), jwt: b.sessionToken, stitcher: b.servers.stitcher };
  } catch (e) { PLUTO = null; }
  return PLUTO;
}
async function plutoUrl(link, deadline) {
  var s = await plutoSession(deadline);
  if (!s || !s.jwt) return null;
  return s.stitcher + "/v2/stitch/hls/channel/" + link.slice(6) + "/master.m3u8?jwt=" + s.jwt + "&masterJWTPassthrough=true";
}

// The guide hands "cdnlive:<name>|<code>" links (cdnlivetv.tv free player). The TV opens the player page itself
// (its playlist token is made for whoever asks): the page splits the playlist address into base64 chunks
//   function d(s){...atob...}  var A='..', B='..';  var src=d(A)+d(B);  var _p2pMode
var CDNLIVE = "https://cdnlivetv.tv";
async function cdnliveUrl(link, deadline) {
  var p = link.slice(8).split("|");
  var page = CDNLIVE + "/api/v1/channels/player/?name=" + encodeURIComponent(p[0]) + "&code=" + encodeURIComponent(p[1] || "") +
    "&user=cdnlivetv&plan=free";
  var r = await get(page, { Referer: CDNLIVE + "/" }, Math.min(7000, deadline - Date.now()));
  var h = r.text || "";
  var dec = /function (\w+)\(s\)\{[^}]*atob/.exec(h);
  if (!dec) return null;
  var a = new RegExp("var (\\w+)=((?:" + dec[1] + "\\(\\w+\\)\\+?)+);\\s*var _p2pMode").exec(h);
  if (!a) return null;
  var vars = {}, m, re = /var (\w+)='([A-Za-z0-9+\/=_-]+)'/g;
  while ((m = re.exec(h))) vars[m[1]] = m[2];
  var parts = a[2].match(new RegExp(dec[1] + "\\((\\w+)\\)", "g")) || [], url = "";
  for (var i = 0; i < parts.length; i++) {
    var v = vars[parts[i].slice(dec[1].length + 1, -1)] || "";
    v = v.replace(/-/g, "+").replace(/_/g, "/");
    while (v.length % 4) v += "=";
    try { url += atob(v); } catch (e) { return null; }
  }
  return /\.m3u8/.test(url) ? url : null;
}

// The guide hands "dlhd:<num>|<embed page>" links (DaddyLive, thedaddy.li). Its default player needs a Cloudflare
// Turnstile check, so the TV uses the site's "cast" player: /cast/stream-<num>.php holds an iframe (the embed page,
// given as a hint so the 650 KB channel page is usually skipped) whose _econfig blob carries a plain signed playlist
// address (valid ~6 h). Decoding: base64 -> 4 equal parts, drop the decoy char at index 3 of each, base64-decode
// each into slots [2,0,3,1], join, base64-decode -> JSON with stream_url. The embed hosts refuse the Windows-Chrome UA.
var DLHD = "https://thedaddy.li";
var DL_UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.0.0 Safari/537.36";
function b64(s) { s = String(s).replace(/-/g, "+").replace(/_/g, "/"); while (s.length % 4) s += "="; return atob(s); }
function econfigUrl(raw) {
  try {
    var d = b64(raw), n = Math.ceil(d.length / 4), slots = ["", "", "", ""], order = [2, 0, 3, 1];
    for (var i = 0; i < 4; i++) { var p = d.substr(i * n, n); slots[order[i]] = b64(p.slice(0, 3) + p.slice(4)); }
    var m = /"stream_url(?:_nop2p)?"\s*:\s*"([^"]+)"/.exec(b64(slots.join("")));
    return m ? unslash(m[1]) : null;
  } catch (e) { return null; }
}
async function dlhdUrl(link, deadline) {
  var p = link.slice(5).split("|"), id = p[0], emb = p.slice(1).join("|");
  for (var k = 0; k < 2; k++) {
    if (!emb) {
      if (deadline - Date.now() < 3000) return null;
      var c = await get(DLHD + "/cast/stream-" + id + ".php", { Referer: DLHD + "/watch.php?id=" + id, "User-Agent": DL_UA }, Math.min(8000, deadline - Date.now()));
      var f = /<iframe[^>]+src="(https:\/\/[^"]+)"/.exec(c.text || "");
      if (!f) return null;
      emb = f[1];
    }
    var r = await get(emb, { Referer: DLHD + "/", "User-Agent": DL_UA }, Math.min(6000, deadline - Date.now()));
    var e = /_econfig\s*=\s*'([^']+)'/.exec(r.text || "");
    var u = e && econfigUrl(e[1]);
    if (u && /\.m3u8/.test(u)) return { url: u, page: originOf(emb) + "/" };
    emb = "";                                                  // stale hint: look the embed page up again
  }
  return null;
}

// A direct live stream (MPEG-TS) rather than an HLS playlist: e.g. ScoreZone's /live/<token>.
function isDirect(u) {
  var path = String(u || "").split("?")[0].toLowerCase();
  return !/\.m3u8$|\.m3u$|\.mpd$/.test(path) && (/\.ts$/.test(path) || /\/live\/[A-Za-z0-9_-]{16,}$/.test(path));
}

function headersFor(page, ua) {
  var h = { "User-Agent": ua || UA };
  if (page) { h.Referer = page; h.Origin = originOf(page); }
  return h;
}

async function getStreams(id, mediaType) {
  if (!/^sports:/.test(String(id || ""))) return [];
  var started = Date.now();
  var isChannel = /^sports:ch:/.test(id);
  var data = null;
  try {
    // games are usually ready at once (saved every 5 min); channels come from a slower upstream source
    var r = await fetch(WORKER + "/embeds/" + encodeURIComponent(id) + (SPANISH ? "?lang=es" : ""), { headers: { "User-Agent": UA }, timeout: isChannel ? 20000 : 12000 });
    data = await r.json();
  } catch (e) { data = null; }
  // checking time starts once the list is here; the app waits 45 s for plugins in all
  // In Spanish the TV also opens the slower whole-channel feeds, so it stops earlier: on a stick the 45 s ran out and
  // every link found was lost (2026-12-26, Hull-Liverpool).
  var deadline = Math.min(started + (SPANISH && !isChannel ? 26000 : 40000), Date.now() + (isChannel ? 18000 : BUDGET_MS));
  var links = ((data && data.links) || []).map(function (l, i) { l._i = i; return l; });
  // The game's TV networks (from the server's ESPN match, e.g. ["fox"]). A link that is a whole TV CHANNEL
  // ("STRMXHD · ESPN", "Sky Sports Main Event", "RTL HD") rather than a game feed only shows this game if the
  // game is on that channel; otherwise it shows whatever that channel carries (49ers–Seahawks -> soccer).
  var nets = (data && data.networks || []).map(function (n) { return String(n).toLowerCase(); });
  links.forEach(function (l) {
    l._offChannel = offChannel(l.label, nets);
    if (l.h || l.mbps) MEASURED[l.url] = { h: l.h || 0, mbps: l.mbps || 0 };   // measured by the server's health check
  });
  // In Spanish, its links are opened first: only MAX_RESOLVE pages are tried in a run.
  function wanted(l) { return SPANISH && language(l.label, l.detail, l.url) === WANT ? 0 : 1; }
  links.sort(function (a, b) { return wanted(a) - wanted(b) || order(a) - order(b) || a._i - b._i; });
  var out = [], seenPage = {}, seenUrl = {}, opened = 0, slow = [], working = {};
  CHECKS = {};
  var loopAt = Date.now(), secondTry = false;
  if (isChannel) {
    // A channel's direct links (iptv-org, usa-tv-next, TVNow…) are checked all at once, not one after another,
    // so a single dead server can't hold up the rest.
    links.forEach(function (l) {
      if (l.direct && /^https?:/.test(l.url || "") && !isDirect(l.url)) checkOnce(l.url, l.page || null, Math.min(deadline, Date.now() + 2600), l.ua);   // a channel server that needs >2.5 s to answer is no good for zapping
    });
  }

  for (var i = 0; i < links.length; i++) {
    var l = links[i];
    if (isChannel && out.length >= 4) break;           // a TV channel: the best few working links are plenty
    if (SPANISH && !isChannel) {
      var spanishOk = out.filter(function (o) { return o.rank <= 1 && language(o.label, o.detail, o.stream.url) === WANT; }).length;
      // The TV's runtime makes one request at a time, so every slow link is waited for: stop at two working Spanish
      // links, or at one after 5 s; a channel that needs over 2.6 s to answer is left for a second try.
      var spent = Date.now() - loopAt, direct = l.direct && /^https?:/.test(l.url || "") && !isDirect(l.url);
      if (wanted(l) === 0) {
        if (spanishOk >= 2 || (spanishOk && spent > 5000) || spent > 14000) continue;
        if (direct && !secondTry) checkOnce(l.url, l.page || null, Math.min(deadline, Date.now() + 2600), l.ua);
      } else if (!spanishOk && !secondTry) {
        secondTry = true;
        var again = links.filter(function (x) { return wanted(x) === 0 && x.direct; });
        again.forEach(function (x) { delete CHECKS[x.url + "|" + (x.page || "")]; delete seenUrl[x.url]; });
        if (again.length) { links = links.slice(0, i).concat(again, links.slice(i)); i--; continue; }
      }
      // Backups in other languages only cost time now, except the ones the server has already seen working.
      if (wanted(l) !== 0 && spanishOk && (out.length >= 3 || l.checked !== "good")) continue;
    }
    var label = String(l.label || "Stream").replace(/\s*\(backup\)$/, "");
    var detail = String(l.detail || "").split("\n").pop();
    if (/^pluto:/.test(l.url || "")) {
      if ((working[label] || 0) >= MAX_PER || Date.now() > deadline - 2500) continue;
      var pu = await plutoUrl(l.url, deadline);
      if (!pu) continue;
      var tP = Date.now(), vP = await check(pu, null, deadline);
      if (vP === "good") {
        working[label] = (working[label] || 0) + 1;
        out.push({ off: l._offChannel, chan: !!l.chan, rank: 1, ms: Date.now() - tP, label: label, detail: detail, stream: { name: "✅ " + label,
          title: specs(pu, label, detail, "Works on this TV · free channel"), url: pu, quality: "Live",
          headers: { "User-Agent": UA } } });
      }
      continue;
    }
    if (/^cdnlive:/.test(l.url || "")) {
      if ((working[label] || 0) >= MAX_PER || Date.now() > deadline - 2500) continue;
      var cu = await cdnliveUrl(l.url, deadline);
      if (!cu || seenUrl[cu]) continue;
      seenUrl[cu] = 1;
      var tC = Date.now(), vC = await check(cu, CDNLIVE + "/", deadline);
      if (vC === "good") {
        working[label] = (working[label] || 0) + 1;
        out.push({ off: l._offChannel, chan: !!l.chan, rank: 1, ms: Date.now() - tC, label: label, detail: detail, stream: { name: "✅ " + label,
          title: specs(cu, label, detail, "Works on this TV · checked just now"), url: cu, quality: "Live",
          headers: headersFor(CDNLIVE + "/") } });
      }
      continue;
    }
    if (/^dlhd:/.test(l.url || "")) {
      if ((working[label] || 0) >= MAX_PER || Date.now() > deadline - 3000) continue;
      var du = await dlhdUrl(l.url, SPANISH && !isChannel ? Math.min(deadline, Date.now() + 7000) : deadline);
      if (!du || seenUrl[du.url]) continue;
      seenUrl[du.url] = 1;
      var tD = Date.now(), vD = await check(du.url, du.page, deadline, DL_UA);
      if (vD === "good") {
        working[label] = (working[label] || 0) + 1;
        out.push({ off: l._offChannel, chan: !!l.chan, rank: 1, ms: Date.now() - tD, label: label, detail: detail, stream: { name: "✅ " + label,
          title: specs(du.url, label, detail, "Works on this TV · checked just now"), url: du.url, quality: "Live",
          headers: headersFor(du.page, DL_UA) } });
      }
      continue;
    }
    if (isDirect(l.url)) {
      // A plain live video stream (not a playlist), made by the source a moment ago and valid ~15 s, so it is
      // listed as is: opening it here would download video forever. The player's auto-backup covers a dead one.
      if (seenUrl[l.url] || (working[label] || 0) >= MAX_PER) continue;
      seenUrl[l.url] = 1;
      working[label] = (working[label] || 0) + 1;
      out.push({ off: l._offChannel, rank: 1, ms: 400, label: label, detail: detail, stream: { name: "✅ " + label,
        title: specs(l.url, label, detail, "Live stream · fresh link"), url: l.url, quality: "Live",
        headers: headersFor(l.page, l.ua) } });
      continue;
    }
    if (l.checked === "good" || l.checked === "short") {
      // The addon saw it playing a few minutes ago — but sources die fast ("channel recovering"), so it is
      // checked again here, on this TV, before it is listed. Dead ones are left out.
      if (seenUrl[l.url] || (working[label] || 0) >= MAX_PER) continue;   // up to MAX_PER working links per channel
      seenUrl[l.url] = 1;
      if (Date.now() > deadline - 1500) break;
      var tA = Date.now();
      var again = await checkOnce(l.url, l.page, deadline);
      var msA = Date.now() - tA;
      if (again === "dead") continue;
      if (again === "slow") {
        slow.push({ rank: 3, stream: { name: "⏳ " + label, title: specs(l.url || url, label, detail, "Slow to answer · try it"),
          url: l.url, quality: "Live", headers: headersFor(l.page, l.ua) } });
        continue;
      }
      if (l.checked === "good") working[label] = (working[label] || 0) + 1;
      out.push({ off: l._offChannel, rank: l.checked === "good" ? 0 : 2, ms: msA, label: label, detail: detail, stream: {
        name: (l.checked === "good" ? "✅ " : "🟡 ") + label,
        title: specs(l.url, label, detail, l.checked === "good" ? "Works on this TV · checked just now" : "Works, may stutter"),
        url: l.url, quality: "Live", headers: headersFor(l.page, l.ua) } });
      continue;
    }
    if (Date.now() > deadline - 2000) break;
    if ((working[label] || 0) >= MAX_PER) continue;                      // this channel already has a working link
    if (slow.length >= MAX_SLOW && order(l) >= 3) continue;
    var res = null;
    // iptv-org links are the stream itself (their "page" is only a Referer to send), so nothing to open
    // direct links (iptv-org, usa-tv-next, TVNow) are the stream itself: their "page" is only a Referer to send
    if (l.page && !l.direct && !/via iptv-org/.test(detail) && !seenPage[l.page] && opened < MAX_RESOLVE) {
      seenPage[l.page] = 1;
      opened++;
      res = await resolvePage(l.page, deadline);
    }
    // nothing better found on the page: try the link as given
    var url = res ? res.url : l.url, page = res ? res.page : l.page;
    var t0 = Date.now();
    if (!url || seenUrl[url]) continue;
    seenUrl[url] = 1;
    var verdict = await checkOnce(url, page, deadline, l.ua);
    if (globalThis.IGUANI_DEBUG) console.log("  " + hostOf(l.page || l.url) + " -> " + (res ? "fresh " : "as given ") + hostOf(url) + " " + verdict + " check " + (Date.now() - t0) + " ms, total " + (Date.now() - started));
    if (verdict === "good") {
      working[label] = (working[label] || 0) + 1;
      if (url !== l.url && MEASURED[l.url] && !MEASURED[url]) MEASURED[url] = MEASURED[l.url];
      out.push({ off: l._offChannel, chan: !!l.chan, pp: !!l.pp, rank: 1, ms: Date.now() - t0, label: label, detail: detail, stream: { name: "✅ " + label, title: specs(url, label, detail, "Works on this TV · checked just now"),
        url: url, quality: "Live", headers: headersFor(page, l.ua) } });
    } else if (verdict === "slow") {
      slow.push({ rank: 3, stream: { name: "⏳ " + label, title: specs(l.url || url, label, detail, "Slow to answer · try it"),
        url: url, quality: "Live", headers: headersFor(page, l.ua) } });
    }
    // "dead": left out
  }
  // Speed-test the best few candidates at the same time (English first), on this TV's connection.
  function hdOf(o) { var q = quality(o.stream.url, o.detail); return q === "1080p" || q === "4K" ? 2 : q === "720p" || q === "HD" ? 1 : 0; }
  function enOf(o) { var lg = language(o.label, o.detail, o.stream.url); return lg === WANT ? 2 : lg === "English" ? 1 : 0; }
  var cands = out.filter(function (o) { return o.rank === 1; }).sort(function (a, b) {
    return (enOf(b) - enOf(a)) || (hdOf(b) - hdOf(a));          // test the English HD ones first
  }).slice(0, 6);
  // The app measures the first links itself before it starts one, so in Spanish that is not done twice.
  var spanishReady = SPANISH && !isChannel && out.some(function (o) { return o.rank <= 1 && language(o.label, o.detail, o.stream.url) === WANT; });
  var left = spanishReady ? 0 : Math.min(isChannel ? 3000 : SPANISH ? 4000 : 7000, Math.max(0, started + 45000 - Date.now()));   // channels: zap fast
  if (left > 1500) {
    await Promise.all(cands.map(function (o) {
      return speed(o.stream.url, o.stream.headers && o.stream.headers.Referer, o.stream.headers && o.stream.headers["User-Agent"], left)
        .then(function (r) {
          o.ratio = r ? r.ratio : null;
          if (r && (r.h || r.mbps)) {
            var me = MEASURED[o.stream.url] || {};
            MEASURED[o.stream.url] = { h: r.h || me.h || 0, mbps: r.mbps || me.mbps || 0 };
            o.stream.title = specs(o.stream.url, o.label, o.detail, (o.stream.title.split("\n").filter(function (t) { return /on this TV|Works|Live stream|try it/.test(t); })[0]) || "");
          }
        }, function () { o.ratio = null; });
    }));
    cands.forEach(function (o) {
      if (o.ratio == null) return;
      var note = o.ratio < 0.4 ? "Smooth on this TV" : o.ratio < 0.8 ? "Should play OK" : "May buffer on this TV";
      o.stream.title = o.stream.title.replace("Works on this TV · checked just now", note + " · checked just now");
      if (o.ratio >= 0.8) o.stream.name = o.stream.name.replace(/^✅ /, "🟡 ");
    });
  }
  // One RECOMMENDED link (the app draws the green box for it): English first, then the one that downloads
  // fastest on this TV (smoothness beats resolution), then HD, then the fastest to answer.
  var best = null, bestScore = -1;
  // A whole-channel feed added because ESPN says the game is on that network (o.chan) is a backup: it is never
  // RECOMMENDED while a game-specific English link works.
  var gameEn = out.some(function (o) { return o.rank <= 1 && !o.off && !o.chan && language(o.label, o.detail, o.stream.url) === WANT; });
  out.forEach(function (o) {
    // In Spanish the game is nearly always on a whole channel (Universo, TUDN), so a Spanish one may lead.
    if (o.rank > 1 || o.off || (o.chan && gameEn)) return;      // ✅ only, and never a channel this game isn't on
    var q = quality(o.stream.url, o.detail);
    var lg = language(o.label, o.detail, o.stream.url);
    var english = lg === WANT ? 3 : lg === "English" ? 2 : lg === "" ? 1 : 0;      // unknown language beats a known foreign one, never a known English one
    var hd = q === "1080p" || q === "4K" ? 2 : q === "720p" || q === "HD" ? 1 : 0;
    var smooth = o.ratio == null ? 1 : o.ratio < 0.8 ? 2 : 0;        // keeps up = good; then quality decides
    // a PenguPlay backup never beats one of our own links of the same language / smoothness / quality
    var score = english * 10000 + smooth * 1000 + hd * 100 + (o.pp ? 0 : 1 + Math.max(0, 98 - Math.floor((o.ms || 9900) / 100)));
    if (score > bestScore) { bestScore = score; best = o; }
  });
  if (best) {
    best.rank = -1;
    best.stream.name = best.stream.name.replace(/^[✅🟡] /, "") + "  ✅ RECOMMENDED";
  }
  out = out.concat(slow);
  out.forEach(function (o) { if (o.rank === 1 && o.ratio != null && o.ratio >= 0.8) o.rank = 2; });   // will-buffer links sink
  // foreign commentary sinks, also links the server already saw working (rank 0): 2026-12-02 a Chinese "CH 2" and a
  // Croatian Sportklub feed sat 2nd/3rd for Lakers-Pelicans because only rank 1 was sunk
  out.forEach(function (o) { var lg = language(o.label, o.detail, o.stream.url); if (o.rank >= 0 && o.rank <= 1 && lg && lg !== WANT && lg !== "English") o.rank = 2; });
  // Unknown-language links sink below working English ones too: on 2026-11-30 an unlabelled "SD SERVER" (LivXow) was a
  // Chinese broadcast of Lakers-Rockets and the TV started it because it downloaded fastest.
  var enOk = out.some(function (o) { return o.rank <= 1 && o.rank >= -1 && language(o.label, o.detail, o.stream.url) === "English"; });
  if (enOk) out.forEach(function (o) { if ((o.rank === 0 || o.rank === 1) && language(o.label, o.detail, o.stream.url) === "") o.rank = 2; });
  // In Spanish everything else, English too, waits behind a working Spanish link.
  if (SPANISH && out.some(function (o) { return o.rank <= 1 && language(o.label, o.detail, o.stream.url) === WANT; })) {
    out.forEach(function (o) { if ((o.rank === 0 || o.rank === 1) && language(o.label, o.detail, o.stream.url) !== WANT) o.rank = 2; });
  }
  out.forEach(function (o) { if (o.off) { o.rank = 4; o.stream.title = "Channel feed · may show another event\n" + o.stream.title.replace(/^[^\n]*on this TV[^\n]*\n?/, ""); } });
  // A channel this game isn't on shows something else (2026-12-01: Jazz–Warriors, on KJZZ/Jazz+, started on a
  // "beIN SPORTS FHD" feed). When the game has its own working links, leave such channel feeds out altogether.
  if (out.some(function (o) { return !o.off && o.rank <= 1; })) out = out.filter(function (o) { return !o.off; });
  out.sort(function (a, b) { return a.rank - b.rank || ((a.pp ? 1 : 0) - (b.pp ? 1 : 0)) || ((a.ratio == null ? 0.6 : a.ratio) - (b.ratio == null ? 0.6 : b.ratio)); });
  console.log("iGuani Live: " + out.length + " links for " + id + " in " + (Date.now() - started) + " ms (" + opened + " pages opened)");
  // The list never refreshes while it is open, so "just now" / "N min ago" go stale: show the clock time of the check.
  out.forEach(function (o) {
    o.stream.title = String(o.stream.title || "").replace(/checked just now/g, "checked " + clock(Date.now()))
      .replace(/checked (\d+) min ago/g, function (_, n) { return "checked " + clock(Date.now() - n * 60e3); });
  });
  return out.map(function (o) { return o.stream; });
}

// "9:41 PM" in the TV's own time zone (no Intl in this runtime).
function clock(ms) {
  var d = new Date(ms), h = d.getHours(), m = d.getMinutes();
  return ((h % 12) || 12) + ":" + (m < 10 ? "0" : "") + m + (h < 12 ? " AM" : " PM");
}

module.exports = { getStreams: getStreams };
