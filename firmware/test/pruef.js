// Prüft Aufnahmen aus dem Nachbau mit dem echten Auswerte-Code der Webseite.
//   node pruef.js RUN_0001.BIN ...        Vergleich mit der wahren Bewegung (mv*.f32, mh*.f32)
//   node pruef.js info RUN_0001.BIN ...   Eckdaten je Datei als JSON
const fs = require('fs'), vm = require('vm');
const src = fs.readFileSync(process.env.CORE || __dirname + '/../../web/core.js', 'utf8');
const C = vm.runInThisContext('(()=>{' + src + ';return{parseBin,processRun,analyze,advise,plan,extras,shockToWheel,toAngle}})()');
const cfg = { hs: 200, minLen: 10, minDur: 20, wheel: { circ: 2300, magnets: 1 }, front: { hub: 180, sag: [15, 20], cal: null }, rear: { hub: 160, stroke: 65, prog: 20, sag: [25, 32], spring: 'coil', cal: null } };
const lies = n => { const b = fs.readFileSync('/tmp/fw/' + n); return C.parseBin(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)); };
const zeit = (t, i) => t.von ? t.von(i) : t[i];   // ältere Fassungen von core.js haben eine Liste
let namen = process.argv.slice(2), schlecht = 0;
if (namen[0] === 'info') {
  for (const n of namen.slice(1)) { const p = lies(n), r = C.processRun(p, cfg, n); console.log(JSON.stringify({ n, werte: p.t.length, rate: p.rate, von: zeit(p.t, 0), bis: zeit(p.t, p.t.length - 1), luecken: p.gaps, epoch: p.startEpoch, pins: p.pins, notes: r.notes, bad: Object.fromEntries(Object.entries(r.ch).map(([k, c]) => [k, c.bad])) })); }
  process.exit(0);
}
const wahr = Object.fromEntries(fs.readFileSync('/tmp/fw/wahr.txt', 'utf8').trim().split('\n').map(l => l.split(' ')).map(a => [a[0], +a[1]]));
const f32 = n => new Float32Array(fs.readFileSync('/tmp/fw/' + n + '.f32').buffer.slice(0));
// Größter und mittlerer Fehler gegen die wahre Bewegung. Der Anfang der Aufnahme ist nur auf wenige ms genau bekannt, deshalb wird ein
// fester Zeitversatz von höchstens 4 ms herausgesucht. Alles, was danach übrig bleibt, ist wirklicher Messfehler.
// VERSATZ: Der Nullpunkt wurde so viele mm zu tief gesetzt (Gabel, hinten im Verhältnis 0,36). Den Rest muss die Auswertung trotzdem treffen
const VERSATZ = +(process.env.VERSATZ || 0);
function vergleiche(r, mm, M, t0, f = x => x, bad = null, ab = 0) {
  if (ab) { const g = f; f = x => g(x - ab); }
  const at = t => { const k = (t0 + t) * 5000, i = Math.floor(k); return i < 0 ? M[0] : i + 1 >= M.length ? M[M.length - 1] : M[i] + (M[i + 1] - M[i]) * (k - i); }, n = mm.length;
  const lauf = (s, st) => { let m = 0, sum = 0, w = 0, falsch = 0; for (let i = 0; i < n; i += st) { if (bad && bad(i)) continue; const e = Math.abs(mm[i] - f(at(zeit(r.t, i) + s))); if (e > m) m = e; if (e > 38) falsch++; sum += Math.min(e, 5); w++; } return { m, mittel: sum / w, falsch: falsch / w, s }; };
  let b = null; for (let s = -4; s <= 4.01; s += 0.25) { const x = lauf(s / 1000, 37); if (!b || x.mittel < b.mittel) b = x; }
  return lauf(b.s, 1);
}
for (const n of namen) {
  try {
    const p = lies(n), r = C.processRun(p, cfg, n), V = f32('mv' + n), H = f32('mh' + n), t0 = wahr[n], e = {};
    // Werte in und neben Lücken sind überbrückt, die zählen nur gegen die weite Grenze
    const lueckig = raw => { const u = new Uint8Array(raw.length); for (let i = 0; i < raw.length; i++) if (raw[i] === 0xFFFF) u.fill(1, Math.max(0, i - 30), i + 31); return i => u[i] === 1; };
    const winkel = (raw, M, dreh) => { const a = C.toAngle(raw).deg; return a.map((x, i) => dreh * (x - a[0]) / 360 * 76.2 + M[Math.max(0, Math.round(t0 * 5000))]); };   // ohne Nullpunkt: nur die Bewegung vergleichen
    if (p.pos.front) {   // hat die Auswertung den Nullpunkt aus Sprüngen nachgestellt, fällt der Versatz weg
      const rad = x => C.shockToWheel(x, 65, 160, 20), av = VERSATZ - (r.ch.front.versatz ? VERSATZ : 0), ah = r.ch.rear.versatz ? 0 : VERSATZ * .36;
      e.v = vergleiche(r, r.ch.front.mm, V, t0, x => x, lueckig(p.raw.front), av); e.vAlle = vergleiche(r, r.ch.front.mm, V, t0, x => x, null, av); e.h = vergleiche(r, r.ch.rear.mm, H, t0, rad, lueckig(p.raw.rear), ah); e.hAlle = vergleiche(r, r.ch.rear.mm, H, t0, rad, null, ah); }
    else { const d = process.env.DREH === '22' ? 1 : -1; e.v = e.vAlle = vergleiche(r, winkel(p.raw.front, V, d), V, t0); e.h = e.hAlle = vergleiche(r, winkel(p.raw.rear, H, d), H, t0); }
    let a = null; const T0 = zeit(r.t, 0), D = zeit(r.t, r.t.length - 1);
    try { a = C.analyze(r, [T0, D], cfg); C.advise(a, cfg); C.plan(a, cfg, {}, C.extras(r, [T0, D], cfg)); } catch (x) { a = { err: x.message }; }
    const grenze = +(process.env.GRENZE || 3), ok = e.v.m < grenze && e.h.m < grenze && e.vAlle.m < 12 && e.hAlle.m < 12 && !a.err; if (!ok) schlecht++;
    console.log(ok ? 'OK     ' : 'FALSCH ', n, 'Dauer', (D - T0).toFixed(1), 'Gabel max', e.v.m.toFixed(2), 'mittel', e.v.mittel.toFixed(3), 'Hinterrad max', e.h.m.toFixed(2), 'mittel', e.h.mittel.toFixed(3), 'falsche Umdrehung', (100 * e.vAlle.falsch).toFixed(1) + '%', 'Luecken', p.gaps, 'Pins', p.pins.length, a.err || '');
  } catch (e) { schlecht++; console.log('FEHLER ', n, e.message); }
}
process.exit(schlecht ? 1 : 0);
