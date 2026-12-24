// ===== Analyse-Kern (ohne DOM) =====
const COUNTS = 4096, INV = 0xFFFF;

function parseBin(buf) {
  const dv = new DataView(buf);
  const magic = buf.byteLength >= 16 ? String.fromCharCode(dv.getUint8(0), dv.getUint8(1), dv.getUint8(2), dv.getUint8(3)) : '';
  if (magic !== 'SUSP') throw new Error('Keine gültige Logdatei (Header „SUSP“ fehlt)');
  const ver = dv.getUint16(4, true), rate = dv.getUint16(6, true) || 1000, mask = dv.getUint8(8);
  if (ver > 3) throw new Error(`Dateiformat Version ${ver} ist neuer als diese Seite. Seite neu laden.`);
  if (ver >= 3 && buf.byteLength < 32) throw new Error('Datei ist unvollständig');
  // Version 3: Seilzug-Kanäle enthalten die Position ab Nullpunkt (Umdrehungen mitgezählt), dazu der Weg je Umdrehung
  const flags = ver >= 3 ? dv.getUint8(15) : 0;
  const pos = { rear: flags & 1 ? { per: dv.getUint16(16, true) / 100 } : null, front: flags & 2 ? { per: dv.getUint16(18, true) / 100 } : null };
  const es0 = ver >= 2 ? dv.getUint32(9, true) : 0, epoch0 = es0 ? es0 * 1000 + dv.getUint16(13, true) : null;
  if (ver >= 3 && dv.getUint8(20) === 1) return fillGaps(parseCompact(dv, buf.byteLength, { rate, mask, ver, pos, startEpoch: epoch0 }));
  const H = ver >= 3 ? 32 : 16, RS = ver >= 2 ? 16 : 8, nr = Math.floor((buf.byteLength - H) / RS);
  // erst zählen, wie viele echte Messwerte es gibt
  let n = 0;
  for (let i = 0; i < nr; i++) { const us = dv.getUint32(H + i * RS, true); if (ver < 2 || us < 0xFFFFFFFE) n++; }
  if (n < rate) throw new Error('Aufnahme kürzer als 1 Sekunde');
  const t = new Float64Array(n), rear = new Uint16Array(n), front = new Uint16Array(n);
  const imu = ver >= 2 && (mask & 4) ? { ax: new Float32Array(n), ay: new Float32Array(n), az: new Float32Array(n) } : null;
  const wheel = ver >= 2 ? new Uint32Array(n) : null;
  const gps = [], pins = [];
  let wrap = 0, prev = 0, k = 0, wAcc = 0, wPrev = -1;
  for (let i = 0; i < nr; i++) {
    const o = H + i * RS, us = dv.getUint32(o, true);
    if (ver >= 2 && us === 0xFFFFFFFF) {
      const tt = k ? t[k - 1] : 0, fix = dv.getUint8(o + 15) & 1;
      if (fix) gps.push({ t: tt, lat: dv.getInt32(o + 4, true) / 1e7, lon: dv.getInt32(o + 8, true) / 1e7, v: dv.getUint16(o + 12, true) / 100, sats: dv.getUint8(o + 14) });
      continue;
    }
    if (ver >= 2 && us === 0xFFFFFFFE) { pins.push({ t: k ? t[k - 1] : 0, n: dv.getUint16(o + 4, true) }); continue; }
    if (k && us < prev) wrap += 4294967296;
    prev = us;
    t[k] = (us + wrap) / 1e6;
    rear[k] = dv.getUint16(o + 4, true);
    front[k] = dv.getUint16(o + 6, true);
    if (imu) { imu.ax[k] = dv.getInt16(o + 8, true) / 2048; imu.ay[k] = dv.getInt16(o + 10, true) / 2048; imu.az[k] = dv.getInt16(o + 12, true) / 2048; }
    if (wheel) { const w = dv.getUint16(o + 14, true); if (wPrev >= 0) wAcc += (w - wPrev + 65536) % 65536; wPrev = w; wheel[k] = wAcc; }
    k++;
  }
  return fillGaps({ rate, mask, ver, t, raw: { rear, front }, pos, imu, wheel: wheel && wheel[n - 1] > 0 ? wheel : null, gps, pins, startEpoch: epoch0 });
}

