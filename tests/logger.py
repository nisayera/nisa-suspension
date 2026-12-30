#!/usr/bin/env python3
"""Bedient die Seite des Loggers im echten Browser. Dahinter läuft die echte Firmware im Nachbau.

  python3 tests/logger.py                braucht g++, playwright und Chrome
  BILDER=/pfad python3 tests/logger.py   legt Bildschirmfotos ab
Läuft nicht bei GitHub mit. Finger werden als echte Berührung geschickt: Halten und Loslassen verhält sich anders als ein Klick."""
import math, os, shutil, subprocess, sys
HIER = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HIER, '../firmware/test'))
from logger_im_browser import Logger, server
from playwright.sync_api import sync_playwright

BILDER = os.environ.get('BILDER')
CHROME = os.environ.get('CHROME') or next((p for p in ('/usr/bin/google-chrome', shutil.which('chromium') or '') if p and os.path.exists(p)), None)
schlecht = 0


def soll(name, ok, det=''):
    global schlecht
    print(('ok     ' if ok else 'FEHLER ') + name + ('' if ok else '\n       ' + str(det)[:900])); schlecht += not ok


class Seite:
    def __init__(self, b, breit=390, hoch=844, farbe='dark', vorher=(), **env):
        self.l = Logger(zustand='/tmp/fw/seite.bin', **{'DREH': '22', 'RAUSCH': .7, 'MITSD': 1, **env}); self.s = server(self.l)
        for z in vorher: self.l.welt(z)
        self.cx = b.new_context(viewport={'width': breit, 'height': hoch}, is_mobile=True, has_touch=True, device_scale_factor=2, color_scheme=farbe, locale='de-DE', timezone_id='Europe/Berlin')
        self.g = self.cx.new_page(); self.fehler = []; self.posts = []
        self.g.on('console', lambda m: self.fehler.append(m.text) if m.type in ('error', 'warning') else None); self.g.on('pageerror', lambda e: self.fehler.append('Absturz: ' + str(e)))
        self.g.on('request', lambda r: self.posts.append(r.url.split('/', 3)[3].split('?')[0]) if r.method == 'POST' else None)
        self.g.goto(f'http://127.0.0.1:{self.s.server_address[1]}/'); self.g.wait_for_function('J'); self.warte(400); self.finger = self.cx.new_cdp_session(self.g)

    def warte(self, ms): self.g.wait_for_timeout(ms)
    def tippe(self, w): self.g.tap(w); self.warte(350)
    def halte(self, w, ms):
        r = self.g.locator(w).bounding_box(); p = {'x': r['x'] + r['width'] / 2, 'y': r['y'] + r['height'] / 2}
        self.finger.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [p]}); self.warte(ms); self.finger.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []}); self.warte(900)
    def text(self, w): return self.g.inner_text(w)
    def breite(self): return self.g.evaluate('document.documentElement.scrollWidth - document.documentElement.clientWidth')
    def bild(self, n):
        if BILDER: self.g.screenshot(path=os.path.join(BILDER, n + '.png'))
    def ende(self): self.cx.close(); self.s.shutdown(); self.l.ende()


FERTIG = ('nullen', 'halt=90', 'halt=0', 'warte=2.5', 'halt=90', 'halt=0', 'warte=2.5')


def strom(b):
    """Logger V3: Akku, Abschaltzeit, Ausschalten"""
    s = Seite(b, vorher=FERTIG, MITSD='', V3=1, AKKU=3950); s.warte(300)
    soll('V3: Akkustand auf der Startseite', 'Akku 80 %' in s.text('#sub') or 'Akku 79 %' in s.text('#sub'), s.text('#sub')); s.bild('v3_start')
    s.tippe('nav a[href="#einrichten"]'); s.tippe('[data-w=logger]'); soll('V3: Feld Akku und Strom', s.g.is_visible('#strom') and '3,9' in s.text('#akt') and s.g.input_value('#nach') == '20' and s.g.is_visible('#austxt'), s.text('#logger')); s.g.evaluate("$('strom').scrollIntoView()"); s.warte(200); s.bild('v3_strom')
    s.g.select_option('#nach', '60'); s.warte(500); soll('V3: Abschaltzeit wird übernommen', s.g.evaluate('J.nach') == 60 and s.g.input_value('#nach') == '60')
    s.tippe('#spar'); s.warte(300); soll('V3: WLAN sparen einschalten', s.g.evaluate('J.spar') == 1 and s.g.get_attribute('#spar', 'aria-checked') == 'true')
    s.tippe('#akab summary'); s.g.fill('#akv', '4,00'); s.g.keyboard.press('Enter'); s.warte(700); soll('V3: Akku abgleichen', abs(s.g.evaluate('J.akku') - 4000) < 30, s.g.evaluate('J.akku'))
    s.tippe('nav a[href="#fahrten"]'); soll('V3: keine Suche nach einer SD-Karte', not s.g.is_visible('#sdb'))
    soll('V3: nichts ragt über den Rand', s.breite() <= 0); s.l.welt('akku=3520'); s.l.zeit(200); s.tippe('nav a[href="#live"]'); s.warte(500); soll('V3: Warnung bei fast leerem Akku', 'Akku fast leer' in s.text('#tips'), s.text('#tips')); s.bild('v3_leer')
    soll('V3: keine Fehler in der Konsole', not s.fehler, s.fehler); s.ende()
    s = Seite(b, vorher=FERTIG, MITSD='', V3=1); s.tippe('nav a[href="#einrichten"]'); s.tippe('[data-w=logger]'); soll('V3 ohne Widerstände: Hinweis statt Akkustand', 'zwei Widerstände' in s.text('#akt') and 'Akku' not in s.text('#held') and not s.g.is_visible('#akab'), s.text('#akt')); s.ende()
    s = Seite(b, vorher=FERTIG); s.tippe('nav a[href="#einrichten"]'); s.tippe('[data-w=logger]'); soll('altes Board: kein Feld Akku und Strom', not s.g.is_visible('#strom') and not s.g.is_visible('#austxt')); s.ende()


