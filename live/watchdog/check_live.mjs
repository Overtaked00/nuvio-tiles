// Watchdog: every live (or starting within 15 min) US game on ESPN must show in iGuani's Sports rows with links.
// node test/check_live.mjs   -> prints problems, exit 1 if any.
const W = "https://nuvio-sports.nuvio-cw.workers.dev";
const j = (p) => fetch(W + p).then((r) => r.json());
const sc = await j("/scores.json");
const want = sc.games.filter((g) => ["NBA", "NFL", "NHL", "MLB", "NCAAF", "NCAAB"].includes(g.lg) && g.streamId &&
  (g.state === "in" || (g.state === "pre" && g.start - Date.now() < 15 * 60e3)));
const rows = new Set();
for (const c of ["live", "nba", "nfl", "nhl", "mlb", "ncaaf", "ncaab"])
  for (const m of (await j(`/catalog/tv/sports-${c}.json`)).metas || []) rows.add(m.id);
let bad = 0;
for (const g of want) {
  const e = await j(`/embeds/${g.streamId}`);
  const n = (e.links || []).length, shown = rows.has(g.streamId);
  // a small college game whose only link is a DaddyLive schedule guess may stay hidden: not a problem
  const ok = shown || n === 0 || (g.lg === "NCAAB" && (e.links || []).every((l) => /^dlhd:/.test(l.url)));
  if (!ok) bad++;
  console.log(`${ok ? "ok " : "BAD"} ${g.short.padEnd(12)} ${g.state.padEnd(4)} links=${String(n).padEnd(3)} ${shown ? "shown" : "HIDDEN"}`);
}
console.log(`${want.length} games checked, ${bad} problems`);
process.exit(bad ? 1 : 0);
