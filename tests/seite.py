#!/usr/bin/env python3
"""Bedient die Webseite in einem echten Browser: Handy schmal, Handy breit, Rechner.

  python3 tests/seite.py                        braucht playwright und Chrome
  WEB=/pfad/alt python3 tests/seite.py          andere Fassung prüfen (Gegenprobe)
  BILDER=/pfad python3 tests/seite.py           legt Bildschirmfotos ab
Läuft nicht bei GitHub mit, dort prüft tests/kern.js den Rechenkern."""
import functools, http.server, os, re, shutil, sys, tempfile, threading, time
from playwright.sync_api import sync_playwright

HIER = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.abspath(os.environ.get('WEB', os.path.join(HIER, '../web')))
DEMO, FAHRT = os.path.join(HIER, '../beispiel/DEMO_RUN.BIN'), os.path.join(HIER, 'daten/alt_intern_v3.BIN')
BILDER, TMP = os.environ.get('BILDER'), tempfile.mkdtemp()
CHROME = os.environ.get('CHROME') or next((p for p in ('/usr/bin/google-chrome', shutil.which('chromium') or '') if p and os.path.exists(p)), None)
schlecht, langsam = 0, threading.Event()


def soll(name, ok, det=''):
    global schlecht
    print(('ok     ' if ok else 'FEHLER ') + name + ('' if ok else '\n       ' + str(det)[:900]))
    schlecht += not ok


class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(self): self.send_header('Cache-Control', 'no-cache'); super().end_headers()   # wie eine Seite, deren Zwischenspeicher abgelaufen ist
    def log_message(self, *a): pass
    def do_GET(self):
        if langsam.is_set(): time.sleep(20)              # WLAN ohne Internet: Anfragen laufen ins Leere
        try: super().do_GET()
        except OSError: pass


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=WEB)); srv.daemon_threads = True
threading.Thread(target=srv.serve_forever, daemon=True).start(); URL = f'http://127.0.0.1:{srv.server_address[1]}/'
GROESSEN = {'360': (360, 740, True), '390': (390, 844, True), 'desktop': (1440, 900, False)}


def seite(b, groesse='390', sw='block'):
    w, h, mob = GROESSEN[groesse]
    cx = b.new_context(viewport={'width': w, 'height': h}, is_mobile=mob, has_touch=mob, device_scale_factor=2 if mob else 1, locale='de-DE', timezone_id='Europe/Berlin', service_workers=sw)
    pg = cx.new_page(); pg.fehler = []
    pg.on('console', lambda m: pg.fehler.append(m.text) if m.type in ('error', 'warning') and 'Service Worker registration blocked' not in m.text else None)
    pg.on('pageerror', lambda e: pg.fehler.append('Absturz: ' + str(e)))
    pg.goto(URL); pg.wait_for_function("document.querySelector('#title').textContent != 'Kein Lauf geladen'"); return pg


def lade(pg, *dateien):
    pg.set_input_files('#file', list(dateien)); n = os.path.basename(dateien[-1])
    pg.wait_for_function('n => document.querySelector("#title").textContent == n', arg=n, timeout=60000); pg.wait_for_timeout(700)


def breite(pg): return pg.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')


