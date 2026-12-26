// Prüft den Auswerte-Kern der Webseite (web/core.js) ohne Browser.   node tests/kern.js [wort ...]
// Gegenprobe mit einer anderen Fassung: CORE=/pfad/core.js node tests/kern.js
const fs = require('fs'), vm = require('vm'), path = require('path');
const quelle = fs.readFileSync(process.env.CORE || path.join(__dirname, '../web/core.js'), 'utf8');
const C = vm.runInThisContext('(()=>{' + quelle + ';const x={};for(const n of ' + JSON.stringify([...new Set([...quelle.matchAll(/^(?:async )?function (\w+)|^const (\w+) ?=/gm)].map(m => m[1] || m[2]))]) + ')try{x[n]=eval(n)}catch(e){}return x})()');
const nur = process.argv.slice(2), P = Object.assign({}, { faelle: [] });
let schlecht = 0;
const teil = (name, f) => P.faelle.push([name, f]);
const soll = (name, ok, det = '') => { console.log((ok ? 'ok     ' : 'FEHLER ') + name + (ok ? '' : '\n       ' + (typeof det === 'string' ? det : JSON.stringify(det)).slice(0, 1500))); if (!ok) schlecht++; };
const nah = (a, b, d) => Math.abs(a - b) <= d;
const CFG = { hs: 200, minLen: 10, minDur: 20, wheel: { circ: 2300, magnets: 1 }, front: { hub: 180, sag: [15, 20], cal: null }, rear: { hub: 160, stroke: 65, prog: 20, sag: [25, 32], spring: 'coil', cal: null } };

// ---------- Dateien bauen ----------
const kopf = ({ ver = 3, rate = 1000, mask = 0x13, flags = 3, per = 7620, art = 0, epoch = 0, dir = 0 } = {}) => {
  const b = Buffer.alloc(ver >= 3 ? 32 : 16); b.write('SUSP', 0, 'latin1'); b.writeUInt16LE(ver, 4); b.writeUInt16LE(rate, 6); b[8] = mask; b.writeUInt32LE(Math.floor(epoch / 1000), 9); b.writeUInt16LE(epoch % 1000, 13);
  if (ver >= 3) { b[15] = flags; b.writeUInt16LE(per, 16); b.writeUInt16LE(per, 18); b[20] = art; b[30] = dir; } return b;
};
const pos = mm => mm == null ? 0xFFFF : Math.max(0, Math.min(65534, Math.round(mm / 76.2 * 4096) + 16384));
const satz = (us, h, v, rest = [0, 0, 0, 0]) => { const b = Buffer.alloc(16); b.writeUInt32LE(us >>> 0, 0); b.writeUInt16LE(h, 4); b.writeUInt16LE(v, 6); b.writeInt16LE(rest[0], 8); b.writeInt16LE(rest[1], 10); b.writeInt16LE(rest[2], 12); b.writeUInt16LE(rest[3], 14); return b; };
const stueck = (us, werte) => { const b = Buffer.alloc(8 + werte.length * 4); b.writeUInt32LE(us >>> 0, 0); b.writeUInt16LE(werte.length, 4); b.writeUInt16LE(0, 6); werte.forEach(([h, v], i) => { b.writeUInt16LE(h, 8 + i * 4); b.writeUInt16LE(v, 10 + i * 4); }); return b; };
const ab = (...t) => { const b = Buffer.concat(t); return b.buffer.slice(b.byteOffset, b.byteOffset + b.length); };
const fehlend = a => { let n = 0; for (const x of a) if (x === 0xFFFF) n++; return n; };

// ---------- Einlesen ----------
teil('einlesen', () => {
  // Stücke aus dem internen Speicher: ihre rechnerischen Zeiten überlappen um 0,4 ms (Messtakt war beim Schreiben etwas spät), dazu eine echte Lücke
  const t = [kopf({ rate: 500, art: 1 })]; let us = 0;
  for (let k = 0; k < 40; k++) { const w = []; for (let i = 0; i < 50; i++) w.push([pos(10), pos(20 + i / 50)]); t.push(stueck(us, w)); us += k === 5 ? 120000 : 99600 - 2000; }
  const p = C.parseBin(ab(...t)), n = fehlend(p.raw.front);
  soll('eine Lücke in der Aufnahme lässt den Rest heil (fehlend ' + n + ' von ' + p.t.length + ')', n < 20, { n, gaps: p.gaps });
});

