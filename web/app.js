{
const $ = s => document.querySelector(s);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const P = x => x == null || !isFinite(x) ? '–' : Math.round(x * 100) + ' %';
const KEYS = ['front', 'rear'], NAME = { front: 'Gabel', rear: 'Dämpfer' };
const LS = { cfg: 'fwt.v1.cfg', runs: 'fwt.v1.runs', setup: 'fwt.v1.lastsetup' };
const lsGet = (k, d) => { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch (e) { return d; } };
const lsSet = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} };

const DEF = { hs: 200, minLen: 10, minDur: 20, wheel: { circ: 2300, magnets: 1 }, front: { hub: 180, sag: [15, 20], cal: null }, rear: { hub: 160, stroke: 65, prog: 20, sag: [25, 32], spring: 'coil', cal: null } };
let cfg = Object.assign(structuredClone(DEF), lsGet(LS.cfg, {}));
let runs = [], cur = null, sel = [0, 1], stats = null, history = lsGet(LS.runs, []), cmpKey = 'rear', picks = [];

const FORK = [['f_psi', 'Luftdruck', 'psi'], ['f_tok', 'Tokens', ''], ['f_hsc', 'HSC', 'Klicks'], ['f_lsc', 'LSC', 'Klicks'], ['f_hsr', 'HSR', 'Klicks'], ['f_lsr', 'LSR', 'Klicks']];
const SHOCK = [['r_spring', 'Feder / Druck', 'lb oder psi'], ['r_pre', 'Vorspannung', 'Umdr.'], ['r_hsc', 'HSC', 'Klicks'], ['r_lsc', 'LSC', 'Klicks'], ['r_hsr', 'HSR', 'Klicks'], ['r_lsr', 'LSR', 'Klicks']];
const field = ([id, l, u]) => `<label>${l}${u ? ' <span class="small">(' + u + ')</span>' : ''}<input id="${id}" inputmode="decimal"></label>`;
$('#fsF').insertAdjacentHTML('beforeend', FORK.map(field).join(''));
$('#fsR').insertAdjacentHTML('beforeend', SHOCK.map(field).join(''));
const last = lsGet(LS.setup, {});
for (const [id] of [...FORK, ...SHOCK]) $('#' + id).value = last[id] ?? '';

const col = v => getComputedStyle(document.documentElement).getPropertyValue(v).trim() || '#888';
function themeCol(name) { const el = document.createElement('i'); el.style.color = `var(${name})`; document.body.appendChild(el); const c = getComputedStyle(el).color; el.remove(); return c; }
let C = {};
const readColors = () => { C = { bl: themeCol('--bl'), or: themeCol('--or'), ink: themeCol('--ink'), mut: themeCol('--mut'), line: themeCol('--line'), card: themeCol('--card'), ok: themeCol('--ok'), bad: themeCol('--bad') }; };

function sizeCanvas(cv) {
  const r = cv.getBoundingClientRect(), d = window.devicePixelRatio || 1;
  const w = Math.max(10, Math.round(r.width)), h = Math.max(10, Math.round(r.height));
  if (cv.width !== w * d || cv.height !== h * d) { cv.width = w * d; cv.height = h * d; }
  const g = cv.getContext('2d'); g.setTransform(d, 0, 0, d, 0, 0); g.clearRect(0, 0, w, h);
  return { g, w, h };
}
const alpha = (c, a) => c.replace(/^rgb\(([^)]+)\)$/, `rgba($1,${a})`);

// ---------- Konfiguration ----------
const calText = pts => (pts || []).map(p => p.map(x => String(x).replace('.', ',')).join('; ')).join('\n');
// Eine Zeile „Wert; Wert“. Getrennt wird an Semikolon oder Tab, sonst an Leerzeichen, erst zuletzt am Komma: „15,5; 42“ und „15,5 42“ sind 15,5 und 42
const calZeile = l => { l = l.trim(); let t = l.split(/[;\t]+/); if (t.length < 2) t = l.split(/,?\s+/); if (t.length < 2) { t = l.split(','); if (t.length === 4) t = [t[0] + ',' + t[1], t[2] + ',' + t[3]]; else if (t.length !== 2) return []; } return t.filter(x => x.trim()).map(x => parseFloat(x.trim().replace(',', '.'))); };
const calParse = s => { const pts = s.split(/\n/).map(calZeile).filter(p => p.length >= 2 && isFinite(p[0]) && isFinite(p[1])).map(p => [p[0], p[1]]); return pts.length >= 2 ? pts : null; };
function curveInfo() {
  const S = parseFloat($('#c_stroke').value) || 65, cu = rearCurve(calParse($('#c_rcurve').value), S), hub = parseFloat($('#c_rhub').value) || 160, el = $('#curveinfo'), z = x => x.toFixed(1).replace('.', ',');
  el.style.color = '';
  if (!cu.fwd) { const txt = $('#c_rcurve').value.trim(); el.textContent = txt ? (cu.err || 'Mindestens 3 Punkte eintragen.') + ' Bis dahin rechnet die Seite mit der Progression.' : ''; if (txt) el.style.color = 'var(--warn)'; return; }
  const w = cu.fwd(S);
  el.textContent = `Kurve gilt. Übersetzung ${z(cu.first)} am Anfang, ${z(cu.last)} am Ende (${Math.round((1 - cu.last / cu.first) * 100)} % Progression). Voller Hub ergibt ${Math.round(w)} mm Radweg` + (Math.abs(w - hub) > hub * 0.05 ? `, eingetragen sind ${Math.round(hub)} mm. Prüf Messung, Hub und Federweg.` : '.') + (cu.off > 2.5 ? ` Der Punkt bei ${z(cu.bad[0])} mm Hub liegt ${z(cu.off)} mm neben der Kurve, miss ihn nach.` : '') + (cu.max < S * 0.7 ? ' Der tiefste Punkt liegt weit vor dem Hubende, miss möglichst noch einen tieferen.' : '');
  if (cu.off > 2.5 || Math.abs(w - hub) > hub * 0.05) el.style.color = 'var(--warn)';
}
for (const id of ['#c_rcurve', '#c_stroke', '#c_rhub']) $(id).addEventListener('input', curveInfo);
function fillCfg() {
  $('#c_fhub').value = cfg.front.hub; $('#c_rhub').value = cfg.rear.hub; $('#c_stroke').value = cfg.rear.stroke ?? 65; $('#c_prog').value = cfg.rear.prog ?? 20;
  $('#c_fs0').value = cfg.front.sag[0]; $('#c_fs1').value = cfg.front.sag[1];
  $('#c_rs0').value = cfg.rear.sag[0]; $('#c_rs1').value = cfg.rear.sag[1];
  $('#c_spring').value = cfg.rear.spring; $('#c_hs').value = cfg.hs; $('#c_minlen').value = cfg.minLen ?? 10; $('#c_mindur').value = cfg.minDur ?? 20; $('#c_circ').value = cfg.wheel?.circ ?? 2300; $('#c_mag').value = cfg.wheel?.magnets ?? 1;
  $('#c_fcal').value = calText(cfg.front.cal); $('#c_rcal').value = calText(cfg.rear.cal); $('#c_rcurve').value = calText(cfg.rear.curve); curveInfo();
}
fillCfg();
$('#cf').addEventListener('submit', e => {
  e.preventDefault();
  const num = (id, d) => { const v = parseFloat($(id).value); return isFinite(v) && v > 0 ? v : d; };
  cfg = { hs: num('#c_hs', 200), minLen: num('#c_minlen', 10), minDur: num('#c_mindur', 20), wheel: { circ: num('#c_circ', 2300), magnets: Math.max(1, Math.round(num('#c_mag', 1))) },
    front: { hub: num('#c_fhub', 180), sag: [num('#c_fs0', 15), num('#c_fs1', 20)], cal: calParse($('#c_fcal').value) },
    rear: { hub: num('#c_rhub', 160), sag: [num('#c_rs0', 25), num('#c_rs1', 32)], spring: $('#c_spring').value, stroke: num('#c_stroke', 65), prog: Math.max(0, Math.min(60, isFinite(parseFloat($('#c_prog').value)) ? parseFloat($('#c_prog').value) : 20)), cal: calParse($('#c_rcal').value), curve: calParse($('#c_rcurve').value) } };
  lsSet(LS.cfg, cfg);
  const curName = cur?.name;
  runs = runs.map(rebuild);
  cur = runs.find(r => r.name === curName) || runs[0] || null;
  fillCfg(); $('#cfok').textContent = 'Übernommen'; setTimeout(() => $('#cfok').textContent = '', 2500);
  refresh();
});

// ---------- Läufe laden ----------
function rebuild(r) {
  const n = processRun(r.parsed, cfg, r.name, r.demo ? { demo: 1, cal: DEMO_CAL } : {});
  n.parsed = r.parsed; return n;
}
function addRun(parsed, name, demo) {
  const r = processRun(parsed, cfg, name, demo ? { demo: 1, cal: DEMO_CAL } : {});
  r.parsed = parsed;
  runs = runs.filter(x => x.name !== name && (demo || !x.demo)).concat(r);
  select(r);
}
const alles = r => [r.t.t0, r.t.ende];
function select(r) {
  cur = r;
  sel = alles(r);
  $('#runs').innerHTML = runs.map((x, i) => `<button data-i="${i}" aria-pressed="${x === cur}">${esc(x.name)}</button>`).join('');
  refresh();
}
$('#runs').addEventListener('click', e => { const b = e.target.closest('button'); if (b) select(runs[+b.dataset.i]); });
$('#demo').addEventListener('click', () => addRun(makeDemo(Math.floor(Math.random() * 1e6)), 'Demo-Lauf', true));
async function loadFiles(files) {
  const schief = []; let gut = 0;
  for (const f of files) {
    status(`${f.name} wird ausgewertet …`); await new Promise(r => setTimeout(r, 30));   // kurz zeichnen lassen, eine Stunde Aufnahme rechnet am Handy ein paar Sekunden
    try { if (!f.size) throw new Error('Die Datei ist leer'); addRun(parseBin(await f.arrayBuffer()), f.name, false); gut++; }
    catch (err) { schief.push(`${f.name}: ${err.message}`); }
  }
  status(schief.join(' · '), schief.length > 0);
  if (schief.length) $('#msg').scrollIntoView({ block: 'center' }); else if (gut) $('#verlauf').scrollIntoView();
}
$('#file').addEventListener('change', e => { loadFiles([...e.target.files]); e.target.value = ''; });
let dragN = 0;
addEventListener('dragenter', e => { e.preventDefault(); dragN++; document.body.classList.add('dragging'); });
addEventListener('dragleave', () => { if (--dragN <= 0) { dragN = 0; document.body.classList.remove('dragging'); } });
addEventListener('dragover', e => e.preventDefault());
addEventListener('drop', e => { e.preventDefault(); dragN = 0; document.body.classList.remove('dragging'); loadFiles([...e.dataTransfer.files]); });

