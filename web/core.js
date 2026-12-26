// ===== Analyse-Kern (ohne DOM) =====
const COUNTS = 4096, INV = 0xFFFF;

// Gleichmäßiger Takt: Zeit des i-ten Werts in s. Spart gegenüber einer Liste 8 Byte je Messwert.
class Takt {
  constructor(t0, rate, length) { this.t0 = t0; this.rate = rate; this.length = length; }
  von(i) { return this.t0 + i / this.rate; }
  get ende() { return this.von(this.length - 1); }
}

// Aufnahme einlesen, alle Versionen (docs/dateiformat.md). Ergebnis: beide Kanäle im gleichmäßigen Takt, fehlende Werte = INV
function parseBin(buf) {
  const dv = new DataView(buf);
  const magic = buf.byteLength >= 16 ? String.fromCharCode(dv.getUint8(0), dv.getUint8(1), dv.getUint8(2), dv.getUint8(3)) : '';
  if (magic !== 'SUSP') throw new Error('Keine gültige Logdatei (Header „SUSP“ fehlt)');
  const ver = dv.getUint16(4, true), rate = dv.getUint16(6, true) || 1000, mask = dv.getUint8(8);
  if (ver > 4) throw new Error(`Dateiformat Version ${ver} ist neuer als diese Seite. Seite neu laden.`);
  if (ver >= 3 && buf.byteLength < 32) throw new Error('Datei ist unvollständig');
  // ab Version 3: Seilzug-Kanäle enthalten die Position ab Nullpunkt (Umdrehungen mitgezählt), dazu der Weg je Umdrehung
  const flags = ver >= 3 ? dv.getUint8(15) : 0, zehntel = o => ver >= 3 ? dv.getUint16(o, true) / 10 : 0;
  const pos = { rear: flags & 1 ? { per: dv.getUint16(16, true) / 100 } : null, front: flags & 2 ? { per: dv.getUint16(18, true) / 100 } : null };
  // was am Logger eingetragen ist: Federweg bzw. Dämpferhub und die ausgezogene Schnurlänge aus dem Einbau-Check (0 = unbekannt)
  const geo = { front: { hub: zehntel(21), aus: zehntel(25) }, rear: { hub: zehntel(23), aus: zehntel(27) } };
  const es0 = ver >= 2 ? dv.getUint32(9, true) : 0, startEpoch = es0 ? es0 * 1000 + dv.getUint16(13, true) : null;
  const r30 = ver >= 3 ? dv.getUint8(30) : 0, dir = r30 >> 7 ? { rear: !!(r30 & 1), front: !!(r30 & 2) } : {};   // Drehrichtung stand am Logger schon fest. Ältere Aufnahmen: unbekannt
  const kopf = { rate, mask, ver, pos, geo, dir, startEpoch }, art = ver >= 3 ? dv.getUint8(20) : 0;
  const p = art ? parseStuecke(dv, buf, kopf) : parseSaetze(buf, kopf);
  // Lücken zählen: mehr als zwei fehlende Werte am Stück, in beiden Kanälen
  let gaps = 0, l = 0;
  for (let i = 0, { rear, front } = p.raw; i < rear.length; i++) { if (rear[i] === INV && front[i] === INV) l++; else { if (l > 2) gaps++; l = 0; } }
  if (!(mask & 3) || p.raw.rear.length) p.gaps = gaps;
  return p;
}

// SD-Karte: ein Datensatz je Messwert (16 Byte, Version 1: 8 Byte), dazwischen GPS und Pins
function parseSaetze(buf, kopf) {
  const { ver, rate, mask } = kopf, H = ver >= 3 ? 32 : 16, W = ver >= 2 ? 4 : 2, nr = Math.floor((buf.byteLength - H) / (W * 4));
  const u32 = new Uint32Array(buf, H, nr * W), u16 = new Uint16Array(buf, H, nr * W * 2), i16 = new Int16Array(buf, H, nr * W * 2);
  // Erster Durchgang: Platz jedes Satzes im Takt. -1 = GPS oder Pin, -2 = unbrauchbar. Der Überlauf der Zeit nach 71 Minuten wird
  // herausgerechnet, unmögliche Sprünge (kaputter Satz) und doppelte Sätze fallen weg.
  const platz = new Int32Array(nr), SPRUNG = 60e6, je = rate / 1e6;
  let n = 0, T0 = -1, prev = -1, wrap = 0, m = 0, ab = 0;
  for (let i = 0, k = 0; i < nr; i++, k += W) {
    const us = u32[k];
    if (ver >= 2 && us >= 0xFFFFFFFE) { platz[i] = -1; continue; }
    let t = us + wrap;
    if (T0 < 0) T0 = t;
    else {
      if (t <= prev) { if (prev - t > 2147483648) { wrap += 4294967296; t += 4294967296; } else { platz[i] = -2; continue; } }
      if (t - prev > SPRUNG) { const x = i + 1 < nr ? u32[k + W] + wrap : -1; if (!(x > t && x - t < SPRUNG)) { platz[i] = -2; continue; } }
    }
    prev = t; n++;
    const x = (t - T0) * je; m = Math.round(x); platz[i] = m; ab += x - m;
  }
  if (n < rate) throw new Error('Aufnahme kürzer als 1 Sekunde');
  // Der Anfang des Takts ist der Mittelwert über alle Sätze. Sonst verschiebt ein verspäteter erster Messwert die ganze Aufnahme
  const start = T0 / 1e6 + ab / n / rate, t = new Takt(start, rate, ++m), rear = new Uint16Array(m).fill(INV), front = new Uint16Array(m).fill(INV);
  const imu = ver >= 2 && (mask & 4) ? { ax: new Int16Array(m), ay: new Int16Array(m), az: new Int16Array(m), skala: 1 / 2048 } : null;
  const gps = [], pins = [], rad = [], dv = new DataView(buf, H); let wPrev = -1, zuletzt = 0;
  // Zweiter Durchgang: jeden Rasterpunkt aus den beiden Messwerten davor und danach berechnen. Mehr als 5 ms Abstand ist eine Lücke.
  // Kanäle ohne Nullpunkt enthalten den reinen Winkel, der läuft bei 4096 über.
  const wR = !kopf.pos.rear, wF = !kopf.pos.front, loch = 5 * rate / 1000;
  const zwischen = (a, b, f, winkel) => { if (a === INV || b === INV) return f < 0.5 ? a : b; let d = b - a; if (winkel) { if (d > 2048) d -= 4096; else if (d < -2048) d += 4096; return Math.round(a + d * f) & 4095; } return Math.round(a + d * f); };
  let xa = -1e9, ra = INV, fa = INV, q0 = 0, hoch = 0, vor = 0;
  for (let i = 0, k = 0; i < nr; i++, k += W * 2) {
    const j = platz[i];
    if (j < 0) {
      if (j === -1 && u32[i * 4] === 0xFFFFFFFF) { const o = i * 16; if (dv.getUint8(o + 15) & 1) gps.push({ t: t.von(zuletzt), lat: dv.getInt32(o + 4, true) / 1e7, lon: dv.getInt32(o + 8, true) / 1e7, v: dv.getUint16(o + 12, true) / 100, sats: dv.getUint8(o + 14) }); }
      else if (j === -1) pins.push({ t: t.von(zuletzt), n: u16[k + 2] });
      continue;
    }
    const us = u32[i * W]; if (us < vor && vor - us > 2147483648) hoch += 4294967296; vor = us;
    const xb = ((us + hoch) / 1e6 - start) * rate, rb = u16[k + 2], fb = u16[k + 3];
    if (xb - xa > loch) { if (j < m) { rear[j] = rb; front[j] = fb; } q0 = j + 1; }
    else for (; q0 <= xb && q0 < m; q0++) { const f = (q0 - xa) / (xb - xa); rear[q0] = zwischen(ra, rb, f, wR); front[q0] = zwischen(fa, fb, f, wF); }
    xa = xb; ra = rb; fa = fb;
    if (imu) for (let q = Math.max(zuletzt, j - 100); q <= j; q++) { imu.ax[q] = i16[k + 4]; imu.ay[q] = i16[k + 5]; imu.az[q] = i16[k + 6]; }
    if (W === 4) { const w = u16[k + 7]; if (w !== wPrev) { if (wPrev >= 0) for (let q = (w - wPrev + 65536) % 65536; q > 0 && q < 100; q--) rad.push(t.von(j)); wPrev = w; } }
    zuletzt = j;
  }
  while (q0 < m) { rear[q0] = ra; front[q0++] = fa; }
  return { ...kopf, t, raw: { rear, front }, imu, rad: rad.length ? rad : null, gps, pins };
}

// Interner Speicher: Stücke mit eigener Startzeit. Typ 0 = Werte ungepackt, 1 = Pin, 2 = gepackt (firmware/fahrwerk_logger/kompakt.h)
const CRC16 = (() => { const t = new Uint16Array(256); for (let i = 0; i < 256; i++) { let c = i << 8; for (let k = 0; k < 8; k++) c = c & 0x8000 ? (c << 1) ^ 0x1021 : c << 1; t[i] = c; } return t; })();
function parseStuecke(dv, buf, kopf) {
  const { rate } = kopf, len = buf.byteLength, u8 = new Uint8Array(buf), segs = [], pins = [];
  let o = 32, n = 0, wrap = 0, prev = 0, kaputt = 0;
  while (o + 8 <= len) {
    const kopfAb = o, us = dv.getUint32(o, true), cnt = dv.getUint16(o + 4, true), typ = dv.getUint16(o + 6, true);
    o += 8;
    if (typ > 2 || (typ !== 1 && !cnt)) break;          // beschädigtes Ende
    if (typ === 2) {
      if (o + 4 > len) break;
      const bytes = dv.getUint16(o, true), soll = dv.getUint16(o + 2, true); o += 4;
      if (o + bytes > len) break;                       // Strom weg während des letzten Stücks
      let c = 0xFFFF;
      for (let i = kopfAb; i < kopfAb + 10; i++) c = (c << 8 ^ CRC16[(c >> 8 ^ u8[i]) & 255]) & 0xFFFF;
      for (let i = o; i < o + bytes; i++) c = (c << 8 ^ CRC16[(c >> 8 ^ u8[i]) & 255]) & 0xFFFF;
      const ab = o; o += bytes;
      if (c !== soll) { kaputt++; continue; }
      if (us < prev && prev - us > 2147483648) wrap += 4294967296;
      prev = us; segs.push([(us + wrap) / 1e6, ab, cnt, 2]); n += cnt; continue;
    }
    if (us < prev && prev - us > 2147483648) wrap += 4294967296;
    if (typ === 1) { pins.push({ t: (us + wrap) / 1e6, n: cnt }); continue; }
    prev = us;
    const m = Math.min(cnt, Math.floor((len - o) / 4));
    segs.push([(us + wrap) / 1e6, o, m, 0]); n += m; o += m * 4;
  }
  // Strom weg während der Aufnahme (alte Firmware): das letzte Stück ist hinten leer (nur 0xFFFF), das gehört nicht zur Fahrt
  while (segs.length && segs[segs.length - 1][3] === 0) {
    const g = segs[segs.length - 1];
    while (g[2] && dv.getUint32(g[1] + (g[2] - 1) * 4, true) === 0xFFFFFFFF) { g[2]--; n--; }
    if (g[2]) break;
    segs.pop();
  }
  if (n < rate) throw new Error('Aufnahme kürzer als 1 Sekunde');
  // Lage im Takt. Bis 1,5 Werte Abweichung ist nur Zittern des Messtakts, dann nahtlos anschließen. Sonst gilt die Zeit des
  // Stücks, auch wenn es das vorige um ein, zwei Werte überlappt: Würde es nur angehängt, liefe die Zeit langsam davon
  let T0 = segs[0][0], frei = 0, ab = 0;
  for (const g of segs) { const x = (g[0] - T0) * rate; const j = Math.abs(x - frei) < 1.5 ? frei : Math.max(0, Math.round(x)); g.push(j); frei = j + g[2]; ab += (x - j) * g[2]; }
  T0 += ab / frei / rate;                               // mittlerer statt erster Zeitstempel als Anfang
  const rear = new Uint16Array(frei).fill(INV), front = new Uint16Array(frei).fill(INV);
  for (const [, ab, m, typ, j] of segs) {
    if (typ === 2) entpacke(u8, ab, m, rear, front, j);
    else for (let i = 0; i < m; i++) { rear[j + i] = dv.getUint16(ab + i * 4, true); front[j + i] = dv.getUint16(ab + i * 4 + 2, true); }
  }
  return { ...kopf, t: new Takt(T0, rate, frei), raw: { rear, front }, imu: null, rad: null, gps: [], pins, kaputt };
}
// Rice-Code, siehe kompakt.h. Schreibt n Werte hinten und n Werte vorne ab Stelle j
function entpacke(d, o, n, rear, front, j) {
  let acc = 0, nb = 0;
  const lies = k => { while (nb < k) { acc = acc << 8 | d[o++]; nb += 8; } nb -= k; return acc >>> nb & (1 << k) - 1; };
  for (const ziel of [rear, front]) {
    let a = 16384, b = 16384;
    for (let s = 0; s < n; s += 64) {
      const m = Math.min(64, n - s), k = lies(4);
      if (k === 15) { b = a; continue; }                // alle fehlen, INV steht schon da
      for (let i = 0; i < m; i++) {
        while (nb < 12) { acc = acc << 8 | d[o++]; nb += 8; }
        const q = Math.clz32(~(acc << 32 - nb));        // Einsen am Anfang
        let w;
        if (q >= 12) { nb -= 12; w = lies(16); }
        else { nb -= q + 1; const z = k ? q << k | lies(k) : q; w = 2 * a - b + (z & 1 ? -(z + 1) / 2 : z / 2); }
        if (w === INV) { b = a; continue; }
        const e = w - (2 * a - b);
        if (e > 2048 || e < -2048) a = b = w; else { b = a; a = w; }
        ziel[j + s + i] = w;
      }
    }
  }
}

