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
const kopf = ({ ver = 3, rate = 1000, mask = 0x13, flags = 3, per = 7620, art = 0, epoch = 0 } = {}) => {
  const b = Buffer.alloc(ver >= 3 ? 32 : 16); b.write('SUSP', 0, 'latin1'); b.writeUInt16LE(ver, 4); b.writeUInt16LE(rate, 6); b[8] = mask; b.writeUInt32LE(Math.floor(epoch / 1000), 9); b.writeUInt16LE(epoch % 1000, 13);
  if (ver >= 3) { b[15] = flags; b.writeUInt16LE(per, 16); b.writeUInt16LE(per, 18); b[20] = art; } return b;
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

for (const [name, f] of P.faelle) if (!nur.length || nur.some(w => name.includes(w))) f();
console.log('FEHLER GESAMT', schlecht); process.exit(schlecht ? 1 : 0);