// ---------- Zeitverlauf ----------
const tl = $('#tl'), tlo = $('#tlo'), ov = $('#ov');
const PAD = { l: 42, r: 8, t: 10, b: 24 };
function drawSeries(g, x0, y0, w, h, a, b, dense) {
  for (const key of KEYS) {
    const ch = cur.ch[key]; if (!ch) continue;
    const t = cur.t, i0 = idxAt(t, a), i1 = Math.min(t.length - 1, idxAt(t, b) + 1);
    const span = b - a, per = (i1 - i0) / w;
    g.strokeStyle = key === 'front' ? C.bl : C.or; 
    // weit herausgezoomt dünner (viele Ausschläge nebeneinander), hineingezoomt kräftig
    g.lineWidth = dense ? Math.max(1.6, Math.min(2.6, 3.4 - 0.45 * Math.log10(Math.max(1, per * 6)))) : 1.4; g.lineJoin = g.lineCap = 'round';
    g.beginPath();
    const Y = mm => y0 + h - Math.max(0, Math.min(1.05, mm / ch.hub)) * h / 1.05;
    if (per <= 2) {
      for (let i = i0; i <= i1; i++) { const x = x0 + (t.von(i) - a) / span * w, y = Y(ch.mm[i]); i === i0 ? g.moveTo(x, y) : g.lineTo(x, y); }
    } else {
      // Durchgehende Linie: je halbem Bildpunkt Anfang, Tiefst-, Höchst- und Endwert. Einzelne Striche von Tiefst- bis Höchstwert
      // wären bei ruhigem Verlauf null Pixel hoch und damit unsichtbar.
      const n = Math.max(1, Math.min(Math.ceil(w * 2), i1 - i0));
      for (let k = 0; k < n; k++) {
        const s = i0 + Math.floor(k * (i1 - i0) / n), e = Math.max(s, Math.min(i1, i0 + Math.floor((k + 1) * (i1 - i0) / n) - 1));
        const [lo, hi] = spanne(ch, s, e + 1), x = x0 + (k + 0.5) / n * w, A = ch.mm[s], B = ch.mm[e];
        k ? g.lineTo(x, Y(A)) : g.moveTo(x, Y(A));
        if (Math.abs(Y(lo) - Y(hi)) > 0.5) { if (A <= B) { g.lineTo(x, Y(lo)); g.lineTo(x, Y(hi)); } else { g.lineTo(x, Y(hi)); g.lineTo(x, Y(lo)); } g.lineTo(x, Y(B)); }
      }
    }
    g.stroke();
  }
}
function drawTL() {
  const { g, w, h } = sizeCanvas(tl);
  if (!cur) return;
  const pw = w - PAD.l - PAD.r, ph = h - PAD.t - PAD.b;
  g.font = '12px Barlow, sans-serif'; g.fillStyle = C.mut; g.strokeStyle = C.line; g.lineWidth = 1;
  for (const p of [0, 25, 50, 75, 100]) {
    const y = PAD.t + ph - p / 105 * ph;
    g.beginPath(); g.moveTo(PAD.l, y + 0.5); g.lineTo(w - PAD.r, y + 0.5); g.stroke();
    g.textAlign = 'right'; g.textBaseline = 'middle'; g.fillText(p + ' %', PAD.l - 6, y);
  }
  const span = sel[1] - sel[0], step = niceStep(span / Math.max(2, pw / 90));
  g.textAlign = 'center'; g.textBaseline = 'top';
  for (let s = Math.ceil(sel[0] / step) * step; s <= sel[1]; s += step) g.fillText(fmtT(s, step), PAD.l + (s - sel[0]) / span * pw, h - PAD.b + 6);
  g.save(); g.beginPath(); g.rect(PAD.l, PAD.t - 2, pw, ph + 4); g.clip();
  drawSeries(g, PAD.l, PAD.t, pw, ph, sel[0], sel[1], true);
  const sp = cur.ride?.sp;
  if (sp) {
    let vm = 1; for (let j = 0; j < sp.v.length; j++) if (sp.v[j] > vm) vm = sp.v[j];
    const a = idxAt(sp.t, sel[0]), b = Math.min(sp.t.length - 1, idxAt(sp.t, sel[1]) + 1), span = sel[1] - sel[0];
    g.strokeStyle = alpha(C.ok, 0.7); g.lineWidth = 1.3; g.beginPath();
    for (let j = a; j <= b; j++) { const x = PAD.l + (sp.t[j] - sel[0]) / span * pw, y = PAD.t + ph - sp.v[j] / vm * ph * 0.95; j === a ? g.moveTo(x, y) : g.lineTo(x, y); }
    g.stroke();
    $('#legv').lastChild.textContent = `Tempo, max. ${Math.round(vm * 3.6)} km/h`;
  }
  for (const q of cur.ride?.pins || []) {
    if (q.t < sel[0] || q.t > sel[1]) continue;
    const x = PAD.l + (q.t - sel[0]) / (sel[1] - sel[0]) * pw;
    g.strokeStyle = C.ink; g.setLineDash([4, 3]); g.lineWidth = 1; g.beginPath(); g.moveTo(x + .5, PAD.t); g.lineTo(x + .5, PAD.t + ph); g.stroke(); g.setLineDash([]);
    const rechts = x > w - 60; g.fillStyle = C.ink; g.textAlign = rechts ? 'right' : 'left'; g.textBaseline = 'top'; g.fillText('Pin ' + q.n, x + (rechts ? -4 : 4), PAD.t + 2);
  }
  g.restore();
}
const niceStep = x => { const p = 10 ** Math.floor(Math.log10(x)), m = x / p; return (m < 1.5 ? 1 : m < 3.5 ? 2 : m < 7.5 ? 5 : 10) * p; };
// Zeiten: kurze Aufnahmen in Sekunden, ab drei Minuten als 12:34
const uhr = (s, nk = 0) => { const f = 10 ** nk, x = Math.max(0, Math.round(s * f)), m = Math.floor(x / 60 / f); return m + ':' + ((x - m * 60 * f) / f).toFixed(nk).replace('.', ',').padStart(nk ? 3 + nk : 2, '0'); };
const lang = () => cur && cur.t.ende - cur.t.t0 > 180;
const zeit = (s, nk = 1) => lang() ? uhr(s, nk) : KOMMA(s, nk) + ' s';
const fmtT = (s, st) => zeit(s, st < 1 ? 1 : 0);
function drawOV() {
  const { g, w, h } = sizeCanvas(ov);
  if (!cur) return;
  g.fillStyle = C.card; g.fillRect(0, 0, w, h);
  const [T0, T1] = alles(cur);
  drawSeries(g, 0, 4, w, h - 8, T0, T1, false);
  const xa = (sel[0] - T0) / (T1 - T0) * w, xb = (sel[1] - T0) / (T1 - T0) * w;
  g.fillStyle = alpha(C.ink, 0.12); g.fillRect(0, 0, xa, h); g.fillRect(xb, 0, w - xb, h);
  g.strokeStyle = C.ink; g.lineWidth = 2; g.strokeRect(xa + 1, 1, Math.max(2, xb - xa - 2), h - 2);
}
function overlay(x, x2) {
  const { g, w, h } = sizeCanvas(tlo);
  if (!cur || x == null) return;
  if (x2 != null) { g.fillStyle = alpha(C.or, 0.18); g.fillRect(Math.min(x, x2), PAD.t, Math.abs(x2 - x), h - PAD.t - PAD.b); }
  g.strokeStyle = C.ink; g.lineWidth = 1; g.beginPath(); g.moveTo(x + 0.5, PAD.t); g.lineTo(x + 0.5, h - PAD.b); g.stroke();
}
const xToT = x => { const pw = tl.getBoundingClientRect().width - PAD.l - PAD.r; return sel[0] + Math.max(0, Math.min(1, (x - PAD.l) / pw)) * (sel[1] - sel[0]); };
function readout(x) {
  if (!cur) return;
  const t = xToT(x), i = idxAt(cur.t, t);
  const parts = KEYS.filter(k => cur.ch[k]).map(k => { const c = cur.ch[k]; return `<span class="${k === 'front' ? 'vo' : 'hi'}">${NAME[k]} ${Math.round(c.mm[i])} mm (${P(c.mm[i] / c.hub)}) · ${Math.round(c.v[i])} mm/s</span>`; });
  $('#read').innerHTML = `${zeit(t, 2)} · ${parts.join(' · ')}`;
}
let dragX = null;
tlo.addEventListener('pointerdown', e => { if (!cur) return; dragX = e.offsetX; tlo.setPointerCapture(e.pointerId); });
tlo.addEventListener('pointermove', e => { if (!cur) return; readout(e.offsetX); overlay(e.offsetX, dragX); });
tlo.addEventListener('pointerup', e => {
  if (dragX != null && Math.abs(e.offsetX - dragX) > 8) {
    const a = xToT(Math.min(dragX, e.offsetX)), b = xToT(Math.max(dragX, e.offsetX));
    if (b - a > 1) { sel = [a, b]; refresh(); }
  }
  dragX = null; overlay(e.offsetX);
});
tlo.addEventListener('pointerleave', () => { if (dragX == null) overlay(null); });
tlo.addEventListener('pointercancel', () => { dragX = null; overlay(null); });
tlo.addEventListener('dblclick', () => { if (cur) { sel = alles(cur); refresh(); } });
let ovDrag = null;
const ovT = e => { const r = ov.getBoundingClientRect(), [T0, T1] = alles(cur); return T0 + Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (T1 - T0); };
ov.addEventListener('pointerdown', e => { if (!cur) return; ovDrag = ovT(e); ov.setPointerCapture(e.pointerId); });
ov.addEventListener('pointermove', e => { if (ovDrag == null) return; const t = ovT(e); if (Math.abs(t - ovDrag) > 1) { sel = [Math.min(t, ovDrag), Math.max(t, ovDrag)]; drawTL(); drawOV(); } });
ov.addEventListener('pointerup', () => { if (ovDrag != null) { ovDrag = null; refresh(); } });
$('#all').addEventListener('click', () => { if (cur) { sel = alles(cur); refresh(); } });
$('#trim').addEventListener('click', () => {
  if (!cur) return;
  const t = cur.t, n = t.length, w = cur.rate;
  const moving = i => KEYS.some(k => cur.ch[k] && Math.abs(cur.ch[k].v[i]) > 60);
  let a = 0, b = n - 1;
  for (let i = 0; i < n; i += w / 10) if (moving(i | 0)) { a = Math.max(0, (i | 0) - w); break; }
  for (let i = n - 1; i > 0; i -= w / 10) if (moving(i | 0)) { b = Math.min(n - 1, (i | 0) + w); break; }
  if (b - a > 2 * w) { sel = [t.von(a), t.von(b)]; refresh(); }
});