def ansichten(b):
    for g in GROESSEN:
        pg = seite(b, g); start = breite(pg); lade(pg, DEMO); raus = []
        for a in pg.query_selector_all('#nav a[href^="#"]'):
            if not a.is_visible(): continue
            ziel = a.get_attribute('href'); a.click(); pg.wait_for_timeout(60); raus += [] if pg.is_visible(ziel) and breite(pg) <= 0 else [ziel]
        soll(f'{g}: Beispieldatei laden, alle Bereiche öffnen, keine Meldung in der Konsole, nichts ragt seitlich heraus', not pg.fehler and not raus and start <= 0, (pg.fehler, raus, start))
        klein = pg.evaluate("""() => [...document.querySelectorAll('button, .btn, select, input:not([type=checkbox]), textarea, #nav a')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1 && r.height < 43.5; }).map(e => (e.id || e.textContent.trim().slice(0, 20)) + ' ' + Math.round(e.getBoundingClientRect().height))""")
        soll(f'{g}: alle Knöpfe und Felder mindestens 44 Punkte hoch', not klein, klein)
        eng = pg.evaluate("""() => { const o = []; for (const l of document.querySelectorAll('.stp li')) { const a = l.querySelector('.nm').getBoundingClientRect(), c = l.querySelector('.chg'); if (c.scrollWidth > c.clientWidth + 1 || c.getBoundingClientRect().right > l.getBoundingClientRect().right || (a.right > c.getBoundingClientRect().left + 1 && a.bottom > c.getBoundingClientRect().top + 1)) o.push(l.textContent.slice(0, 40)); } for (const i of document.querySelectorAll('.leg span:not([hidden]) i')) if (i.getBoundingClientRect().width < 8) o.push('Legende ohne Farbpunkt'); for (const s of document.querySelectorAll('.leg span:not([hidden])')) if (s.scrollWidth > s.clientWidth + 1) o.push('Legende ragt heraus: ' + s.textContent); return o; }""")
        soll(f'{g}: „Zum Ideal“ ohne Überlappung, Legende mit Farbpunkten', not eng, eng)
        punkt = pg.evaluate(r"""() => { const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), o = []; while (w.nextNode()) { const t = w.currentNode; if (/^(SCRIPT|STYLE)$/.test(t.parentElement.tagName)) continue; if (/(^|\s)\d+\.\d{1,2}(?!\d|\.\d)(\s|$|–)/.test(t.data)) o.push(t.data.trim().slice(0, 80)); } return o; }""")
        soll(f'{g}: überall Dezimalkomma', not punkt, punkt)
        if BILDER: pg.evaluate('scrollTo(0, 0)'); pg.screenshot(path=f'{BILDER}/web-{g}.png', full_page=True)
        pg.context.close()


def bedienen(b):
    pg = seite(b); lade(pg, DEMO)
    soll('nach dem Laden steht der Verlauf im Bild', abs(pg.evaluate("document.querySelector('#verlauf').getBoundingClientRect().top")) < 200, pg.evaluate("document.querySelector('#verlauf').getBoundingClientRect().top"))
    kaputt = os.path.join(TMP, 'KAPUTT.BIN'); open(kaputt, 'wb').write(b'xx' * 50); leer = os.path.join(TMP, 'LEER.BIN'); open(leer, 'wb').close()
    pg.set_input_files('#file', [kaputt, leer, FAHRT]); pg.wait_for_function("document.querySelector('#title').textContent == 'alt_intern_v3.BIN'"); pg.wait_for_timeout(700)
    t = pg.evaluate("document.body.innerText"); soll('zwei kaputte Dateien und eine gute: beide werden genannt, die gute ist offen', 'KAPUTT.BIN' in t and 'LEER.BIN' in t, pg.evaluate("document.querySelector('#msg').innerText + ' | ' + document.querySelector('#warnline').innerText"))
    pg.evaluate("scrollTo(0, 0)"); pg.set_input_files('#file', [kaputt]); pg.wait_for_timeout(500)
    im_bild = pg.evaluate("""() => { const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); while (w.nextNode()) if (w.currentNode.data.includes('KAPUTT.BIN')) { const r = w.currentNode.parentElement.getBoundingClientRect(); if (r.height && r.top >= 0 && r.bottom <= innerHeight) return true; } return false; }""")
    soll('Fehlermeldung zu einer kaputten Datei ist zu sehen, ohne zu blättern', im_bild)
    # Sprünge und Durchschläge führen zur Stelle im Verlauf
    lade(pg, DEMO); n = pg.evaluate("document.querySelectorAll('#dets button[data-t]').length"); pg.evaluate("document.querySelector('#dets button[data-t]').click()"); pg.wait_for_timeout(300)
    soll('Klick auf eine Stelle zeigt 6 s Ausschnitt', n > 0 and re.search(r'\b6([.,]0)? s\)', pg.inner_text('#sub')), (n, pg.inner_text('#sub')))
    soll('keine Meldung in der Konsole', not pg.fehler, pg.fehler); pg.context.close()