// Aufnahmen aus älterer Firmware müssen lesbar bleiben. Die beiden Dateien in daten/ hat die Firmware vor der Umstellung (Commit e4818ed) im Nachbau geschrieben
teil('alte Dateien', () => {
  const lade = n => { const b = fs.readFileSync(path.join(__dirname, n)); const p = C.parseBin(ab(b)), r = C.processRun(p, CFG, n), k = {}; for (const c in r.ch) { let s = 0, m = -1e9; for (const x of r.ch[c].mm) { s += x; if (x > m) m = x; } k[c] = [s / p.t.length, m]; } return { p, r, k }; };
  const passt = (k, soll) => Object.keys(soll).every(c => nah(k[c][0], soll[c][0], .1) && nah(k[c][1], soll[c][1], .05));
  let x = lade('daten/alt_intern_v3.BIN'); soll('Version 3 aus dem internen Speicher: 12,0 s, Werte wie bisher, Pin da', x.p.t.length === 6000 && x.p.rate === 500 && !x.p.gaps && x.p.pins.length === 1 && passt(x.k, { rear: [48.83, 160.0], front: [40.26, 179.92] }), x.k);
  x = lade('daten/alt_sd_v3.BIN'); soll('Version 3 von der SD-Karte', nah(x.p.t.length, 3002, 2) && !x.p.gaps && x.p.pins.length === 1 && passt(x.k, { rear: [28.27, 62.55], front: [23.2, 51.94] }), x.k);
  x = lade('../beispiel/DEMO_RUN.BIN'); soll('Version 2 (Beispieldatei)', x.p.t.length === 150000 && x.p.pins.length === 2 && x.p.gps.length > 700 && x.p.rad.length > 300 && passt(x.k, { rear: [69.03, 183.27], front: [76.02, 211.17] }), { k: x.k, gps: x.p.gps.length, rad: x.p.rad?.length });
  const v1 = [kopf({ ver: 1, mask: 3 })]; for (let i = 0; i < 3000; i++) { const b = Buffer.alloc(8); b.writeUInt32LE(i * 1000, 0); b.writeUInt16LE(1000 + i % 100, 4); b.writeUInt16LE((4000 + i) % 4096, 6); v1.push(b); }
  const p = C.parseBin(ab(...v1)); soll('Version 1', p.t.length === 3000 && p.raw.rear[250] === 1050 && p.raw.front[200] === 104 && !p.gaps, { n: p.t.length, r: p.raw.rear[250], f: p.raw.front[200] });
  let f = ''; try { C.parseBin(ab(kopf({ ver: 9 }), Buffer.alloc(9999))); } catch (e) { f = e.message; } soll('Datei aus neuerer Firmware: klare Meldung statt Unsinn', /neuer als diese Seite/.test(f), f);
});