// ---------- Kennzahlen ----------
function renderFigs() {
  $('#figs').innerHTML = KEYS.filter(k => stats[k]).map(k => {
    const s = stats[k], c = k === 'front' ? 'var(--bl)' : 'var(--or)', tgt = cfg[k].sag;
    const n = [[P(s.maxP), 'max. Federweg'], [P(s.avgP), 'Ø Federweg'], [P(s.p95P), '95 %-Wert'], ...(k === 'rear' && s.shaftMax != null ? [[s.shaftMax.toFixed(1).replace('.', ','), 'mm Dämpferhub max.']] : []), [s.calibrated ? s.bottoms : '–', 'Durchschläge'], [s.calibrated ? P(s.sag) : '–', `Stand-Sag (Ziel ${tgt[0]}–${tgt[1]} %)`], [s.jumps + (s.landAvg && s.calibrated ? ` <small style="font-size:16px">· ${P(s.landAvg)}</small>` : ''), 'Sprünge · Ø Landung']];
    return `<div class="fig"><h3 style="color:${c}">${NAME[k]}${s.calibrated ? '' : ' <span class="mut small">· unkalibriert</span>'}</h3>
      <div class="nums">${n.map(([v, l]) => `<div><b>${v}</b><span>${l}</span></div>`).join('')}</div>
      <div class="bar" title="Ø und max. Federweg"><i style="width:${Math.min(100, s.maxP * 100)}%;background:${c};opacity:.35"></i><i style="width:${Math.min(100, s.avgP * 100)}%;background:${c}"></i><em style="left:calc(${tgt[0]}% - 1px)"></em><em style="left:calc(${tgt[1]}% - 1px)"></em></div>
      <div class="mut small" style="margin-top:6px">Balken: Ø (voll) und Maximum (hell), Striche: Sag-Ziel</div></div>`;
  }).join('');
}
function renderIdeal() {
  const box = $('#idealbox');
  if (!stats) return;
  const setup = {}; for (const [id] of [...FORK, ...SHOCK]) setup[id] = $('#' + id).value.trim();
  const pl = plan(stats, cfg, setup, exs);
  const val = x => String(Math.round(x * 10) / 10).replace('.', ',');
  const item = it => {
    const cls = it.ch === 'front' ? 'F' : 'R';
    const chg = it.to !== null && it.now !== null
      ? `<span>${esc(val(it.now))}</span><span class="ar">→</span><span class="${it.ch === 'front' ? 'vo' : 'hi'}">${esc(val(it.to))}</span>${it.unit ? `<small>${esc(it.unit)}</small>` : ''}`
      : `<span>${esc(it.rel)}</span>`, nurText = it.to === null || it.now === null;
    const hint = it.to === null || it.now === null ? ' Aktuellen Wert oben eintragen, dann steht hier der Zielwert.' : '';
    return `<li class="${cls}"><div><div class="nm">${esc(it.label)}</div></div><div class="chg${nurText ? ' txt' : ''}">${chg}</div><p class="why">${nurText ? '' : esc(it.rel) + '. '}${esc(it.why)}${esc(hint)}</p></li>`;
  };
  const list = a => `<ul class="stp">${a.map(item).join('')}</ul>`;
  const total = pl.gauges.length, good = total - pl.open;
  let steps;
  if (pl.sagFirst) {
    steps = `<div class="pan"><h3>Schritt 1: Sag einstellen</h3><p class="sub">Erst Feder oder Luftdruck, weil ein falscher Sag alle anderen Werte verfälscht. Danach neuen Lauf aufnehmen.</p>${list(pl.sag)}</div>`
      + (pl.damp.length ? `<div class="pan later" style="margin-top:16px"><h3>Danach, mit dem neuen Lauf</h3><p class="sub">Noch nicht anfassen. Diese Punkte zeigen sich nach dem Sag-Schritt noch einmal neu.</p>${list(pl.damp.slice(0, 4))}</div>` : '');
  } else if (pl.damp.length) {
    const now = pl.damp.filter(x => x.prio <= 3).slice(0, 3), rest = pl.damp.filter(x => !now.includes(x));
    steps = `<div class="pan"><h3>Das als Nächstes ändern</h3><p class="sub">Sag passt. Ändere ${now.length === 1 ? 'diese Einstellung' : 'diese ' + now.length + ' Einstellungen'}, fahr dieselbe Strecke nochmal und vergleiche. Klicks von ganz zu gezählt.</p>${list(now)}</div>`
      + (rest.length ? `<div class="pan later" style="margin-top:16px"><h3>Falls es danach nicht reicht</h3>${list(rest)}</div>` : '');
  } else {
    steps = `<div class="pan"><h3>Im Zielbereich</h3><p class="ok-big">Alle Messwerte dieses Abschnitts liegen in den Richtwerten.</p><p class="sub" style="margin-top:8px">Feintuning nach Gefühl. Ändere dann immer nur eine Sache und vergleiche mit einem neuen Lauf.</p></div>`;
  }
  const gl = `<div class="pan"><h3>Ist und Soll</h3><div class="prog" aria-hidden="true"><i style="width:${Math.round(good / Math.max(1, total) * 100)}%"></i></div><p class="sub" style="margin-top:-6px">${good} von ${total} Werten im Ziel</p><ul class="gl">${pl.gauges.map(g => `<li class="${g.ok ? 'ok' : 'no'}"><i></i><span>${esc(g.label)}</span><b>${esc(g.ist)}</b><span class="so">Soll ${esc(g.soll)}</span></li>`).join('')}</ul></div>`;
  box.innerHTML = `<div>${steps}</div>${gl}`;
}
$('#sf').addEventListener('input', renderIdeal);

function renderTips() {
  $('#tips').innerHTML = advise(stats, cfg).map(t => `<div class="tip ${t.lvl}"><h3>${esc(t.t)}</h3><p>${esc(t.d)}</p>${t.a ? `<p class="act">→ ${esc(t.a)}</p>` : ''}</div>`).join('');
}