// Seilzug-Kanal: Position in der Datei -> mm Schnurweg ab Nullpunkt, Einfedern positiv
const POS_OFFSET = 16384;
// Der Sensor kennt nur den Winkel, die Umdrehungen zählt der Logger. War das Fahrwerk beim Einschalten belastet oder fiel
// der Sensor kurz aus, kann er um ganze Umdrehungen danebenliegen. Für jedes Stück zwischen zwei Ausfällen wird die
// Umdrehung gesucht, die in den möglichen Weg passt und die Bewegung über den Ausfall am besten fortsetzt.
// Rückgabe: Stücke [von, bis, Umdrehungen]
function fixTurns(raw, sgn, per, lim, rate) {
  const n = raw.length, min = Math.max(5, Math.round(rate * 0.01)), segs = [], mm = i => sgn * (raw[i] - POS_OFFSET) / COUNTS * per;
  let a = -1, last = -1;
  for (let i = 0; i < n; i++) {
    if (raw[i] === INV) continue;
    if (a < 0) a = i;
    else if (i - last > min) { segs.push([a, last, 0]); a = i; }
    last = i;
  }
  if (a < 0) return segs;
  segs.push([a, last, 0]);
  const K = [-4, -3, -2, -1, 0, 1, 2, 3, 4], slope = (i, j) => j > i ? (mm(j) - mm(i)) / (j - i) : 0;
  const near = (i, d, end) => { let j = i; for (let k = i + d; k !== end + d && Math.abs(k - i) <= 6; k += d) if (raw[k] !== INV) j = k; return d > 0 ? slope(i, j) : slope(j, i); };
  // Häufigkeit je Millimeter statt Sortieren: 1200 Fächer von -600 bis 600 mm
  const h = new Uint32Array(1200);
  const cost = segs.map(([s, e]) => {
    const st = Math.max(1, Math.floor(rate / 100)), dur = (e - s) / rate; let m = 0; h.fill(0);
    for (let i = s; i <= e; i += st) if (raw[i] !== INV) { h[Math.max(0, Math.min(1199, Math.floor(mm(i)) + 600))]++; m++; }
    let low = 0, acc = 0; for (; low < 1200 && acc <= m * 0.02; low++) acc += h[low]; low -= 600.5;
    return K.map(k => {
      let o = 0;
      for (let q = 0; q < 1200; q++) if (h[q]) { const y = q - 599.5 + k * per; o += h[q] * Math.min(1, (Math.max(0, -12 - y) + Math.max(0, y - lim - 12)) / 30); }
      return o / Math.max(1, m) * Math.max(dur, 0.2) * 4 + (dur > 10 && low + k * per > per * 0.9 ? 1 : 0);
    });
  });
  let c = K.map((k, q) => Math.abs(k) * 0.4 + cost[0][q]);
  const from = [];
  for (let g = 1; g < segs.length; g++) {
    const e = segs[g - 1][1], s = segs[g][0], w = s - e, long = w > rate;
    const pred = (near(e, -1, segs[g - 1][0]) + near(s, 1, segs[g][1])) / 2 * w, disp = mm(s) - mm(e), nc = [], f = [];
    K.forEach((kb, q) => {
      let best = Infinity, bi = 0;
      K.forEach((ka, p) => { const d = kb - ka, x = c[p] + (d ? 0.3 : 0) + (long ? 0 : Math.abs(pred - disp - d * per) / per); if (x < best) { best = x; bi = p; } });
      nc.push(best + cost[g][q]); f.push(bi);
    });
    c = nc; from.push(f);
  }
  let q = c.indexOf(Math.min(...c));
  for (let g = segs.length - 1; g >= 0; g--) { segs[g][2] = K[q]; if (g) q = from[g - 1][q]; }
  return segs;
}
// Nullpunkt nachstellen: Beim Springen federt das Fahrwerk bis an den oberen Anschlag aus und steht dort kurz still. Dieser
// Wert ist die wahre Null, auch wenn die Schnur anders eingehängt wurde oder sich ein Knoten gesetzt hat. Gezählt werden nur
// Stillstände direkt nach schnellem Ausfedern, sonst würde ruhiges Stehen mit Sag mitzählen. Rückgabe: Versatz in mm oder 0
function nullVersatz(mm, rate, weg) {
  const n = mm.length, still = Math.max(3, Math.round(0.05 * rate)), vor = Math.max(1, Math.round(0.02 * rate)), hoechst = Math.min(12, weg * 0.12), lv = [];
  for (let i = vor; i + still < n; i++) {
    const x = mm[i];
    if (x > hoechst || x < -hoechst || mm[i - vor] - x < 0.2 * vor / rate * 1000 * (weg / 180) || Math.abs(mm[i + still] - x) > 0.5) continue;   // vorher mehr als 200 mm/s Ausfedern
    let lo = x, hi = x, s = 0; for (let k = i; k < i + still; k++) { const y = mm[k]; if (y < lo) lo = y; if (y > hi) hi = y; s += y; }
    if (hi - lo > 0.8) continue;
    lv.push(s / still); i += Math.round(0.15 * rate);
  }
  if (lv.length < 3) return { mm: 0, n: lv.length };
  lv.sort((a, b) => a - b);
  const mitte = lv[lv.length >> 1], nah = lv.filter(x => Math.abs(x - mitte) < 1);
  let tiefer = 0; for (let i = 0; i < n; i += 5) if (mm[i] < mitte - 1.5) tiefer++;      // darunter darf fast nichts liegen, sonst ist es kein Anschlag
  if (nah.length < Math.max(3, lv.length * 0.7) || tiefer > n / 5 * 0.0005) return { mm: 0, n: lv.length };
  return { mm: Math.abs(mitte) >= 0.8 ? mitte : 0, n: nah.length };
}
// Rohwerte eines Seilzug-Kanals -> mm (Float32). fwd rechnet den Dämpferhub in Radweg um
function posToMm(raw, per, lim, rate, fwd, fest) {
  const n = raw.length, h = new Uint32Array(65536); let valid = 0;
  for (let i = 0; i < n; i++) h[raw[i]]++;
  valid = n - h[INV]; if (valid < 10) return null;
  // Werte unter null: Entweder ist die Drehrichtung noch nicht eingerichtet, oder es fehlt nur eine Umdrehung (siehe fixTurns). Schläge
  // gehen immer weit in eine Richtung, daran erkennt man, wo „eingefedert“ ist. Stand die Richtung am Logger schon fest, muss es
  // eindeutig sein. War sie nur vorläufig, zählt die Form auch dann, wenn die Mitte bei null liegt (Nullpunkt mit Fahrer gesetzt).
  let sum = 0, med = 0, acc = 0; for (let q = 0; q < INV; q++) if (h[q]) { sum += q * h[q]; if (acc <= valid / 2 && acc + h[q] > valid / 2) med = q; acc += h[q]; }
  const avg = sum / valid; let schief = 0, quad = 0; for (let q = 0; q < INV; q++) if (h[q]) { const d = q - avg; quad += h[q] * d * d; schief += h[q] * d ** 3; }
  schief /= valid * (quad / valid) ** 1.5 || 1;
  const flipped = (med - POS_OFFSET) / COUNTS * per < -4 && schief <= (fest ? -1 : 0) || fest === false && schief < -0.3, sgn = flipped ? -1 : 1;
  const segs = fixTurns(raw, sgn, per, lim, rate), turns = segs.filter(s => s[2]).length, mm = new Float32Array(n), f = sgn * per / COUNTS;
  let p = -1;
  for (const [von, bis, k] of segs) for (let i = von; i <= bis; i++) {
    if (raw[i] === INV) continue;
    const x = (raw[i] - POS_OFFSET) * f + k * per; mm[i] = x;
    if (p < 0) mm.fill(x, 0, i); else if (i - p > 1) { const y = mm[p], d = (x - y) / (i - p); for (let j = p + 1; j < i; j++) mm[j] = y + d * (j - p); }
    p = i;
  }
  mm.fill(mm[p], p + 1);
  const nul = nullVersatz(mm, rate, lim); let schaftMax = -1e9;
  if (nul.mm) for (let i = 0; i < n; i++) mm[i] -= nul.mm;
  for (let i = 0; i < n; i++) if (mm[i] > schaftMax) schaftMax = mm[i];
  if (fwd) {                                            // Tabelle in Schritten von 0,02 mm statt Formel je Messwert
    const von = -60, F = 50, tab = new Float32Array((lim + 160 - von) * F); for (let q = 0; q < tab.length; q++) tab[q] = fwd(von + q / F);
    for (let i = 0; i < n; i++) { const q = (mm[i] - von) * F, k = q | 0; mm[i] = k >= 0 && k < tab.length - 1 ? tab[k] + (tab[k + 1] - tab[k]) * (q - k) : fwd(mm[i]); }
  }
  return { mm, bad: n - valid, flipped, turns, versatz: nul.mm, anschlaege: nul.n, schaftMax };
}

// Dämpferhub -> Radweg. Übersetzung fällt linear vom Anfang bis zum Ende des Hubs, prog = Abfall in Prozent.
function shockToWheel(s, stroke, hub, prog) {
  const p = Math.max(0, Math.min(60, prog)) / 100, L0 = hub / stroke / (1 - p / 2);
  if (s <= 0) return s * L0;
  if (s >= stroke) return hub + (s - stroke) * L0 * (1 - p);
  return L0 * (s - p * s * s / (2 * stroke));
}

