#!/usr/bin/env node
/* Daevanion plans for the hourly job. Uses the optimiser inside the published page (index.html, DVOPT-START..DVOPT-END).
   `--models`: stdout {rid: {fp, model}} for dvexact.py.  Otherwise stdout {rid: summary}; chars may carry few/best
   (per board the tiles to flip, from dvexact.py), else the in-page search is used.
   stdin: {share: {Class: {skill: [open, total]}}, chars: {rid: {cls, skills, boards, free, few?, best?, proven?}}} */
const fs = require("fs"), path = require("path");
const html = fs.readFileSync(path.join(__dirname, "..", "index.html"), "utf8");
const a = html.indexOf("/* DVOPT-START"), b = html.indexOf("/* DVOPT-END */");
if (a < 0 || b < 0) { console.error("optimiser not found in index.html"); process.exit(1); }
const O = new Function(html.slice(a, b) + "\nreturn {dvOptimise, dvFingerprint, dvSequence};")();
const input = JSON.parse(fs.readFileSync(0, "utf8")), models = process.argv.includes("--models");
const tier = l => [8, 12, 16, 20].filter(x => l >= x).pop() || 0, out = {};
for (const [rid, c] of Object.entries(input.chars || {})) {
  try {
    const ps = {}, sh = (input.share || {})[c.cls] || {}, free = c.free || 0;
    for (const k in sh) if (sh[k][1]) ps[k] = sh[k][0] / sh[k][1];
    const fp = O.dvFingerprint(c.boards, c.skills || [], ps, free);
    if (models) { out[rid] = {fp, model: O.dvOptimise(c.boards, c.skills || [], {passive: ps, free, model: true})}; continue; }
    const r = O.dvOptimise(c.boards, c.skills || [], {passive: ps, free, plan: c.few || null});
    const up = r.changes.filter(x => x.kind === "Active" && x.eq && tier(x.to) > tier(x.from)).map(x => [x.s, x.from, x.to]);
    const key = n => n.b + ":" + n.r + ":" + n.c;
    const sig = r.unspec.map(i => "-" + key(r.nodes[i])).concat(r.pick.map(i => "+" + key(r.nodes[i]))).sort().join(",");
    let h = 0; for (let i = 0; i < sig.length; i++) h = (h * 31 + sig.charCodeAt(i)) | 0;
    out[rid] = {up, free, u: r.unspec.length, p: r.pick.length, gain: Math.round(r.gain * 10) / 10, items: r.tiles, sig: sig ? (h >>> 0).toString(36) : ""};
    if (c.few && c.best) {
      const rb = O.dvOptimise(c.boards, c.skills || [], {passive: ps, free, plan: c.best});
      Object.assign(out[rid], {fp, few: c.few, best: c.best, proven: c.proven ? 1 : 0, val: [r.raw0, r.rawA, rb.rawA].map(x => Math.round(x * 100) / 100),
        seq: [O.dvSequence(r.nodes, r.unspec, r.pick, r.spare).ok, O.dvSequence(rb.nodes, rb.unspec, rb.pick, rb.spare).ok]});
    }
  } catch (e) { out[rid] = {err: String(e)}; }
}
process.stdout.write(JSON.stringify(out));