def aufnahme(b):
    s = Seite(b, vorher=FERTIG); soll('Startseite: bereit, beide Sensoren', s.text('#state') == 'Bereit' and s.g.is_visible('#front') and s.g.is_visible('#rear') and not s.text('#tips'), s.text('main'))
    s.l.welt('schuettel=60,5,30'); s.tippe('#rec'); s.warte(800); soll('ein Tipp startet die Aufnahme', s.g.evaluate('rec') and s.posts.count('start') == 1, s.posts)
    s.tippe('#pin'); s.warte(600); soll('Pin setzen', '1 Pin' in s.text('#sub'), s.text('#sub'))
    s.tippe('#rec'); s.halte('#rec', 500); soll('Tippen und zu kurzes Halten beenden nicht', s.g.evaluate('rec') and 'stop' not in s.posts, s.posts); s.bild('aufnahme')
    s.halte('#rec', 1300); s.warte(1200); soll('1 Sekunde halten beendet, Loslassen startet keine neue', not s.g.evaluate('rec') and s.posts.count('stop') == 1 and s.posts.count('start') == 1, s.posts)
    soll('Fahrtwerte stehen auf der Startseite', 'Fahrt 1' in s.text('#fahrt') and 'Durchschläge' in s.text('#fahrt') and s.g.get_attribute('#fahrt a', 'href') == '/auswertung?f=RUN_0001.BIN', s.text('#fahrt')); s.bild('fahrt')
    s.tippe('nav a[href="#fahrten"]'); soll('Liste der Fahrten', 'Fahrt 1' in s.text('#files'), s.text('#files'))
    s.g.click('#files a.p'); s.g.wait_for_function("document.querySelector('#title') && document.querySelector('#title').textContent != 'Kein Lauf geladen'", timeout=30000); soll('Auswerten öffnet die Auswertung mit dieser Fahrt, gleiche Schrift', s.g.evaluate("document.fonts.check('700 20px \"Barlow Condensed\"') && [...document.fonts].some(f => f.status == 'loaded')")); s.bild('auswertung')
    s.g.click('#zurueck'); s.g.wait_for_function('J'); s.warte(500); soll('zurück landet wieder bei den Fahrten', s.g.is_visible('#fahrten') and not s.g.is_visible('#live'))
    s.tippe('[data-del]'); s.tippe('#nein'); vor = 'del' in s.posts; s.tippe('[data-del]'); s.tippe('#ja'); s.warte(900); soll('Löschen fragt vorher nach', not vor and s.posts.count('del') == 1 and 'Noch keine Fahrten' in s.text('#files'), s.text('#files'))
    s.g.evaluate("$('rec').focus()"); s.g.keyboard.press('Enter'); s.warte(900); lief = s.g.evaluate('rec'); s.g.evaluate("$('rec').focus()"); s.g.keyboard.press('Enter'); s.warte(300); s.g.click('#ja'); s.warte(1200); soll('Tastatur: Enter startet, beim Beenden fragt sie nach', lief and not s.g.evaluate('rec'))
    soll('keine Fehler in der Konsole', not s.fehler, s.fehler); s.ende()