// ---------- Auswerten ----------
// Aufnahme aus zwei Funktionen mm(t) bauen, wie sie der Logger auf die Karte schreibt. hinten = Dämpferhub
const lauf = (dauer, vorn, hinten, cfg = CFG, opt = {}) => { const t = [kopf(opt)]; for (let i = 0; i < dauer * 1000; i++) t.push(satz(i * 1000, pos(hinten(i / 1000)), pos(vorn(i / 1000)))); const p = C.parseBin(ab(...t)); return C.processRun(p, cfg, 'test'); };
const ganz = r => [r.t.t0 ?? r.t[0], r.t.ende ?? r.t[r.t.length - 1]];
const welle = (t, f) => 0.5 - 0.5 * Math.cos(2 * Math.PI * f * t);
teil('sag', () => {
  // 8 s Schieben (ausgefedert), dann ruhig draufsitzen, dann fahren
  const mm = (hub, p) => t => t < 8 ? 0 : t < 12 ? hub * p : t < 40 ? hub * (p + .4 * welle(t, 1.3)) : 0, r = lauf(45, mm(180, .18), mm(65, .30)), s = C.analyze(r, ganz(r), CFG);
  soll(`Sag wird auch gefunden, wenn man erst nach 8 s aufsitzt: Gabel ${s.front.sag}, Dämpfer ${s.rear.sag}`, s.front.sag != null && nah(s.front.sag, .18, .005) && nah(s.rear.sag, .30, .01));
  const q = lauf(20, t => 90 * welle(t, 1.3), t => 40 * welle(t, 1.3)), u = C.analyze(q, ganz(q), CFG); soll('ohne ruhige Stelle gibt es keinen Sag', u.front.sag == null && u.rear.sag == null, [u.front.sag, u.rear.sag]);
});
teil('spruenge', () => {
  // zwei Sprünge (0,5 und 0,3 s), Gabel landet beim ersten 60 ms früher. Dazwischen ein Schlag, bei dem nur die Gabel ganz ausfedert
  const flug = [[5, .5], [12, .3]], f = (hub, spaet) => t => { let x = .3; for (const [a, d] of flug) { const e = a + d + spaet; if (t > a - .15 && t <= a) x = .3 * (a - t) / .15; else if (t > a && t < e) x = 0; else if (t >= e && t < e + .5) x = .3 + .5 * Math.sin(Math.PI * (t - e) / .5) - .3 * Math.max(0, 1 - (t - e) / .05); } if (hub === 180 && t > 9 && t < 9.3) x = 0; return hub * x; };
  const r = lauf(16, f(180, 0), f(65, .06)), s = C.analyze(r, ganz(r), CFG); soll(`zwei Sprünge erkannt, nur vorn ausgefedert zählt nicht: ${s.luft?.map(l => l.t.toFixed(2) + ' s, ' + l.dur.toFixed(2) + ' s, ' + l.zuerst).join(' | ')}`, s.luft?.length === 2 && nah(s.luft[0].t, 5, .05) && nah(s.luft[0].dur, .5, .06) && s.luft[0].zuerst === 'front' && s.front.jumps === 2, s.front.jumps);
});
teil('null und umdrehung', () => {
  const f = (hub, dazu) => t => dazu + hub * (t < 2 ? .25 : t % 3 < .3 ? 0 : .25 + .3 * welle(t, 2));
  let r = lauf(40, f(180, 4), f(65, 0)); soll(`Nullpunkt 4 mm daneben: aus den Anschlägen beim Ausfedern erkannt (${r.ch.front.versatz?.toFixed(1)} mm), hinten bleibt er (${r.ch.rear.versatz?.toFixed(1)})`, nah(r.ch.front.versatz, 4, .4) && r.ch.rear.versatz === 0);
  const h = (hub, dazu, vz = 1) => t => dazu + vz * hub * (t < 2 ? .25 : .25 + .04 * Math.sin(t * 11) + .35 * Math.exp(-(t % 1.1) / .06) * Math.min(1, t % 1.1 / .01));   // Sag mit kurzen Schlägen, wie auf dem Trail
  for (const k of [-3, -1, 1, 2, 3]) { r = lauf(30, h(180, k * 76.2), h(65, 0)); let m = 0; for (const x of r.ch.front.mm) m = Math.max(m, x); soll(`${k} Umdrehungen verzählt, Datei ohne Angabe zur Drehrichtung: zurückgerechnet`, nah(m, 104, 6) && r.notes.includes('front:umdrehung') && !r.notes.includes('front'), [m, r.notes]); }
  for (const k of [-3, -1, 1, 2, 3]) { r = lauf(30, f(180, k * 76.2), f(65, 0), CFG, { dir: 0x83 }); let m = 0; for (const x of r.ch.front.mm) m = Math.max(m, x); soll(`${k} Umdrehungen verzählt (Schnur der V2 ist bis 3,8 Umdrehungen lang): zurückgerechnet, auch bei gleichmäßiger Bewegung`, nah(m, 180 * .55, 6) && r.notes.includes('front:umdrehung'), m); }
  // Richtung am Logger nur vorläufig und falsch herum, dazu Nullpunkt mit Fahrer gesetzt: Die Mitte liegt bei null, nur die Form verrät es
  r = lauf(30, h(180, 45, -1), h(65, 0), CFG, { dir: 0x81 }); let q = 0; for (const x of r.ch.front.mm) q = Math.max(q, x); soll('vorläufige Richtung falsch, Mitte bei null: trotzdem umgedreht', nah(q, 104 - 45, 6) && r.notes.includes('front'), [q, r.notes]);
  r = lauf(30, h(180, -45), h(65, 0), CFG, { dir: 0x81 }); q = 0; for (const x of r.ch.front.mm) q = Math.max(q, x); soll('vorläufige Richtung stimmt, Mitte bei null: bleibt', nah(q, 104 - 45, 6) && !r.notes.includes('front'), [q, r.notes]);
  r = lauf(30, h(180, 0, -1), h(65, 0)); let m = 0; for (const x of r.ch.front.mm) m = Math.max(m, x); soll('Drehrichtung der V2, bevor der Logger sie erkannt hat: umgedreht', nah(m, 104, 6) && r.notes.includes('front'), m);
});
teil('tempo und bild', () => {
  const n = 5000, mm = new Float32Array(n), R = (s => () => (s = s * 16807 % 2147483647) / 2147483647)(7); for (let i = 0; i < n; i++) mm[i] = 60 + 50 * Math.sin(i / 90) + R(); const v = C.velocity(mm, 1000), k = 10; let e = 0;
  for (let i = k; i < n - k; i++) { let z = 0, w = 0; for (let q = 1; q <= k; q++) { z += q * (mm[i + q] - mm[i - q]); w += 2 * q * q; } e = Math.max(e, Math.abs(v[i] - z / w * 1000)); } soll(`Geschwindigkeit mit laufenden Summen gleich der direkten Formel (größter Unterschied ${e.toFixed(3)} mm/s)`, e < .5);
  const ch = { mm: new Float32Array(300000).map((_, i) => 80 + 50 * Math.sin(i / 700) + 20 * R()) }; let gut = true; for (let q = 0; q < 200; q++) { const a = Math.floor(R() * 250000), b = a + 1 + Math.floor(R() * 49000), [x, y] = C.spanne(ch, a, b), k = b - a > 16384 ? 1024 : b - a > 1024 ? 64 : 1, w = ch.mm.subarray(Math.max(0, a - k), b + k), z = ch.mm.subarray(a, b); if (x > z.reduce((p, c) => Math.min(p, c)) || y < z.reduce((p, c) => Math.max(p, c)) || x < w.reduce((p, c) => Math.min(p, c)) || y > w.reduce((p, c) => Math.max(p, c))) gut = false; } soll('Kurve zeichnen: kein Ausschlag geht verloren, keiner kommt dazu', gut);
});
teil('ratschlaege', () => {
  const seite = (o = {}) => ({ dur: 60, hub: 180, max: 160, maxP: .9, avg: 50, avgP: .28, p95: 120, p95P: .66, deepP: .001, bottoms: 0, sag: .17, calibrated: true, jumps: 0, landAvg: null, top: [], unten: [], comp: { avg: 300, ls: 90, hs: 500, hsShare: .3, max: 2000, share: .4 }, reb: { avg: 300, ls: 90, hs: 500, hsShare: .3, max: 2000, share: .4 }, ...o });
  const alle = (st, setup = {}) => JSON.stringify([C.advise(st, CFG), C.plan(st, CFG, setup, null)]);
  let t = alle({ rear: seite({ hub: 160, sag: null, calibrated: false, bottoms: 5, maxP: 1.1, deepP: .1 }) }); soll('nicht kalibriert: kein Rat zu Durchschlägen oder Federweg aus geschätzten Werten', !/HSC|LSC|Durchschlag/.test(t.replace(/Sag, Federweg und Durchschläge lassen sich so nicht beurteilen/, '')), t);
  t = alle({ rear: seite({ hub: 160, sag: .28, deepP: .06 }) }); soll('tief im Federweg ohne Durchschlag: nirgends „0× Durchschlag“', !t.includes('0× Durchschlag'), t);
  const p = C.plan({ rear: seite({ hub: 160, sag: .40 }) }, CFG, {}, null); soll(`Feder nicht eingetragen: Rat als Verhältnis („${p.sag[0].rel}“)`, /\d+ % härtere Feder/.test(p.sag[0].rel), p.sag);
  t = alle({ rear: seite({ hub: 160, sag: .325 }) }, { r_spring: '450' }); soll('Dezimalkomma auch in den Ratschlägen', !/\d\.\d/.test(t.replace(/"[a-zA-Z]+":-?[\d.]+/g, '')), t);
  const x = C.advise({ front: seite({ reb: { avg: 420, ls: 90, hs: 500, hsShare: .3, max: 2000, share: .4 } }), rear: seite({ hub: 160, sag: .28 }) }, CFG).find(a => /Zugstufen-Balance/.test(a.t))?.t || '', y = C.plan({ front: seite({ reb: { avg: 420, ls: 90, hs: 500, hsShare: .3, max: 2000, share: .4 } }), rear: seite({ hub: 160, sag: .28 }) }, CFG, {}, null).gauges.find(g => /Zugstufen-Balance/.test(g.label)); soll('Hinweise und „Zum Ideal“ widersprechen sich bei der Zugstufen-Balance nicht', /Gabel federt schneller/.test(x) && parseInt(y.ist) > 100, { x, y });
});

for (const [name, f] of P.faelle) if (!nur.length || nur.some(w => name.includes(w))) { try { f(); } catch (e) { soll(name + ' bricht ab', false, e.message); } }
console.log('FEHLER GESAMT', schlecht); process.exit(schlecht ? 1 : 0);