// Kompaktes Format aus dem internen Flash: Stücke mit Startzeit, darin nur die beiden Federwege
function parseCompact(dv, len, base) {
  const { rate } = base, segs = [], pins = [];
  let o = 32, n = 0, wrap = 0, prev = 0;
  while (o + 8 <= len) {
    const us = dv.getUint32(o, true), cnt = dv.getUint16(o + 4, true), typ = dv.getUint16(o + 6, true);
    o += 8;
    if (typ > 1) break;                                 // beschädigtes Ende
    if (us < prev && prev - us > 2147483648) wrap += 4294967296;
    prev = us;
    const t0 = (us + wrap) / 1e6;
    if (typ === 1) { pins.push({ t: t0, n: cnt }); continue; }
    const m = Math.min(cnt, Math.floor((len - o) / 4));
    segs.push([t0, o, m]); n += m; o += m * 4;
  }
  // Strom weg während der Aufnahme: das letzte Stück ist teilweise leer (nur 0xFFFF), das gehört nicht zur Fahrt
  while (segs.length) {
    const g = segs[segs.length - 1];
    while (g[2] && dv.getUint32(g[1] + (g[2] - 1) * 4, true) === 0xFFFFFFFF) { g[2]--; n--; }
    if (g[2]) break;
    segs.pop();
  }
  if (n < rate) throw new Error('Aufnahme kürzer als 1 Sekunde');
  const t = new Float64Array(n), rear = new Uint16Array(n), front = new Uint16Array(n);
  let k = 0;
  for (const [t0, p, m] of segs) for (let i = 0; i < m; i++) { t[k] = t0 + i / rate; rear[k] = dv.getUint16(p + i * 4, true); front[k] = dv.getUint16(p + i * 4 + 2, true); k++; }
  return { ...base, t, raw: { rear, front }, imu: null, wheel: null, gps: [], pins };
}

// Die Auswertung rechnet mit gleichmäßigem Takt. Lücken als „fehlt“ einfügen, sie werden später überbrückt.
function fillGaps(p) {
  const { t, rate } = p, n = t.length, dt = 1 / rate;
  let gaps = 0;
  for (let i = 1; i < n; i++) if (t[i] - t[i - 1] > 2.5 * dt) gaps++;
  p.gaps = gaps;
  if (!gaps) return p;
  const T0 = t[0], m = Math.floor((t[n - 1] - T0) * rate + 0.5) + 1;
  if (m > 40e6 || m < 2) return p;
  const nt = new Float64Array(m), rear = new Uint16Array(m).fill(INV), front = new Uint16Array(m).fill(INV);
  const imu = p.imu ? { ax: new Float32Array(m), ay: new Float32Array(m), az: new Float32Array(m) } : null, wheel = p.wheel ? new Uint32Array(m) : null;
  let q = 0;
  for (let j = 0; j < m; j++) {
    const x = T0 + j * dt; nt[j] = x;
    while (q + 1 < n && t[q + 1] <= x + dt / 2) q++;    // nie am Abstand messen: Stücke können sich minimal überlappen, dann bliebe q stehen
    if (Math.abs(t[q] - x) <= 1.1 * dt) { rear[j] = p.raw.rear[q]; front[j] = p.raw.front[q]; }
    if (imu) { imu.ax[j] = p.imu.ax[q]; imu.ay[j] = p.imu.ay[q]; imu.az[j] = p.imu.az[q]; }
    if (wheel) wheel[j] = p.wheel[q];
  }
  return { ...p, t: nt, raw: { rear, front }, imu, wheel };
}