// ---------- Histogramme ----------
function hist(cv, series, kind) {
  const { g, w, h } = sizeCanvas(cv);
  const pl = 34, pb = 22, pt = 6, pw = w - pl - 6, ph = h - pb - pt;
  let lo = 0, hi = series[0]?.vals.length || 1;
  if (kind === 'v') { const m = VB / 2, half = Math.min(m, 30); lo = m - half; hi = m + half; }
  let max = 0;
  for (const s of series) for (let i = lo; i < hi; i++) max = Math.max(max, s.vals[i]);
  max = max || 1; const ys = niceStep(max / 3);
  g.font = '12px Barlow, sans-serif'; g.fillStyle = C.mut; g.strokeStyle = C.line; g.lineWidth = 1;
  for (let y = 0; y <= max + 1e-9; y += ys) { const yy = pt + ph - y / max * ph; g.beginPath(); g.moveTo(pl, yy + .5); g.lineTo(w - 6, yy + .5); g.stroke(); g.textAlign = 'right'; g.textBaseline = 'middle'; g.fillText(+y.toFixed(1) + '', pl - 5, yy); }
  const nb = hi - lo, bw = pw / nb;
  g.textAlign = 'center'; g.textBaseline = 'top';
  if (kind === 'v') {
    for (let mm = -3000; mm <= 3000; mm += 1000) g.fillText(mm === 0 ? '0' : (mm / 1000) + 'k', pl + ((mm / VW + VB / 2) - lo) / nb * pw, h - pb + 5);
    const zx = pl + (VB / 2 - lo) / nb * pw; g.strokeStyle = C.ink; g.beginPath(); g.moveTo(zx + .5, pt); g.lineTo(zx + .5, pt + ph); g.stroke();
    for (const sgn of [-1, 1]) { const x = pl + ((sgn * cfg.hs / VW + VB / 2) - lo) / nb * pw; g.setLineDash([3, 3]); g.strokeStyle = C.mut; g.beginPath(); g.moveTo(x + .5, pt); g.lineTo(x + .5, pt + ph); g.stroke(); g.setLineDash([]); }
  } else for (let p = 0; p <= 100; p += 25) g.fillText(p + ' %', pl + p / 100 * pw, h - pb + 5);
  for (const s of series) {
    g.beginPath(); g.moveTo(pl, pt + ph);
    for (let i = lo; i < hi; i++) { const y = pt + ph - s.vals[i] / max * ph, x = pl + (i - lo) * bw; g.lineTo(x, y); g.lineTo(x + bw, y); }
    g.lineTo(pl + pw, pt + ph); g.closePath();
    if (s.fill) { g.fillStyle = alpha(s.color, 0.28); g.fill(); }
    g.strokeStyle = s.color; g.lineWidth = s.fill ? 1.5 : 2; if (s.dash) g.setLineDash([5, 4]); g.stroke(); g.setLineDash([]);
  }
}
let exs = null, balMode = 'all';
function drawBalance() {
  const cv = $('#bal'); if (!cv) return;
  const { g, w, h } = sizeCanvas(cv);
  const b = exs?.balance;
  if (!b) { g.fillStyle = C.mut; g.font = '14px Barlow, sans-serif'; g.textAlign = 'center'; g.fillText('Dafür braucht es Gabel und Dämpfer in derselben Aufnahme.', w / 2, h / 2); $('#balnote').textContent = ''; return; }
  const pl = 52, pb = 40, pt = 8, pr = 12, pw = w - pl - pr, ph = h - pb - pt;
  const X = v => pl + v / 100 * pw, Y = v => pt + ph - v / 100 * ph;
  g.font = '12px Barlow, sans-serif'; g.fillStyle = C.mut; g.strokeStyle = C.line; g.lineWidth = 1;
  for (let v = 0; v <= 100; v += 25) {
    g.beginPath(); g.moveTo(pl, Y(v) + .5); g.lineTo(pl + pw, Y(v) + .5); g.stroke();
    g.beginPath(); g.moveTo(X(v) + .5, pt); g.lineTo(X(v) + .5, pt + ph); g.stroke();
    g.textAlign = 'right'; g.textBaseline = 'middle'; g.fillText(v + ' %', pl - 5, Y(v));
    g.textAlign = 'center'; g.textBaseline = 'top'; g.fillText(v + ' %', X(v), h - pb + 6);
  }
  g.textAlign = 'center'; g.textBaseline = 'alphabetic'; g.fillText('Federweg Dämpfer', pl + pw / 2, h - 4); g.save(); g.translate(11, pt + ph / 2); g.rotate(-Math.PI / 2); g.textAlign = 'center'; g.fillText('Federweg Gabel', 0, 0); g.restore();
  g.setLineDash([5, 4]); g.strokeStyle = C.mut; g.beginPath(); g.moveTo(X(0), Y(0)); g.lineTo(X(100), Y(100)); g.stroke(); g.setLineDash([]);
  const kind = { all: null, comp: 1, reb: 2 }[balMode];
  for (const q of b.pts) {
    if (kind !== null && q[2] !== kind) continue;
    g.fillStyle = alpha(q[2] === 1 ? C.or : q[2] === 2 ? C.bl : C.mut, 0.35);
    g.fillRect(X(q[0]) - 1.2, Y(q[1]) - 1.2, 2.4, 2.4);
  }
  const L = b[balMode];
  if (L) {
    const x0 = 0, x1 = 100, y0 = Math.max(0, Math.min(100, L.a * x0 + L.b)), y1 = Math.max(0, Math.min(100, L.a * x1 + L.b));
    g.strokeStyle = C.ink; g.lineWidth = 2.5; g.beginPath(); g.moveTo(X(x0), Y(y0)); g.lineTo(X(x1), Y(y1)); g.stroke(); g.lineWidth = 1;
  }
  const f = x => x ? x.a.toFixed(2).replace('.', ',') : '–';
  $('#balnote').textContent = `Steigung der Ausgleichsgeraden: Alles ${f(b.all)} · Druck ${f(b.comp)} · Zug ${f(b.reb)}. Gemeint ist das Verhältnis der Ausschläge vorn zu hinten, ideal nahe 1.`;
}
function drawHeat(cv, hm, color) {
  const { g, w, h } = sizeCanvas(cv);
  if (!hm) { g.fillStyle = C.mut; g.font = '14px Barlow, sans-serif'; g.fillText('Kein Sensor', 8, 20); return; }
  const pl = 38, pb = 16, pt = 8, pw = w - pl - 4, ph = h - pb - pt, cw = pw / hm.cols, rh = ph / hm.rows;
  let mx = 0; for (const v of hm.m) mx = Math.max(mx, v);
  mx = Math.max(mx, 1e-6);
  for (let c = 0; c < hm.cols; c++) for (let r = 0; r < hm.rows; r++) {
    const v = hm.m[c * hm.rows + r]; if (v <= 0) continue;
    g.fillStyle = alpha(color, Math.min(1, Math.sqrt(v / mx) * 0.95 + 0.04));
    g.fillRect(pl + c * cw, pt + ph - (r + 1) * rh, cw + .6, rh + .6);
  }
  g.font = '11px Barlow, sans-serif'; g.fillStyle = C.mut; g.textAlign = 'right'; g.textBaseline = 'middle';
  for (const p of [0, 50, 100]) g.fillText(p + ' %', pl - 4, pt + ph - p / 100 * ph);
  g.textBaseline = 'top'; g.textAlign = 'left'; g.fillText(zeit(hm.t0, 0), pl, h - pb + 3); g.textAlign = 'right'; g.fillText(zeit(hm.t1, 0), pl + pw, h - pb + 3);
  g.strokeStyle = C.line; g.strokeRect(pl + .5, pt + .5, pw, ph);
}
function drawCalCurves() {
  const cv = $('#calc'), curves = []; if (!cv) return;
  for (const k of ['front', 'rear']) {
    const cal = cfg[k].cal || (cur?.demo ? DEMO_CAL[k] : null); if (!cal || cal.length < 2) continue;
    const pts = cal.map(q => [q[0], q[1]]).sort((a, b) => a[1] - b[1]);
    let off = 0; const u = [pts[0][0]];
    for (let i = 1; i < pts.length; i++) { let d = pts[i][0] - pts[i - 1][0]; if (d > 180) d -= 360; if (d < -180) d += 360; off += d; u.push(pts[0][0] + off); }
    const rel = u.map(a => Math.abs(a - u[0]));
    const mono = u.every((a, i) => i === 0 || Math.sign(a - u[i - 1]) === Math.sign(u[1] - u[0]) && a !== u[i - 1]);
    curves.push({ k, pts: pts.map((q, i) => [rel[i], q[1]]), mono });
  }
  cv.hidden = !curves.length;
  if (!curves.length) { $('#calnote').textContent = 'Keine Kalibrierung eingetragen. Für die Seilzug-Box brauchst du keine.'; return; }
  const { g, w, h } = sizeCanvas(cv);
  const pl = 44, pb = 24, pt = 8, pr = 10, pw = w - pl - pr, ph = h - pb - pt;
  const mxA = Math.max(...curves.flatMap(c => c.pts.map(q => q[0])), 1), mxM = Math.max(...curves.flatMap(c => c.pts.map(q => q[1])), 1);
  const X = a => pl + a / mxA * pw, Y = m => pt + ph - m / mxM * ph;
  g.font = '12px Barlow, sans-serif'; g.fillStyle = C.mut; g.strokeStyle = C.line; g.lineWidth = 1;
  for (let i = 0; i <= 4; i++) { const m = mxM * i / 4; g.beginPath(); g.moveTo(pl, Y(m) + .5); g.lineTo(pl + pw, Y(m) + .5); g.stroke(); g.textAlign = 'right'; g.textBaseline = 'middle'; g.fillText(Math.round(m) + ' mm', pl - 5, Y(m)); }
  g.textAlign = 'center'; g.textBaseline = 'top';
  for (let i = 0; i <= 4; i++) { const a = mxA * i / 4; g.fillText(Math.round(a) + '°', X(a), h - pb + 6); }
  const bad = [];
  for (const c of curves) {
    const col = c.k === 'front' ? C.bl : C.or;
    g.strokeStyle = col; g.lineWidth = 2.4; g.beginPath(); c.pts.forEach((q, i) => i ? g.lineTo(X(q[0]), Y(q[1])) : g.moveTo(X(q[0]), Y(q[1]))); g.stroke();
    g.fillStyle = col; for (const q of c.pts) { g.beginPath(); g.arc(X(q[0]), Y(q[1]), 4, 0, 7); g.fill(); }
    if (!c.mono) bad.push(NAME[c.k]);
  }
  $('#calnote').textContent = bad.length ? `Achtung: Die Winkel von ${bad.join(' und ')} laufen nicht gleichmäßig in eine Richtung. Das spricht für einen Tippfehler oder einen Magneten, der nicht mittig sitzt.` : 'Radweg über dem Drehwinkel (ab dem eingefederten Anfangswinkel gezählt). Eine gerade Linie heißt: gleichmäßige Übersetzung. Knicke zeigen die Progression.';
}
$('#balmode').addEventListener('click', e => {
  const m = e.target.dataset.m; if (!m) return; balMode = m;
  for (const b of $('#balmode').children) b.setAttribute('aria-pressed', String(b.dataset.m === m));
  drawBalance();
});
function renderExtras() { drawBalance(); drawHeat($('#heatR'), exs?.heat.rear, C.or); drawHeat($('#heatF'), exs?.heat.front, C.bl); }
// Drucken: kurz auf helles Farbschema umstellen
let printTheme;
window.addEventListener('beforeprint', () => { printTheme = document.documentElement.dataset.theme; document.documentElement.dataset.theme = 'light'; if (cur) { refresh(); renderExtras(); } drawCalCurves(); });
window.addEventListener('afterprint', () => { if (printTheme === undefined) delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = printTheme; if (cur) refresh(); });
$('#print').addEventListener('click', () => window.print());

// ---------- Bike-Profile ----------
const LSB = 'fwt.v1.bikes';
const readSetup = () => { const s = {}; for (const [id] of [...FORK, ...SHOCK]) s[id] = $('#' + id).value.trim(); return s; };
let bikes = lsGet(LSB, null);
if (!bikes || !Array.isArray(bikes.list) || !bikes.list.length) { bikes = { active: 'b1', list: [{ id: 'b1', name: 'Mein Bike', cfg: structuredClone(cfg), setup: lsGet(LS.setup, {}) }] }; lsSet(LSB, bikes); }
function activeBike() { return bikes.list.find(b => b.id === bikes.active) || bikes.list[0]; }
function saveBike() { const b = activeBike(); b.cfg = structuredClone(cfg); b.setup = readSetup(); lsSet(LSB, bikes); }
function renderBikes() {
  $('#bike').innerHTML = bikes.list.map(b => `<option value="${esc(b.id)}"${b.id === activeBike().id ? ' selected' : ''}>${esc(b.name)}</option>`).join('');
  $('#bikeName').value = activeBike().name; $('#bikeDel').disabled = bikes.list.length < 2;
  $('#bikeline').textContent = `Bike: ${activeBike().name}. Wechseln unter Einstellungen.`;
}
function loadBike(id) {
  bikes.active = id; const b = activeBike();
  cfg = Object.assign(structuredClone(DEF), b.cfg || {}); lsSet(LS.cfg, cfg); fillCfg();
  for (const [fid] of [...FORK, ...SHOCK]) $('#' + fid).value = b.setup?.[fid] ?? '';
  lsSet(LS.setup, b.setup || {}); lsSet(LSB, bikes);
  const curName = cur?.name; runs = runs.map(rebuild); cur = runs.find(x => x.name === curName) || runs[0] || null;
  renderBikes(); refresh();
}
$('#bike').addEventListener('change', e => { saveBike(); loadBike(e.target.value); });
$('#bikeName').addEventListener('change', e => { activeBike().name = e.target.value.trim().slice(0, 60) || 'Bike'; lsSet(LSB, bikes); renderBikes(); });
$('#bikeNew').addEventListener('click', () => { saveBike(); const id = 'b' + Date.now(); bikes.list.push({ id, name: 'Bike ' + (bikes.list.length + 1), cfg: structuredClone(DEF), setup: {} }); loadBike(id); $('#bikeName').focus(); $('#bikeName').select(); });
let bikeDelArm = 0;
$('#bikeDel').addEventListener('click', e => {
  if (bikes.list.length < 2) return;
  if (!bikeDelArm) { bikeDelArm = 1; e.target.textContent = 'Wirklich löschen?'; setTimeout(() => { bikeDelArm = 0; e.target.textContent = 'Bike löschen'; }, 3000); return; }
  bikeDelArm = 0; e.target.textContent = 'Bike löschen';
  bikes.list = bikes.list.filter(b => b.id !== activeBike().id); loadBike(bikes.list[0].id);
});
$('#cf').addEventListener('submit', () => saveBike());
$('#sf').addEventListener('input', () => { lsSet(LS.setup, readSetup()); saveBike(); });
$('#hfilter').addEventListener('input', () => renderHistory());
renderBikes();