def einrichten(b):
    s = Seite(b); soll('neu: Hinweis mit Knopf zum Einrichten', s.text('#state') == 'Fast bereit' and s.g.locator('[data-geh=front]').count() == 1 and not s.g.is_visible('#kurve'), s.text('main'))
    s.tippe('[data-geh=front]'); s.tippe('[data-t=marke][data-c=front]'); s.warte(500); s.l.welt('vorn=-250'); s.warte(1500); t = s.text('#frontw'); s.bild('einrichten')
    soll('Einbau-Check zeigt Länge und Urteil', '250 mm' in t and 'Passt' in t, t); s.tippe('#frontw [data-t=null]'); s.warte(500); soll('Einbau-Check fertig', 'Fertig eingerichtet' in s.text('#frontg') and s.g.is_visible('#frontf'), s.text('#fronte'))
    s.tippe('#wahl [data-w=rear]'); s.tippe('#rearn [data-t=null]'); s.warte(400); t = s.text('#rearr'); soll('nur Nullpunkt: danach Schritt 3', 'einfedern' in t and s.g.locator('#rearw li.jetzt').inner_text().startswith('Einmal'), t)
    s.l.welt('hinten=45'); s.l.welt('hinten=0'); s.l.welt('warte=2.5'); s.warte(600); soll('einmal tief einfedern, dann fertig', 'Fertig eingerichtet' in s.text('#rearg') and not s.g.is_visible('#rearw'), s.text('#reare'))
    s.g.evaluate("$('frontw').closest('.pan')"); s.tippe('#wahl [data-w=front]'); s.g.locator('#fronte summary').first.tap(); s.g.fill('#fronth', '170'); s.g.press('#fronth', 'Enter'); s.g.evaluate("$('fronth').blur()"); s.warte(700); soll('Federweg wird gespeichert', s.g.evaluate('J.front.hub') == 170, s.posts)
    s.tippe('#wahl [data-w=logger]'); s.tippe('#auto'); s.warte(400); soll('Automatik lässt sich einschalten', s.g.get_attribute('#auto', 'aria-checked') == 'true' and s.g.evaluate('J.au') == 1)
    s.tippe('#thema [data-th=light]'); hell = s.g.evaluate("getComputedStyle(document.body).backgroundColor"); s.g.reload(); s.g.wait_for_function('J'); soll('helle Darstellung bleibt nach dem Neuladen', hell == 'rgb(243, 245, 247)' == s.g.evaluate("getComputedStyle(document.body).backgroundColor"), hell)
    s.g.evaluate("zeige('einrichten');waehle('logger');$('testb').click()"); s.warte(600); soll('Anschlusstest lässt sich ansehen', 'Sensor Gabel: gefunden' in s.text('#testt'), s.text('#testt')); soll('keine Fehler in der Konsole', not s.fehler, s.fehler); s.ende()


def messen(b):
    s = Seite(b, vorher=FERTIG); s.tippe('nav a[href="#messen"]'); s.tippe('#sagb'); s.warte(500); vor = s.text('#ansage'); s.l.welt('halt=35'); s.warte(4200); t = s.text('#mess'); s.bild('sag')
    soll('Sag: wartet auf den Fahrer und misst dann von selbst', 'Aufsitzen' in vor and 'Fertig' in t and 'Passt.' in t and '19%' in t.replace(' ', '').replace('\n', ''), t)
    s.tippe('#fertig'); soll('Sag: letzter Wert bleibt stehen', 'Gabel 19 %' in s.text('#sagalt'), s.text('#sagalt'))
    s.tippe('#zugb'); s.warte(1800); vor = s.text('#ansage'); s.l.welt('halt=130'); s.l.welt('halt=35'); s.warte(3500); t = s.text('#mess'); s.bild('zugstufe')
    soll('Zugstufe: Ablauf bis zum Ergebnis', 'kräftig' in vor and 'Fertig' in t and 'nachgeschwungen' in t and 'ähnlich schnell' in t, (vor, t))
    # Rechnung gegen eine gedämpfte Schwingung, deren Rückweg genau bekannt ist
    for f, d in ((1.6, .75), (2.2, .35), (2.2, .15), (1.2, 1.4)):
        w = 2 * math.pi * f
        def x(t, w=w, d=d):
            if d < 1: q = w * math.sqrt(1 - d * d); return math.exp(-d * w * t) * (math.cos(q * t) + d * w / q * math.sin(q * t))
            q = w * math.sqrt(d * d - 1); a, c = -d * w + q, -d * w - q; return (c * math.exp(a * t) - a * math.exp(c * t)) / (c - a)
        r = next(i / 1000 for i in range(9000) if x(i / 1000) <= .1); feder = 55; bis = [x(i / 1000) * feder for i in range(6000)]; n, seite = 0, 1
        for v in bis:
            if seite > 0 and v < -3: n += 1; seite = -1
            elif seite < 0 and v > 3: n += 1; seite = 1
        kurve = [360 + 4 * (i % 3 - 1) for i in range(90)] + [360 + feder * 18 * math.sin(math.pi / 2 * i / 8) for i in range(8)] + [360 + feder * 18 * x(i / 50) for i in range(260)]
        e = s.g.evaluate('([a,h]) => { for (let n = 100; n <= a.length; n += 7) { const r = auswerten(a.slice(0, n), h); if (r.phase == 3) return { r: r.r, p: r.pendel, m: r.m, n } } return null }', [kurve, 180])
        soll(f'Zugstufe rechnet richtig bei {f} Hz, Dämpfung {d}: {r:.2f} s, {n}× nachgeschwungen', e and abs(e['r'] - r) < .025 and e['p'] == n and abs(e['m'] - 75) < 1.5, e)
    soll('Zugstufe: ohne Bewegung kein Ergebnis', s.g.evaluate('auswerten(Array(300).fill(360),180).phase') == 1); soll('Zugstufe: Lücken stören nicht', s.g.evaluate('auswerten([null,null,...Array(30).fill(360)],180).phase') == 0)
    soll('keine Fehler in der Konsole', not s.fehler, s.fehler); s.ende()