// Seilzug-Kanal: Position in der Datei -> mm Schnurweg ab Nullpunkt, Einfedern positiv
const POS_OFFSET = 16384;
// Der Sensor kennt nur den Winkel, die Umdrehungen zählt der Logger. War das Fahrwerk beim Einschalten belastet oder fiel
// der Sensor kurz aus, kann er um ganze Umdrehungen danebenliegen. Für jedes Stück zwischen zwei Ausfällen wird die
// Umdrehung gesucht, die in den möglichen Weg passt und die Bewegung über den Ausfall am besten fortsetzt.
function fixTurns(mm, raw, per, lim, rate) {
  const n = raw.length, min = Math.max(5, Math.round(rate * 0.01)), segs = [];
  let a = -1, last = -1;
  for (let i = 0; i < n; i++) {
    if (raw[i] === INV) continue;
    if (a < 0) a = i;
    else if (i - last > min) { segs.push([a, last]); a = i; }
    last = i;
  }
  if (a < 0) return 0;
  segs.push([a, last]);
  const K = [-2, -1, 0, 1, 2], slope = (i, j) => j > i ? (mm[j] - mm[i]) / (j - i) : 0;
  const near = (i, d, end) => { let j = i; for (let k = i + d; k !== end + d && Math.abs(k - i) <= 6; k += d) if (raw[k] !== INV) j = k; return d > 0 ? slope(i, j) : slope(j, i); };
  const cost = segs.map(([s, e]) => {
    const st = Math.max(1, Math.floor(rate / 100)), v = [];
    for (let i = s; i <= e; i += st) if (raw[i] !== INV) v.push(mm[i]);
    v.sort((x, y) => x - y);
    const dur = (e - s) / rate, low = v[Math.floor(v.length * 0.02)] ?? 0;
    return K.map(k => {
      let o = 0;
      for (const x of v) { const y = x + k * per; o += Math.min(1, (Math.max(0, -12 - y) + Math.max(0, y - lim - 12)) / 30); }
      return o / Math.max(1, v.length) * Math.max(dur, 0.2) * 4 + (dur > 10 && low + k * per > per * 0.9 ? 1 : 0);
    });
  });
  let c = K.map((k, q) => Math.abs(k) * 0.4 + cost[0][q]);
  const from = [];
  for (let g = 1; g < segs.length; g++) {
    const e = segs[g - 1][1], s = segs[g][0], w = s - e, long = w > rate;
    const pred = (near(e, -1, segs[g - 1][0]) + near(s, 1, segs[g][1])) / 2 * w, disp = mm[s] - mm[e], nc = [], f = [];
    K.forEach((kb, q) => {
      let best = Infinity, bi = 0;
      K.forEach((ka, p) => { const d = kb - ka, x = c[p] + (d ? 0.3 : 0) + (long ? 0 : Math.abs(pred - disp - d * per) / per); if (x < best) { best = x; bi = p; } });
      nc.push(best + cost[g][q]); f.push(bi);
    });
    c = nc; from.push(f);
  }
  let q = c.indexOf(Math.min(...c)), fixed = 0;
  for (let g = segs.length - 1; g >= 0; g--) {
    if (K[q]) { fixed++; for (let i = segs[g][0]; i <= segs[g][1]; i++) if (raw[i] !== INV) mm[i] += K[q] * per; }
    if (g) q = from[g - 1][q];
  }
  return fixed;
}
function posToMm(raw, per, lim, rate) {
  const n = raw.length, mm = new Float64Array(n), smp = [];
  let valid = 0;
  for (let i = 0; i < n; i++) if (raw[i] !== INV) { mm[i] = (raw[i] - POS_OFFSET) / COUNTS * per; if (valid++ % 20 === 0) smp.push(mm[i]); }
  if (valid < 10) return null;
  // Einfedern negativ: Drehrichtung nie eingerichtet. Schläge gehen immer weit in eine Richtung, daran erkennt man, wo „eingefedert“ ist.
  const med = smp.slice().sort((x, y) => x - y)[smp.length >> 1], avg = smp.reduce((x, y) => x + y, 0) / smp.length;
  let flipped = false;
  if (med < -4 && smp.reduce((x, y) => x + (y - avg) ** 3, 0) <= 0) { for (let i = 0; i < n; i++) mm[i] = -mm[i]; flipped = true; }
  const turns = fixTurns(mm, raw, per, lim, rate);
  let p = -1;
  for (let i = 0; i < n; i++) {
    if (raw[i] === INV) continue;
    if (p < 0) for (let j = 0; j < i; j++) mm[j] = mm[i];
    else for (let j = p + 1; j < i; j++) mm[j] = mm[p] + (mm[i] - mm[p]) * (j - p) / (i - p);
    p = i;
  }
  for (let i = p + 1; i < n; i++) mm[i] = mm[p];
  return { mm, bad: n - valid, flipped, turns };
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
  const a = new Float64Array(n);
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
  const n = deg.length, mm = new Float64Array(n);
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

// Geschwindigkeit: Savitzky-Golay 1. Ableitung (Fenster ±halfMs)
function velocity(mm, rate, halfMs = 10) {
  const n = mm.length, m = Math.max(2, Math.round(rate * halfMs / 1000)), v = new Float64Array(n);
  let S = 0;
  for (let k = 1; k <= m; k++) S += 2 * k * k;
  for (let i = 0; i < n; i++) {
    let acc = 0;
    if (i >= m && i < n - m) {
      for (let k = 1; k <= m; k++) acc += k * (mm[i + k] - mm[i - k]);
      v[i] = acc / S * rate;
    }
  }
  for (let i = 0; i < Math.min(m, n); i++) v[i] = v[Math.min(m, n - 1)];
  for (let i = Math.max(n - m, 0); i < n; i++) v[i] = v[Math.max(n - m - 1, 0)];
  return v;
}

const TB = 20, VB = 80, VW = 100, DEAD = 20; // Weg-Bins, Geschw.-Bins, Breite mm/s, Totband

function channelStats(ch, t, i0, i1, hub, hs, rate) {
  const { mm, v } = ch, n = i1 - i0;
  const th = new Array(TB).fill(0), vh = new Array(VB).fill(0), fine = new Array(200).fill(0);
  let max = -1e9, sum = 0, deep = 0, bott = 0, inBott = false;
  let air = 0, airRun = 0, landings = [];
  const airMin = Math.round(0.12 * rate);
  const c = { n: 0, s: 0, ls: 0, lsn: 0, hsn: 0, hss: 0, max: 0 }, r = { n: 0, s: 0, ls: 0, lsn: 0, hsn: 0, hss: 0, max: 0 };
  for (let i = i0; i < i1; i++) {
    const x = mm[i], p = x / hub;
    if (x > max) max = x;
    sum += x;
    th[Math.min(TB - 1, Math.max(0, Math.floor(p * TB)))]++;
    fine[Math.min(199, Math.max(0, Math.floor(p * 200)))]++;
    if (p >= 0.9) deep++;
    if (!inBott && p >= 0.97) { bott++; inBott = true; } else if (inBott && p < 0.9) inBott = false;
    if (p < 0.03) airRun++;
    else {
      if (airRun >= airMin) {
        air++;
        let pk = 0;
        for (let j = i; j < Math.min(i1, i + Math.round(0.6 * rate)); j++) if (mm[j] > pk) pk = mm[j];
        landings.push(pk / hub);
      }
      airRun = 0;
    }
    const s = v[i];
    vh[Math.min(VB - 1, Math.max(0, Math.floor(s / VW + VB / 2)))]++;
    if (s > DEAD) { c.n++; c.s += s; if (s > c.max) c.max = s; if (s > hs) { c.hsn++; c.hss += s; } else { c.lsn++; c.ls += s; } }
    else if (s < -DEAD) { r.n++; r.s -= s; if (-s > r.max) r.max = -s; if (-s > hs) { r.hsn++; r.hss -= s; } else { r.lsn++; r.ls -= s; } }
  }
  const pct = q => { let acc = 0; for (let b = 0; b < 200; b++) { acc += fine[b]; if (acc >= q * n) return (b + 0.5) / 200 * hub; } return hub; };
  const avg = (s, k) => k ? s / k : 0;
  return {
    dur: n / rate, hub,
    max, maxP: max / hub, avg: sum / n, avgP: sum / n / hub, p95: pct(0.95), p95P: pct(0.95) / hub,
    deepP: deep / n, bottoms: bott, jumps: air, landAvg: landings.length ? landings.reduce((a, b) => a + b, 0) / landings.length : null,
    comp: { avg: avg(c.s, c.n), ls: avg(c.ls, c.lsn), hs: avg(c.hss, c.hsn), hsShare: c.n ? c.hsn / c.n : 0, max: c.max, share: c.n / n },
    reb: { avg: avg(r.s, r.n), ls: avg(r.ls, r.lsn), hs: avg(r.hss, r.hsn), hsShare: r.n ? r.hsn / r.n : 0, max: r.max, share: r.n / n },
    travelHist: th.map(x => x / n * 100), velHist: vh.map(x => x / n * 100)
  };
}

// Stand-Sag: ruhige erste 2 Sekunden der Aufnahme
function standSag(mm, rate, hub) {
  const k = Math.min(mm.length, 2 * rate);
  if (k < rate) return null;
  let s = 0, q = 0;
  for (let i = 0; i < k; i++) { s += mm[i]; q += mm[i] * mm[i]; }
  const m = s / k, sd = Math.sqrt(Math.max(0, q / k - m * m));
  if (sd > 0.02 * hub || m < 0.05 * hub) return null;
  return m / hub;
}

function processRun(parsed, cfg, name, extra = {}) {
  const run = { name, rate: parsed.rate, t: parsed.t, gaps: parsed.gaps, ch: {}, notes: [], demo: !!extra.demo };
  for (const key of ['rear', 'front']) {
    const hub = cfg[key].hub, pos = parsed.pos?.[key];
    if (pos) {
      const q = posToMm(parsed.raw[key], pos.per, key === 'rear' ? cfg.rear.stroke || 65 : hub, parsed.rate);
      if (!q) continue;
      const mm = q.mm;
      let shaftMax = null;
      if (key === 'rear') {
        const map = rearMap(cfg.rear);
        shaftMax = -1e9;
        for (let i = 0; i < mm.length; i++) { if (mm[i] > shaftMax) shaftMax = mm[i]; mm[i] = map.fwd(mm[i]); }
      }
      if (q.flipped) run.notes.push(key);
      if (q.turns) run.notes.push(key + ':umdrehung');
      let peak = 0;
      for (const x of mm) if (x > peak) peak = x;
      run.ch[key] = { mm, peak, v: velocity(mm, parsed.rate), hub, calibrated: true, bad: q.bad, sag: standSag(mm, parsed.rate, hub), shaftMax, string: true };
      continue;
    }
    const a = toAngle(parsed.raw[key]);
    if (!a) continue;
    const cal = prepCal(extra.cal ? extra.cal[key] : cfg[key].cal);
    const { mm, calibrated } = angleToMm(a.deg, cal, hub);
    const v = velocity(mm, parsed.rate);
    run.ch[key] = { mm, v, hub, calibrated, bad: a.bad, sag: standSag(mm, parsed.rate, hub) };
  }
  if (!run.ch.rear && !run.ch.front) throw new Error('Keine gültigen Sensordaten in der Datei');
  run.ride = rideChannels(parsed, cfg);
  return run;
}

// ===== Fahrt: Geschwindigkeit, Bremsen, Beschleunigung, GPS =====
// Geschwindigkeit als Reihe mit 50 Hz. Quelle: Radsensor, sonst GPS.
function rideChannels(p, cfg) {
  const out = { pins: p.pins || [], gps: p.gps || [], src: null, imu: p.imu || null, sp: null, startEpoch: p.startEpoch || null, gpsSrc: p.gpsSrc || 'GPS-Modul' };
  const T0 = p.t[0], T1 = p.t[p.t.length - 1], dt = 0.02, m = Math.max(2, Math.floor((T1 - T0) / dt) + 1);
  const st = new Float64Array(m), sv = new Float32Array(m);
  for (let j = 0; j < m; j++) st[j] = T0 + j * dt;
  if (p.wheel) {
    const circ = (cfg.wheel?.circ ?? 2300) / 1000, mag = Math.max(1, cfg.wheel?.magnets ?? 1);
    // Impulszeiten sammeln, Geschwindigkeit aus dem Abstand der Impulse, ab 2 s ohne Impuls Stillstand
    const pt = []; for (let i = 1; i < p.t.length; i++) if (p.wheel[i] > p.wheel[i - 1]) pt.push(p.t[i]);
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
    const i0 = idxAt(run.t, sel[0]), i1 = idxAt(run.t, sel[1]), { ax, ay, az } = rd.imu;
    // Vibration: Effektivwert des Betrags ohne den langsamen Anteil (gleitender Mittelwert über 0,25 s)
    const W = Math.max(5, Math.round(run.rate * 0.25)); let acc = 0, sq = 0, n = 0, mx = 0, hits = 0, inHit = false;
    const mag = i => Math.sqrt(ax[i] * ax[i] + ay[i] * ay[i] + az[i] * az[i]);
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

function idxAt(t, time) { let lo = 0, hi = t.length - 1; while (hi - lo > 1) { const m = (lo + hi) >> 1; if (t[m] <= time) lo = m; else hi = m; } return lo; }

function analyze(run, sel, cfg) {
  const i0 = idxAt(run.t, sel[0]), i1 = Math.max(i0 + run.rate, idxAt(run.t, sel[1]) + 1);
  const out = {};
  for (const key of ['rear', 'front']) {
    const ch = run.ch[key];
    if (!ch) continue;
    out[key] = channelStats(ch, run.t, i0, Math.min(i1, run.t.length), ch.hub, cfg.hs, run.rate);
    out[key].sag = ch.sag;
    out[key].calibrated = ch.calibrated;
    if (ch.shaftMax != null) { let q = -1e9; for (let i = i0; i < Math.min(i1, run.t.length); i++) if (ch.mm[i] > q) q = ch.mm[i]; out[key].shaftMax = rearMap({ ...cfg.rear, hub: ch.hub }).inv(q); }
  }
  return out;
}

// ===== Setup-Hinweise (Richtwerte, regelbasiert) =====
function advise(st, cfg) {
  const tips = [], P = x => Math.round(x * 100) + ' %', V = x => Math.round(x) + ' mm/s';
  const name = { rear: 'Dämpfer', front: 'Gabel' };
  const coil = cfg.rear.spring === 'coil';
  for (const key of ['front', 'rear']) {
    const s = st[key];
    if (!s) continue;
    const N = name[key], isFork = key === 'front';
    const tgt = cfg[key].sag;
    if (!s.calibrated) tips.push({ lvl: 'info', ch: key, t: `${N}: nicht kalibriert`, d: 'Alle mm-Werte sind eine lineare Schätzung aus dem gemessenen Winkelbereich. Für echte Zahlen im Bereich Einstellungen die Kalibrierung eintragen.', a: '' });
    if (s.sag != null) {
      if (s.sag < tgt[0] / 100 - 0.02) tips.push({ lvl: 'warn', ch: key, t: `${N}: Sag zu gering (${P(s.sag)})`, d: `Ziel ${tgt[0]}–${tgt[1]} %. Das Fahrwerk steht zu hoch im Federweg und spricht schlechter an.`, a: isFork ? 'Luftdruck in 3–5-psi-Schritten senken.' : (coil ? 'Weichere Feder (ca. 25–50 lb). Vorspannung nicht zum Sag-Einstellen nutzen.' : 'Luftdruck senken.') });
      else if (s.sag > tgt[1] / 100 + 0.02) tips.push({ lvl: 'warn', ch: key, t: `${N}: Sag zu groß (${P(s.sag)})`, d: `Ziel ${tgt[0]}–${tgt[1]} %. Das Fahrwerk hängt tief und hat weniger Reserve.`, a: isFork ? 'Luftdruck in 3–5-psi-Schritten erhöhen.' : (coil ? 'Härtere Feder (ca. 25–50 lb). Mehr als 1 Umdrehung Vorspannung ist keine Lösung.' : 'Luftdruck erhöhen.') });
    }
    if (s.bottoms >= 3 || s.deepP > 0.03) tips.push({ lvl: 'bad', ch: key, t: `${N}: ${s.bottoms}× Durchschlag`, d: `${P(s.deepP)} der Zeit in den letzten 10 % Federweg. ${s.comp.hsShare > 0.35 ? 'Viel Highspeed-Druckstufe: harte Schläge und Landungen.' : 'Passiert eher bei langsamen Bewegungen: das Fahrwerk sackt durch.'}`, a: s.comp.hsShare > 0.35 ? (isFork ? 'HSC 1–2 Klicks zu. Reicht das nicht: 1 Token mehr für mehr Endprogression.' : 'HSC 1–2 Klicks zu. Reicht das nicht: härtere Feder.') : (isFork ? 'LSC 2 Klicks zu oder 3–5 psi mehr.' : 'LSC 2 Klicks zu. Bei zu großem Sag: härtere Feder.') });
    else if (s.maxP < 0.78 && s.dur > 20) tips.push({ lvl: 'warn', ch: key, t: `${N}: nur ${P(s.maxP)} Federweg genutzt`, d: 'Auf einer ruppigen Abfahrt sollten etwa 85–95 % genutzt werden, mit höchstens 1–2 weichen Durchschlägen. Prüf vorher, ob der Abschnitt wirklich hart genug war.', a: isFork ? 'Erst HSC 1–2 Klicks auf. Danach Token raus oder 3–5 psi weniger.' : 'HSC 1–2 Klicks auf. Ist der Sag dabei schon an der Grenze: weichere Feder.' });
    if (s.avgP > 0.42) tips.push({ lvl: 'warn', ch: key, t: `${N}: sitzt tief im Federweg (Ø ${P(s.avgP)})`, d: 'Ein hoher Durchschnitt kostet Reserve und Geometrie (Lenkwinkel, Tretlager).', a: isFork ? 'LSC 1–2 Klicks zu oder 3–5 psi mehr.' : 'LSC 1–2 Klicks zu. Bleibt es so: härtere Feder.' });
    else if (s.avgP < 0.15 && s.dur > 20) tips.push({ lvl: 'warn', ch: key, t: `${N}: arbeitet kaum (Ø ${P(s.avgP)})`, d: 'Das Fahrwerk bleibt im oberen Bereich. Das kostet Grip und Komfort.', a: isFork ? 'LSC 1–2 Klicks auf oder 3 psi weniger.' : 'LSC 1–2 Klicks auf.' });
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
    if (gap < 0.5 && s1 > s0 + 0.01) { if (!run) base = s0; run++; if (run >= 3 && s1 - base >= 0.12) { res.packdown.push(t[C[k].a]); run = 0; } }
    else run = 0;
  }
  // Pogo: nach einem großen Druckhub schießt der Zughub schnell deutlich über die Sag-Lage hinaus
  let ref = ch.sag; if (ref == null) { let sm = 0; for (let i = i0; i < i1; i++) sm += ch.mm[i]; ref = sm / Math.max(1, i1 - i0) / hub; }
  for (let k = 0; k + 1 < st.length; k++) {
    const c1 = st[k], r1 = st[k + 1];
    if (c1.d !== 1 || r1.d !== -1 || c1.len < 0.3 * hub) continue;
    const sP = ch.mm[c1.a] / hub, eP = ch.mm[r1.b] / hub;
    if (eP < ref - 0.08 && r1.vavg > 1.3 * c1.vavg) res.pogo.push(t[r1.a]);
  }
  // Wippen beim Treten (nur Hinterbau): viele kleine, gleichmäßige Hübe ohne größere Schläge
  if (isRear) {
    const sm = segment(ch.mm, ch.v, i0, i1, rate, 3, 0).filter(q => q.d === 1);
    const win = 4 * rate, stp = 2 * rate; let hit = 0, tot = 0;
    for (let w0 = i0; w0 + win <= i1; w0 += stp) {
      tot++;
      const inW = sm.filter(q => q.a >= w0 && q.a < w0 + win);
      if (inW.length < 5 || inW.some(q => q.len > 25 || q.vmax > 400)) continue;
      const iv = inW.slice(1).map((q, j) => (q.a - inW[j].a) / rate).sort((a, b) => a - b), med = iv[iv.length >> 1];
      if (med >= 0.25 && med <= 1.0) hit++;
    }
    res.bob = tot ? hit / tot : 0;
  }
  return res;
}

function extras(run, sel, cfg, cols = 120, rows = 20) {
  const i0 = idxAt(run.t, sel[0]), i1 = Math.min(run.t.length, Math.max(i0 + run.rate, idxAt(run.t, sel[1]) + 1));
  const out = { heat: {}, balance: null };
  for (const key of ['rear', 'front']) {
    const ch = run.ch[key]; if (!ch) continue;
    const m = new Float32Array(cols * rows), tot = new Float32Array(cols), n = i1 - i0;
    for (let i = i0; i < i1; i++) {
      const col = Math.min(cols - 1, Math.floor((i - i0) / n * cols));
      const row = Math.min(rows - 1, Math.max(0, Math.floor(ch.mm[i] / ch.hub * rows)));
      m[col * rows + row]++; tot[col]++;
    }
    for (let c2 = 0; c2 < cols; c2++) if (tot[c2]) for (let r = 0; r < rows; r++) m[c2 * rows + r] /= tot[c2];
    out.heat[key] = { cols, rows, m, t0: run.t[i0], t1: run.t[i1 - 1] };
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
  const fmt = x => (Math.round(x * 10) / 10).toString().replace('.', ',');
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
    const okSag = s.sag == null ? true : (s.sag >= tgt[0] / 100 - 0.005 && s.sag <= tgt[1] / 100 + 0.005);
    // ---- Gauges (Ist / Soll) ----
    if (s.sag != null) gauges.push({ ch: key, label: `${N}: Stand-Sag`, ist: P(s.sag), soll: `${tgt[0]}–${tgt[1]} %`, ok: okSag });
    gauges.push({ ch: key, label: `${N}: max. Federweg`, ist: P(s.maxP), soll: '85–100 %', ok: s.maxP >= 0.78 || s.dur <= 20 });
    gauges.push({ ch: key, label: `${N}: Durchschläge`, ist: String(s.bottoms), soll: '0–2', ok: !(s.bottoms >= 3 || s.deepP > 0.03) });
    gauges.push({ ch: key, label: `${N}: Ø Federweg`, ist: P(s.avgP), soll: '15–42 %', ok: s.avgP <= 0.42 && (s.avgP >= 0.15 || s.dur <= 20) });
    if (s.comp.avg > 0 && s.reb.avg > 0) { const q = s.reb.avg / s.comp.avg; gauges.push({ ch: key, label: `${N}: Zug zu Druck`, ist: q.toFixed(2).replace('.', ','), soll: '0,65–1,35', ok: q >= 0.65 && q <= 1.35 }); }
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
        sag.push({ ch: key, id, label: `${N} Luftdruck`, now: isNaN(now) ? null : now, to, delta: to === null ? null : to - now, unit: 'psi', rel: `ca. ${Math.round(Math.abs(to !== null ? to / now - 1 : f - 1) * 100)} % ${dir} Druck`, why: `Sag ${P(s.sag)}, Ziel ${tgt[0]}–${tgt[1]} %. ${r > 1 ? 'Das Fahrwerk hängt zu tief.' : 'Das Fahrwerk steht zu hoch und spricht schlechter an.'}`, prio: 1 });
      } else {
        const id = 'r_spring', now = num(setup[id]);
        used.add(id);
        let kNew = isNaN(now) ? null : Math.round(now * r / 25) * 25;
        if (kNew !== null) kNew = Math.min(now + 75, Math.max(now - 75, kNew));
        if (kNew !== null && kNew !== now) sag.push({ ch: key, id, label: 'Dämpfer Feder', now, to: kNew, delta: kNew - now, unit: 'lb', rel: `${r > 1 ? 'härtere' : 'weichere'} Feder`, why: `Sag ${P(s.sag)}, Ziel ${tgt[0]}–${tgt[1]} %. Rechnung: Federrate × Ist-Sag ÷ Ziel-Sag, auf 25 lb gerundet.`, prio: 1 });
        else {
          const pre = num(setup.r_pre), d = r > 1 ? 0.5 : -0.5;
          used.add('r_pre');
          sag.push({ ch: key, id: 'r_pre', label: 'Dämpfer Vorspannung', now: isNaN(pre) ? null : pre, to: isNaN(pre) ? null : clamp0(pre + d), delta: d, unit: 'Umdr.', rel: `${Math.abs(d)} Umdrehung ${d > 0 ? 'mehr' : 'weniger'}`, why: `Sag ${P(s.sag)}, Ziel ${tgt[0]}–${tgt[1]} %. Der Rest ist so klein, dass eine neue Feder nicht nötig ist. Mehr als 1 Umdrehung ist keine Lösung.`, prio: 1 });
        }
      }
    }
    // ---- 2) Durchschläge / Federwegnutzung / Mittelwert ----
    const bo = s.bottoms >= 3 || s.deepP > 0.03;
    if (bo) {
      if (s.comp.hsShare > 0.35) { click(key, 'hsc', -2, `${s.bottoms}× Durchschlag bei vielen schnellen Druckbewegungen: harte Schläge.`, 2, damp); if (isFork && okSag) { const id = 'f_tok', now = num(setup[id]); used.add(id); damp.push({ ch: key, id, label: 'Gabel Tokens', now: isNaN(now) ? null : now, to: isNaN(now) ? null : now + 1, delta: 1, unit: '', rel: '1 Token mehr', why: 'Mehr Endprogression. Nur wenn der HSC-Schritt nicht reicht.', prio: 4 }); } }
      else click(key, 'lsc', -2, `${s.bottoms}× Durchschlag bei eher langsamen Bewegungen: das Fahrwerk sackt durch.`, 2, damp);
    } else if (s.maxP < 0.78 && s.dur > 20) {
      click(key, 'hsc', +2, `Nur ${P(s.maxP)} Federweg genutzt. Die Druckstufe hält zu stark gegen.`, 3, damp);
      if (isFork && okSag) { const tk = num(setup.f_tok); if (!isNaN(tk) && tk > 0) { used.add('f_tok'); damp.push({ ch: key, id: 'f_tok', label: 'Gabel Tokens', now: tk, to: tk - 1, delta: -1, unit: '', rel: '1 Token weniger', why: 'Weniger Endprogression, falls HSC allein nicht reicht.', prio: 4 }); } }
    }
    if (s.avgP > 0.42) click(key, 'lsc', -1, `Ø ${P(s.avgP)} Federweg: das Fahrwerk sitzt tief und verliert Reserve.`, 3, damp);
    else if (s.avgP < 0.15 && s.dur > 20) click(key, 'lsc', +1, `Ø ${P(s.avgP)} Federweg: das Fahrwerk arbeitet kaum.`, 3, damp);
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
    const fr = f.reb.avg / f.hub, rr = r.reb.avg / r.hub;
    if (fr > 0 && rr > 0) {
      gauges.push({ ch: 'both', label: 'Zugstufen-Balance (auf Federweg bezogen)', ist: Math.round(fr / rr * 100) + ' %', soll: '80–120 %', ok: Math.abs(fr / rr - 1) <= 0.2 });
      if (Math.abs(fr / rr - 1) > 0.2) click(fr > rr ? 'front' : 'rear', 'lsr', -1, `${fr > rr ? 'Gabel' : 'Dämpfer'} federt im Verhältnis zum Federweg schneller aus als die andere Seite.`, 3, damp);
    }
  }
  const bl = ex?.balance?.comp;
  if (bl && bl.r2 >= 0.15 && bl.a > 0 && f && r && f.calibrated && r.calibrated) {
    gauges.push({ ch: 'both', label: 'Balance-Steigung bei Druck (Gabel je Heck)', ist: bl.a.toFixed(2).replace('.', ','), soll: '0,90–1,10', ok: bl.a >= 0.9 && bl.a <= 1.1 });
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
  const t = new Float64Array(n);
  for (let i = 0; i < n; i++) t[i] = i / rate + R() * 2e-5;
  // Fahrt: Geschwindigkeit mit Bremsungen vor Sprüngen, Radsensor (1 Magnet, 2,3 m), Beschleunigung aus dem Hinterbau, GPS-Spur mit 5 Hz
  const vel = new Float64Array(n), circ = 2.3, wheel = new Uint32Array(n), ax = new Float32Array(n), ay = new Float32Array(n), az = new Float32Array(n);
  let x = 0, wAcc = 0, lastV = 0;
  for (let i = 0; i < n; i++) {
    const s = i / rate;
    let v = s < 3 ? s * 2.4 : 7.5 + 2.5 * Math.sin(s / 9) + 1.2 * Math.sin(s / 2.3);
    for (const j of jumps) { const d = j - s; if (d > 0 && d < 2.5) v -= 4.5 * Math.sin(Math.PI * (2.5 - d) / 2.5) * (d > 1.2 ? 1 : d / 1.2); }
    if (s > dur - 4) v *= Math.max(0, (dur - s) / 4);
    v = Math.max(0, v); vel[i] = v; x += v / rate;
    wAcc = Math.floor(x / circ); wheel[i] = wAcc;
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
  return { rate, mask: 0x1F, ver: 2, t, raw: { rear: toRaw(rearMm, DEMO_CAL.rear), front: toRaw(frontMm, DEMO_CAL.front) }, gaps: 0, imu: { ax, ay, az }, wheel, gps, pins: [{ t: 5, n: 1 }, { t: dur - 5, n: 2 }] };
}
// ===== Ende Analyse-Kern =====