// ---------- Hübe und Erkennungen ----------
function barHist(cv, series, nb, label, every) {
  const { g, w, h } = sizeCanvas(cv);
  const pl = 34, pb = 22, pt = 6, pw = w - pl - 6, ph = h - pb - pt;
  let max = 0; for (const s of series) for (let i = 0; i < nb; i++) max = Math.max(max, s.vals[i]);
  if (!max) { g.fillStyle = C.mut; g.font = '13px Barlow, sans-serif'; g.fillText('Keine Hübe über dem Mindesthub', pl, h / 2); return; }
  const ys = niceStep(max / 3);
  g.font = '12px Barlow, sans-serif'; g.fillStyle = C.mut; g.strokeStyle = C.line; g.lineWidth = 1;
  for (let y = 0; y <= max + 1e-9; y += ys) { const yy = pt + ph - y / max * ph; g.beginPath(); g.moveTo(pl, yy + .5); g.lineTo(w - 6, yy + .5); g.stroke(); g.textAlign = 'right'; g.textBaseline = 'middle'; g.fillText(+y.toFixed(1) + '', pl - 5, yy); }
  const bw = pw / nb; g.textAlign = 'center'; g.textBaseline = 'top';
  for (let i = 0; i <= nb; i += every) g.fillText(label(i), pl + i * bw, h - pb + 5);
  for (const s of series) {
    g.beginPath(); g.moveTo(pl, pt + ph);
    for (let i = 0; i < nb; i++) { const y = pt + ph - s.vals[i] / max * ph; g.lineTo(pl + i * bw, y); g.lineTo(pl + (i + 1) * bw, y); }
    g.lineTo(pl + pw, pt + ph);
    g.strokeStyle = s.color; g.lineWidth = 2; if (s.dash) g.setLineDash([5, 4]); g.stroke(); g.setLineDash([]);
  }
}
function renderStrokes() {
  const S = exs?.strokes; if (!S) return;
  const ks = KEYS.filter(k => S[k]), any = S[ks[0]];
  if (!any) return;
  const ser = f => ks.flatMap(k => [{ vals: S[k].comp[f], color: k === 'front' ? C.bl : C.or }, { vals: S[k].reb[f], color: k === 'front' ? C.bl : C.or, dash: true }]);
  const hubMax = Math.max(...ks.map(k => cur.ch[k].hub));
  barHist($('#hL'), ser('lenHist'), any.LB, i => Math.round(i / any.LB * 100) + ' %', 4);
  barHist($('#hS'), ser('velHist'), any.SB, i => i * any.SW >= 1000 ? (i * any.SW / 1000) + 'k' : String(i * any.SW), 5);
  $('#stnote').textContent = `Ein Hub ist eine Bewegung in eine Richtung von mindestens ${any.minLen} mm und ${any.minDur} ms (einstellbar unter Einstellungen). Linie = Druck, gestrichelt = Zug, blau Gabel, orange Dämpfer.`;
  const R = x => Math.round(x);
  const rows = [['Druckhübe', k => S[k].comp.n], ['Zughübe', k => S[k].reb.n], ['Druckhübe je Minute', k => R(S[k].comp.perMin)], ['Ø Hublänge Druck (mm)', k => R(S[k].comp.lenAvg)], ['Ø Hublänge Zug (mm)', k => R(S[k].reb.lenAvg)], ['Ø Geschwindigkeit Druck (mm/s)', k => R(S[k].comp.vAvg)], ['Ø Geschwindigkeit Zug (mm/s)', k => R(S[k].reb.vAvg)], ['Max. Geschwindigkeit Druck (mm/s)', k => R(S[k].comp.vMax)], ['Max. Geschwindigkeit Zug (mm/s)', k => R(S[k].reb.vMax)]];
  $('#sttab').innerHTML = `<thead><tr><th></th>${ks.map(k => `<th class="${k === 'front' ? 'vo' : 'hi'}">${NAME[k]}</th>`).join('')}</tr></thead><tbody>${rows.map(([l, f]) => `<tr><td>${l}</td>${ks.map(k => `<td>${f(k)}</td>`).join('')}</tr>`).join('')}</tbody>`;
  const times = a => a.length ? `<div class="tt">${a.slice(0, 10).map(t => `<button class="ghost" data-t="${t.toFixed(2)}">${zeit(t)}</button>`).join('')}${a.length > 10 ? `<span class="mut small">und ${a.length - 10} weitere</span>` : ''}</div>` : '';
  const luft = stats.luft || [], mal = (n, schlimm) => `<b class="${schlimm ? 'bad' : ''}">${n}×</b>`, Z = { front: 'Gabel zuerst', rear: 'Hinterrad zuerst', beide: 'beide zugleich' };
  $('#dets').innerHTML = (luft.length ? `<div class="det"><h4>Sprünge</h4><p class="mut small" style="margin:0 0 6px">Zeit in der Luft und welches Rad zuerst landet</p><div class="tt">${luft.slice(0, 20).map(l => `<button class="ghost" data-t="${l.t.toFixed(2)}">${zeit(l.t)} · ${KOMMA(l.dur, 2)} s Luft${l.zuerst ? ', ' + Z[l.zuerst] : ''}</button>`).join('')}</div></div>` : '') + ks.map(k => { const q = S[k], s = stats[k];
    return `<div class="det"><h4 class="${k === 'front' ? 'vo' : 'hi'}">${NAME[k]}</h4>
      ${s?.calibrated ? `<div class="row2"><span>Durchschläge</span>${mal(s.unten.length, s.unten.length > 2)}</div>${times(s.unten)}
      <div class="row2"><span>Harter Anschlag beim Ausfedern</span>${mal(s.top.length)}</div>${times(s.top.map(x => x.t))}` : ''}
      <div class="row2"><span>Pack-down</span><b class="${q.packdown.length ? 'bad' : ''}">${q.packdown.length}×</b></div>${times(q.packdown)}
      <div class="row2"><span>Pogo</span><b class="${q.pogo.length ? 'bad' : ''}">${q.pogo.length}×</b></div>${times(q.pogo)}
      ${q.bob != null ? `<div class="row2"><span>Wippen im Pedaltakt</span><b class="${q.bob >= 0.1 ? 'bad' : ''}">${P(q.bob)} der Zeit</b></div>` : ''}</div>`; }).join('');
}
$('#dets').addEventListener('click', e => {
  const t = +e.target.dataset.t; if (!cur || !isFinite(t)) return;
  const [T0, T1] = alles(cur); sel = [Math.max(T0, t - 3), Math.min(T1, t + 3)]; refresh();
  $('#verlauf').scrollIntoView({ behavior: 'smooth' });
});

