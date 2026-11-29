# iGuani Live (Nuvio plugin)

On-TV link maker for the iGuani Sports addon's live games and channels. Many live-sport sites sign each link with the
IP of whoever opened their player page, so links made on a server are refused; this plugin opens the player page on the
TV itself, takes the fresh link, checks it (`#EXTM3U` with the page as Referer) and lists only working ones.

- `live.js` – the plugin (`module.exports.getStreams(id)`; runs only for `sports:` ids, plugin type `live`)
- `manifest.json` – Nuvio plugin repository manifest
- `test/run.mjs` – runs the plugin in Node exactly as the TV does: `node test/run.mjs sports:<game-id>`

Needs the iGuani app patch that gives `sports:` ids the plugin type `live` (nuvio-arc commit 979f9a934).
Recipes for la18hd / streamtp / streamxhd adapted from github.com/xuper-plugin/kino-plugin-futbol-libre.