// Rohwerte -> Winkel in Grad, über 0/360 hinweg entwickelt, Lücken interpoliert
function toAngle(raw) {
  const n = raw.length;
  let first = -1, valid = 0;
  for (let i = 0; i < n; i++) if (raw[i] !== INV) { valid++; if (first < 0) first = i; }
  if (valid < 10) return null;
  const a = new Float32Array(n);
  let p = first;
  a[first] = raw[first] * 360 / COUNTS;
  for (let i = first + 1; i < n; i++) {
    if (raw[i] === INV) continue;
    let x = raw[i] * 360 / COUNTS;
    x += 360 * Math.round((a[p] - x) / 360);
    a[i] = x;
    for (let j = p + 1; j < i; j++) a[j] = a[p] + (x - a[p]) * (j - p) / (i - p);
    p = i;
  }
  for (let i = 0; i < first; i++) a[i] = a[first];
  for (let i = p + 1; i < n; i++) a[i] = a[p];
  const med = sampledMedian(a);
  const k = 360 * Math.floor(med / 360);
  if (k) for (let i = 0; i < n; i++) a[i] -= k;
  return { deg: a, bad: n - valid };
}

// Umkehrung von shockToWheel (Halbierungssuche)
function wheelToShock(w, stroke, hub, prog) {
  let a = -stroke, b = stroke * 1.3;
  for (let i = 0; i < 40; i++) { const m = (a + b) / 2; if (shockToWheel(m, stroke, hub, prog) < w) a = m; else b = m; }
  return (a + b) / 2;
}

// Gemessene Hinterbaukurve: Punkte [Dämpferhub, Radweg] -> Ausgleichskurve durch den Nullpunkt.
// Sie mittelt Messfehler, statt exakt durch jeden Punkt zu laufen. Bis 6 Punkte quadratisch (Übersetzung fällt linear), ab 7 kubisch.
function rearCurve(pts, stroke = 65) {
  const m = new Map();
  for (const p of pts || []) if (p && isFinite(p[0]) && isFinite(p[1]) && p[0] > 0.5) m.set(+p[0], +p[1]);
  const q = [...m].sort((a, b) => a[0] - b[0]);
  if (!q.length) return { err: '' };
  if (q.length < 3) return { err: 'Mindestens 3 Punkte eintragen, der Nullpunkt zählt nicht mit.' };
  const max = q[q.length - 1][0];
  if (max < stroke * 0.5) return { err: `Der tiefste Punkt liegt bei ${max} mm. Miss auch in der zweiten Hälfte des Hubs.` };
  const n = q.length >= 7 ? 3 : 2, A = [];
  for (let i = 0; i < n; i++) {
    A.push(new Array(n + 1).fill(0));
    for (const [x, y] of q) { const u = x / stroke; for (let j = 0; j < n; j++) A[i][j] += u ** (i + j + 2); A[i][n] += u ** (i + 1) * y; }
  }
  for (let i = 0; i < n; i++) for (let r = 0; r < n; r++) if (r !== i) { const f = A[r][i] / A[i][i]; for (let k = i; k <= n; k++) A[r][k] -= f * A[i][k]; }
  const co = A.map((r, i) => r[n] / r[i]);
  const val = s => { const u = s / stroke; let v = 0; for (let i = n; i > 0; i--) v = (v + co[i - 1]) * u; return v; };
  const slope = s => { const u = s / stroke; let v = 0; for (let i = n; i > 0; i--) v = v * u + i * co[i - 1]; return v / stroke; };
  const end = n === 3 ? Math.min(max, stroke) : stroke, first = slope(0), last = slope(end), yEnd = val(end);
  const fwd = s => s <= 0 ? s * first : s >= end ? yEnd + (s - end) * last : val(s);
  let lo = 1e9, hi = -1e9;
  for (let i = 0; i <= 20; i++) { const v = slope(end * i / 20); if (v < lo) lo = v; if (v > hi) hi = v; }
  let off = 0, bad = null;
  for (const p of q) { const d = Math.abs(fwd(p[0]) - p[1]); if (d > off) { off = d; bad = p; } }
  if (!(lo > 0.8 && hi < 6)) return { err: `Aus den Punkten ergibt sich eine unmögliche Übersetzung. Am auffälligsten ist der Punkt bei ${bad ? bad[0] : max} mm Hub, miss ihn noch einmal.` };
  return { fwd, first, last, max, off, bad };
}
// Dämpferhub -> Radweg: gemessene Kurve, sonst Schätzung aus Hub, Federweg und Progression
function rearMap(rear) {
  const S = rear.stroke ?? 65, pr = rear.prog ?? 20, cu = rearCurve(rear.curve, S);
  const fwd = cu.fwd || (s => shockToWheel(s, S, rear.hub, pr));
  if (!cu.fwd) return { fwd, inv: w => wheelToShock(w, S, rear.hub, pr), measured: false };
  return { fwd, measured: true, inv: w => { let a = -S, b = S * 1.3; for (let i = 0; i < 40; i++) { const m = (a + b) / 2; if (fwd(m) < w) a = m; else b = m; } return (a + b) / 2; } };
}

function sampledMedian(a, i0 = 0, i1 = a.length) {
  const step = Math.max(1, Math.floor((i1 - i0) / 4000)), s = [];
  for (let i = i0; i < i1; i += step) s.push(a[i]);
  s.sort((x, y) => x - y);
  return s[s.length >> 1];
}

// Kalibrierpunkte [[grad, mm], ...] in Eingabereihenfolge
function prepCal(pts) {
  const ok = (pts || []).filter(p => isFinite(p[0]) && isFinite(p[1]));
  if (ok.length < 2) return null;
  const d = [ok[0][0]];
  for (let i = 1; i < ok.length; i++) { let x = ok[i][0]; x += 360 * Math.round((d[i - 1] - x) / 360); d.push(x); }
  const pairs = d.map((x, i) => [x, ok[i][1]]).sort((p, q) => p[0] - q[0]);
  return { x: pairs.map(p => p[0]), y: pairs.map(p => p[1]) };
}

function interpLin(x, xs, ys) {
  const n = xs.length;
  if (x <= xs[0]) return ys[0] + (x - xs[0]) * (ys[1] - ys[0]) / (xs[1] - xs[0]);
  if (x >= xs[n - 1]) return ys[n - 1] + (x - xs[n - 1]) * (ys[n - 1] - ys[n - 2]) / (xs[n - 1] - xs[n - 2]);
  let lo = 0, hi = n - 1;
  while (hi - lo > 1) { const m = (lo + hi) >> 1; if (xs[m] <= x) lo = m; else hi = m; }
  return ys[lo] + (x - xs[lo]) * (ys[hi] - ys[lo]) / (xs[hi] - xs[lo]);
}

// Winkel -> Federweg in mm. Ohne Kalibrierung: lineare Schätzung über den gemessenen Bereich.
function angleToMm(deg, cal, hub) {
  const n = deg.length, mm = new Float32Array(n);
  if (cal) {
    // Der Sensor kennt nur 0 bis 360 Grad. Die ganze Umdrehung so wählen, dass die Messung am besten in den kalibrierten
    // Bereich passt. Reicht der über mehr als eine Umdrehung, gibt der Ruhewert (nahe ausgefedert) den Ausschlag.
    const x0 = cal.x[0], x1 = cal.x[cal.x.length - 1], step = Math.max(1, Math.floor(n / 5000));
    const top = Math.abs(cal.y[0]) <= Math.abs(cal.y[cal.y.length - 1]) ? x0 : x1, inward = top === x0 ? 1 : -1;
    const smp = []; for (let i = 0; i < n; i += step) smp.push(deg[i]);
    smp.sort((a, b) => a - b);
    const lo = smp[Math.floor(smp.length * 0.002)], hi = smp[Math.floor(smp.length * 0.998)], med = smp[smp.length >> 1];
    const k0 = Math.round((med - (x0 + x1) / 2) / 360);
    let shift = 0, best = Infinity;
    for (let k = k0 - 4; k <= k0 + 4; k++) {
      const s = 360 * k, out = Math.max(0, x0 - (lo - s)) + Math.max(0, (hi - s) - x1);
      const rest = inward > 0 ? lo - s - x0 : x1 - (hi - s);   // wie weit der oberste Messwert vom ausgefederten Ende weg ist
      const cost = Math.max(0, out - 15) * 10 + Math.abs(rest);
      if (cost < best) { best = cost; shift = s; }
    }
    for (let i = 0; i < n; i++) mm[i] = interpLin(deg[i] - shift, cal.x, cal.y);
    return { mm, calibrated: true };
  }
  const step = Math.max(1, Math.floor(n / 20000)), s = [];
  for (let i = 0; i < n; i += step) s.push(deg[i]);
  s.sort((a, b) => a - b);
  const lo = s[Math.floor(s.length * 0.001)], hi = s[Math.floor(s.length * 0.999)];
  const med = s[s.length >> 1];
  const span = Math.max(hi - lo, 1e-6);
  const topIsLow = (med - lo) < (hi - med); // Fahrer sitzt näher am ausgefederten Ende
  for (let i = 0; i < n; i++) mm[i] = (topIsLow ? (deg[i] - lo) : (hi - deg[i])) / span * hub * 0.9;
  return { mm, calibrated: false };
}

// Geschwindigkeit: Savitzky-Golay 1. Ableitung (Fenster ±halfMs). A = Summe im Fenster, B = Summe mit Gewicht -m..m, beide laufend
function velocity(mm, rate, halfMs = 10) {
  const n = mm.length, m = Math.max(2, Math.round(rate * halfMs / 1000)), v = new Float32Array(n);
  if (n < 2 * m + 2) return v;
  let S = 0, A = 0, B = 0;
  for (let k = 1; k <= m; k++) S += 2 * k * k;
  for (let k = -m; k <= m; k++) { A += mm[m + k]; B += k * mm[m + k]; }
  const f = rate / S;
  for (let i = m; ; i++) {
    v[i] = B * f;
    if (i + m + 1 >= n) break;
    B += -A + (m + 1) * mm[i - m] + m * mm[i + m + 1]; A += mm[i + m + 1] - mm[i - m];
  }
  v.fill(v[m], 0, m); v.fill(v[n - m - 1], n - m);
  return v;
}

// Kleinster und größter Wert je 64 und je 1024 Messwerte. Damit dauert das Zeichnen einer Stunde so lange wie das einer Minute
function pyramide(mm) {
  const stufe = (lo, hi, k) => { const m = Math.ceil(lo.length / k), a = new Float32Array(m), b = new Float32Array(m); for (let q = 0; q < m; q++) { let x = Infinity, y = -Infinity; for (let i = q * k, e = Math.min(lo.length, i + k); i < e; i++) { if (lo[i] < x) x = lo[i]; if (hi[i] > y) y = hi[i]; } a[q] = x; b[q] = y; } return [a, b]; };
  const a = stufe(mm, mm, 64), b = stufe(a[0], a[1], 16);
  return { 64: a, 1024: b };
}
// Kleinster und größter Wert in [von, bis)
function spanne(ch, von, bis) {
  if (!ch.pyr && bis - von > 4096) ch.pyr = pyramide(ch.mm);
  const n = bis - von, k = n > 16384 ? 1024 : n > 1024 ? 64 : 1; let x = Infinity, y = -Infinity;
  const [lo, hi] = k > 1 && ch.pyr ? ch.pyr[k] : [ch.mm, ch.mm], q = k > 1 && ch.pyr ? k : 1;
  for (let i = Math.floor(von / q), e = Math.min(lo.length, Math.max(i + 1, Math.ceil(bis / q))); i < e; i++) { if (lo[i] < x) x = lo[i]; if (hi[i] > y) y = hi[i]; }
  return [x, y];
}