def zustaende(b):
    s = Seite(b, vorher=('post=/zero?ch=front', 'vorn=90', 'vorn=0', 'warte=2.5'), SENSOR='01'); soll('nur Gabel: bereit, Dämpfer fehlt ohne Fehlermeldung', s.text('#state') == 'Bereit' and not s.g.is_visible('#rear') and s.g.is_visible('#front'), s.text('main')); s.bild('nur_gabel')
    s.tippe('nav a[href="#einrichten"]'); s.tippe('#wahl [data-w=rear]'); soll('nur Gabel: Einrichten erklärt den fehlenden Dämpfer', 'Kein Sensor' in s.text('#rearg') and not s.g.is_visible('#rearn'), s.text('#reare')); s.tippe('nav a[href="#messen"]'); s.tippe('#sagb'); s.l.welt('vorn=35'); s.warte(4200); soll('nur Gabel: Sag geht', 'Fertig' in s.text('#ansage') and 'Dämpfer' not in s.text('#sagv'), s.text('#mess')); s.ende()
    s = Seite(b, SENSOR='00'); soll('ohne Sensoren: klare Ansage', 'Kein Sensor angeschlossen' in s.text('#tips'), s.text('main')); s.s.shutdown(); s.s.server_close(); s.warte(1500); soll('Verbindung weg: steht da', s.text('#state') == 'Getrennt' and 'getrennt' in s.text('#netz'), s.text('#kopf')); s.cx.close(); s.l.ende()
    for w, h, farbe in ((360, 640, 'light'), (320, 568, 'dark'), (430, 932, 'light'), (844, 390, 'dark'), (1280, 800, 'light')):
        s = Seite(b, w, h, farbe, vorher=FERTIG); raus = []; s.l.welt('schuettel=60,5,30')
        for t in ('live', 'fahrten', 'messen', 'einrichten'):
            s.g.evaluate(f"zeige('{t}')"); s.warte(250)
            for c in (['front', 'rear', 'logger'] if t == 'einrichten' else ['']):
                if c: s.g.evaluate(f"waehle('{c}')"); s.g.evaluate("document.querySelectorAll('details').forEach(d=>d.open=true)")
                if s.breite(): raus.append((t, c, s.breite()))
                raus += [(t, c, x) for x in s.g.evaluate("[...document.querySelectorAll('button,.b,nav a,summary,input,select')].filter(e=>e.offsetParent&&(e.scrollWidth>e.clientWidth+1||e.offsetHeight<44)).map(e=>e.textContent.trim().slice(0,30)+' '+e.offsetHeight)")]
        s.g.evaluate("zeige('live')"); s.tippe('#rec'); s.warte(900); raus += [('rec', s.breite())] if s.breite() else []; soll(f'{w} x {h} {farbe}: nichts läuft über, alles groß genug zum Tippen', not raus and not s.fehler, (raus, s.fehler)); s.bild(f'gross_{w}'); s.ende()


if __name__ == '__main__':
    subprocess.run([sys.executable, os.path.join(HIER, '../tools/seiten_bauen.py'), '--pruefen'], check=True)
    if BILDER: os.makedirs(BILDER, exist_ok=True)
    nur = sys.argv[1:]
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=CHROME)
        for t in (aufnahme, einrichten, messen, strom, zustaende):
            if not nur or t.__name__ in nur: t(br)
        br.close()
    print('FEHLER GESAMT', schlecht); sys.exit(schlecht > 0)
