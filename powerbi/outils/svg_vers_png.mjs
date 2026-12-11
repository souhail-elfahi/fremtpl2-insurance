// Rend des SVG 1280x720 en PNG avec Edge headless (protocole DevTools). Les polices installées sur le poste sont utilisées.
// Usage : node svg_vers_png.mjs <dossierSvg> <dossierPng> <dpr> <nom1,nom2,...>   (écrit <nom>.png, ou <nom>@2x.png si dpr=2)
import { spawn } from "node:child_process"; import fs from "node:fs"; import os from "node:os"; import path from "node:path";
const [, , SVG, PNG, DPR, NOMS] = process.argv;
const EDGE = ["C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe"].find(fs.existsSync);
if (!EDGE) { console.error("Edge introuvable"); process.exit(2); }
const profil = fs.mkdtempSync(path.join(os.tmpdir(), "edge-svg-")); const port = 9350 + Math.floor(Math.random() * 100);
const proc = spawn(EDGE, ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${profil}`, "--no-first-run", "--hide-scrollbars", "about:blank"], { stdio: "ignore" });
const dodo = (ms) => new Promise((r) => setTimeout(r, ms)); let cibles;
for (let i = 0; i < 80; i++) { try { cibles = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json(); if (cibles.length) break; } catch {} await dodo(250); }
const ws = new WebSocket(cibles.find((c) => c.type === "page").webSocketDebuggerUrl); await new Promise((r) => (ws.onopen = r));
let n = 0; const att = new Map(); ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && att.has(d.id)) { att.get(d.id)(d); att.delete(d.id); } };
const send = (method, params = {}) => new Promise((res, rej) => { const id = ++n; att.set(id, (d) => (d.error ? rej(new Error(JSON.stringify(d.error))) : res(d.result))); ws.send(JSON.stringify({ id, method, params })); });
await send("Page.enable"); await send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 720, deviceScaleFactor: Number(DPR), mobile: false });
for (const nom of NOMS.split(",")) {
  await send("Page.navigate", { url: "file:///" + path.resolve(SVG, nom + ".svg").replace(/\\/g, "/") }); await dodo(900);
  const r = await send("Page.captureScreenshot", { format: "png" });
  fs.writeFileSync(path.resolve(PNG, nom + (Number(DPR) === 2 ? "@2x" : "") + ".png"), Buffer.from(r.data, "base64"));
}
ws.close(); proc.kill(); try { fs.rmSync(profil, { recursive: true, force: true }); } catch {} process.exit(0);