const TB = 20, VB = 80, VW = 100, DEAD = 20; // Weg-Bins, Geschw.-Bins, Breite mm/s, Totband

function channelStats(ch, t, i0, i1, hub, hs, rate) {
  const { mm, v } = ch, n = i1 - i0, F = 200;
  // ein feines Fach je 0,5 % Federweg, daraus folgen Histogramm, Mittelwert der Anteile und der 95-%-Wert
  const fein = new Uint32Array(F), vh = new Uint32Array(VB), fh = F / hub, vf = 1 / VW, vm = VB / 2;
  let max = -1e9, sum = 0, deep = 0, inBott = false;
  const x90 = 0.9 * hub, x97 = 0.97 * hub, unten = [];
  let cn = 0, cs = 0, cls = 0, chn = 0, chs = 0, cmax = 0, rn = 0, rs = 0, rls = 0, rhn = 0, rhs = 0, rmax = 0;
  for (let i = i0; i < i1; i++) {
    const x = mm[i], s = v[i];
    if (x > max) max = x;
    sum += x;
    let q = x * fh | 0; fein[q < 0 ? 0 : q >= F ? F - 1 : q]++;
    if (x >= x90) { deep++; if (!inBott && x >= x97) { unten.push(i); inBott = true; } } else inBott = false;
    q = Math.floor(s * vf + vm); vh[q < 0 ? 0 : q >= VB ? VB - 1 : q]++;
    if (s > DEAD) { cn++; cs += s; if (s > cmax) cmax = s; if (s > hs) { chn++; chs += s; } else cls += s; }
    else if (s < -DEAD) { const r = -s; rn++; rs += r; if (r > rmax) rmax = r; if (r > hs) { rhn++; rhs += r; } else rls += r; }
  }
  const th = new Array(TB).fill(0); for (let b = 0; b < F; b++) th[Math.floor(b * TB / F)] += fein[b];
  const pct = q => { let acc = 0; for (let b = 0; b < F; b++) { acc += fein[b]; if (acc >= q * n) return (b + 0.5) / F * hub; } return hub; };
  const avg = (s, k) => k ? s / k : 0;
  return {
    dur: n / rate, hub,
    max, maxP: max / hub, avg: sum / n, avgP: sum / n / hub, p95: pct(0.95), p95P: pct(0.95) / hub,
    deepP: deep / n, bottoms: unten.length, unten: unten.map(i => t.von(i)),
    comp: { avg: avg(cs, cn), ls: avg(cls, cn - chn), hs: avg(chs, chn), hsShare: cn ? chn / cn : 0, max: cmax, share: cn / n },
    reb: { avg: avg(rs, rn), ls: avg(rls, rn - rhn), hs: avg(rhs, rhn), hsShare: rn ? rhn / rn : 0, max: rmax, share: rn / n },
    travelHist: th.map(x => x / n * 100), velHist: Array.from(vh, x => x / n * 100)
  };
}

// Stand-Sag: Der Fahrer sitzt oder steht ruhig auf dem Rad. Gesucht wird die längste ruhige Stelle (ab 1,5 s) in den ersten zwei
// Minuten, sonst in der ganzen Aufnahme. Beide Kanäle müssen gleichzeitig belastet und ruhig sein. Hinten zählt wie auf der Anzeige
// am Dämpfer und in den Vorgaben der Hersteller der Dämpferhub, nicht der Radweg.
function standSag(run, cfg) {
  const ks = ['front', 'rear'].filter(k => run.ch[k]); if (!ks.length) return null;
  const n = run.t.length, st = Math.max(1, Math.round(run.rate / 50)), je = run.rate / st, m = Math.floor(n / st), w = Math.round(1.5 * je);
  const suche = bis => {
    let best = null, ab = -1;
    const sum = ks.map(() => 0), q = ks.map(() => 0);
    for (let j = 0; j < Math.min(m, bis); j++) {
      let gut = j >= w - 1;
      ks.forEach((k, c) => {
        const { mm, hub } = run.ch[k], x = mm[j * st]; sum[c] += x; q[c] += x * x;
        if (j >= w) { const y = mm[(j - w) * st]; sum[c] -= y; q[c] -= y * y; }
        if (gut) { const a = sum[c] / w, sd = Math.sqrt(Math.max(0, q[c] / w - a * a)); if (a < 0.05 * hub || a > 0.6 * hub || sd > 0.012 * hub) gut = false; }
      });
      if (gut) { if (ab < 0) ab = j - w + 1; if (!best || j - ab > best[1] - best[0]) best = [ab, j]; } else ab = -1;
    }
    return best;
  };
  const s = suche(120 * je) || suche(m); if (!s) return null;
  const out = { t: run.t.von(s[0] * st), dur: (s[1] - s[0] + 1) / je };
  for (const k of ks) {
    const { mm, hub } = run.ch[k]; let a = 0; for (let j = s[0]; j <= s[1]; j++) a += mm[j * st]; a /= s[1] - s[0] + 1;
    if (k === 'rear') { const map = rearMap({ ...cfg.rear, hub }), S = cfg.rear.stroke || 65, x = map.inv(a); out.rear = { p: x / S, mm: x }; } else out.front = { p: a / hub, mm: a };
  }
  return out;
}

function processRun(parsed, cfg, name, extra = {}) {
  const run = { name, rate: parsed.rate, t: parsed.t, gaps: parsed.gaps, ch: {}, notes: [], demo: !!extra.demo };
  for (const key of ['rear', 'front']) {
    const hub = cfg[key].hub, pos = parsed.pos?.[key];
    if (pos) {
      const hinten = key === 'rear', q = posToMm(parsed.raw[key], pos.per, hinten ? cfg.rear.stroke || 65 : hub, parsed.rate, hinten ? rearMap(cfg.rear).fwd : null, parsed.dir?.[key]);
      if (!q) continue;
      if (q.flipped) run.notes.push(key);
      if (q.turns) run.notes.push(key + ':umdrehung');
      let peak = 0; for (let i = 0, { mm } = q; i < mm.length; i++) if (mm[i] > peak) peak = mm[i];
      // Schnur ganz eingezogen? Dann hat die Box den Weg begrenzt, nicht das Fahrwerk
      const aus = parsed.geo?.[key]?.aus || 0;
      run.ch[key] = { mm: q.mm, peak, v: velocity(q.mm, parsed.rate), hub, calibrated: true, bad: q.bad, shaftMax: hinten ? q.schaftMax : null, versatz: q.versatz, anschlaege: q.anschlaege, boxAmEnde: aus > 0 && q.schaftMax > aus - 2, string: true };
      continue;
    }
    const a = toAngle(parsed.raw[key]);
    if (!a) continue;
    const cal = prepCal(extra.cal ? extra.cal[key] : cfg[key].cal);
    const { mm, calibrated } = angleToMm(a.deg, cal, hub);
    run.ch[key] = { mm, v: velocity(mm, parsed.rate), hub, calibrated, bad: a.bad };
  }
  if (!run.ch.rear && !run.ch.front) throw new Error('Keine gültigen Sensordaten in der Datei');
  run.sag = standSag(run, cfg);
  run.ride = rideChannels(parsed, cfg);
  return run;
}