def einstellungen(b):
    # Kalibrierung mit Dezimalkomma
    pg = seite(b); pg.fill('#c_fcal', '15,5; 0\n60,5; 42,5\n100 80,5\n140, 160'); pg.evaluate("document.querySelector('#cf').requestSubmit()"); pg.wait_for_timeout(300)
    cal = pg.evaluate("JSON.parse(localStorage.getItem('fwt.v1.cfg')).front.cal"); soll('Kalibrierung mit Dezimalkomma wird richtig gelesen', cal == [[15.5, 0], [60.5, 42.5], [100, 80.5], [140, 160]], cal)
    # Sichern und auf einem anderen Gerät laden: Räder, Hinterbaukurve, nichts überschreiben
    pg.fill('#c_rcurve', '13, 37\n26, 72\n39, 104\n52, 134\n65, 160'); pg.evaluate("document.querySelector('#cf').requestSubmit()"); pg.fill('#bikeName', 'Decoy'); pg.dispatch_event('#bikeName', 'change')
    pg.evaluate("document.querySelector('#bikeNew').click()"); pg.wait_for_timeout(200); pg.fill('#bikeName', 'Hardtail'); pg.dispatch_event('#bikeName', 'change'); pg.fill('#c_fhub', '130'); pg.evaluate("document.querySelector('#cf').requestSubmit()"); pg.wait_for_timeout(200)
    with pg.expect_download() as d: pg.click('#exp')
    sich = os.path.join(TMP, 'sicherung.json'); d.value.save_as(sich); pg.context.close()
    raeder = "(() => { const b = JSON.parse(localStorage.getItem('fwt.v1.bikes')); return { aktiv: b.list.find(x => x.id === b.active).name, list: Object.fromEntries(b.list.map(x => [x.name, [x.cfg.front.hub, (x.cfg.rear.curve || []).length]])), zahl: b.list.length } })()"
    pg = seite(b); pg.set_input_files('#imp', sich); pg.wait_for_timeout(500); r = pg.evaluate(raeder)
    soll('Sicherung auf neuem Gerät: beide Räder da, mit Hinterbaukurve, das zuletzt benutzte ist aktiv', r['list'] == {'Decoy': [180, 5], 'Hardtail': [130, r['list'].get('Hardtail', [0, 0])[1]]} and r['aktiv'] == 'Hardtail', r)
    pg.set_input_files('#imp', sich); pg.wait_for_timeout(500); soll('dieselbe Sicherung zweimal geladen: nichts doppelt', pg.evaluate(raeder)['zahl'] == 2, pg.evaluate(raeder)); pg.context.close()
    pg = seite(b); pg.fill('#bikeName', 'Mein Enduro'); pg.dispatch_event('#bikeName', 'change'); pg.fill('#c_fhub', '170'); pg.evaluate("document.querySelector('#cf').requestSubmit()"); pg.wait_for_timeout(200)
    pg.set_input_files('#imp', sich); pg.wait_for_timeout(500); r = pg.evaluate(raeder); soll('Sicherung laden überschreibt das eigene Rad nicht', r['list'].get('Mein Enduro', [0])[0] == 170 and r['aktiv'] == 'Mein Enduro' and pg.input_value('#c_fhub') == '170' and {'Decoy', 'Hardtail'} <= set(r['list']), r)
    soll('keine Meldung in der Konsole', not pg.fehler, pg.fehler); pg.context.close()


def ohne_internet(b):
    # Handy hängt im WLAN des Loggers: verbunden, aber ohne Internet. Die Seite muss trotzdem schnell da sein
    pg = seite(b, sw='allow'); pg.evaluate('navigator.serviceWorker.ready'); pg.wait_for_timeout(1500); pg.reload(); pg.wait_for_timeout(500); langsam.set(); t = time.time()
    try: pg.goto(URL, wait_until='commit', timeout=15000); pg.wait_for_function("document.querySelector('#title') && document.querySelector('#title').textContent != 'Kein Lauf geladen'", timeout=15000); d = time.time() - t
    except Exception as e: d = 99
    langsam.clear(); soll(f'im WLAN ohne Internet öffnet sich die Seite nach {d:.1f} s aus dem Zwischenspeicher', d < 8); pg.context.close()


if __name__ == '__main__':
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=['--no-sandbox'])
        for f in (ansichten, bedienen, einstellungen, ohne_internet):
            if len(sys.argv) < 2 or any(w in f.__name__ for w in sys.argv[1:]):
                try: f(b)
                except Exception as e: soll(f.__name__ + ' bricht ab', False, e)
        b.close()
    shutil.rmtree(TMP, ignore_errors=True); print('FEHLER GESAMT', schlecht); sys.exit(1 if schlecht else 0)