$('#gpxin').addEventListener('change', async e => {
  const f = e.target.files[0]; e.target.value = '';
  if (!f || !cur) return;
  try {
    if (f.size > 50e6) throw new Error('Datei zu groß');
    const T1 = cur.t.ende;
    const { gps, aligned } = gpxToTrack(await f.text(), cur.parsed.startEpoch, T1);
    cur.parsed.gps = gps; cur.parsed.gpsSrc = 'Handy-GPS';
    const name = cur.name; runs = runs.map(x => x.name === name ? rebuild(x) : x); cur = runs.find(x => x.name === name);
    refresh();
    say(aligned ? `${gps.length} GPS-Punkte über die Uhrzeit zugeordnet.` : `${gps.length} GPS-Punkte zugeordnet, aber ohne Uhrzeit vom Logger: Anfang der GPX = Anfang der Aufnahme. Für die genaue Zuordnung vor der Fahrt einmal die Logger-Seite am Handy öffnen.`);
    $('#fahrt').scrollIntoView({ behavior: 'smooth' });
  } catch (err) { say('GPX zuordnen fehlgeschlagen: ' + err.message); }
});
// ---------- Fahrt ----------
let rideS = null;
const kmh = x => (Math.round(x * 10) / 10).toString().replace('.', ',');
function renderPins() {
  const pins = cur?.ride?.pins || [], bar = $('#pinbar');
  if (!pins.length) { bar.innerHTML = ''; return; }
  const [T0, T1] = alles(cur), edges = [{ t: T0, l: 'Start' }, ...pins.map(q => ({ t: q.t, l: 'Pin ' + q.n })), { t: T1, l: 'Ende' }];
  const segs = []; for (let j = 0; j + 1 < edges.length; j++) if (edges[j + 1].t - edges[j].t > 2) segs.push([edges[j], edges[j + 1]]);
  bar.innerHTML = '<span class="mut small" style="align-self:center">Abschnitt zwischen Pins:</span>' + segs.map(([a, b]) => `<button class="ghost" data-a="${a.t.toFixed(3)}" data-b="${b.t.toFixed(3)}">${a.l} bis ${b.l} (${zeit(b.t - a.t, 0)})</button>`).join('');
}
$('#pinbar').addEventListener('click', e => { const a = +e.target.dataset.a, b = +e.target.dataset.b; if (isFinite(a) && isFinite(b)) { sel = [a, b]; refresh(); } });
function renderRide() {
  const has = !!(cur && (cur.ride?.sp || cur.ride?.imu || cur.ride?.gps?.length));
  $('#fahrt').hidden = !has; $('#navfahrt').hidden = !has; $('#legv').hidden = !cur?.ride?.sp;
  renderPins();
  if (!has) { rideS = null; return; }
  rideS = rideStats(cur, sel);
  const R = rideS, cards = [];
  const card = (title, cls, items, note) => `<div class="hc"><h3>${title}</h3><div class="big3">${items.map(([v, l]) => `<div><b class="${cls}">${v}</b><span>${l}</span></div>`).join('')}</div>${note ? `<p class="mut small" style="margin:10px 0 0">${note}</p>` : ''}</div>`;
  if (R.speed) cards.push(card('Tempo', '', [[kmh(R.speed.max), 'km/h max.'], [kmh(R.speed.avg), 'km/h Ø in Fahrt'], [(R.speed.dist / 1000).toFixed(2).replace('.', ','), 'km Strecke']], `Quelle: ${esc(R.src)}. ${Math.round(R.speed.moving)} s in Bewegung.`));
  if (R.brake) cards.push(card('Bremsen', '', [[String(R.brake.n), 'Bremsphasen'], [P(R.brake.share), 'der Zeit'], [R.brake.maxDec.toFixed(2).replace('.', ','), 'g stärkste Verzögerung']], 'Bremsphase: mindestens 0,3 s lang über 2 m/s² Verzögerung, gemessen am Tempo.'));
  if (R.acc) cards.push(card('Beschleunigung', '', [[R.acc.max.toFixed(1).replace('.', ','), 'g Spitze'], [R.acc.vib.toFixed(2).replace('.', ','), 'g Vibration (Effektivwert)'], [String(R.acc.hits), 'Schläge über 3 g']], 'Gemessen am Logger, also am Rahmen. Vibration ist der schnelle Anteil ohne Schwerkraft und Fahrmanöver.'));
  if (R.gps) cards.push(card('GPS', '', [[String(R.gps.n), 'Positionen'], [(R.gps.dist / 1000).toFixed(2).replace('.', ','), 'km laut GPS'], [String(R.gps.sats), 'Satelliten Ø']], ''));
  $('#ridecards').innerHTML = cards.join('');
  $('#fahrtnote').textContent = 'Alle Werte für den markierten Abschnitt.';
  $('#mapbox').hidden = !(cur.ride.gps.length >= 2);
  drawMap();
}
function drawMap() {
  const cv = $('#map'), pts = cur?.ride?.gps || [];
  if ($('#mapbox').hidden || pts.length < 2) return;
  const { g, w, h } = sizeCanvas(cv);
  const k = Math.cos(pts[0].lat * Math.PI / 180);
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const q of pts) { const x = q.lon * k, y = q.lat; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  const pad = 22, sc = Math.min((w - 2 * pad) / Math.max(1e-9, x1 - x0), (h - 2 * pad) / Math.max(1e-9, y1 - y0));
  const ox = (w - (x1 - x0) * sc) / 2, oy = (h - (y1 - y0) * sc) / 2;
  const X = q => ox + (q.lon * k - x0) * sc, Y = q => h - oy - (q.lat - y0) * sc;
  // Maßstab
  const mPerPx = 111320 / sc, bar = niceStep(mPerPx * 120), bpx = bar / mPerPx;
  g.strokeStyle = C.mut; g.fillStyle = C.mut; g.lineWidth = 2; g.beginPath(); g.moveTo(14, h - 14); g.lineTo(14 + bpx, h - 14); g.stroke();
  g.font = '12px Barlow, sans-serif'; g.textAlign = 'left'; g.textBaseline = 'bottom'; g.fillText(bar >= 1000 ? bar / 1000 + ' km' : bar + ' m', 14, h - 18);
  let vm = 1; for (const q of pts) vm = Math.max(vm, q.v);
  const mix = (a, b, f) => a.map((x, i) => Math.round(x + (b[i] - x) * f));
  const toArr = c => (c.match(/\d+/g) || [0, 0, 0]).slice(0, 3).map(Number);
  const cb = toArr(C.bl), co = toArr(C.or);
  g.lineCap = 'round'; g.lineWidth = 4;
  for (let j = 1; j < pts.length; j++) {
    const a = pts[j - 1], b = pts[j], inSel = b.t >= sel[0] && a.t <= sel[1];
    const c = mix(cb, co, Math.min(1, b.v / vm));
    g.strokeStyle = `rgba(${c[0]},${c[1]},${c[2]},${inSel ? 1 : 0.18})`;
    g.beginPath(); g.moveTo(X(a), Y(a)); g.lineTo(X(b), Y(b)); g.stroke();
  }
  const dot = (q, col, lab) => { g.fillStyle = col; g.beginPath(); g.arc(X(q), Y(q), 6, 0, 7); g.fill(); g.fillStyle = C.ink; g.textBaseline = 'middle'; g.fillText(lab, X(q) + 9, Y(q)); };
  dot(pts[0], C.ok, 'Start'); dot(pts[pts.length - 1], C.bad, 'Ende');
  for (const pn of cur.ride.pins) { const q = pts[Math.max(0, pts.findIndex(z => z.t >= pn.t))]; if (q) { g.fillStyle = C.ink; g.beginPath(); g.arc(X(q), Y(q), 4, 0, 7); g.fill(); g.fillText('Pin ' + pn.n, X(q) + 7, Y(q) - 8); } }
}
$('#gpx').addEventListener('click', () => {
  const pts = cur?.ride?.gps || []; if (pts.length < 2) return;
  const se = cur.ride.startEpoch, start = se ? se + pts[0].t * 1000 : Date.now() - (pts[pts.length - 1].t - pts[0].t) * 1000;
  const xe = s => String(s).replace(/[<>&"]/g, c => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;' })[c]);
  const trk = pts.map(q => `<trkpt lat="${q.lat.toFixed(7)}" lon="${q.lon.toFixed(7)}"><time>${new Date(start + (q.t - pts[0].t) * 1000).toISOString()}</time></trkpt>`).join('\n');
  download(`${cur.name.replace(/\.[^.]*$/, '').replace(/[^\w.-]+/g, '_')}.gpx`, `<?xml version="1.0" encoding="UTF-8"?>\n<gpx version="1.1" creator="nisa-suspension" xmlns="http://www.topografix.com/GPX/1/1"><trk><name>${xe(cur.name)}</name><trkseg>\n${trk}\n</trkseg></trk></gpx>\n`, 'application/gpx+xml');
  say(se ? 'GPX gespeichert.' : 'GPX gespeichert. Die Uhrzeiten sind geschätzt, weil vor der Fahrt kein Handy mit dem Logger verbunden war.');
});

function renderHist() {
  const ser = f => KEYS.filter(k => stats[k]).map(k => ({ vals: stats[k][f], color: k === 'front' ? C.bl : C.or, fill: true }));
  hist($('#hT'), ser('travelHist'), 't'); hist($('#hV'), ser('velHist'), 'v'); renderExtras(); renderStrokes(); drawCalCurves();
  $('#hsnote').textContent = `Ø Geschwindigkeit in mm/s, Grenze ${cfg.hs} mm/s`;
  let mx = 1;
  for (const k of KEYS) { const s = stats[k]; if (s) mx = Math.max(mx, s.comp.ls, s.comp.hs, s.reb.ls, s.reb.hs); }
  $('#speeds').innerHTML = KEYS.filter(k => stats[k]).map(k => { const s = stats[k];
    const rows = [['Druck LS', s.comp.ls], ['Druck HS', s.comp.hs], ['Zug LS', s.reb.ls], ['Zug HS', s.reb.hs]];
    return `<div><b class="${k === 'front' ? 'vo' : 'hi'}">${NAME[k]}</b>${rows.map(([l, v]) => `<div class="sp"><span>${l}</span><div class="tr"><i style="width:${v / mx * 100}%;background:var(${k === 'front' ? '--bl' : '--or'})"></i></div><b>${Math.round(v)}</b></div>`).join('')}<div class="mut small">Highspeed-Anteil: Druck ${P(s.comp.hsShare)}, Zug ${P(s.reb.hsShare)}</div></div>`; }).join('');
}

// ---------- Gesamtaktualisierung ----------
function refresh() {
  readColors();
  if (!cur) { drawTL(); drawOV(); return; }
  stats = analyze(cur, sel, cfg);
  exs = extras(cur, sel, cfg);
  const dur = cur.t.ende - cur.t.t0;
  $('#title').textContent = cur.name;
  $('#sub').textContent = `${cur.demo ? 'Simulierte Beispieldaten · ' : ''}${cur.parsed?.startEpoch ? new Date(cur.parsed.startEpoch).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' }) + ' · ' : ''}${lang() ? uhr(dur) + ' min' : Math.round(dur) + ' s'} Aufnahme, ${cur.rate} Hz · ${sel[1] - sel[0] > dur - 0.01 ? 'ganz ausgewertet' : `Abschnitt ${zeit(sel[0])} bis ${zeit(sel[1])} (${zeit(sel[1] - sel[0])})`}`;
  const w = [];
  if (cur.gaps) w.push(`${cur.gaps === 1 ? '1 Lücke' : cur.gaps + ' Lücken'} in der Aufnahme, geradlinig überbrückt`);
  if (cur.parsed?.kaputt) w.push(`${cur.parsed.kaputt === 1 ? '1 beschädigter Block' : cur.parsed.kaputt + ' beschädigte Blöcke'} ausgelassen, der Rest ist in Ordnung`);
  for (const k of KEYS) if (cur.notes?.includes(k + ':umdrehung')) w.push(`${NAME[k]}: Um eine Rollenumdrehung verzählt, automatisch korrigiert. Beim Einschalten sollte niemand auf dem Rad sitzen`);
  for (const k of KEYS) if (cur.notes?.includes(k)) w.push(`${NAME[k]}: Drehrichtung war am Logger noch nicht erkannt, hier umgedreht. Nach dem Nullsetzen einmal kräftig einfedern`);
  for (const k of KEYS) if (cur.ch[k]?.versatz) w.push(`${NAME[k]}: Nullpunkt lag ${KOMMA(Math.abs(cur.ch[k].versatz))} mm daneben, aus den Sprüngen nachgestellt`);
  for (const k of KEYS) if (cur.ch[k]?.boxAmEnde) w.push(`${NAME[k]}: Schnur war ganz eingezogen, die Box hat den Weg begrenzt. Einbau-Check am Logger wiederholen`);
  if (!cur.gaps) for (const k of KEYS) if (cur.ch[k]?.bad) w.push(`${NAME[k]}: ${cur.ch[k].bad} ungültige Messwerte interpoliert`);
  const mmz = x => x.toFixed(0) + ' mm', FC = cur.ch.front, RC = cur.ch.rear;
  if (FC?.string && FC.peak > FC.hub * 1.03) w.push(`Gabel: ${mmz(FC.peak)} gemessen, in den Einstellungen stehen aber nur ${mmz(FC.hub)} Federweg`);
  if (RC?.string && RC.shaftMax > (cfg.rear.stroke || 65) * 1.04) w.push(`Dämpfer: ${mmz(RC.shaftMax)} Hub gemessen, in den Einstellungen stehen aber nur ${mmz(cfg.rear.stroke || 65)}`);
  if (!cur.ch.front) w.push('Kein Gabelsensor in dieser Aufnahme');
  if (!cur.ch.rear) w.push('Kein Dämpfersensor in dieser Aufnahme');
  $('#warnline').textContent = w.join(' · ');
  drawTL(); drawOV(); overlay(null);
  renderFigs(); renderTips(); renderIdeal(); renderHist(); renderRide();
}

// ---------- Speichern & Verlauf ----------
$('#sf').addEventListener('submit', e => {
  e.preventDefault();
  if (!cur || !stats) return;
  const setup = {}; for (const [id] of [...FORK, ...SHOCK]) setup[id] = $('#' + id).value.trim();
  lsSet(LS.setup, setup);
  const now = new Date();
  const entry = { id: 'r' + now.getTime(), saved: now.getTime(), date: now.toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' }), name: cur.name, demo: cur.demo, ride: rideS ? { maxKmh: rideS.speed?.max ?? null, avgKmh: rideS.speed?.avg ?? null, dist: rideS.speed?.dist ?? rideS.gps?.dist ?? null, brakes: rideS.brake?.n ?? null, maxG: rideS.acc?.max ?? null, vib: rideS.acc?.vib ?? null } : null, track: $('#s_track').value.trim(), note: $('#s_note').value.trim(), tags: $('#s_tags').value.split(',').map(x => x.trim().slice(0, 30)).filter(Boolean).slice(0, 10), bike: activeBike().name, rate: $('#s_rate').value === '' ? null : Math.min(10, Math.max(0, Math.round(+$('#s_rate').value) || 0)), sel: sel.map(x => +x.toFixed(2)), setup, stats: JSON.parse(JSON.stringify(stats)) };
  history = history.filter(h => h.id !== entry.id).concat(entry);
  lsSet(LS.runs, history);
  $('#saved').textContent = 'Gespeichert';
  setTimeout(() => $('#saved').textContent = '', 3000);
  renderHistory();
});
function renderHistory() {
  const fq = ($('#hfilter')?.value || '').trim().toLowerCase();
  const list = history.slice().sort((a, b) => b.saved - a.saved).filter(h => !fq || [h.track, h.name, h.note, h.bike, ...(h.tags || [])].join(' ').toLowerCase().includes(fq));
  picks = picks.filter(id => list.some(h => h.id === id));
  $('#hist').innerHTML = list.length ? list.map(h => {
    const r = h.stats.rear, f = h.stats.front, bt = r ? Number(r.bottoms) || 0 : 0;
    return `<div class="hr"><input type="checkbox" data-id="${esc(h.id)}" ${picks.includes(h.id) ? 'checked' : ''} aria-label="Zum Vergleich wählen"><div><div class="n">${esc(h.track || h.name)}${h.demo ? ' <span class="mut small">· Demo</span>' : ''}${h.bike ? ` <span class="chip">${esc(h.bike)}</span>` : ''}${(h.tags || []).map(x => `<span class="chip">${esc(x)}</span>`).join('')}</div><div class="mut small">${esc(h.date)} · ${esc(h.name)}${f ? ` · Gabel max ${P(f.maxP)}` : ''}${r ? ` · Dämpfer max ${P(r.maxP)}, ${bt}× Durchschlag` : ''}${h.rate != null ? ' · Bewertung ' + Number(h.rate) + '/10' : ''}${h.note ? ' · ' + esc(h.note) : ''}</div></div><button class="ghost" data-del="${esc(h.id)}">Löschen</button></div>`;
  }).join('') : (fq ? '<p class="mut">Kein gespeicherter Lauf passt zum Filter.</p>' : '<p class="mut">Noch keine Läufe gespeichert. Lauf laden, Abschnitt wählen, Setup eintragen und speichern.</p>');
  renderCompare();
}
$('#hist').addEventListener('change', e => {
  const id = e.target.dataset.id; if (!id) return;
  picks = e.target.checked ? picks.concat(id).slice(-2) : picks.filter(x => x !== id);
  renderHistory();
});
const delArm = {};
$('#hist').addEventListener('click', e => {
  const id = e.target.dataset.del; if (!id) return;
  if (!delArm[id]) { delArm[id] = 1; e.target.textContent = 'Wirklich?'; setTimeout(() => { delete delArm[id]; renderHistory(); }, 3000); return; }
  history = history.filter(h => h.id !== id); lsSet(LS.runs, history);
  renderHistory();
});
const MET = [['Max. Federweg', 'maxP', 'p', 0], ['Ø Federweg', 'avgP', 'p', 0], ['95 %-Wert', 'p95P', 'p', 0], ['Durchschläge', 'bottoms', 'n', -1], ['Zeit über 90 %', 'deepP', 'p', -1], ['Stand-Sag', 'sag', 'p', 0], ['Druck Ø (mm/s)', 'comp.avg', 'n', 0], ['Druck Highspeed-Anteil', 'comp.hsShare', 'p', 0], ['Zug Ø (mm/s)', 'reb.avg', 'n', 0], ['Zug Highspeed-Anteil', 'reb.hsShare', 'p', 0]];
const getp = (o, p) => p.split('.').reduce((a, k) => a == null ? a : a[k], o);
function rideCmp(A, B) {
  const a = A.ride, b = B.ride; if (!a || !b) return '';
  const rows = [['Tempo max. (km/h)', 'maxKmh', 1], ['Tempo Ø (km/h)', 'avgKmh', 1], ['Strecke (m)', 'dist', 0], ['Bremsphasen', 'brakes', 0], ['Beschleunigung Spitze (g)', 'maxG', 1], ['Vibration (g)', 'vib', 2]]
    .filter(([, k]) => a[k] != null && b[k] != null)
    .map(([l, k, d]) => { const f = x => Number(x).toFixed(d).replace('.', ','), df = b[k] - a[k]; return `<tr><td>${l}</td><td>${f(a[k])}</td><td>${f(b[k])}</td><td>${df > 0 ? '+' : ''}${f(df)}</td></tr>`; }).join('');
  return rows ? `<h3 style="margin-top:14px">Fahrt</h3><div class="scroll"><table><thead><tr><th></th><th>A</th><th>B</th><th>B − A</th></tr></thead><tbody>${rows}</tbody></table></div>` : '';
}
function renderCompare() {
  const box = $('#cmp');
  if (picks.length < 2) { box.innerHTML = picks.length ? '<p class="mut">Noch einen zweiten Lauf ankreuzen.</p>' : ''; return; }
  const [A, B] = picks.map(id => history.find(h => h.id === id)).sort((a, b) => a.saved - b.saved);
  const keys = KEYS.filter(k => A.stats[k] && B.stats[k]);
  if (!keys.includes(cmpKey)) cmpKey = keys[0];
  if (!cmpKey) { box.innerHTML = '<p class="mut">Die Läufe haben keinen gemeinsamen Sensor.</p>'; return; }
  const a = A.stats[cmpKey], b = B.stats[cmpKey];
  const fmt = (v, t) => v == null ? '–' : t === 'p' ? P(v) : Math.round(v);
  const rows = MET.map(([l, p, t, good]) => {
    const va = getp(a, p), vb = getp(b, p), d = va != null && vb != null ? vb - va : null;
    const ds = d == null ? '–' : (d > 0 ? '+' : '') + (t === 'p' ? Math.round(d * 100) + ' Pkt.' : Math.round(d));
    const cls = d && good === -1 ? (d < 0 ? 'up' : 'dn') : '';
    return `<tr><td>${l}</td><td>${fmt(va, t)}</td><td>${fmt(vb, t)}</td><td class="${cls}">${ds}</td></tr>`;
  }).join('');
  const lab = Object.fromEntries([...FORK, ...SHOCK].map(([id, l]) => [id, (id[0] === 'f' ? 'Gabel ' : 'Dämpfer ') + l]));
  const diffs = Object.keys(lab).filter(id => (A.setup[id] || '') !== (B.setup[id] || '')).map(id => `<li>${lab[id]}: ${esc(A.setup[id] || '–')} → <b>${esc(B.setup[id] || '–')}</b></li>`).join('');
  box.innerHTML = `<div id="cmpch">${keys.map(k => `<button data-k="${k}" aria-pressed="${k === cmpKey}">${NAME[k]}</button>`).join('')}</div>
    <div class="cols" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,420px),1fr));gap:16px">
      <div class="hc"><h3>Kennzahlen</h3><div class="mut small">A: ${esc(A.track || A.name)}, ${esc(A.date)}${A.rate != null ? ', Bewertung ' + Number(A.rate) + '/10' : ''} · B: ${esc(B.track || B.name)}, ${esc(B.date)}${B.rate != null ? ', Bewertung ' + Number(B.rate) + '/10' : ''}</div>
        <div class="scroll"><table><thead><tr><th></th><th>A</th><th>B</th><th>B − A</th></tr></thead><tbody>${rows}</tbody></table></div>
        ${rideCmp(A, B)}
        <h3 style="margin-top:14px">Setup-Änderungen</h3>${diffs ? `<ul style="margin:6px 0 0;padding-left:20px">${diffs}</ul>` : '<p class="mut">Keine Änderungen eingetragen.</p>'}</div>
      <div class="hc"><h3>Federweg</h3><div class="mut small">A gestrichelt, B gefüllt</div><canvas id="cT"></canvas><h3 style="margin-top:10px">Geschwindigkeit</h3><canvas id="cV"></canvas></div>
    </div>`;
  const colr = cmpKey === 'front' ? C.bl : C.or;
  hist($('#cT'), [{ vals: a.travelHist, color: C.mut, dash: 1 }, { vals: b.travelHist, color: colr, fill: 1 }], 't');
  hist($('#cV'), [{ vals: a.velHist, color: C.mut, dash: 1 }, { vals: b.velHist, color: colr, fill: 1 }], 'v');
}
$('#cmp').addEventListener('click', e => { const k = e.target.closest('#cmpch button')?.dataset.k; if (k) { cmpKey = k; renderCompare(); } });


// ---------- Sichern, Laden, CSV ----------
const say = t => { $('#msg').textContent = t; clearTimeout(say.t); say.t = setTimeout(() => $('#msg').textContent = '', 6000); };
const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
function download(name, text, type) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
$('#exp').addEventListener('click', () => {
  download(`nisa-suspension-${today()}.json`, JSON.stringify({ format: 'nisa-suspension', version: 1, config: cfg, bikes: (saveBike(), bikes), runs: history }), 'application/json');
  say(`${history.length === 1 ? '1 Lauf' : history.length + ' Läufe'} und die Einstellungen gesichert`);
});

const fin = (x, d = 0) => { x = Number(x); return Number.isFinite(x) ? x : d; };
const txt = (x, n = 200) => String(x ?? '').slice(0, n);
const nums = (a, n) => Array.from({ length: n }, (_, i) => fin(a?.[i]));
const cDir = d => ({ avg: fin(d?.avg), ls: fin(d?.ls), hs: fin(d?.hs), hsShare: fin(d?.hsShare), max: fin(d?.max), share: fin(d?.share) });
const cStats = s => (s && typeof s === 'object') ? {
  dur: fin(s.dur), hub: fin(s.hub, 160), max: fin(s.max), maxP: fin(s.maxP), avg: fin(s.avg), avgP: fin(s.avgP), p95: fin(s.p95), p95P: fin(s.p95P),
  deepP: fin(s.deepP), bottoms: fin(s.bottoms), jumps: fin(s.jumps), landAvg: s.landAvg == null ? null : fin(s.landAvg),
  comp: cDir(s.comp), reb: cDir(s.reb), travelHist: nums(s.travelHist, TB), velHist: nums(s.velHist, VB),
  sag: s.sag == null ? null : fin(s.sag), calibrated: !!s.calibrated } : null;
const cEntry = e => {
  if (!e || typeof e.id !== 'string' || !/^r\d{6,}$/.test(e.id)) return null;
  const st = {}; const rear = cStats(e.stats?.rear), front = cStats(e.stats?.front);
  if (rear) st.rear = rear; if (front) st.front = front;
  if (!rear && !front) return null;
  const setup = {}; for (const [id] of [...FORK, ...SHOCK]) setup[id] = txt(e.setup?.[id], 40);
  return { id: e.id, saved: fin(e.saved), date: txt(e.date, 40), name: txt(e.name, 120), demo: !!e.demo, track: txt(e.track), note: txt(e.note, 400), ride: e.ride && typeof e.ride === 'object' ? Object.fromEntries(['maxKmh', 'avgKmh', 'dist', 'brakes', 'maxG', 'vib'].map(k => [k, e.ride[k] == null || !isFinite(+e.ride[k]) ? null : +e.ride[k]])) : null, tags: Array.isArray(e.tags) ? e.tags.slice(0, 10).map(x => txt(x, 30)).filter(Boolean) : [], bike: txt(e.bike, 60), rate: isFinite(+e.rate) && e.rate !== null && e.rate !== '' ? Math.min(10, Math.max(0, Math.round(+e.rate))) : null, sel: nums(e.sel, 2), setup, stats: st };
};
const cCal = c => { const p = Array.isArray(c) ? c.slice(0, 60).map(q => [fin(q?.[0], NaN), fin(q?.[1], NaN)]).filter(q => isFinite(q[0]) && isFinite(q[1])) : []; return p.length >= 2 ? p : null; };
const cSide = (o, d, extra) => ({ hub: Math.max(1, fin(o?.hub, d.hub)), sag: [fin(o?.sag?.[0], d.sag[0]), fin(o?.sag?.[1], d.sag[1])], cal: cCal(o?.cal), ...extra });
const cCfg = c => ({ hs: Math.max(1, fin(c?.hs, DEF.hs)), minLen: Math.max(1, fin(c?.minLen, 10)), wheel: { circ: Math.max(100, fin(c?.wheel?.circ, 2300)), magnets: Math.max(1, Math.round(fin(c?.wheel?.magnets, 1))) }, minDur: Math.max(0, fin(c?.minDur, 20)), front: cSide(c?.front, DEF.front, {}), rear: cSide(c?.rear, DEF.rear, { spring: c?.rear?.spring === 'air' ? 'air' : 'coil', stroke: Math.max(10, fin(c?.rear?.stroke, 65)), prog: Math.max(0, Math.min(60, fin(c?.rear?.prog, 20))), curve: cCal(c?.rear?.curve) }) });
const cBike = (x, id) => { const setup = {}; for (const [f] of [...FORK, ...SHOCK]) setup[f] = txt(x?.setup?.[f], 40); return { id, name: txt(x?.name, 60) || 'Bike', cfg: cCfg(x?.cfg), setup }; };
const bikeInhalt = b => { const x = cBike(b, ''); return JSON.stringify([x.cfg, x.setup]); };

$('#imp').addEventListener('change', async e => {
  const f = e.target.files[0]; e.target.value = '';
  if (!f) return;
  try {
    if (f.size > 20e6) throw new Error('Datei zu groß');
    const j = JSON.parse(await f.text());
    if (j?.format !== 'nisa-suspension' || !Array.isArray(j.runs)) throw new Error('keine nisa-suspension-Sicherung');
    const ok = j.runs.map(cEntry).filter(Boolean);
    const have = new Set(history.map(h => h.id));
    const fresh = ok.filter(r => !have.has(r.id));
    history = history.concat(fresh); lsSet(LS.runs, history);
    // Räder: Nichts überschreiben. Ein gleichnamiges Rad mit anderen Werten kommt als zweites dazu. Nur ein unberührtes „Mein Bike“ auf
    // einem neuen Gerät wird durch die Sicherung ersetzt. Sehr alte Sicherungen haben keine Räder, nur eine Einstellung
    const b = j.bikes, quelle = (Array.isArray(b?.list) ? b.list : Array.isArray(b) ? b : j.config ? [{ name: 'Aus Sicherung', cfg: j.config }] : []).slice(0, 30);
    saveBike();
    const unberuehrt = bikes.list.length === 1 && bikeInhalt(bikes.list[0]) === bikeInhalt({ cfg: DEF });
    let nr = Date.now(), neu = 0, aktiv = null;
    if (unberuehrt && quelle.length) bikes.list = [];
    for (const x of quelle) {
      if (!x || typeof x !== 'object') continue;
      const da = bikes.list.find(y => y.name === (txt(x.name, 60) || 'Bike') && bikeInhalt(y) === bikeInhalt(x));
      const rad = da || cBike(x, 'b' + nr++);
      if (!da) { if (bikes.list.some(y => y.name === rad.name)) rad.name = (rad.name + ' (Sicherung)').slice(0, 60); bikes.list.push(rad); neu++; }
      if (x.id === b?.active || quelle.length === 1) aktiv = rad;
    }
    if (!bikes.list.length) bikes.list = [{ id: 'b1', name: 'Mein Bike', cfg: structuredClone(DEF), setup: {} }];
    if (unberuehrt) loadBike((aktiv || bikes.list[0]).id); else { lsSet(LSB, bikes); renderBikes(); }
    renderHistory();
    say(`${fresh.length === 1 ? '1 neuer Lauf' : fresh.length + ' neue Läufe'} geladen${ok.length - fresh.length ? `, ${ok.length - fresh.length} schon vorhanden` : ''}${neu ? `, ${neu === 1 ? '1 Rad' : neu + ' Räder'} dazu (Auswahl unter Einstellungen)` : ''}`);
  } catch (err) { say('Laden fehlgeschlagen: ' + err.message); }
});

$('#csv').addEventListener('click', () => {
  if (!cur) return;
  const i0 = idxAt(cur.t, sel[0]), i1 = Math.min(cur.t.length - 1, idxAt(cur.t, sel[1]) + 1), step = Math.max(1, Math.round(cur.rate / 200));
  const ks = KEYS.filter(k => cur.ch[k]), nm = { front: 'gabel', rear: 'daempfer' };
  const rows = [['zeit_s', ...ks.flatMap(k => [nm[k] + '_mm', nm[k] + '_mm_pro_s'])].join(';')];
  for (let i = i0; i <= i1; i += step) rows.push([cur.t.von(i).toFixed(3), ...ks.flatMap(k => [cur.ch[k].mm[i].toFixed(2), cur.ch[k].v[i].toFixed(1)])].join(';').replace(/\./g, ','));
  download(`${cur.name.replace(/\.[^.]*$/, '').replace(/[^\w.-]+/g, '_')}_${sel[0].toFixed(0)}-${sel[1].toFixed(0)}s.csv`, rows.join('\r\n'), 'text/csv');
  say(`CSV mit ${rows.length - 1} Zeilen (200 Hz, Dezimalkomma, Semikolon) gespeichert`);
});

if (!window.LOGGER && 'serviceWorker' in navigator && location.protocol.startsWith('http')) navigator.serviceWorker.register('sw.js').catch(() => {});
document.fonts?.ready.then(() => { if (cur) refresh(); });

// ---------- Auswertung direkt auf dem Logger (Seite /auswertung, siehe tools/seiten_bauen.py) ----------
// Lädt in einem Rutsch und macht nach einem Funkabriss an derselben Stelle weiter.
async function ladeStueckweise(url, melde) {
  let teile = [], da = 0, ganz = 0, fehl = 0;
  const pause = ms => new Promise(r => setTimeout(r, ms)), ende = t => Object.assign(new Error(t), { ende: true });
  while (!ganz || da < ganz) {
    const a = new AbortController(); let uhr = setTimeout(() => a.abort(), 12000);
    try {
      const r = await fetch(url, { headers: da ? { Range: `bytes=${da}-` } : {}, signal: a.signal, cache: 'no-store' });
      if (r.status === 409) throw ende('Am Logger läuft gerade eine Aufnahme. Erst beenden.');
      if (r.status === 404) throw ende('Diese Aufnahme gibt es auf dem Logger nicht mehr.');
      if (!r.ok) throw new Error();
      if (da && r.status !== 206) { teile = []; da = 0; }
      const cr = r.headers.get('Content-Range'); ganz = cr ? +cr.split('/')[1] : +r.headers.get('Content-Length');
      const rd = r.body.getReader();
      for (;;) {
        const { done, value } = await rd.read(); if (done) break;
        teile.push(value); da += value.length; fehl = 0; melde(da, ganz);
        clearTimeout(uhr); uhr = setTimeout(() => a.abort(), 12000);
      }
    } catch (e) { if (e.ende) throw e; } finally { clearTimeout(uhr); }
    if (!ganz || da < ganz) { if (++fehl > 10) throw new Error('Verbindung zum Logger abgerissen. Näher herangehen und noch einmal versuchen.'); melde(da, ganz, true); await pause(300 * fehl); }
  }
  const aus = new Uint8Array(da); let o = 0; for (const x of teile) { aus.set(x, o); o += x.length; }
  return aus.buffer;
}
async function vomLogger(name) {
  try {
    const buf = await ladeStueckweise('/dl?f=/' + encodeURIComponent(name), (da, ganz, abriss) => status(`${name} wird geladen: ${ganz ? Math.floor(da / ganz * 100) + ' %' : ''}${abriss ? ', Verbindung stockt …' : ''}`));
    status('Wird ausgewertet …'); await new Promise(r => setTimeout(r, 30));
    addRun(parseBin(buf), name, false); status('');
    $('#verlauf').scrollIntoView();
  } catch (err) { status(err.message, true); }
}
const status = (t, fehler) => { const m = $('#msg'); clearTimeout(say.t); m.textContent = t; m.classList.toggle('fehler', !!fehler); };
async function startLogger() {
  document.body.classList.add('logger');
  try {   // Federweg und Dämpferhub stehen am Logger, solange hier noch nichts eingestellt wurde
    const j = await (await fetch('/live')).json();
    if (!localStorage.getItem(LS.cfg)) { if (j.front?.hub) cfg.front.hub = j.front.hub; if (j.rear?.hub) cfg.rear.stroke = j.rear.hub; fillCfg(); }
  } catch (e) {}
  const f = new URLSearchParams(location.search).get('f');
  if (f && /^RUN_\d{4}\.BIN$/.test(f)) vomLogger(f); else status('Keine Aufnahme gewählt. Zurück zum Logger und dort auf „Auswerten“ tippen.');
}

// ---------- Start ----------
let lastW = 0;
const ro = new ResizeObserver(() => { const w = document.documentElement.clientWidth; if (w === lastW) return; lastW = w; if (cur) { readColors(); drawTL(); drawOV(); renderHist(); drawMap(); renderCompare(); } });
ro.observe(document.documentElement);
const mq = matchMedia('(prefers-color-scheme: dark)');
mq.addEventListener?.('change', refresh);
new MutationObserver(refresh).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
readColors();
if (window.LOGGER) startLogger(); else addRun(makeDemo(7), 'Demo-Lauf', true);
renderHistory();
}