// ===== Fahrt: Geschwindigkeit, Bremsen, Beschleunigung, GPS =====
// Geschwindigkeit als Reihe mit 50 Hz. Quelle: Radsensor, sonst GPS.
function rideChannels(p, cfg) {
  const out = { pins: p.pins || [], gps: p.gps || [], src: null, imu: p.imu || null, sp: null, startEpoch: p.startEpoch || null, gpsSrc: p.gpsSrc || 'GPS-Modul' };
  const T0 = p.t.t0, T1 = p.t.ende, dt = 0.02, m = Math.max(2, Math.floor((T1 - T0) / dt) + 1);
  const st = new Float64Array(m), sv = new Float32Array(m);
  for (let j = 0; j < m; j++) st[j] = T0 + j * dt;
  if (p.rad) {
    const circ = (cfg.wheel?.circ ?? 2300) / 1000, mag = Math.max(1, cfg.wheel?.magnets ?? 1);
    // Impulszeiten sammeln, Geschwindigkeit aus dem Abstand der Impulse, ab 2 s ohne Impuls Stillstand
    const pt = p.rad;
    let q = 0;
    for (let j = 0; j < m; j++) {
      while (q + 1 < pt.length && pt[q + 1] <= st[j]) q++;
      if (!pt.length || pt[q] > st[j] || q + 1 >= pt.length && st[j] - pt[q] > 2) { sv[j] = 0; continue; }
      const nxt = q + 1 < pt.length ? pt[q + 1] : Infinity, period = Math.max(st[j] - pt[q], q > 0 ? pt[q] - pt[q - 1] : Infinity);
      const per = Math.min(period, nxt - pt[q]);
      sv[j] = per > 2 || !isFinite(per) ? 0 : circ / mag / per;
    }
    out.src = 'Radsensor';
  } else if (out.gps.length >= 2) {
    let q = 0;
    for (let j = 0; j < m; j++) {
      while (q + 1 < out.gps.length && out.gps[q + 1].t <= st[j]) q++;
      const a = out.gps[q], b = out.gps[Math.min(q + 1, out.gps.length - 1)];
      sv[j] = b.t > a.t && st[j] >= a.t ? a.v + (b.v - a.v) * Math.min(1, (st[j] - a.t) / (b.t - a.t)) : a.v;
    }
    out.src = out.gpsSrc;
  }
  if (out.src) {
    // leicht glätten (0,2 s), damit Bremsen nicht auf Messrauschen reagiert
    const w = 5, sm = new Float32Array(m); let acc = 0;
    for (let j = 0; j < m; j++) { acc += sv[j]; if (j >= w) acc -= sv[j - w]; sm[j] = acc / Math.min(j + 1, w); }
    out.sp = { t: st, v: sm };
  }
  return out;
}
// GPX einer Handy-App den Aufnahmezeiten zuordnen. startEpoch: Uhrzeit des Aufnahmestarts (ms) oder null.
function gpxToTrack(text, startEpoch, T1) {
  const pts = [];
  const re = /<trkpt\b[^>]*?lat="([-\d.]+)"[^>]*?lon="([-\d.]+)"[^>]*>([\s\S]*?)<\/trkpt>|<trkpt\b[^>]*?lon="([-\d.]+)"[^>]*?lat="([-\d.]+)"[^>]*>([\s\S]*?)<\/trkpt>/g;
  let m;
  while ((m = re.exec(text)) && pts.length < 200000) {
    const lat = +(m[1] ?? m[5]), lon = +(m[2] ?? m[4]), body = m[3] ?? m[6], tm = /<time>([^<]+)<\/time>/.exec(body);
    const ms = tm ? Date.parse(tm[1]) : NaN;
    if (isFinite(lat) && isFinite(lon) && isFinite(ms) && Math.abs(lat) <= 90 && Math.abs(lon) <= 180) pts.push({ ms, lat, lon });
  }
  if (pts.length < 2) throw new Error('Keine Punkte mit Zeitangabe in der GPX-Datei');
  pts.sort((a, b) => a.ms - b.ms);
  let aligned = !!startEpoch, base = startEpoch || pts[0].ms;
  let out = pts.map(q => ({ t: (q.ms - base) / 1000, lat: q.lat, lon: q.lon, v: 0, sats: 0 })).filter(q => q.t >= -5 && q.t <= T1 + 5);
  if (aligned && out.length < 2) throw new Error('Die GPX-Datei passt zeitlich nicht zu dieser Aufnahme');
  for (let j = 0; j < out.length; j++) {
    const a = out[Math.max(0, j - 1)], b = out[Math.min(out.length - 1, j + 1)];
    out[j].v = b.t > a.t ? haversine(a, b) / (b.t - a.t) : 0;
  }
  return { gps: out, aligned };
}
function haversine(a, b) { const R = 6371000, r = Math.PI / 180, dl = (b.lat - a.lat) * r, dn = (b.lon - a.lon) * r; const h = Math.sin(dl / 2) ** 2 + Math.cos(a.lat * r) * Math.cos(b.lat * r) * Math.sin(dn / 2) ** 2; return 2 * R * Math.asin(Math.sqrt(h)); }
function rideStats(run, sel) {
  const rd = run.ride; if (!rd) return null;
  const res = { src: rd.src, speed: null, brake: null, acc: null, gps: null };
  if (rd.sp) {
    const { t, v } = rd.sp; let a = idxAt(t, sel[0]), b = idxAt(t, sel[1]);
    let mx = 0, sum = 0, nMove = 0, dist = 0;
    for (let j = a; j <= b; j++) { if (v[j] > mx) mx = v[j]; if (v[j] > 1) { sum += v[j]; nMove++; } if (j > a) dist += (v[j] + v[j - 1]) / 2 * (t[j] - t[j - 1]); }
    // Bremsphasen: Verzögerung über 2 m/s² für mindestens 0,3 s
    const ev = []; let st = -1, peak = 0, v0 = 0;
    for (let j = a + 1; j <= b; j++) {
      const dec = -(v[j] - v[j - 1]) / (t[j] - t[j - 1]);
      if (dec > 2 && v[j - 1] > 1.5) { if (st < 0) { st = j - 1; peak = 0; v0 = v[j - 1]; } peak = Math.max(peak, dec); }
      else if (st >= 0) { if (t[j - 1] - t[st] >= 0.3) ev.push({ t: t[st], dur: t[j - 1] - t[st], peak, dv: v0 - v[j - 1] }); st = -1; }
    }
    const btime = ev.reduce((x, e) => x + e.dur, 0);
    res.speed = { max: mx * 3.6, avg: nMove ? sum / nMove * 3.6 : 0, dist, moving: nMove * 0.02 };
    res.brake = { n: ev.length, share: (t[b] - t[a]) > 0 ? btime / (t[b] - t[a]) : 0, maxDec: ev.reduce((x, e) => Math.max(x, e.peak), 0) / 9.81, ev };
  }
  if (rd.imu) {
    const i0 = idxAt(run.t, sel[0]), i1 = idxAt(run.t, sel[1]), { ax, ay, az, skala } = rd.imu;
    // Vibration: Effektivwert des Betrags ohne den langsamen Anteil (gleitender Mittelwert über 0,25 s)
    const W = Math.max(5, Math.round(run.rate * 0.25)); let acc = 0, sq = 0, n = 0, mx = 0, hits = 0, inHit = false;
    const mag = i => skala * Math.sqrt(ax[i] * ax[i] + ay[i] * ay[i] + az[i] * az[i]);
    const buf = new Float32Array(W);
    for (let i = i0; i <= i1; i++) {
      const g = mag(i); if (g > mx) mx = g;
      if (!inHit && g > 3) { hits++; inHit = true; } else if (inHit && g < 2) inHit = false;
      const k = (i - i0) % W; acc += g - buf[k]; buf[k] = g;
      if (i - i0 >= W) { const d = g - acc / W; sq += d * d; n++; }
    }
    res.acc = { max: mx, vib: n ? Math.sqrt(sq / n) : 0, hits };
  }
  if (rd.gps.length) {
    const pts = rd.gps.filter(q => q.t >= sel[0] && q.t <= sel[1]);
    let d = 0; for (let j = 1; j < pts.length; j++) d += haversine(pts[j - 1], pts[j]);
    res.gps = { n: pts.length, dist: d, sats: pts.length ? Math.round(pts.reduce((x, q) => x + q.sats, 0) / pts.length) : 0 };
  }
  return res;
}

// Stelle des letzten Werts, der nicht nach time liegt
function idxAt(t, time) {
  if (t instanceof Takt) return Math.max(0, Math.min(t.length - 2, Math.floor((time - t.t0) * t.rate + 1e-6)));
  let lo = 0, hi = t.length - 1; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (t[m] <= time) lo = m; else hi = m; } return lo;
}

function analyze(run, sel, cfg) {
  const i0 = idxAt(run.t, sel[0]), i1 = Math.min(run.t.length, Math.max(i0 + run.rate, idxAt(run.t, sel[1]) + 2));
  const out = {}, luft = spruenge(run, i0, i1);
  for (const key of ['rear', 'front']) {
    const ch = run.ch[key];
    if (!ch) continue;
    const s = out[key] = channelStats(ch, run.t, i0, i1, ch.hub, cfg.hs, run.rate);
    s.sag = run.sag?.[key]?.p ?? null; s.sagMm = run.sag?.[key]?.mm ?? null;
    s.calibrated = ch.calibrated;
    s.jumps = luft.length; const l = luft.map(j => j[key]); s.landAvg = l.length ? l.reduce((a, b) => a + b, 0) / l.length : null;
    s.top = topouts(ch, run.t, i0, i1, run.rate);
    if (ch.shaftMax != null) s.shaftMax = rearMap({ ...cfg.rear, hub: ch.hub }).inv(s.max);
  }
  out.luft = luft;
  return out;
}
// Sprünge: alle vorhandenen Kanäle gleichzeitig mindestens 0,15 s fast ganz ausgefedert (unter 4 %). Kurzes Zurückfedern bis 30 ms
// zählt noch dazu. Landung = tiefster Punkt in den 0,6 s danach.
function spruenge(run, i0, i1) {
  const ks = ['front', 'rear'].filter(k => run.ch[k]), c = ks.map(k => run.ch[k].mm), g = ks.map(k => run.ch[k].hub * 0.04), out = [];
  const min = Math.round(0.15 * run.rate), luecke = Math.round(0.03 * run.rate), nach = Math.round(0.6 * run.rate);
  let ab = -1, zuletzt = -1;
  const ende = i => {
    if (ab >= 0 && zuletzt - ab + 1 >= min && ab > i0 && zuletzt + 1 < i1) {
      const e = { t: run.t.von(ab), dur: (zuletzt - ab + 1) / run.rate }, erst = [];
      ks.forEach((k, q) => { let m = 0, w = -1; for (let j = zuletzt; j < Math.min(i1, zuletzt + nach); j++) { const x = c[q][j]; if (x > m) m = x; if (w < 0 && x > 2 * g[q]) w = j; } e[k] = m / run.ch[k].hub; erst.push(w); });
      if (ks.length === 2 && erst[0] >= 0 && erst[1] >= 0) e.zuerst = Math.abs(erst[0] - erst[1]) < 0.02 * run.rate ? 'beide' : erst[0] < erst[1] ? 'front' : 'rear';
      if (Math.max(...ks.map(k => e[k])) > 0.12) out.push(e);   // ohne Landung war es nur ein angehobenes Rad
    }
    ab = -1;
  };
  for (let i = i0; i < i1; i++) {
    let oben = true; for (let q = 0; q < c.length; q++) if (c[q][i] >= g[q]) { oben = false; break; }
    if (oben) { if (ab < 0) ab = i; zuletzt = i; } else if (ab >= 0 && i - zuletzt > luecke) ende(i);
  }
  ende(i1);
  return out;
}
// Harter Anschlag beim Ausfedern: Das Fahrwerk kommt mit mehr als 0,8 m/s am oberen Ende an
function topouts(ch, t, i0, i1, rate) {
  const { mm, v, hub } = ch, g = hub * 0.015, vor = Math.round(0.012 * rate), out = [];
  for (let i = i0 + vor; i < i1; i++) {
    if (mm[i] > g || mm[i - 1] <= g) continue;
    let vm = 0; for (let j = i - vor; j <= i; j++) if (-v[j] > vm) vm = -v[j];
    if (vm > 800) out.push({ t: t.von(i), v: vm });
    i += vor;
  }
  return out;
}

// ===== Setup-Hinweise (Richtwerte, regelbasiert) =====
const KOMMA = (x, n = 1) => Number(x).toFixed(n).replace('.', ',');
function advise(st, cfg) {
  const tips = [], P = x => Math.round(x * 100) + ' %', V = x => Math.round(x) + ' mm/s';
  const name = { rear: 'Dämpfer', front: 'Gabel' };
  const coil = cfg.rear.spring === 'coil';
  for (const key of ['front', 'rear']) {
    const s = st[key];
    if (!s) continue;
    const N = name[key], isFork = key === 'front';
    const tgt = cfg[key].sag;
    if (!s.calibrated) tips.push({ lvl: 'info', ch: key, t: `${N}: nicht kalibriert`, d: 'Alle mm-Werte sind eine lineare Schätzung aus dem gemessenen Winkelbereich. Sag, Federweg und Durchschläge lassen sich so nicht beurteilen.', a: 'Im Bereich Einstellungen die Kalibrierung eintragen.' });
    else {
      if (s.maxP > 1.04) tips.push({ lvl: 'warn', ch: key, t: `${N}: mehr Weg gemessen als eingestellt (${P(s.maxP)})`, d: 'Der eingetragene Federweg stimmt nicht, oder der Nullpunkt sitzt falsch. Alle Prozentwerte sind dann verschoben.', a: 'Federweg unter Einstellungen prüfen und am Logger den Nullpunkt neu setzen.' });
      if (s.sag != null) {
        if (s.sag < tgt[0] / 100 - 0.02) tips.push({ lvl: 'warn', ch: key, t: `${N}: Sag zu gering (${P(s.sag)})`, d: `Ziel ${tgt[0]}–${tgt[1]} %. Das Fahrwerk steht zu hoch im Federweg und spricht schlechter an.`, a: isFork ? 'Luftdruck in 3–5-psi-Schritten senken.' : (coil ? 'Weichere Feder (ca. 25–50 lb). Vorspannung nicht zum Sag-Einstellen nutzen.' : 'Luftdruck senken.') });
        else if (s.sag > tgt[1] / 100 + 0.02) tips.push({ lvl: 'warn', ch: key, t: `${N}: Sag zu groß (${P(s.sag)})`, d: `Ziel ${tgt[0]}–${tgt[1]} %. Das Fahrwerk hängt tief und hat weniger Reserve.`, a: isFork ? 'Luftdruck in 3–5-psi-Schritten erhöhen.' : (coil ? 'Härtere Feder (ca. 25–50 lb). Mehr als 1 Umdrehung Vorspannung ist keine Lösung.' : 'Luftdruck erhöhen.') });
      }
      if (s.bottoms >= 3 || s.deepP > 0.03) tips.push({ lvl: 'bad', ch: key, t: s.bottoms >= 3 ? `${N}: ${s.bottoms}× Durchschlag` : `${N}: oft am Ende des Federwegs`, d: `${P(s.deepP)} der Zeit in den letzten 10 % Federweg. ${s.comp.hsShare > 0.35 ? 'Viel Highspeed-Druckstufe: harte Schläge und Landungen.' : 'Passiert eher bei langsamen Bewegungen: das Fahrwerk sackt durch.'}`, a: s.comp.hsShare > 0.35 ? (isFork ? 'HSC 1–2 Klicks zu. Reicht das nicht: 1 Token mehr für mehr Endprogression.' : 'HSC 1–2 Klicks zu. Reicht das nicht: härtere Feder.') : (isFork ? 'LSC 2 Klicks zu oder 3–5 psi mehr.' : 'LSC 2 Klicks zu. Bei zu großem Sag: härtere Feder.') });
      else if (s.maxP < 0.78 && s.dur > 20) tips.push({ lvl: 'warn', ch: key, t: `${N}: nur ${P(s.maxP)} Federweg genutzt`, d: 'Auf einer ruppigen Abfahrt sollten etwa 85–95 % genutzt werden, mit höchstens 1–2 weichen Durchschlägen. Prüf vorher, ob der Abschnitt wirklich hart genug war.', a: isFork ? 'Erst HSC 1–2 Klicks auf. Danach Token raus oder 3–5 psi weniger.' : 'HSC 1–2 Klicks auf. Ist der Sag dabei schon an der Grenze: weichere Feder.' });
      if (s.avgP > 0.42) tips.push({ lvl: 'warn', ch: key, t: `${N}: sitzt tief im Federweg (Ø ${P(s.avgP)})`, d: 'Ein hoher Durchschnitt kostet Reserve und Geometrie (Lenkwinkel, Tretlager).', a: isFork ? 'LSC 1–2 Klicks zu oder 3–5 psi mehr.' : 'LSC 1–2 Klicks zu. Bleibt es so: härtere Feder.' });
      else if (s.avgP < 0.15 && s.dur > 20) tips.push({ lvl: 'warn', ch: key, t: `${N}: arbeitet kaum (Ø ${P(s.avgP)})`, d: 'Das Fahrwerk bleibt im oberen Bereich. Das kostet Grip und Komfort.', a: isFork ? 'LSC 1–2 Klicks auf oder 3 psi weniger.' : 'LSC 1–2 Klicks auf.' });
      if (s.top?.length >= 5 && s.top.length / s.dur > 0.03) tips.push({ lvl: 'info', ch: key, t: `${N}: ${s.top.length}× harter Anschlag beim Ausfedern`, d: `Das Fahrwerk kommt mit bis zu ${KOMMA(Math.max(...s.top.map(x => x.v)) / 1000)} m/s ganz oben an. Vor Sprüngen ist das normal, auf der Geraden kostet es Grip.`, a: 'Wenn es klackt oder das Rad springt: LSR 1 Klick zu.' });
    }
    // Zug vs. Druck
    if (s.comp.avg > 0 && s.reb.avg > 0) {
      const q = s.reb.avg / s.comp.avg;
      const knob = s.reb.hsShare > 0.35 ? 'LSR, nach harten Schlägen auch HSR,' : 'LSR';
      if (q > 1.35) tips.push({ lvl: q > 1.5 ? 'warn' : 'info', ch: key, t: `${N}: Zugstufe schnell (Zug Ø ${V(s.reb.avg)}, Druck Ø ${V(s.comp.avg)})`, d: `Der Zug ist ${Math.round((q - 1) * 100)} % schneller als die Druckstufe. Typisch dafür: hektisches Ausfedern, das Bike kickt nach Kanten.`, a: `${knob} 1–2 Klicks zu.` });
      else if (q < 0.65) tips.push({ lvl: q < 0.55 ? 'warn' : 'info', ch: key, t: `${N}: Zugstufe langsam (Zug Ø ${V(s.reb.avg)}, Druck Ø ${V(s.comp.avg)})`, d: 'Der Zug ist deutlich langsamer als die Druckstufe. In Wurzelfeldern kommt das Fahrwerk dann nicht schnell genug zurück und sackt immer tiefer (Packing).', a: `${knob} 1–2 Klicks auf.` });
    }
  }
  const f = st.front, r = st.rear;
  if (f && r && f.calibrated && r.calibrated) {
    const d = f.avgP - r.avgP;
    if (Math.abs(d) > 0.08) tips.push({ lvl: 'warn', ch: 'both', t: `Balance: ${d > 0 ? 'Front' : 'Heck'} sitzt tiefer (${P(f.avgP)} vorne / ${P(r.avgP)} hinten)`, d: 'Vorne und hinten sollten im Mittel ähnlich tief im Federweg arbeiten. Sonst kippt das Bike nach vorn oder hinten und das Handling leidet.', a: d > 0 ? 'Gabel straffer (psi oder LSC) oder Heck weicher.' : 'Heck straffer (LSC/Feder) oder Gabel weicher.' });
    const fr = f.reb.avg / f.hub, rr = r.reb.avg / r.hub;
    if (fr > 0 && rr > 0 && Math.abs(fr / rr - 1) > 0.2) tips.push({ lvl: 'info', ch: 'both', t: `Zugstufen-Balance: ${fr > rr ? 'Gabel' : 'Dämpfer'} federt schneller aus`, d: `Bezogen auf den Federweg ist die Zugstufe vorne ${Math.round(fr / rr * 100)} % so schnell wie hinten. Gleich schnelle Zugstufen halten das Bike ruhig.`, a: fr > rr ? 'Gabel-LSR 1 Klick zu oder Dämpfer-LSR 1 Klick auf.' : 'Dämpfer-LSR 1 Klick zu oder Gabel-LSR 1 Klick auf.' });
  }
  const order = { bad: 0, warn: 1, info: 2 };
  tips.sort((a, b) => order[a.lvl] - order[b.lvl]);
  if (!tips.some(x => x.lvl !== 'info')) tips.push({ lvl: 'ok', ch: 'both', t: 'Keine Auffälligkeiten in diesem Abschnitt', d: 'Federwegnutzung, Durchschläge, Zug/Druck-Verhältnis und Balance liegen in den Richtwerten.', a: 'Feintuning nach Gefühl, dann mit einem neuen Lauf vergleichen.' });
  return tips;
}

// ===== Zusatzanalysen: Balance (Gabel gegen Heck) und Federweg-Nutzung über die Zeit =====
function ols(xs, ys) {
  const n = xs.length; if (n < 30) return null;
  let sx = 0, sy = 0; for (let i = 0; i < n; i++) { sx += xs[i]; sy += ys[i]; }
  const mx = sx / n, my = sy / n; let sxx = 0, sxy = 0, syy = 0;
  for (let i = 0; i < n; i++) { const dx = xs[i] - mx, dy = ys[i] - my; sxx += dx * dx; sxy += dx * dy; syy += dy * dy; }
  if (sxx < 1e-9) return null;
  // Ausgleichsgerade nach der Hauptachsen-Methode (RMA): robust gegen Messrauschen, Steigung = Streuung vorn ÷ Streuung hinten mit Vorzeichen der Korrelation
  const a = (sxy >= 0 ? 1 : -1) * Math.sqrt(syy / sxx), b = my - a * mx;
  return { a, b, n, r2: syy > 1e-12 ? sxy * sxy / (sxx * syy) : 0 };
}
// Hübe: Zickzack-Zerlegung mit Hysterese. Ein Hub zählt erst, wenn sich die Richtung um mindestens minLen mm umkehrt.
function segment(mm, v, i0, i1, rate, minLen, minDur) {
  const out = [];
  const push = (a, b, d) => {
    const len = Math.abs(mm[b] - mm[a]), dur = (b - a) / rate;
    if (len < minLen || dur * 1000 < minDur || dur <= 0) return;
    let vmax = 0; for (let i = a; i <= b; i++) { const q = d * v[i]; if (q > vmax) vmax = q; }
    out.push({ d, a, b, len, dur, vavg: len / dur, vmax });
  };
  let dir = 0, piv = i0, ext = i0, lo = i0, hi = i0;
  for (let i = i0 + 1; i < i1; i++) {
    const x = mm[i];
    if (dir === 0) {
      if (x < mm[lo]) lo = i; if (x > mm[hi]) hi = i;
      if (x - mm[lo] >= minLen) { dir = 1; piv = lo; ext = i; } else if (mm[hi] - x >= minLen) { dir = -1; piv = hi; ext = i; }
    } else if (dir === 1) {
      if (x >= mm[ext]) ext = i; else if (mm[ext] - x >= minLen) { push(piv, ext, 1); piv = ext; ext = i; dir = -1; }
    } else {
      if (x <= mm[ext]) ext = i; else if (x - mm[ext] >= minLen) { push(piv, ext, -1); piv = ext; ext = i; dir = 1; }
    }
  }
  if (dir) push(piv, ext, dir);
  return out;
}
function strokeStats(ch, t, i0, i1, rate, cfg, isRear) {
  const hub = ch.hub, minLen = cfg.minLen ?? 10, minDur = cfg.minDur ?? 20;
  const st = segment(ch.mm, ch.v, i0, i1, rate, minLen, minDur), mins = (i1 - i0) / rate / 60;
  const LB = 16, SB = 30, SW = 100;
  const side = d => {
    const a = st.filter(q => q.d === d), n = a.length;
    const lenHist = new Array(LB).fill(0), velHist = new Array(SB).fill(0);
    let ls = 0, vs = 0, vm = 0;
    for (const q of a) { lenHist[Math.min(LB - 1, Math.floor(q.len / hub * LB))]++; velHist[Math.min(SB - 1, Math.floor(q.vavg / SW))]++; ls += q.len; vs += q.vavg; if (q.vmax > vm) vm = q.vmax; }
    return { n, perMin: mins > 0 ? n / mins : 0, lenAvg: n ? ls / n : 0, vAvg: n ? vs / n : 0, vMax: vm, lenHist: lenHist.map(x => n ? x / n * 100 : 0), velHist: velHist.map(x => n ? x / n * 100 : 0) };
  };
  const res = { comp: side(1), reb: side(-1), LB, SB, SW, minLen, minDur, packdown: [], pogo: [], bob: null };
  // Pack-down: in schnellen Schlagfolgen beginnt jeder Druckhub tiefer als der vorige (Zugstufe kommt nicht zurück)
  const C = st.filter(q => q.d === 1);
  let run = 0, base = 0;
  for (let k = 1; k < C.length; k++) {
    const gap = (C[k].a - C[k - 1].a) / rate, s0 = ch.mm[C[k - 1].a] / hub, s1 = ch.mm[C[k].a] / hub;
    if (gap < 0.5 && s1 > s0 + 0.01) { if (!run) base = s0; run++; if (run >= 3 && s1 - base >= 0.12) { res.packdown.push(t.von(C[k].a)); run = 0; } }
    else run = 0;
  }
  // Pogo: nach einem großen Druckhub schießt der Zughub schnell deutlich über die Sag-Lage hinaus
  let ref = cfg.sagRad?.[isRear ? 'rear' : 'front']; if (ref == null) { let sm = 0; for (let i = i0; i < i1; i++) sm += ch.mm[i]; ref = sm / Math.max(1, i1 - i0) / hub; }
  for (let k = 0; k + 1 < st.length; k++) {
    const c1 = st[k], r1 = st[k + 1];
    if (c1.d !== 1 || r1.d !== -1 || c1.len < 0.3 * hub) continue;
    const sP = ch.mm[c1.a] / hub, eP = ch.mm[r1.b] / hub;
    if (eP < ref - 0.08 && r1.vavg > 1.3 * c1.vavg) res.pogo.push(t.von(r1.a));
  }
  // Wippen beim Treten (nur Hinterbau): viele kleine, gleichmäßige Hübe ohne größere Schläge
  if (isRear) {
    const sm = segment(ch.mm, ch.v, i0, i1, rate, 3, 0).filter(q => q.d === 1);
    const win = 4 * rate, stp = 2 * rate; let hit = 0, tot = 0, von = 0;
    for (let w0 = i0; w0 + win <= i1; w0 += stp) {
      tot++;
      while (von < sm.length && sm[von].a < w0) von++;
      const inW = []; for (let q = von; q < sm.length && sm[q].a < w0 + win; q++) inW.push(sm[q]);
      if (inW.length < 5 || inW.some(q => q.len > 25 || q.vmax > 400)) continue;
      const iv = inW.slice(1).map((q, j) => (q.a - inW[j].a) / rate).sort((a, b) => a - b), med = iv[iv.length >> 1];
      if (med >= 0.25 && med <= 1.0) hit++;
    }
    res.bob = tot ? hit / tot : 0;
  }
  return res;
}

function extras(run, sel, cfg, cols = 120, rows = 20) {
  const i0 = idxAt(run.t, sel[0]), i1 = Math.min(run.t.length, Math.max(i0 + run.rate, idxAt(run.t, sel[1]) + 2));
  const out = { heat: {}, balance: null };
  // Sag-Lage als Anteil am Radweg, für die Pogo-Erkennung
  cfg = { ...cfg, sagRad: run.sag ? { front: run.sag.front?.p, rear: run.sag.rear && run.ch.rear ? rearMap({ ...cfg.rear, hub: run.ch.rear.hub }).fwd(run.sag.rear.mm) / run.ch.rear.hub : undefined } : null };
  for (const key of ['rear', 'front']) {
    const ch = run.ch[key]; if (!ch) continue;
    const m = new Float32Array(cols * rows), n = i1 - i0, mm = ch.mm, f = rows / ch.hub;
    for (let c2 = 0; c2 < cols; c2++) {
      const a = i0 + Math.floor(c2 * n / cols), b = i0 + Math.floor((c2 + 1) * n / cols), o = c2 * rows;
      for (let i = a; i < b; i++) { const r = mm[i] * f | 0; m[o + (r < 0 ? 0 : r >= rows ? rows - 1 : r)]++; }
      if (b > a) for (let r = 0; r < rows; r++) m[o + r] /= b - a;
    }
    out.heat[key] = { cols, rows, m, t0: run.t.von(i0), t1: run.t.von(i1 - 1) };
    out.strokes = out.strokes || {};
    out.strokes[key] = strokeStats(ch, run.t, i0, i1, run.rate, cfg, key === 'rear');
  }
  const R = run.ch.rear, F = run.ch.front;
  if (R && F) {
    const step = Math.max(1, Math.round(run.rate / 100), Math.ceil((i1 - i0) / 6000));
    const pts = [], dead = 20, ax = { all: [[], []], comp: [[], []], reb: [[], []] };
    for (let i = i0; i < i1; i += step) {
      const x = R.mm[i] / R.hub * 100, y = F.mm[i] / F.hub * 100, v = R.v[i];
      const k = v > dead ? 1 : v < -dead ? 2 : 0;
      pts.push([x, y, k]);
      ax.all[0].push(x); ax.all[1].push(y);
      if (k === 1) { ax.comp[0].push(x); ax.comp[1].push(y); } else if (k === 2) { ax.reb[0].push(x); ax.reb[1].push(y); }
    }
    out.balance = { pts, all: ols(...ax.all), comp: ols(...ax.comp), reb: ols(...ax.reb) };
  }
  return out;
}

// ===== Zum Ideal: konkrete Zielwerte aus Messung + aktuellem Setup =====
// Alles Richtwerte. Reihenfolge: erst Sag (Feder/Druck), danach Dämpfung, weil falscher Sag die Dämpfungsmessung verfälscht.
function plan(st, cfg, setup, ex) {
  const num = v => { const x = parseFloat(String(v ?? '').replace(',', '.')); return isFinite(x) ? x : NaN; };
  const NAME = { front: 'Gabel', rear: 'Dämpfer' };
  const used = new Set(), sag = [], damp = [], gauges = [];
  const P = x => Math.round(x * 100) + ' %';
  const clamp0 = x => Math.max(0, x);
  const fid = (k, n) => (k === 'front' ? 'f_' : 'r_') + n;
  const L = { psi: 'Luftdruck', tok: 'Tokens', hsc: 'HSC', lsc: 'LSC', hsr: 'HSR', lsr: 'LSR', spring: 'Feder', pre: 'Vorspannung' };
  // Klick-Regler: Klicks von ganz zu gezählt, weniger Klicks = zu = mehr Dämpfung
  function click(key, knob, delta, why, prio, list) {
    const id = fid(key, knob); if (used.has(id)) return; used.add(id);
    const now = num(setup[id]);
    const to = isNaN(now) ? null : clamp0(now + delta);
    if (to !== null && to === now) { used.delete(id); return; }
    list.push({ ch: key, id, label: `${NAME[key]} ${L[knob]}`, now: isNaN(now) ? null : now, to, delta: to !== null ? to - now : delta, unit: 'Klicks', rel: `${Math.abs(delta)} ${Math.abs(delta) === 1 ? 'Klick' : 'Klicks'} ${delta < 0 ? 'zu' : 'auf'}`, why, prio });
  }
  for (const key of ['front', 'rear']) {
    const s = st[key]; if (!s) continue;
    const isFork = key === 'front', tgt = cfg[key].sag, mid = (tgt[0] + tgt[1]) / 2 / 100;
    const air = isFork || cfg.rear.spring !== 'coil';
    const N = NAME[key];
    // Ohne Kalibrierung ist der Federweg nur geschätzt: Sag, Durchschläge und Mittelwert sagen dann nichts
    if (s.calibrated) {
    const okSag = s.sag == null ? true : (s.sag >= tgt[0] / 100 - 0.005 && s.sag <= tgt[1] / 100 + 0.005);
    // ---- Gauges (Ist / Soll) ----
    if (s.sag != null) gauges.push({ ch: key, label: `${N}: Stand-Sag`, ist: P(s.sag), soll: `${tgt[0]}–${tgt[1]} %`, ok: okSag });
    gauges.push({ ch: key, label: `${N}: max. Federweg`, ist: P(s.maxP), soll: '85–100 %', ok: s.maxP <= 1.04 && (s.maxP >= 0.78 || s.dur <= 20) });
    gauges.push({ ch: key, label: `${N}: Durchschläge`, ist: String(s.bottoms), soll: '0–2', ok: !(s.bottoms >= 3 || s.deepP > 0.03) });
    gauges.push({ ch: key, label: `${N}: Ø Federweg`, ist: P(s.avgP), soll: '15–42 %', ok: s.avgP <= 0.42 && (s.avgP >= 0.15 || s.dur <= 20) });
    // ---- 1) Sag: Feder / Luftdruck ----
    if (s.sag != null && !okSag) {
      const r = s.sag / mid;                         // >1: zu weich, <1: zu hart
      const dir = r > 1 ? 'mehr' : 'weniger';
      if (air) {
        const id = fid(key, isFork ? 'psi' : 'spring');
        const now = num(setup[id]);
        const f = 1 + 0.85 * (r - 1);                // Luftfeder: Sag etwa umgekehrt proportional zum Druck, bewusst vorsichtig
        let to = isNaN(now) ? null : Math.round(now * f);
        if (to !== null) to = Math.min(now + 10, Math.max(now - 10, to));
        used.add(id);
        const pz = Math.round(Math.abs(to !== null ? to / now - 1 : f - 1) * 100);   // ohne bekannten Druck höchstens 10 % auf einmal
        sag.push({ ch: key, id, label: `${N} Luftdruck`, now: isNaN(now) ? null : now, to, delta: to === null ? null : to - now, unit: 'psi', rel: to === null && pz > 10 ? `erst einmal 10 % ${dir} Druck` : `ca. ${pz} % ${dir} Druck`, why: `Sag ${P(s.sag)}, Ziel ${tgt[0]}–${tgt[1]} %. ${r > 1 ? 'Das Fahrwerk hängt zu tief.' : 'Das Fahrwerk steht zu hoch und spricht schlechter an.'}`, prio: 1 });
      } else {
        const id = 'r_spring', now = num(setup[id]);
        used.add(id);
        let kNew = isNaN(now) ? null : Math.round(now * r / 25) * 25;
        if (kNew !== null) kNew = Math.min(now + 75, Math.max(now - 75, kNew));
        if (kNew === null) {                           // Federrate nicht eingetragen: nur das Verhältnis nennen
          const pz = Math.round(Math.abs(r - 1) * 100);
          sag.push({ ch: key, id, label: 'Dämpfer Feder', now: null, to: null, delta: null, unit: 'lb', rel: `etwa ${pz} % ${r > 1 ? 'härtere' : 'weichere'} Feder`, why: `Sag ${P(s.sag)}, Ziel ${tgt[0]}–${tgt[1]} %. Rechnung: Federrate × Ist-Sag ÷ Ziel-Sag.`, prio: 1 });
        } else if (kNew !== now) sag.push({ ch: key, id, label: 'Dämpfer Feder', now, to: kNew, delta: kNew - now, unit: 'lb', rel: `${r > 1 ? 'härtere' : 'weichere'} Feder`, why: `Sag ${P(s.sag)}, Ziel ${tgt[0]}–${tgt[1]} %. Rechnung: Federrate × Ist-Sag ÷ Ziel-Sag, auf 25 lb gerundet.`, prio: 1 });
        else {
          const pre = num(setup.r_pre), d = r > 1 ? 0.5 : -0.5;
          used.add('r_pre');
          sag.push({ ch: key, id: 'r_pre', label: 'Dämpfer Vorspannung', now: isNaN(pre) ? null : pre, to: isNaN(pre) ? null : clamp0(pre + d), delta: d, unit: 'Umdr.', rel: `${KOMMA(Math.abs(d))} Umdrehung ${d > 0 ? 'mehr' : 'weniger'}`, why: `Sag ${P(s.sag)}, Ziel ${tgt[0]}–${tgt[1]} %. Der Rest ist so klein, dass eine neue Feder nicht nötig ist. Mehr als 1 Umdrehung ist keine Lösung.`, prio: 1 });
        }
      }
    }
    // ---- 2) Durchschläge / Federwegnutzung / Mittelwert ----
    const bo = s.bottoms >= 3 || s.deepP > 0.03;
    if (bo) {
      const was = s.bottoms >= 3 ? `${s.bottoms}× Durchschlag` : `${P(s.deepP)} der Zeit am Ende des Federwegs`;
      if (s.comp.hsShare > 0.35) { click(key, 'hsc', -2, `${was} bei vielen schnellen Druckbewegungen: harte Schläge.`, 2, damp); if (isFork && okSag) { const id = 'f_tok', now = num(setup[id]); used.add(id); damp.push({ ch: key, id, label: 'Gabel Tokens', now: isNaN(now) ? null : now, to: isNaN(now) ? null : now + 1, delta: 1, unit: '', rel: '1 Token mehr', why: 'Mehr Endprogression. Nur wenn der HSC-Schritt nicht reicht.', prio: 4 }); } }
      else click(key, 'lsc', -2, `${was} bei eher langsamen Bewegungen: das Fahrwerk sackt durch.`, 2, damp);
    } else if (s.maxP < 0.78 && s.dur > 20) {
      click(key, 'hsc', +2, `Nur ${P(s.maxP)} Federweg genutzt. Die Druckstufe hält zu stark gegen.`, 3, damp);
      if (isFork && okSag) { const tk = num(setup.f_tok); if (!isNaN(tk) && tk > 0) { used.add('f_tok'); damp.push({ ch: key, id: 'f_tok', label: 'Gabel Tokens', now: tk, to: tk - 1, delta: -1, unit: '', rel: '1 Token weniger', why: 'Weniger Endprogression, falls HSC allein nicht reicht.', prio: 4 }); } }
    }
    if (s.avgP > 0.42) click(key, 'lsc', -1, `Ø ${P(s.avgP)} Federweg: das Fahrwerk sitzt tief und verliert Reserve.`, 3, damp);
    else if (s.avgP < 0.15 && s.dur > 20) click(key, 'lsc', +1, `Ø ${P(s.avgP)} Federweg: das Fahrwerk arbeitet kaum.`, 3, damp);
    }
    if (s.comp.avg > 0 && s.reb.avg > 0) { const q = s.reb.avg / s.comp.avg; gauges.push({ ch: key, label: `${N}: Zug zu Druck`, ist: KOMMA(q, 2), soll: '0,65–1,35', ok: q >= 0.65 && q <= 1.35 }); }
    // ---- Erkennungen (Hübe) ----
    const sk = ex?.strokes?.[key];
    if (sk) {
      gauges.push({ ch: key, label: `${N}: Pack-down`, ist: String(sk.packdown.length), soll: '0', ok: sk.packdown.length === 0 });
      gauges.push({ ch: key, label: `${N}: Pogo`, ist: String(sk.pogo.length), soll: '0', ok: sk.pogo.length === 0 });
      if (sk.packdown.length >= 2) { click(key, 'lsr', +1, `${sk.packdown.length}× Pack-down: in Schlagfolgen kommt das Fahrwerk nicht schnell genug zurück und sackt ab.`, 2, damp); if (s.reb.hsShare > 0.35) click(key, 'hsr', +1, 'Pack-down bei schnellen Ausfederbewegungen.', 3, damp); }
      else if (sk.pogo.length >= 2) click(key, 'lsr', -1, `${sk.pogo.length}× Pogo: nach großen Schlägen schießt das Fahrwerk über den Ausgangspunkt hinaus.`, 2, damp);
      if (!isFork && sk.bob != null) {
        gauges.push({ ch: key, label: 'Dämpfer: Wippen beim Treten', ist: P(sk.bob), soll: 'unter 10 %', ok: sk.bob < 0.1 });
        if (sk.bob >= 0.1) click(key, 'lsc', -2, `In ${P(sk.bob)} der Zeit wippt der Hinterbau im Pedaltakt. Bergauf hilft auch der Climb-Hebel.`, 3, damp);
      }
    }
    // ---- 3) Zugstufe ----
    if (s.comp.avg > 0 && s.reb.avg > 0) {
      const q = s.reb.avg / s.comp.avg;
      if (q > 1.35) { const n = q > 1.5 ? 2 : 1; click(key, 'lsr', -n, `Zug ist ${Math.round((q - 1) * 100)} % schneller als Druck: das Bike kickt nach Kanten.`, 2, damp); if (s.reb.hsShare > 0.35) click(key, 'hsr', -1, 'Viele schnelle Ausfederbewegungen nach harten Schlägen.', 3, damp); }
      else if (q < 0.65) { const n = q < 0.55 ? 2 : 1; click(key, 'lsr', +n, `Zug ist nur ${Math.round(q * 100)} % so schnell wie Druck: das Fahrwerk kommt nicht schnell genug zurück.`, 2, damp); }
    }
  }
  const f = st.front, r = st.rear;
  if (f && r && f.calibrated && r.calibrated) {
    const d = f.avgP - r.avgP;
    gauges.push({ ch: 'both', label: 'Balance vorn/hinten (Ø Federweg)', ist: (d >= 0 ? '+' : '') + Math.round(d * 100) + ' Pkt.', soll: '±8 Pkt.', ok: Math.abs(d) <= 0.08 });
    if (Math.abs(d) > 0.08) click(d > 0 ? 'front' : 'rear', 'lsc', -1, `${d > 0 ? 'Gabel' : 'Dämpfer'} arbeitet im Mittel ${Math.round(Math.abs(d) * 100)} Punkte tiefer als die andere Seite.`, 3, damp);
    const fr = f.reb.avg / f.hub, rr = r.reb.avg / r.hub, vh = fr > 0 && rr > 0 ? fr / rr : null;
    if (vh != null) {
      gauges.push({ ch: 'both', label: 'Zugstufen-Balance (auf Federweg bezogen)', ist: Math.round(vh * 100) + ' %', soll: '80–120 %', ok: Math.abs(vh - 1) <= 0.2 });
      if (Math.abs(vh - 1) > 0.2) click(vh > 1 ? 'front' : 'rear', 'lsr', -1, `${vh > 1 ? 'Gabel' : 'Dämpfer'} federt im Verhältnis zum Federweg ${Math.round(Math.abs((vh > 1 ? vh : 1 / vh) - 1) * 100)} % schneller aus als die andere Seite.`, 3, damp);
    }
  }
  const bl = ex?.balance?.comp;
  if (bl && bl.r2 >= 0.15 && bl.a > 0 && f && r && f.calibrated && r.calibrated) {
    gauges.push({ ch: 'both', label: 'Balance-Steigung bei Druck (Gabel je Heck)', ist: KOMMA(bl.a, 2), soll: '0,90–1,10', ok: bl.a >= 0.9 && bl.a <= 1.1 });
    if (bl.a > 1.1) click('front', 'hsc', -1, `Bei tieferem Federweg geht die Gabel ${Math.round((bl.a - 1) * 100)} % weiter als das Heck mit. Ihr fehlt Gegenhalt.`, 3, damp);
    else if (bl.a < 0.9) click('front', 'hsc', +1, `Bei tieferem Federweg geht die Gabel ${Math.round((1 - bl.a) * 100)} % weniger weit als das Heck mit. Sie ist zu straff.`, 3, damp);
  }
  damp.sort((a, b) => a.prio - b.prio);
  const open = gauges.filter(g => !g.ok).length;
  return { sag, damp, gauges, open, sagFirst: sag.length > 0 };
}

// ===== Demo-Daten (physikalisch grob simuliert) =====
const DEMO_CAL = {
  rear: [[212, 0], [206.6, 30], [201.3, 60], [196.2, 90], [191.4, 120], [185.0, 160]],
  front: [[60, 0], [105, 90], [150, 180]]
};
function rng(seed) { return () => { seed |= 0; seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

function makeDemo(seed = 7) {
  const rate = 1000, dur = 150, n = rate * dur, R = rng(seed);
  const events = [];
  for (let s = 4; s < dur - 4; s += 0.06 + R() * 0.12) events.push({ t: s, imp: 250 + R() * 650 });
  for (let s = 6; s < dur - 4; s += 0.6 + R() * 1.4) events.push({ t: s, imp: 1300 + R() * 1400 });
  const jumps = [24, 51, 77, 104, 128];
  const air = new Uint8Array(n);
  for (const j of jumps) {
    const len = 0.45 + R() * 0.35;
    for (let i = Math.round(j * rate); i < Math.round((j + len) * rate); i++) air[i] = 1;
    events.push({ t: j + len, imp: 3200 + R() * 900, land: 1 });
  }
  events.sort((a, b) => a.t - b.t);
  const sim = (hub, sag, kBase, cC, cR, delay, scale, prog) => {
    const out = new Float64Array(n);
    let s = sag * hub, ds = 0, e = 0;
    const dt = 1 / rate, del = Math.round(delay * rate);
    for (let i = 0; i < n; i++) {
      const ia = Math.max(0, i - del), inAir = air[ia];
      while (e < events.length && events[e].t * rate + del <= i) { if (!inAir || events[e].land) ds += events[e].imp * scale * (events[e].land ? 1.12 : 1); e++; }
      const p = s / hub, k = kBase * (1 + prog * p * p * p);
      const eq = inAir ? 0 : sag * hub;
      const acc = -k * (s - eq) - (ds > 0 ? cC : cR) * ds;
      ds += acc * dt; s += ds * dt;
      if (s > hub) { s = hub; ds = -0.25 * Math.abs(ds); }
      if (s < 0) { s = 0; ds = 0; }
      out[i] = s;
    }
    return out;
  };
  const rearMm = sim(160, 0.31, 520, 26, 14, 0.2, 1.18, 1.8);
  const frontMm = sim(180, 0.19, 650, 24, 22, 0, 0.79, 6);
  const toRaw = (mm, pts) => {
    const cal = prepCal(pts), inv = { x: cal.y.slice(), y: cal.x.slice() };
    const ord = inv.x.map((x, i) => [x, inv.y[i]]).sort((a, b) => a[0] - b[0]);
    const xs = ord.map(o => o[0]), ys = ord.map(o => o[1]);
    const raw = new Uint16Array(mm.length);
    for (let i = 0; i < mm.length; i++) {
      const d = interpLin(mm[i], xs, ys) + (R() - 0.5) * 0.12;
      raw[i] = Math.round((((d % 360) + 360) % 360) / 360 * COUNTS) & 0xFFF;
    }
    return raw;
  };
  // Fahrt: Geschwindigkeit mit Bremsungen vor Sprüngen, Radsensor (1 Magnet, 2,3 m), Beschleunigung aus dem Hinterbau, GPS-Spur mit 5 Hz
  const vel = new Float64Array(n), circ = 2.3, rad = [], ax = new Float32Array(n), ay = new Float32Array(n), az = new Float32Array(n);
  let x = 0, wAcc = 0, lastV = 0;
  for (let i = 0; i < n; i++) {
    const s = i / rate;
    let v = s < 3 ? s * 2.4 : 7.5 + 2.5 * Math.sin(s / 9) + 1.2 * Math.sin(s / 2.3);
    for (const j of jumps) { const d = j - s; if (d > 0 && d < 2.5) v -= 4.5 * Math.sin(Math.PI * (2.5 - d) / 2.5) * (d > 1.2 ? 1 : d / 1.2); }
    if (s > dur - 4) v *= Math.max(0, (dur - s) / 4);
    v = Math.max(0, v); vel[i] = v; x += v / rate;
    if (Math.floor(x / circ) > wAcc) { wAcc++; rad.push(s); }
    lastV += (v - lastV) * 0.02;
    const along = i >= 100 ? Math.max(-1.5, Math.min(1.5, (vel[i] - vel[i - 100]) * 10 / 9.81)) : 0;
    const bump = i >= 5 ? Math.max(-1.5, Math.min(5, (rearMm[i] - rearMm[i - 5]) * 0.12)) : 0;
    ax[i] = along + (R() - 0.5) * 0.25; ay[i] = (R() - 0.5) * 0.35; az[i] = (air[i] ? 0.1 : 1) + bump + (R() - 0.5) * 0.4;
  }
  const gps = [], lat0 = 53.9934, lon0 = 10.6889; let hd = 0.6, la = lat0, lo = lon0;
  for (let i = 0; i < n; i += 200) {
    const s = i / rate; hd += Math.sin(s / 7) * 0.05 + Math.sin(s / 2.7) * 0.03;
    const d = vel[i] * 0.2; la += d * Math.cos(hd) / 111320; lo += d * Math.sin(hd) / (111320 * Math.cos(lat0 * Math.PI / 180));
    gps.push({ t: s, lat: la, lon: lo, v: vel[i], sats: 9 });
  }
  return { rate, mask: 0x1F, ver: 2, t: new Takt(0, rate, n), raw: { rear: toRaw(rearMm, DEMO_CAL.rear), front: toRaw(frontMm, DEMO_CAL.front) }, gaps: 0, imu: { ax, ay, az, skala: 1 }, rad, gps, pins: [{ t: 5, n: 1 }, { t: dur - 5, n: 2 }] };
}
// ===== Ende Analyse-Kern =====
