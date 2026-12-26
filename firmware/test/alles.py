"""Lässt die echte Firmware in einem ESP32-Nachbau laufen: Fahrten, voller Speicher, Stromausfälle, Neustarts.

Aufruf:  python3 alles.py              alles (braucht g++ und node)
         python3 alles.py taster sd    nur Teile, deren Name eines der Wörter enthält
         FIRMWARE=/pfad/alt.ino python3 alles.py taster    andere Firmware prüfen (Gegenprobe)
Der Nachbau hat virtuelle Zeit, ein AS5600-Modell und Flash, der nur Bits löschen kann. Befehle stehen in sim.cpp."""
import fcntl, itertools, json, os, random, re, struct, subprocess, sys

os.chdir(os.path.dirname(os.path.abspath(__file__)))
os.makedirs('/tmp/fw', exist_ok=True)
SPERRE = open('/tmp/fw/.sperre', 'w'); fcntl.flock(SPERRE, fcntl.LOCK_EX)   # zwei Läufe gleichzeitig würden sich die Dateien in /tmp/fw überschreiben
FW = os.environ.get('FIRMWARE')
subprocess.run(['g++', '-std=c++17', '-O1', '-w', '-I.', *(['-DFIRMWARE="%s"' % os.path.abspath(FW)] if FW else []), 'sim.cpp', '-o', '/tmp/fw/sim'], check=True)
S = '/tmp/fw/st.bin'
F = 0
TEILE = []


def teil(f):
    TEILE.append(f)
    return f


def sim(*a, **env):
    e = {**os.environ, **{k: str(v) for k, v in env.items()}}
    r = subprocess.run(['/tmp/fw/sim', S, *a], capture_output=True, text=True, errors='replace', env=e, timeout=300)
    return r.returncode, r.stdout + r.stderr


def neu(voll=False):
    """Fabrikneuer Speicher. voll=True: es liegt noch etwas Fremdes darin"""
    open(S, 'wb').write((os.urandom(0x260000) if voll else b'\xff' * 0x260000) + b'\0\0\0\0')
    open('/tmp/fw/wahr.txt', 'w').close()


def js(*n):
    """Aufnahmen mit der Auswertung der Webseite gegen die wahre Bewegung prüfen"""
    r = subprocess.run(['node', 'pruef.js', *n], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


def info(*n):
    """Eckdaten von Aufnahmen: Zeiten, Pins, Lücken"""
    r = subprocess.run(['node', 'pruef.js', 'info', *n], capture_output=True, text=True)
    return [json.loads(l) for l in r.stdout.splitlines()] if r.returncode == 0 else [{'fehler': r.stderr}]


def soll(n, ok, t=''):
    global F
    print(('ok     ' if ok else 'FEHLER ') + n, '' if ok else '\n' + str(t)[:6000] if os.environ.get('LANG_AUS') else '\n' + str(t)[:900])
    F += not ok


def live(o):
    """alle Antworten von /live aus der Ausgabe, in der Reihenfolge"""
    return [json.loads(m) for m in re.findall(r'^live 200 (\{.*\})$', o, re.M)]


def nvs(**neu_):
    """Einstellungsspeicher lesen, dabei Werte ändern (None = löschen)"""
    b = open(S, 'rb').read(); fl, rest = b[:0x260000], b[0x260000:]; n = struct.unpack('<i', rest[:4])[0]
    d = {rest[4 + i * 40:36 + i * 40].split(b'\0')[0].decode(): struct.unpack('<d', rest[36 + i * 40:44 + i * 40])[0] for i in range(n)}
    for k, v in neu_.items():
        if v is None: d.pop(k, None)
        else: d[k] = v
    if neu_: open(S, 'wb').write(fl + struct.pack('<i', len(d)) + b''.join(k.encode().ljust(32, b'\0') + struct.pack('<d', v) for k, v in d.items()))
    return d


def start(o):
    return re.search(r'start .*?/(RUN_\d+\.BIN)', o)[1]


@teil
def fahrten():
    neu(True); c, o = sim('nullen', 'fahrt=120', 'dl=/RUN_0001.BIN'); c2, j = js('RUN_0001.BIN')
    soll('erste Fahrt 120 s, altes Dateisystem im Speicher', c == 0 and c2 == 0, o + j); print('   ', j.strip())
    for last in (0, 10, 30, 55):
        c, o = sim('fahrt=40', LAST=last); n = start(o); sim('dl=/' + n); c2, j = js(n)
        soll(f'Neustart mit {last} mm Vorlast', c == 0 and c2 == 0, o + j)


@teil
def ausgehaengt():
    # Schnur beim Einschalten ausgehängt (so weit ist sie eingezogen), danach eingehängt. Box V1 bis 200 mm, V2 bis 290 mm
    for dreh, wege in (('11', (186, 190, 194)), ('22', (186, 240, 285))):
        # Richtung noch nicht bestätigt (nur 60 mm eingefedert): Nach dem Einhängen muss die Anzeige trotzdem stimmen, sobald das Rad kurz steht
        neu(); sim('nullen', 'halt=60', 'halt=0', 'warte=1', DREH=dreh); c, o = sim('halt=0', 'warte=2.5', 'live', 'fahrt=40', 'dl=/RUN_0001.BIN', 'halt=0', 'warte=2.5', 'live', LAST=wege[-1], DREH=dreh); l = live(o); c2, j = js('RUN_0001.BIN')
        soll(f'Box V{dreh[0]}: Richtung noch vorläufig, mit ausgehängter Schnur ({wege[-1]} mm) eingeschaltet, eingehängt: Anzeige und Fahrt stimmen, danach steht sie fest', c == c2 == 0 and all(abs(x[k]['mm']) < 1 for x in l for k in ('front', 'rear')) and l[1]['front']['ri'] == l[1]['rear']['ri'] == 2, o + j)
        neu(); c, o = sim('nullen', 'halt=90', 'halt=0', 'warte=1', DREH=dreh)
        for last in wege:
            c, o = sim('live', 'halt=0', 'live', 'fahrt=40', LAST=last, DREH=dreh); n = start(o); sim('dl=/' + n); c2, j = js(n)
            lv = [round(l[k]['mm'], 2) for l in live(o)[1:2] for k in ('front', 'rear')]
            soll(f'Box V{dreh[0]}: Einschalten mit ausgehängter Schnur ({last} mm), dann einhängen: Anzeige {lv}', c == 0 and c2 == 0 and len(lv) == 2 and all(abs(v) < 1 for v in lv), o + j)
        # Umdrehung falsch erwischt (beim Einschalten saß jemand auf dem Rad): entlastet stehen lassen stellt es richtig
        c, o = sim('live', 'halt=0', 'warte=3', 'live', 'halt=50', 'live', LAST=70, DREH=dreh, RAUSCH=.7); l = live(o)
        soll(f'Box V{dreh[0]}: mit 70 mm Last eingeschaltet (Anzeige {l[0]["front"]["mm"]:.0f} mm), entlastet 3 s stehen: {l[1]["front"]["mm"]:.1f} mm', c == 0 and abs(l[1]['front']['mm']) < .2 and abs(l[2]['front']['mm'] - 50) < .2, o)


@teil
def richtung():
    name = {'1': 'V1', '2': 'V2'}
    for d in ('11', '22', '12', '21'):   # hinten, vorne
        wer = f'hinten {name[d[0]]}, vorne {name[d[1]]}'
        neu(); c, o = sim('nullen', 'live', 'vorn=60', 'live', 'hinten=25', 'live', 'halt=0', 'live', 'halt=90', 'halt=0', 'warte=1', 'live', DREH=d); l = live(o); e = nvs()
        ok = [l[0]['front']['ri'], l[0]['rear']['ri']] == [0, 0] and l[1]['front']['ri'] == 1 and l[1]['rear']['ri'] == 0 and l[2]['rear']['ri'] == 1 \
            and abs(l[1]['front']['mm'] - 60) < .1 and abs(l[2]['rear']['mm'] - 25) < .1 and all(abs(l[3][k]['mm']) < .1 for k in ('front', 'rear')) \
            and (e['rdir'], e['fdir']) == tuple(-1 if x == '1' else 1 for x in d) and e['rok'] == e['fok'] == 1 and l[4]['front']['ri'] == l[4]['rear']['ri'] == 2
        soll(f'Drehrichtung von selbst erkannt und gespeichert: {wer}', c == 0 and ok, o + str(e))
        c, o = sim('fahrt=40', DREH=d, LAST=30); n = start(o); sim('dl=/' + n); c2, j = js(n); soll('  nach Neustart mit 30 mm Vorlast stimmt die Fahrt', c == 0 and c2 == 0 and 'Richtung' not in j, o + j)
        neu(); c, o = sim('nullen', 'warte=20', 'live', 'vorn=60', 'hinten=25', 'live', 'halt=0', 'warte=1', DREH=d, RAUSCH=.7); c1, o1 = sim('halt=0', 'warte=1', 'halt=60', 'live', DREH=d, RAUSCH=.7); l = live(o) + live(o1)
        soll('  auch mit Sensorrauschen', c == c1 == 0 and l[0]['front']['ri'] == l[0]['rear']['ri'] == 0 and l[1]['front']['ri'] == l[1]['rear']['ri'] == 1 and all(abs(x['front']['mm'] - 60) < .2 for x in l[1:]) and abs(l[1]['rear']['mm'] - 25) < .2, o + o1)
    # Einstellungen aus älterer Firmware haben den Eintrag "ok" nicht: Nullpunkt und Richtung bleiben gültig, nichts wird neu erkannt
    neu(); sim('nullen', 'halt=60', 'halt=0', 'warte=1'); alt = nvs(rok=None, fok=None); c, o = sim('live', 'halt=0', 'halt=70', 'live', 'halt=0', LAST=20); l = live(o); e = nvs()
    soll('alte Einstellungen ohne Richtungseintrag bleiben gültig', c == 0 and l[0]['front']['ri'] == 2 and abs(l[0]['front']['mm'] - 20) < .1 and abs(l[1]['front']['mm'] - 70) < .1 and l[1]['front']['rn'] == 0 and e['fdir'] == alt['fdir'] == -1, o)
    for d in ('11', '22'):
        w = f"Box {name[d[0]]}"
        neu(); c, o = sim('nullen', *['vorn=6,.1', 'vorn=-6,.1', 'vorn=9,.1', 'vorn=-9,.1'] * 3, 'vorn=0', 'live', 'vorn=50', 'live', DREH=d); l = live(o)
        soll(f'{w}: Wackeln bis 9 mm nach dem Nullpunkt entscheidet nichts, danach stimmt die Richtung', c == 0 and l[0]['front']['ri'] == 0 and l[1]['front']['ri'] == 1 and abs(l[1]['front']['mm'] - 50) < .1, o)
        neu(); c, o = sim('halt=18', 'nullen', 'halt=0', 'live', 'halt=70', 'live', 'halt=0', 'warte=1', DREH=d); l = live(o); e = nvs()
        soll(f'{w}: Nullpunkt bei belastetem Rad gesetzt, die Richtung stimmt nach dem ersten Einfedern trotzdem', c == 0 and abs(l[1]['front']['mm'] - 52) < .1 and e['fdir'] == (-1 if d == '11' else 1), o + str(e))
        # Strom weg, bevor das Rad bewegt wurde: beim nächsten Mal erkennen. Auch wenn die Schnur dabei noch ausgehängt war
        for last in (0, 240):
            neu(); sim('nullen', DREH=d); c, o = sim('live', 'halt=0', 'warte=1', 'live', 'halt=60', 'live', 'halt=0', 'live', DREH=d, LAST=last); l = live(o)
            soll(f'{w}: Neustart vor der ersten Bewegung, Schnur {"eingehängt" if not last else "erst danach eingehängt"}', c == 0 and l[1]['front']['ri'] == 0 and abs(l[1]['front']['mm']) < .1 and l[2]['front']['ri'] == 1 and abs(l[2]['front']['mm'] - 60) < .1 and abs(l[3]['front']['mm']) < .1, o)
        # Aufnahme gleich nach dem Nullpunkt: in der Datei darf sich die Richtung nicht mittendrin ändern
        neu(); c, o = sim('nullen', 'fahrt=40', 'dl=/RUN_0001.BIN', 'warte=1', 'halt=0', 'halt=60', 'live', DREH=d); c2, j = js('RUN_0001.BIN'); l = live(o)
        soll(f'{w}: Aufnahme direkt nach dem Nullpunkt ist auswertbar, danach ist die Richtung erkannt', c == 0 and c2 == 0 and l[0]['front']['ri'] == 2 and abs(l[0]['front']['mm'] - 60) < .1, o + j)


@teil
def richtung_belastet():
    # Nullpunkt am stehenden oder sogar besetzten Rad, dann anheben: Das sieht aus wie Einfedern. Fest darf die Richtung erst nach tiefem Einfedern sein
    for d in ('11', '22'):
        w, soll_dir = f'Box V{d[0]}', -1 if d == '11' else 1
        for s in (13, 20, 30, 45):
            neu(); c, o = sim(f'halt={s}', 'nullen', 'halt=0', 'warte=2', 'live', DREH=d); l = live(o)[0]; e = nvs()
            soll(f'{w}: Nullpunkt mit {s} mm Sag, angehoben: noch nicht fest gespeichert, die Seite sagt, was fehlt', c == 0 and l['front']['ri'] == 1 and e['fok'] == 0 and 'einfedern' in l['front'].get('rt', ''), o + str(e))
            for wie, last in (('stehend', s), ('angehoben', 0)) if s < 40 else ():
                st = open(S, 'rb').read(); c, o = sim('live', 'fahrt=60', 'warte=1', 'live', 'dl=/RUN_0001.BIN', 'halt=0', 'warte=2.5', 'halt=90', 'halt=0', 'warte=2.5', DREH=d, LAST=last)
                r = subprocess.run(['node', 'pruef.js', 'RUN_0001.BIN'] if s <= 20 else ['true'], capture_output=True, text=True, env={**os.environ, 'VERSATZ': str(s)}); e = nvs()
                soll(f'{w}: danach aus und {wie} wieder ein, 60 s Fahrt: {"Auswertung stimmt, " if s <= 20 else ""}Richtung danach richtig gespeichert', c == 0 and r.returncode == 0 and e['fdir'] == soll_dir and e['fok'] == 1, r.stdout + str(e) + o)
                open(S, 'wb').write(st)
        # Löschen setzt die Verfolgung zurück wie ein Neustart
        neu(); c, o = sim('halt=20', 'nullen', 'halt=0', 'warte=1', 'delall', 'halt=20', 'warte=2.5', 'halt=100', 'halt=20', 'warte=2.5', 'halt=60', 'live', DREH=d); l = live(o)[0]
        soll(f'{w}: Aufnahmen löschen zwischendurch schadet nicht', c == 0 and l['front']['ri'] == 2 and abs(l['front']['mm'] - 40) < .2 and nvs()['fdir'] == soll_dir, o)
        # In einem Rutsch, ohne Neustart
        neu(); c, o = sim('halt=20', 'nullen', 'halt=0', 'warte=1', 'halt=100', 'halt=0', 'warte=1', 'live', DREH=d); l = live(o)[0]
        soll(f'{w}: nach tiefem Einfedern steht sie fest, und die Seite meldet den zu tiefen Nullpunkt: {l["front"].get("rt")}', c == 0 and l['front']['ri'] == 2 and '20 mm' in l['front'].get('rt', '') and nvs()['fdir'] == soll_dir, o)
        c, o = sim('live', 'nullen', 'halt=100', 'halt=0', 'warte=1', 'live', DREH=d); l = live(o); soll(f'{w}:   der Hinweis bleibt nach dem Neustart und verschwindet mit dem neuen Nullpunkt', c == 0 and '20 mm' in l[0]['front'].get('rt', '') and l[1]['front'].get('rt') == '' and l[1]['front']['ri'] == 2, o)
        # Wer nie tief einfedert: Anzeige stimmt, die Seite nennt den fehlenden Weg, auch nach dem Neustart. Einmal kräftig reicht dann
        neu(); c, o = sim('nullen', 'live', 'halt=30', 'halt=0', 'warte=1', 'live', DREH=d); c2, o2 = sim('live', 'warte=1', 'halt=25', 'live', 'halt=0', 'halt=90', 'live', 'halt=0', 'warte=2.5', 'live', DREH=d); l = live(o); m = live(o2)
        soll(f'{w}: nur 30 mm eingefedert: „{l[1]["front"].get("rt")}“', c == c2 == 0 and l[0]['front']['ri'] == 0 and l[1]['front']['ri'] == 1 and '30' in l[1]['front'].get('rt', '') and '72 mm' in l[1]['front'].get('rt', '') and '26 mm' in l[1]['rear'].get('rt', ''), o)
        soll(f'{w}:   nach dem Neustart stimmt die Anzeige, der Hinweis steht noch da, nach einmal kräftig ist er weg', m[0]['front'].get('rt') and abs(m[1]['front']['mm'] - 25) < .2 and m[1]['front'].get('rt') and m[3]['front']['ri'] == m[3]['rear']['ri'] == 2 and not m[3]['front']['rt'], o2)
        # Nullpunkt bei ausgehängter, ganz eingezogener Schnur gesetzt, dann eingehängt
        neu(); c, o = sim('halt=240', 'nullen', 'halt=0', 'warte=1', 'halt=60', 'halt=0', 'warte=1', 'live', DREH=d); l = live(o)[0]
        soll(f'{w}: Nullpunkt bei ausgehängter Schnur: nichts wird fest, Hinweis „{l["front"].get("rt")}“', c == 0 and l['front']['ri'] < 2 and nvs()['fok'] == 0 and 'einhängen' in l['front'].get('rt', ''), o)
        # Nullpunkt in derselben Sitzung nachgesetzt: nicht noch einmal einfedern müssen
        neu(); c, o = sim('nullen', 'halt=90', 'halt=0', 'warte=1', 'nullen', 'warte=1', 'live', DREH=d); l = live(o)[0]; soll(f'{w}: Nullpunkt nachgesetzt, Richtung bleibt fest', c == 0 and l['front']['ri'] == 2 and l['front']['rt'] == '' and nvs()['fok'] == 1, o)

    for d in ('11', '22'):
        w, soll_dir = f'Box V{d[0]}', -1 if d == '11' else 1
        # Beim Einschalten verzurrt (100 mm eingefedert), Richtung noch offen. Losmachen sieht dann aus wie Einfedern in die Gegenrichtung
        neu(); sim('nullen', DREH=d); c, o = sim('warte=3', 'halt=0', 'warte=5', 'halt=100', 'warte=2.5', 'halt=0', 'warte=1', DREH=d, LAST=100); e = nvs()
        soll(f'{w}: verzurrt eingeschaltet, losgemacht, noch einmal tief gehalten: nichts Falsches gespeichert', c == 0 and not (e['fok'] == 1 and e['fdir'] != soll_dir) and not (e['rok'] == 1 and e['rdir'] != soll_dir), o + str(e))
        neu(); sim('nullen', DREH=d); c, o = sim('warte=3', 'halt=0', 'halt=175', 'warte=3', DREH=d, LAST=100); e = nvs(); soll(f'{w}:   losgemacht und gleich voll eingefedert gehalten: auch nicht', c == 0 and not (e['fok'] == 1 and e['fdir'] != soll_dir), o + str(e))
        neu(); sim('nullen', DREH=d); c, o = sim('delall', 'halt=76', 'warte=.8', 'halt=0', 'halt=76', 'warte=.8', 'halt=0', 'warte=1', DREH=d); e = nvs(); soll(f'{w}: nach dem Löschen zweimal genau eine Umdrehung tief gehalten: auch nicht', c == 0 and not (e['fok'] == 1 and e['fdir'] != soll_dir), o + str(e))
        # Sensor fällt aus, während das Rad einfedert: Danach fehlt eine Umdrehung, und was vorher gemessen wurde, zählt nicht mehr
        neu(); c, o = sim('nullen', 'stoer=0,.15', 'vorn=60,.12', 'warte=.2', 'halt=0', 'warte=1', 'halt=45', 'warte=3', 'live', DREH=d); e = nvs(); soll(f'{w}: Gabelsensor beim ersten Einfedern kurz weg: nichts Falsches gespeichert', c == 0 and not (e['fok'] == 1 and e['fdir'] != soll_dir), o + str(e))
        # Andere Box angebaut, neuer Nullpunkt: die alte Richtung gilt nicht mehr
        neu(); sim('nullen', 'halt=90', 'halt=0', 'warte=1', DREH=d); alt = nvs(); c, o = sim('nullen', 'warte=1', 'live', DREH={'11': '22', '22': '11'}[d]); e = nvs(); c2, o2 = sim('halt=0', 'warte=2.5', 'halt=90', 'halt=0', 'warte=2.5', DREH={'11': '22', '22': '11'}[d]); f = nvs()
        soll(f'{w} gegen die andere getauscht: nach dem neuen Nullpunkt wieder offen, nach dem Einfedern richtig', c == c2 == 0 and alt['fok'] == 1 and alt['fdir'] == soll_dir and e['fok'] == 0 and f['fok'] == 1 and f['fdir'] == -soll_dir, o + o2 + str(f))
    # Zufällige Bedienung: anheben, aufsitzen, einfedern, tief gehalten, fahren, aus- und einhängen mit der Schnur in der Hand, löschen, Bus-Hänger,
    # ausschalten. Was dabei fest gespeichert wird, muss stimmen
    fest = offen = 0; schlimm = []
    for lauf in range(int(os.environ.get('ZUFALL', 150))):
        R = random.Random(lauf); d = R.choice(('11', '22', '12', '21')); wahr = {'f': -1 if d[1] == '1' else 1, 'r': -1 if d[0] == '1' else 1}; neu(); last = R.choice((0, 0, 5, 10, 13, 16, 20, 30, 45)); alles = []
        ein = lambda: [f'vorn={R.randint(40, 150)}', f'hinten={R.randint(20, 60)}', f'warte={R.choice((0, .6, 1.5))}'][:3 * (R.random() < .4)] + ['halt=0', f'warte={R.choice((0, 1, 3, 7))}']
        for sitzung in range(R.randint(2, 4)):
            a = ein() if last == 240 else []
            if not sitzung or R.random() < .15: a += ['nullen']
            for _ in range(R.randint(1, 7)):
                w = R.random()
                if w < .35: a += [f'halt={R.choice((0, 0, 5, 10, 15, 20, 30, 36, 45))}', f'warte={R.choice((0, .3, 1, 2, 4))}']
                elif w < .6: a += [f'halt={R.choice((40, 60, 76, 80, 100, 130, 170))}', f'warte={R.choice((0, 0, .2, .8, 1.2))}', f'halt={R.choice((0, 10, 20, 36))}', f'warte={R.choice((0, .5, 1, 3))}']
                elif w < .75: a += [f'{R.choice(("fahrt", "sanft"))}={R.randint(8, 30)}', f'warte={R.choice((0, 1, 2))}']
                elif w < .85: a += [f'vorn={R.choice((190, 200, 215, 240, 280))}', f'hinten={R.choice((76, 90, 120, 200, 280))}', f'warte={R.choice((0, 1, 8))}'] + ein()
                elif w < .9: a += ['delall']
                else: a += [f'haengt={R.choice("vh")},{R.random() * 3:.2f},{R.choice((.01, .05, .4, 2))}']
            c, o = sim(*a, f'warte={R.choice((0, .5, 2))}', DREH=d, LAST=last, RAUSCH=.7); e = nvs(); alles.append((last, a)); last = R.choice((0, 5, 20, 36, 240))
            for k in 'fr':
                fest += e[k + 'ok'] == 1; offen += e[k + 'ok'] != 1
                if c or e[k + 'ok'] == 1 and e[k + 'dir'] != wahr[k]: schlimm.append((lauf, sitzung, k, alles[:]))
    soll(f'zufällige Bedienung: {fest} Mal fest gespeichert, {len(schlimm)}x falsch, {offen} Mal noch offen', not schlimm and fest > 100, schlimm[:1])


@teil
def anschlusstest():
    # jede Verkabelung muss die richtige Meldung geben, ein guter Aufbau keine Warnung
    for name, env, muss, nicht in (
        ('alles dran, kein SD-Modul', {}, ['Sensor Gabel: gefunden', 'Sensor Dämpfer: gefunden', 'kein Modul angeschlossen'], ['->', 'FEHLT']),
        ('Gabel nicht angesteckt', dict(SENSOR='10'), ['Sensor Gabel: FEHLT', 'Beide Kabel offen', 'Sensor Dämpfer: gefunden'], ['VERTAUSCHT']),
        ('Gabel SDA/SCL vertauscht', dict(SENSOR='13'), ['Sensor Gabel: FEHLT', 'VERTAUSCHT'], []),
        ('Dämpfer ohne Strom', dict(SENSOR='21'), ['Sensor Dämpfer: FEHLT', 'keinen Strom', 'Sensor Gabel: gefunden'], []),
        ('Dämpfer stumm', dict(SENSOR='41'), ['aber der Chip antwortet nicht'], []),
        ('beide ohne Strom, melden sich scheinbar', dict(SENSOR='77'), ['Sensor Gabel: FEHLT', 'Sensor Dämpfer: FEHLT', 'keinen Strom', 'Beide Sensoren fehlen gleichzeitig'], ['gefunden']),
        ('beide ohne Strom', dict(SENSOR='22'), ['Sensor Gabel: FEHLT', 'Sensor Dämpfer: FEHLT', 'Beide Sensoren fehlen gleichzeitig'], ['gefunden']),
        ('beide abgezogen', dict(SENSOR='00'), ['Beide Kabel offen', 'Beide Sensoren fehlen gleichzeitig'], ['gefunden']),
        ('Gabel nur mit alten Einstellungen', dict(SENSOR='15'), ['Antwortet mit anderen Einstellungen (200 kHz', 'Sensor Dämpfer: gefunden'], ['Beide Sensoren']),
        ('Platinen ohne Widerstände, Gabel ab', dict(SENSOR='60'), ['Alle vier Kabel', 'Sensor Dämpfer: gefunden'], ['Beide Kabel offen']),
        ('SD-Modul dran, Karte stumm', dict(SDM='1111', SDA_='FF'), ['SD-Modul:', 'Keine Antwort'], ['kein Modul']),
        ('SD-Modul ohne Karte', dict(SDM='1111'), ['0xFF', 'Karte einrasten'], ['sind vertauscht']),
        ('SD-Karte zieht MISO auf 0', dict(SDM='1111', SDA_='00'), ['0x00', 'MISO berührt'], ['sind vertauscht']),
        ('SD-Karte zieht den Strom herunter', dict(SDM='1111', SDZIEHT=1), ['Sensor Gabel: gefunden', 'ACHTUNG: Seit die SD-Karte'], []),
        ('SD-Karte exFAT', dict(SDM='1111', SDA_='01'), ['über SPI: 0x01', 'FAT32'], ['sind vertauscht']),
        ('SD-Karte in Ordnung', dict(MITSD=1), ['SD-Karte: gefunden'], ['->', 'ACHTUNG']),
        ('Strom eingebrochen', dict(RESET=9), ['EINGEBROCHEN'], [])):
        neu(); c, o = sim('test', **env)
        soll('Anschlusstest: ' + name, c == 0 and all(x in o for x in muss) and not any(x in o for x in nicht), o)
    neu(); c, o = sim('live', SENSOR='13'); l = live(o)[0]
    soll('Gabel vertauscht: Dämpfer misst weiter', c == 0 and l['rear']['on'] and not l['front']['on'], o)
    neu(); c, o = sim('nullen', 'fahrt=40', 'dl=/RUN_0001.BIN', SENSOR='15'); c2, j = js('RUN_0001.BIN')
    soll('Gabel nur mit langer Wartezeit: Aufnahme stimmt trotzdem', c == 0 and c2 == 0, o + j)
    # SD-Kabel in jeder der 24 Reihenfolgen: der Logger muss die Karte finden und die richtigen Pins nennen
    schlecht = []
    for q in itertools.permutations((5, 18, 19, 23)):
        neu(); c, o = sim('test', MITSD=1, SDV=','.join(map(str, q))); vt = f'CS steckt an GPIO {q[0]}, CLK an {q[1]}, MISO an {q[2]}, MOSI an {q[3]}.' in o
        if c or 'SD-Karte: gefunden' not in o or vt == (q == (5, 18, 19, 23)): schlecht.append((q, o))
    soll('SD-Kabel: alle 24 Reihenfolgen erkannt', not schlecht, str(schlecht[:1]))
    # Chips, die sich anders verhalten: Werte und Aufnahme müssen trotzdem stimmen
    for z, was in (('8', 'obere Bits gesetzt'), ('9', 'Zeiger wandert')):
        neu(); c, o = sim('nullen', 'live', 'fahrt=40', 'dl=/RUN_0001.BIN', 'test', SENSOR=z + z); c2, j = js('RUN_0001.BIN')
        soll('Chip mit Eigenheit (' + was + '): Aufnahme stimmt', c == 0 and c2 == 0 and o.count('"on":true') >= 2, o + j)


@teil
def taster():
    for pin, name in ((0, 'BOOT'), (4, 'GPIO 4')):
        neu(); c, o = sim('nullen', f'taste={pin},150', 'warte=.5', 'live', f'taste={pin},150', f'taste={pin},900', 'live', f'taste={pin},2300', 'live', PRELL=1); l = live(o)
        soll(f'{name}: kurz = Start, kurz = Pin, 2 s halten = Ende, auch mit prellendem Taster', c == 0 and [x['rec'] for x in l] == [True, True, False] and l[1]['pins'] == 2, o)
        # beim Einschalten gedrückt (Bootloader-Griff, verklemmter Taster) darf nichts auslösen, danach geht der Taster normal
        neu(); c, o = sim('live', 'warte=3', 'live', f'taste={pin},150', 'live', TASTE=f'{pin},0,7000'); l = live(o)
        soll(f'{name}: beim Einschalten gedrückt löst nichts aus, danach geht er', c == 0 and [x['rec'] for x in l] == [False, False, True], o)
    neu(); c, o = sim('live', 'warte=5', 'live', 'taste=4,150', 'live', BOOTLOW=1); l = live(o)
    soll('BOOT liegt dauerhaft auf 0 (USB-Chip): keine Wirkung, GPIO 4 geht', c == 0 and [x['rec'] for x in l] == [False, False, True], o)
    neu(); c, o = sim('taste=0,8000', 'warte=.5', 'live'); soll('im Leerlauf lange gehalten startet nicht', c == 0 and not live(o)[0]['rec'], o)
    # Handy geht beim Herunterladen aus der Reichweite: loop() hängt 10 s in der Übertragung
    neu(); c, o = sim('nullen', 'fahrt=60', 'warte=1', 'netzweg=10000', 'tasteab=4,1,200', 'dl=/RUN_0001.BIN', 'warte=.1', 'live'); l = live(o)
    soll('Druck während eines hängenden Downloads geht nicht verloren', c == 0 and l[0]['rec'], o)
    # Fahrt nur mit dem Taster, Uhrzeit kommt vom Handy, das vorher einmal verbunden war
    neu(); c, o = sim('nullen', 'get=/live?ms=1797966874621', 'warte=30', 'tfahrt=40', 'dl=/RUN_0001.BIN', 'files'); c2, j = js('RUN_0001.BIN'); i = info('RUN_0001.BIN')[0]; f = json.loads(re.search(r'^files 200 (.*)$', o, re.M)[1])['files'][0]
    soll('Fahrt nur mit BOOT: stimmt, Startzeit vom Handy auf 0,2 s genau, Dauer in der Liste', c == 0 and c2 == 0 and abs(i['epoch'] - 1797966874621 - 30000) < 400 and f['t'] == i['epoch'] // 1000 and abs(f['d'] - 42) <= 1, o + j + str(i))
    # LED: bereit blitzt, Aufnahme leuchtet, Fehler blinkt schnell, Start ohne Platz blinkt schnell
    neu(); c, o = sim('led=9', 'taste=0,150', 'warte=.2', 'led=5', 'agc=64,64,0,0', SENSOR='11'); a = re.findall(r'led an (\d+)% wechsel (\d+)', o)
    neu(); c2, o2 = sim('led=5', SENSOR='00'); b = re.findall(r'led an (\d+)% wechsel (\d+)', o2)
    neu(); c3, o3 = sim('post=/start', 'warte=60', 'live', RAUSCH=3); l = live(o3)[0]; uebrig = l['free'] / l['perSec']
    neu(); c3, o3 = sim('post=/start', f'warte={60 + uebrig - 200:.0f}', 'led=4', 'warte=150', 'led=4', RAUSCH=3); w = [int(x) for x in re.findall(r'wechsel (\d+)', o3)]; soll(f'LED warnt in den letzten 2 Minuten Speicher: Wechsel {w}', w[0] == 0 and w[1] >= 20, o3)
    soll(f'LED: bereit {a[0]}, Aufnahme {a[1]}, Fehler {b[0]}', 1 <= int(a[0][0]) <= 4 and int(a[0][1]) == 6 and a[1] == ('100', '0') and int(b[0][1]) >= 45, o + o2)


@teil
def download():
    neu(); c, o = sim('nullen', 'fahrt=30', 'dl=/RUN_0001.BIN'); ganz = open('/tmp/fw/RUN_0001.BIN', 'rb').read(); g = len(ganz); teile = b''; gut = True
    for von in range(0, g, 20011):
        c, o = sim(f'bereich=/RUN_0001.BIN,bytes={von}-{von + 20010}'); teile += open('/tmp/fw/bereich.bin', 'rb').read(); gut = gut and 'bereich /RUN_0001.BIN 206' in o and f'bytes {von}-{min(g - 1, von + 20010)}/{g}' in o
    soll('Download in Stücken ergibt dieselbe Datei', gut and teile == ganz, o)
    c, o = sim(f'bereich=/RUN_0001.BIN,bytes={g - 100}-'); soll('Weiterladen ab einer Stelle bis zum Ende', open('/tmp/fw/bereich.bin', 'rb').read() == ganz[-100:] and ' 206 ' in o, o)
    c, o = sim(f'bereich=/RUN_0001.BIN,bytes={g}-', 'bereich=/RUN_0001.BIN,bytes=-5', 'bereich=/RUN_0001.BIN,quatsch', 'bereich=/RUN_0009.BIN,bytes=0-5', 'dl=/../x', 'dl=RUN_0001.BIN')
    soll('Bereich hinter dem Ende: 416, unverständlicher Bereich: ganze Datei, fremde Namen: 404', re.findall(r'BIN (\d{3}) |x (\d{3}) ', o) and [m for m in re.findall(r'^(?:bereich|dl) \S+ (\d{3})', o, re.M)] == ['416', '200', '200', '404', '404', '404'], o)
    neu(); c, o = sim('nullen', 'fahrt=30', 'bereich=/RUN_0001.BIN,bytes=1000-9999', MITSD=1); ganz = open('/tmp/fw/RUN_0001.BIN', 'rb').read()
    soll('Download in Stücken von der SD-Karte', open('/tmp/fw/bereich.bin', 'rb').read() == ganz[1000:10000], o)


@teil
def nummern():
    for sd in ({}, dict(MITSD=1)):
        w = 'SD-Karte' if sd else 'interner Speicher'
        neu(); c, o = sim('nullen', 'fahrt=5', 'fahrt=5', 'fahrt=5', 'del=/RUN_0002.BIN', 'del=/RUN_0003.BIN', 'fahrt=5', 'del=/RUN_0004.BIN', 'del=/RUN_0001.BIN', 'fahrt=5', 'files', **sd)
        soll(f'{w}: eine Nummer kommt auch nach dem Löschen nie zweimal vor', re.findall(r'start 200 ok /RUN_(\d+)', o) == ['0001', '0002', '0003', '0004', '0005'] and '"files":[{"n":"/RUN_0005.BIN"' in o, o)


@teil
def pins():
    # Ein Pin kann der erste Eintrag in einem Speicherblock sein. 600 Pins im Abstand von 101 ms treffen jede Lage im Block (512 Werte)
    neu(); c, o = sim('nullen', 'post=/start', *['warte=.101', 'post=/pin'] * 600, 'post=/stop', 'dl=/RUN_0001.BIN'); i = info('RUN_0001.BIN')[0]; t = [q['t'] for q in i['pins']]
    soll('600 Pins: Zeiten laufen vorwärts und liegen in der Aufnahme', c == 0 and len(t) == 600 and all(0.05 < b - a < 0.25 for a, b in zip(t, t[1:])) and t[0] > 0, str(t[:5]) + str([x for x in t if x < .05][:5]))


@teil
def speicher_voll():
    neu(); c, o = sim('nullen', 'fahrt=2600', 'files', 'live', 'fahrt=5', 'dl=/RUN_0001.BIN', 'delall', 'files', 'fahrt=30', RAUSCH=2); c1, j1 = js('RUN_0001.BIN')
    soll('Speicher voll: stoppt selbst, meldet es, nach Alles-löschen geht es weiter', c == 0 and 'lief noch 0' in o and '500 Interner Speicher voll' in o and '"files":[]' in o and 'Speicher voll' in live(o)[0]['hin'], o)
    print('    ' + '\n    '.join(l[:200] for l in o.split('\n') if re.match('start|stop|files|del', l))); soll('  die volle Aufnahme stimmt', c1 == 0, j1); print('   ', j1.strip())
    n = re.findall(r'start 200 ok /(RUN_\d+\.BIN)', o)[-1]; sim('dl=/' + n); c2, j = js(n); soll('  Fahrt danach stimmt', c2 == 0, j)


@teil
def kapazitaet():
    # So lange reicht der interne Speicher (2,5 MB) bei einer durchgehend ruppigen Fahrt. Rauschen des AS5600 laut Datenblatt: 0,5 Schritte
    for hz, mind in ((1000, 50), (500, 80)):
        neu(); c, o = sim('nullen', f'post=/rate?hz={hz}', 'schuettel=400', 'post=/start', 'warte=300', 'live', 'post=/stop', 'files', RAUSCH=.5); l = live(o)[0]; f = json.loads(re.search(r'^files 200 (.*)$', o, re.M)[1])['files'][0]; m = 2490112 / (f['s'] / 300) / 60
        soll(f'{hz} Hz: Speicher reicht für {m:.0f} Minuten, die Seite schätzt {2490112 / l["perSec"] / 60:.0f}', c == 0 and l['hz'] == hz and m > mind and abs(l['perSec'] * 300 / f['s'] - 1) < .1 and f['d'] in (299, 300), o)


@teil
def gepackt():
    # beide Takte, mit Rauschen, ein Kanal fehlt ganz, Sensor zwischendurch weg, Pins, Neustart. Aufnahmen aus alter Firmware bleiben lesbar
    for hz in (1000, 500):
        neu(); sim('nullen', f'post=/rate?hz={hz}'); c, o = sim('fahrt=90', 'dl=/RUN_0001.BIN', RAUSCH=.7); c2, j = js('RUN_0001.BIN'); i = info('RUN_0001.BIN')[0]
        soll(f'{hz} Hz gepackt, mit Rauschen, nach Neustart: {j.strip()[8:95]}', c == 0 and c2 == 0 and i['rate'] == hz and abs(i['werte'] - 90 * hz) <= 4 and len(i['pins']) == 1 and abs(i['pins'][0]['t'] - 36) < .1 and float(re.search(r'mittel ([\d.]+)', j)[1]) < .06, o + j + str(i))
        neu(); c, o = sim('nullen', f'post=/rate?hz={hz}', 'schuettel=60', 'post=/start', 'warte=50', 'post=/stop', 'dl=/RUN_0001.BIN', SENSOR='01'); i = info('RUN_0001.BIN')[0]
        soll(f'{hz} Hz, nur Gabel angeschlossen: eine Datei mit einem Kanal, {len(open("/tmp/fw/RUN_0001.BIN", "rb").read()) // 50} Byte je Sekunde', c == 0 and list(i['bad']) == ['front'] and i['bad']['front'] == 0 and abs(i['werte'] - 50 * hz) <= hz * .01, o + str(i))
        neu(); c, o = sim(f'post=/rate?hz={hz}', 'fahrt=40', 'dl=/RUN_0001.BIN', RAUSCH=.5); c2, j = js('RUN_0001.BIN'); soll(f'{hz} Hz, noch kein Nullpunkt gesetzt (reiner Winkel, läuft bei 360 Grad über): {j.strip()[8:95]}', c == 0 and c2 == 0, o + j)
    roh = subprocess.run(['g++', '-std=c++17', '-O2', '-I../fahrwerk_logger', 'kompakt_probe.cpp', '-o', '/tmp/fw/kompakt'], capture_output=True, text=True)
    r = subprocess.run(['/tmp/fw/kompakt', '/tmp/fw/probe.bin'], capture_output=True, text=True); r2 = subprocess.run(['node', '../../tests/kompakt_gegen.js', '/tmp/fw/probe.bin'], capture_output=True, text=True)
    soll('Zufallswerte, Sprünge und Lücken: gepackt und in der Webseite entpackt bitgenau gleich', roh.returncode == 0 and r2.returncode == 0, roh.stderr + r.stdout + r2.stdout + r2.stderr); print('   ', r2.stdout.strip())
    try: import matplotlib, numpy, scipy
    except ImportError: print('    (tools/auswertung.py nicht geprüft, numpy, scipy oder matplotlib fehlen)'); return
    neu(); c, o = sim('nullen', 'fahrt=30', 'dl=/RUN_0001.BIN', RAUSCH=.7)
    r = subprocess.run([sys.executable, '-c', "import sys; sys.path.insert(0, '../../tools'); import auswertung as a; r, m, d = a.lade_bin('/tmp/fw/RUN_0001.BIN'); d = d['seilzug']; print(r, len(d['v']), d['v'].mean(), d['v'].max(), d['h'].mean(), d['h'].max())"], capture_output=True, text=True)
    n = subprocess.run(['node', '-e', "const fs=require('fs'),C=eval('(()=>{'+fs.readFileSync('../../web/core.js','utf8')+';return{parseBin}})()'),b=fs.readFileSync('/tmp/fw/RUN_0001.BIN'),p=C.parseBin(b.buffer.slice(b.byteOffset,b.byteOffset+b.length)),f=a=>{let s=0,m=0;for(const x of a){const y=(x-16384)/4096*76.2;s+=y;if(y>m)m=y}return s/a.length+' '+m};console.log(p.rate,p.t.length,f(p.raw.front),f(p.raw.rear))"], capture_output=True, text=True)
    x, y = [[float(v) for v in q.stdout.split()] for q in (r, n)]; soll('tools/auswertung.py liest dieselben Werte wie die Webseite', len(x) == len(y) == 6 and all(abs(p - q) < .02 for p, q in zip(x, y)), r.stdout + r.stderr + n.stdout + n.stderr)


@teil
def loeschen():
    # Lücken im Speicher: löschen in der Mitte, größter Bereich wird benutzt
    neu(); sim('nullen', *['fahrt=20'] * 6); c, o = sim('del=/RUN_0002.BIN', 'del=/RUN_0004.BIN', 'del=/RUN_0005.BIN', 'fahrt=25', 'files')
    for n in (1, 3, 6, 7): sim(f'dl=/RUN_000{n}.BIN')
    c2, j = js(*[f'RUN_000{n}.BIN' for n in (1, 3, 6, 7)]); soll('Löschen in der Mitte, Rest bleibt heil', c == 0 and c2 == 0, o + j)


@teil
def strom_weg():
    bad = 0; det = ''; random.seed(4)
    for k in range(60):
        neu(); sim('nullen', 'fahrt=15', SAAT=k); w = random.uniform(6, 40); c, o = sim('fahrt=60', WEG=f'{w:.4f}', SAAT=k); c1, o1 = sim('files')
        fs = re.findall(r'RUN_\d+\.BIN', [l for l in o1.split('\n') if l.startswith('files')][0]); sim(*[f'dl=/{n}' for n in fs]); c2, j = js(*fs)
        dau = {a: float(b) for a, b in re.findall(r'(RUN_\d+)\.BIN Dauer ([\d.]+)', j)}; rec = re.search(r'start 200', o)
        c3, o3 = sim('fahrt=12', 'files'); nn = re.search(r'start 200 ok /(RUN_\d+\.BIN)', o3); sim('dl=/' + nn[1]); c4, j4 = js('RUN_0001.BIN', nn[1])
        if c1 or c2 or c3 or c4 or (rec and w > 8 and 'RUN_0002' not in dau): bad += 1; det += f'k={k} w={w:.2f}\n{o}\n{o1}\n{j}\n{o3}\n{j4}\n'
    soll('60 x Strom weg während der Aufnahme: Datei gerettet, alte Datei heil, nächste Fahrt geht', bad == 0, det[:3000])
    bad = 0; det = ''
    for k in range(30):
        neu(); sim('nullen', 'fahrt=20', 'fahrt=60', 'fahrt=20'); w = random.uniform(4.0, 5.6); c, o = sim('del=/RUN_0002.BIN', WEG=f'{w:.4f}'); c1, o1 = sim('fahrt=15', 'files')
        fs = re.findall(r'RUN_\d+\.BIN', [l for l in o1.split('\n') if l.startswith('files')][0]); sim(*[f'dl=/{n}' for n in fs]); g = [f for f in fs if f != 'RUN_0002.BIN']; c2, j = js(*g)
        if c1 or c2 or len(g) < 3: bad += 1; det += f'k={k} w={w}\n{o}\n{o1}\n{j}\n'
    soll('30 x Strom weg beim Löschen: Nachbardateien heil', bad == 0, det[:3000])
    bad = 0
    for k in range(10):
        neu(True); c, o = sim(WEG=random.uniform(3, 11)); c1, o1 = sim('nullen', 'fahrt=10', 'dl=/RUN_0001.BIN'); c2, j = js('RUN_0001.BIN'); bad += bool(c1 or c2)
    soll('10 x Strom weg beim ersten Vorbereiten', bad == 0)


@teil
def aussetzer():
    neu(); c, o = sim('nullen', 'stoer=10', 'fahrt=30', 'dl=/RUN_0001.BIN'); c2, j = js('RUN_0001.BIN'); print('    60 ms Wackelkontakt in der Fahrt:', j.strip())


    # Sensor 0,8 s weg, während das Rad von 60 auf 0 mm ausfedert: Der Wert steht danach eine Umdrehung zu hoch
    neu(); c, o = sim('nullen', 'halt=60', 'stoer=.05,.8', 'halt=0', 'warte=.4', 'live', 'warte=2.2', 'live', 'halt=50', 'live', RAUSCH=.7); l = [x['front']['mm'] for x in live(o)]
    soll(f'Umdrehung verloren (Anzeige {l[0]:.0f} mm am entlasteten Rad): stellt sich in 2 s richtig', c == 0 and abs(l[0] - 76.2) < .3 and abs(l[1]) < .3 and abs(l[2] - 50) < .3, o)


@teil
def einrichten():
    neu(); c, o = sim('cal=front,100', 'nullen', 'halt=5', 'cal=front,100', 'halt=100', 'live', 'cal=front,98,5', 'live', 'cal=front,50', 'reset=front', 'live', 'cal=rear,abc')
    a = re.findall(r'^cal (.*)$', o, re.M); l = live(o)
    soll('Einrichten: Weg eintragen, falsche Angaben ablehnen', len(a) == 5 and a[0].startswith('409') and a[1].startswith('409') and a[2] == '200 ok' and a[3].startswith('409') and a[4].startswith('400')
         and abs(l[0]['front']['mm'] - 100) < .1 and abs(l[1]['front']['mm'] - 98.5) < .1 and not l[2]['front']['zero'], o)


@teil
def einbau():
    def ablauf(vorn, hinten=150, *mehr, box=0, dreh='22', **env):
        neu(); c, o = sim(f'post=/hub?ch=front&box={box}', f'post=/hub?ch=rear&box={box}', f'vorn={vorn}', f'hinten={hinten}', 'post=/marke?ch=front', 'post=/marke?ch=rear', 'live', 'vorn=0,2', 'hinten=0,2', 'live', 'nullen', 'live', 'warte=1', *mehr, DREH=dreh, **env)
        return c, o, live(o)
    # ausgezogene Länge bei ausgefederter Gabel -> Urteil. V2: 190 bis 285 mm, V1: 185 bis 195 mm bei 180 mm Federweg
    for box, laenge, muss in ((0, 240, 'Passt, Reserve 50 mm. Voll eingefedert bleiben 60 mm bis zum Anschlag, ausgefedert 50 mm Schnur auf der Rolle.'), (0, 190.5, 'Passt, Reserve 11 mm'), (0, 284.4, 'Passt, Reserve 6 mm'), (0, 170, 'Box 20 mm tiefer setzen'), (0, 289, 'Box 4 mm höher setzen'),
                              (1, 190, 'Passt, Reserve 10 mm'), (1, 178, 'Box 7 mm tiefer setzen'), (1, 199, 'Box 4 mm höher setzen')):
        c, o, l = ablauf(laenge, box=box, dreh='22' if box == 0 else '11'); f = l[2]['front']
        soll(f'Einbau-Check Box {"V2" if box == 0 else "V1"}, {laenge} mm ausgezogen: {f["eint"][:46]}', c == 0 and l[0]['front']['mark'] and l[0]['front']['aus'] == 0 and abs(l[1]['front']['aus'] - laenge) < .2 and l[1]['front']['eint'].startswith(muss) and abs(f['aus'] - laenge) < .2 and f['eint'].startswith(muss) and f['ein'] == muss.startswith('Passt') and not f['mark'], o)
    for dreh in ('11', '22', '12', '21'):   # die Richtung steht nach dem Check ohne Einfedern fest, auch nach einem Neustart
        c, o, l = ablauf(240, 150, 'vorn=50', 'hinten=20', 'live', dreh=dreh); c1, o1 = sim('live', 'halt=50', 'live', DREH=dreh); n = live(o1)
        soll(f'nach dem Einbau-Check steht die Drehrichtung fest (hinten V{dreh[0]}, vorne V{dreh[1]}), Ergebnis bleibt gespeichert', c == c1 == 0 and l[2]['front']['ri'] == l[2]['rear']['ri'] == 2 and abs(l[3]['front']['mm'] - 50) < .1 and abs(l[3]['rear']['mm'] - 20) < .1
             and abs(n[0]['front']['aus'] - 240) < .2 and abs(n[0]['rear']['aus'] - 150) < .2 and abs(n[1]['front']['mm'] - 50) < .1, o + o1)
    c, o, l = ablauf(240, 60); soll('Dämpfer zu kurz ausgezogen: ' + l[2]['rear']['eint'], 'Box 15 mm weiter weg vom Einhängepunkt setzen oder die Schnur 15 mm kürzer' in l[2]['rear']['eint'], o)
    neu(); c, o = sim('vorn=240', 'post=/marke?ch=front', 'post=/zero?ch=front', 'live'); soll('Nullpunkt bei noch eingezogener Schnur wird abgelehnt', '409 Die Schnur ist noch eingezogen' in o and not live(o)[0]['front']['zero'], o)
    c, o, l = ablauf(240, 150, 'vorn=3', 'post=/zero?ch=front', 'live', 'vorn=30', 'post=/zero?ch=front', 'live')
    soll('Nullpunkt 3 mm nachgestellt: Länge zieht mit. 27 mm verschoben: Check gilt nicht mehr', abs(l[3]['front']['aus'] - 237) < .2 and l[4]['front']['aus'] == 0, o)
    neu(); c, o = sim('vorn=240', 'post=/marke?ch=front', 'stoer=.2,.6', 'vorn=0,1.5', 'live', 'post=/zero?ch=front', 'live'); l = live(o); soll('Sensor war beim Ausziehen kurz weg: lieber kein Ergebnis als ein falsches', not l[0]['front']['mark'] and l[1]['front']['aus'] == 0 and l[1]['front']['zero'], o)
    neu(); c, o = sim('post=/hub?ch=front&mm=170,5', 'post=/hub?ch=front&mm=5', 'post=/hub?ch=front&box=7', 'post=/hub?ch=rear&mm=300', 'live'); c1, o1 = sim('live'); l = live(o1)[0]
    soll('Federweg eintragen, mit Dezimalkomma, Unsinn ablehnen', re.findall(r'-> (\d+)', o) == ['200', '400', '400', '200'] and l['front']['hub'] == 170.5 and l['rear']['hub'] == 300, o + o1)
    d = open('/tmp/fw/RUN_0001.BIN', 'rb').read(32) if not sim('fahrt=5', 'dl=/RUN_0001.BIN')[0] else b''; soll('Federwege stehen im Kopf der Aufnahme', struct.unpack('<4H', d[21:29]) == (1705, 3000, 0, 0) and d[29] == 0x11, d)


@teil
def magnet():
    for a, st, sig, wort, led in ((64, 0, 3, 'gut', 0), (100, 0, 3, 'gut', 0), (112, 0, 2, 'grenzwertig, etwas schwach', 0), (128, 0x10, 1, 'zu schwach', 1), (127, 0, 1, 'zu schwach', 1), (8, 0, 4, 'grenzwertig, etwas stark', 0), (0, 8, 5, 'zu stark', 1)):
        neu(); c, o = sim('test', 'live', 'led=3', AGC=f'{a},64', STATUS=f'{st},0'); l = live(o)[0]; blinkt = int(re.search(r'wechsel (\d+)', o)[1]) > 20
        soll(f'Magnet, Signalwert {a}: {wort}', c == 0 and l['front']['sig'] == sig and l['front']['st'] == wort and f'Magnet Gabel: {wort} (Signalwert {a}' in o and bool(l['front']['rat']) == (sig != 3) and blinkt == bool(led), o)
    neu(); c, o = sim('warte=2', 'live', 'test', DIRLOSE=1); l = live(o)[0]; soll('DIR nicht an GND: wird erkannt und benannt', l['front']['sig'] == 6 and 'DIR auf der Platine an GND löten' in l['front']['rat'] and l['rear']['sig'] == 3, o)
    neu(); c, o = sim('nullen', 'fahrt=60', 'live', RAUSCH=.7); soll('  harte Fahrt löst das nicht aus', live(o)[0]['front']['sig'] == 3, o)


@teil
def sd_karte():
    neu(); c, o = sim('nullen', 'fahrt=40', 'files', MITSD=1); c2, j = js('RUN_0001.BIN'); soll('mit SD-Karte', c == 0 and c2 == 0 and '"store":"SD"' in o, o + j); print('   ', j.strip())
    # Wackelkontakt an den Steckern: 0,3 s weg. Alte Firmware: der Rest der Fahrt war verloren
    for was, env in (('', {}), (', Block halb geschrieben', dict(SDTEIL=1))):
        neu(); c, o = sim('nullen', 'sdweg=10,.3', 'fahrt=40', 'live', MITSD=1, **env); c2, j = js('RUN_0001.BIN'); i = info('RUN_0001.BIN')[0]
        soll(f'SD-Karte 0,3 s ohne Kontakt{was}: Aufnahme geht weiter, höchstens 1,2 s fehlen', c == 0 and c2 == 0 and i['bis'] > 39.9 and i['bad']['front'] < 1200 and live(o)[0]['auss'] == 1, o + j + str(i))
    neu(); c, o = sim('nullen', *[f'sdweg={k * 7},.2' for k in (1,)], 'fahrt=30', 'sdweg=4,.1', 'fahrt=30', 'sdweg=11,.5', 'fahrt=30', MITSD=1, SDTEIL=1); c2, j = js('RUN_0001.BIN', 'RUN_0002.BIN', 'RUN_0003.BIN')
    soll('drei Fahrten mit je einem Aussetzer', c == 0 and c2 == 0, o + j)
    # Karte fällt ganz aus: weiter im internen Speicher
    neu(); c, o = sim('nullen', 'sdweg=10,1000', 'fahrt=40', 'live', 'files', 'dl=/RUN_0002.BIN', MITSD=1); c2, j = js('RUN_0001.BIN', 'RUN_0002.BIN'); a, b = info('RUN_0001.BIN', 'RUN_0002.BIN')
    soll(f'SD-Karte fällt aus: zweiter Teil liegt im internen Speicher, dazwischen fehlen {b["von"] - a["bis"]:.1f} s', c == 0 and c2 == 0 and b['bis'] > 39.9 and b['von'] - a['bis'] < 1.5 and a['epoch'] == b['epoch'] and 'SD-Karte ausgefallen' in live(o)[0]['hin'], o + j)
    neu(); c, o = sim('nullen', 'sdraus', 'fahrt=20', 'live', 'dl=/RUN_0001.BIN', 'sdrein', 'post=/sd', 'fahrt=20', 'files', MITSD=1); l = live(o)
    c1, j1 = js('RUN_0002.BIN'); soll('Karte im Leerlauf gezogen: Aufnahme geht in den internen Speicher, nach dem Einstecken wieder auf die Karte', c == 0 and c1 == 0 and 'Keine SD-Karte mehr da' in l[0]['hin'] and l[0]['store'] == 'Flash' and '200 SD-Karte gefunden' in o and '"files":[{"n":"/RUN_0002.BIN"' in o and '"store":"SD"' in o, o + j1)
    # Karte voll
    neu(); c, o = sim('nullen', 'fahrt=20', 'live', 'dl=/RUN_0001.BIN', MITSD=1, SDGROESSE=1000000); c2, j = js('RUN_0001.BIN'); soll('Karte schon beim Start voll: Aufnahme liegt im internen Speicher, Hinweis auf der Seite', c == 0 and c2 == 0 and 'voll' in live(o)[0]['hin'], o + j)
    neu(); c, o = sim('nullen', 'fahrt=320', 'live', 'dl=/RUN_0002.BIN', MITSD=1, SDGROESSE=4500000); c2, j = js('RUN_0001.BIN', 'RUN_0002.BIN'); a, b = info('RUN_0001.BIN', 'RUN_0002.BIN')
    soll(f'Karte wird unterwegs voll: weiter im internen Speicher ({a["bis"]:.0f} s Karte, dann bis {b["bis"]:.0f} s)', c == 0 and c2 == 0 and b['bis'] > 319 and b['von'] - a['bis'] < 1.5, o + j)
    bad = ''
    random.seed(7)
    for k in range(12):
        neu(); sim('nullen', MITSD=1); w = random.uniform(9, 40); c, o = sim('fahrt=60', WEG=f'{w:.3f}', MITSD=1, SAAT=k); c2, j = js('RUN_0001.BIN'); i = info('RUN_0001.BIN')[0]
        if c2 or i.get('bis', 0) < w - 5.6 - 1.8: bad += f'w={w} {i}\n{o}{j}'
    soll('12 x Strom weg während der Aufnahme auf Karte: höchstens die letzten 1,8 s fehlen', not bad, bad)


@teil
def sensor_haengt():
    # Kabel gequetscht, Datenleitung liegt auf 0: jeder Zugriff läuft in die Zeitgrenze. Der andere Sensor muss weiter sauber messen
    for wer, heil, x in (('Dämpfer', 'front', 'h'), ('Gabel', 'rear', 'v')):
        neu(); c, o = sim('nullen', f'haengt={x},5,20', 'fahrt=40', 'dl=/RUN_0001.BIN', 'live'); i = info('RUN_0001.BIN')[0]; c2, j = js('RUN_0001.BIN'); f = [float(v) for v in re.findall(r'max ([\d.]+)', j)]
        soll(f'{wer}-Kabel blockiert 20 s lang: der andere Sensor misst richtig weiter, danach kommt {"die" if x == "v" else "der"} {wer} zurück', c == 0 and i['bad'][heil] < 60 and f[0 if heil == 'front' else 1] < 6 and i['luecken'] <= 14 and abs(live(o)[0]['rear']['mm'] - 16) < .2 and abs(live(o)[0]['front']['mm'] - 35) < .2, o + j + str(i))


def wie_arduino(ziel):
    """Sketch so umbauen wie arduino-cli: Prototypen aller Funktionen vor die erste Funktion setzen, Kommentare und Texte beachten"""
    q = open(FW or '../fahrwerk_logger/fahrwerk_logger.ino').read()
    leer = re.sub(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\\n])*"', lambda m: re.sub(r'[^\n]', ' ', m[0]), q, flags=re.S)
    f = [m for m in re.finditer(r'^(?!struct|enum|union|class|namespace|else|return|#)((?:[\w:]+(?:<[^>\n]*>)?[\s*&]+)+(\w+)\(([^;{}]*)\))\s*\{', leer, re.M) if '=' not in m[3]]
    proto = '\n'.join(q[m.start(1):m.end(1)].replace('\n', ' ') + ';' for m in f)
    open(ziel, 'w').write('#include <Arduino.h>\n' + q[:f[0].start()] + proto + '\n' + q[f[0].start():])
    return len(f)


@teil
def hubzaehler():
    def wahr(n):   # Hübe über 20 mm und Weg aus der wahren Bewegung, 5000 Werte je Sekunde, nur solange der Logger lief
        import array
        a = array.array('f'); a.frombytes(open('/tmp/fw/' + n, 'rb').read()); weg = sum(abs(a[i] - a[i - 1]) for i in range(1, len(a))); h = 0; auf = False; e = a[0]
        for x in a:
            if (x > e) if auf else (x < e): e = x
            elif abs(x - e) >= 20: h += auf; auf = not auf; e = x
        return h, weg / 1000
    for dreh in ('11', '22'):
        neu(); c, o = sim('fahrt=300', 'warte=5', 'live', RAUSCH=.7, DREH=dreh); l = live(o)[0]; w = {'front': wahr('mvRUN_0001.BIN.f32'), 'rear': wahr('mhRUN_0001.BIN.f32')}; t = {k: (l[k]['n'], l[k]['weg']) for k in w}
        soll(f'zählt Hübe und Weg, Drehrichtung {dreh}, ohne Nullpunkt: {t}, wahr {({k: (a, round(b, 1)) for k, (a, b) in w.items()})}', c == 0 and all(w[k][0] > 20 and abs(t[k][0] - w[k][0]) <= 2 and -.06 * w[k][1] - 1 <= t[k][1] - w[k][1] <= .5 for k in w), o)
        c, o = sim('live', 'nullen', 'warte=1', 'live', DREH=dreh); a = live(o); soll('  nach dem Ausschalten noch da, Nullpunkt setzen ändert nichts', all((x[k]['n'], x[k]['weg']) == t[k] for x in a for k in w), o)
        c, o = sim('post=/zaehler?ch=front', 'live', DREH=dreh); c, o2 = sim('live', DREH=dreh); a = live(o)[0], live(o2)[0]; soll('  zurücksetzen gilt nur für die eine Achse und bleibt', all(x['front']['n'] == 0 and x['front']['weg'] == 0 and x['rear']['n'] == t['rear'][0] for x in a), o + o2)
    neu(); c, o = sim('halt=30', 'warte=3600', 'live', 'nvs', RAUSCH=2); l = live(o)[0]; n = int(re.search(r'nvs (\d+)', o)[1]); soll('eine Stunde Stillstand mit starkem Rauschen: kein Hub, kein Weg, nichts geschrieben', all(l[k]['n'] == 0 and l[k]['weg'] == 0 for k in ('front', 'rear')) and n == 0, o)
    # Schreibzugriffe: in der Fahrt keiner, danach höchstens einer je Wert. 60 Minuten Dauerbewegung im Leerlauf
    neu(); c, o = sim('schuettel=900', 'post=/start', 'warte=890', 'nvs', 'warte=20', 'nvs', 'post=/stop', 'warte=2', 'nvs'); n = [int(x) for x in re.findall(r'nvs (\d+)', o)]; soll(f'15 Minuten Fahrt: Schreibzugriffe während der Fahrt {n[0]}, im Stand danach {n[1]}, nach dem Ende {n[2]}', n[0] <= 1 and n[2] <= 12, o)
    # Strom weg, ohne die Aufnahme zu beenden, 10 s nach dem Anhalten
    neu(); c, o = sim('schuettel=300', 'post=/start', 'warte=310', 'live'); a = live(o)[0]; c, o2 = sim('live'); b = live(o2)[0]; soll(f'einfach ausgeschaltet statt beendet: {b["front"]["n"]} von {a["front"]["n"]} Hüben gezählt', a['front']['n'] > 100 and a['front']['n'] == b['front']['n'], o + o2)
    # Hinweis ab 25.000, nur bei Box V2; nachgesehen = 10.000 Hübe Ruhe; neue Feder = wieder ganz
    sim('live'); nvs(rhz=24999, rwg=2500, fhz=24999, fwg=2500, fbox=1)
    c, o = sim('live', 'hinten=30', 'hinten=0', 'vorn=30', 'vorn=0', 'live', 'post=/zaehler?ch=rear&ok=1', 'live'); a = live(o)
    soll('Hinweis "Feder prüfen" ab 25.000 Hüben, nur bei Box V2, verschwindet nach dem Nachsehen', [(x['rear']['fp'], x['front']['fp']) for x in a] == [(0, 0), (1, 0), (0, 0)] and a[1]['rear']['n'] == a[2]['rear']['n'] == 25000, o)
    nvs(rhz=34999); c, o = sim('live', 'hinten=30', 'hinten=0', 'live', 'post=/zaehler?ch=rear', 'live'); a = live(o); soll('  kommt nach weiteren 10.000 wieder, neue Feder zählt ab 0', [x['rear']['fp'] for x in a] == [0, 1, 0] and a[2]['rear']['n'] == 0, o)
    c, o = sim('post=/start', 'warte=1', 'post=/zaehler?ch=rear', 'post=/stop', 'post=/zaehler?ch=quatsch'); soll('  während der Aufnahme und mit falschem Namen abgelehnt', len(re.findall(r'zaehler\S+ -> 409', o)) == 2, o)
    # springende Werte (DIR offen) sind keine Hübe
    neu(); c, o = sim('halt=30', 'warte=600', 'live', DIRLOSE=1); l = live(o)[0]; soll(f'springender Sensor zählt keine Hübe: {l["front"]["n"]}', l['front']['n'] <= 5, o)


@teil
def bus_haenger():
    # Datenleitung kurz blockiert, mitten in der Fahrt. Danach am entlasteten Rad muss null stehen, und die Auswertung muss stimmen
    for x, wer in (('v', 'Gabel'), ('h', 'Dämpfer')):
        for dauer in (.002, .01, .03, .1):
            falsch = schlecht = 0; n = 12
            for k in range(n):
                neu(); c, o = sim('nullen', 'halt=90', 'halt=0', 'warte=1', f'haengt={x},{6 + k * 1.37:.2f},{dauer}', 'fahrt=25', 'live', 'halt=0', 'warte=3', 'live', 'dl=/RUN_0001.BIN', SAAT=k, RAUSCH=.7); l = live(o)[-1]
                falsch += any(abs(l[q]['mm']) > .5 for q in ('front', 'rear')); schlecht += max(float(m) for m in re.findall(r'max ([\d.]+)', js('RUN_0001.BIN')[1])) > 3   # außerhalb der Lücke. In ihr ist die Bewegung nur überbrückt
            soll(f'{wer}-Kabel {dauer * 1000:.0f} ms blockiert, {n} Fahrten: Anzeige danach {falsch}x falsch, Auswertung {schlecht}x falsch', falsch == 0 and schlecht == 0)
    # Kein Fehlalarm: ruhige und wilde Fahrt ohne Aussetzer, und Aussetzer ohne Bus-Hänger
    neu(); c, o = sim('nullen', 'halt=90', 'halt=0', 'warte=1', 'fahrt=120', 'halt=0', 'live', 'dl=/RUN_0001.BIN'); l = live(o)[0]; c2, j = js('RUN_0001.BIN'); soll('ohne Störung 120 s hart gefahren: sofort null, nichts korrigiert', c == c2 == 0 and abs(l['front']['mm']) < .1 and abs(l['rear']['mm']) < .1, o + j)


@teil
def arbeitsspeicher():
    # Speichermangel beim Einschalten darf nicht still bleiben. Reihenfolge der Anforderungen: Warteschlangen, Tasks, Puffer, WLAN
    neu(); c, o = sim('nullen', 'fahrt=20', 'live', 'dl=/RUN_0001.BIN', HEAP=150000); soll('genug Speicher: keine Meldung, Fahrt geht', c == 0 and live(o)[0]['hin'] == '' and js('RUN_0001.BIN')[0] == 0, o)
    neu(); c, o = sim('live', 'post=/start', 'taste=0,150', 'warte=1', 'live', 'led=2', 'files', HEAP=70000, LAUT=1); l = live(o)
    soll('nur ein Puffer frei: keine Aufnahme, Klartext auf der Seite und seriell, LED blinkt schnell', c == 0 and len(l) == 2 and all('Arbeitsspeicher' in x['hin'] and not x['sdok'] and not x['rec'] for x in l) and re.search(r'/start -> 5\d\d .*Arbeitsspeicher', o) and re.search(r'\[ESP32\].*Arbeitsspeicher', o) and int(re.search(r'wechsel (\d+)', o)[1]) >= 15, o)
    neu(); c, o = sim('nullen', 'fahrt=20', 'live', 'dl=/RUN_0001.BIN', HEAP=95000); l = live(o)[0]; soll('vier von acht Puffern: Aufnahme geht und stimmt', c == 0 and l['hin'] == '' and l['dropped'] == 0 and js('RUN_0001.BIN')[0] == 0, o)
    for h, was in ((250, 'Warteschlangen'), (3000, 'Mess-Task'), (9000, 'Schreib-Task')):
        neu(); c, o = sim('taste=0,150', 'warte=1', 'led=2', HEAP=h, LAUT=1); soll(f'schon die {was} passen nicht: kein Absturz, Meldung seriell, LED blinkt schnell', c == 0 and re.search(r'\[ESP32\].*Arbeitsspeicher', o) and int(re.search(r'wechsel (\d+)', o)[1]) >= 15, o)
    neu(); c, o = sim('led=2', 'taste=0,150', 'warte=5', 'led=1', 'taste=0,2300', 'warte=1', HEAP=50000, LAUT=1)
    soll('WLAN startet nicht: Meldung seriell, LED blinkt im Leerlauf, Aufnahme am Taster geht trotzdem', c == 0 and re.search(r'\[ESP32\].*WLAN.*nicht', o) and int(re.search(r'wechsel (\d+)', o)[1]) >= 15 and 'Aufnahme beendet' in o, o)


@teil
def kurve():
    """Live-Kurve der Handy-Seite: /live?ab=N liefert lückenlos alles nach Wert N"""
    def k(o): return [json.loads(m)['k'] for m in re.findall(r'^get /live\S* -> 200 (\{.*\})$', o, re.M)]
    neu(); c, o = sim('nullen', 'get=/live?ab=0', 'live', DREH='22'); e = k(o)[0]['s']; soll('ohne ab kommt keine Kurve mit', c == 0 and 'k' not in live(o)[0], o)
    neu(); c, o = sim('nullen', 'halt=50', 'get=/live?ab=0', 'warte=1', 'halt=0', f'get=/live?ab={e}', 'warte=20', f'get=/live?ab={e}', 'get=/live?ab=99999999', 'reset=rear', 'warte=.1', 'get=/live?ab=0', DREH='22', RAUSCH=.7); q = k(o)
    soll('Kurve: 50 Werte je Sekunde, 1/10 mm, beide Kanäle gleich lang', c == 0 and all(len(x['v']) == len(x['h']) for x in q) and abs(q[0]['v'][-1] - 500) < 8 and abs(q[0]['h'][-1] - 180) < 8 and len(q[0]['v']) == min(q[0]['s'], 252), o)
    soll('Kurve: höchstens 5 s, auch wenn das Handy lange weg war oder der Logger neu gestartet hat', [len(x['v']) for x in q[2:4]] == [252, 252] and abs(q[2]['s'] - q[1]['s'] - 1000) < 5, [(x['s'], len(x['v'])) for x in q])
    soll('Kurve: Kanal ohne Nullpunkt ist leer', q[4]['h'][-1] is None and q[4]['v'][-1] is not None, q[4])
    neu(); c, o = sim('nullen', 'schuettel=20', 'warte=1', 'get=/live?ab=0', DREH='22'); s1 = k(o)[0]
    neu(); c, o = sim('nullen', 'schuettel=20', 'warte=1', 'get=/live?ab=0', 'warte=1', f'get=/live?ab={s1["s"]}', 'get=/live?ab=0', DREH='22'); q = k(o)
    soll('Kurve: Häppchen ergeben zusammen dieselbe Kurve', (lambda n: (q[0]['v'] + q[1]['v'])[-190:] == q[2]['v'][:len(q[2]['v']) - n][-190:])(q[2]['s'] - q[1]['s']) and len(q[1]['v']) == q[1]['s'] - q[0]['s'] > 40, o)


@teil
def fahrtwerte():
    """Kennwerte nach der Aufnahme gegen die wahre Bewegung, mit denselben Regeln wie in der Auswertung"""
    def wahr(m, hub, ab, bis):
        w = struct.unpack('<%df' % (os.path.getsize(m) // 4), open(m, 'rb').read())[int(ab * 5000):int(bis * 5000)]; un, drin = 0, False
        for x in w:
            if x < .9 * hub: drin = False
            elif x >= .97 * hub and not drin: drin = True; un += 1
        return max(w), sum(w) / len(w), un
    for saat in range(1, 5):
        neu(); c, o = sim('nullen', 'halt=90', 'halt=0', 'warte=1', 'fahrt=60', 'warte=1', 'live', DREH='22', RAUSCH=.7, SAAT=saat); f = live(o)[0].get('fa') or {}; t0 = float(open('/tmp/fw/wahr.txt').read().split()[1]); raus = []
        for c2, d, hub in (('front', 'mv', 180), ('rear', 'mh', 65)):
            g = wahr(f'/tmp/fw/{d}RUN_0001.BIN.f32', hub, t0, 60); w = f.get(c2) or {'max': 0, 'avg': 0, 'un': -1}; raus.append((abs(w['max'] - g[0]) < 1.5 and abs(w['avg'] - g[1]) < .6 and w['un'] == g[2], w, g))
        soll(f'Fahrtwerte {saat}: Maximum, Mittel und Durchschläge stimmen', c == 0 and f.get('nr') == 1 and abs(f['d'] - 60 + t0) < .5 and all(r[0] for r in raus), raus)
    neu(); c, o = sim('live', 'nullen', 'reset=rear', 'fahrt=20', 'live', DREH='22'); l = live(o); soll('Fahrtwerte: vor der ersten Fahrt nichts, ohne Nullpunkt kein Wert', 'fa' not in l[0] and l[1]['fa']['rear'] is None and l[1]['fa']['front']['n'] > 0, o)


@teil
def automatik():
    """Aufnahme startet und endet von selbst"""
    def liste(o): return [json.loads(m)['files'] for m in re.findall(r'^files 200 (.*)$', o, re.M)][-1]
    los = ['nullen', 'halt=90', 'halt=0', 'warte=1']
    neu(); c, o = sim(*los, 'warte=11', 'schuettel=40,5,30', 'warte=60', 'files', DREH='22'); soll('Automatik ist ab Werk aus', c == 0 and liste(o) == [], o)
    neu(); c, o = sim(*los, 'post=/auto?an=1', 'live', 'warte=11', 'schuettel=40,5,30', 'warte=12', 'live', 'warte=150', 'live', 'warte=1', 'files', DREH='22'); l = live(o); f = liste(o)
    soll('Automatik: startet beim Fahren, endet nach 2 min Stillstand', c == 0 and [(x['rec'], x['aul'], x['au']) for x in l] == [(False, 0, 1), (True, 1, 1), (False, 0, 1)] and len(f) == 1 and 145 < f[0]['d'] < 165, o)
    c, o = sim('halt=0', 'warte=3', 'schuettel=40,5,30', 'warte=12', 'live', DREH='22', LAST=30); soll('Automatik: gilt nach dem Ausschalten weiter, auch ohne Handy', c == 0 and live(o)[0]['rec'] and live(o)[0]['aul'] == 1, o)
    neu(); c, o = sim(*los, 'post=/auto?an=1', 'warte=11', 'live', 'schuettel=30,5,30', *['warte=5', 'live'] * 6, DREH='22'); soll('Automatik: solange die Seite offen ist, startet nichts', c == 0 and not any(x['rec'] for x in live(o)), o)
    neu(); c, o = sim(*los, 'post=/auto?an=1', 'warte=11', 'halt=60', 'halt=20', 'halt=40', 'halt=20', 'warte=15', 'vorn=60', 'vorn=0', 'warte=20', 'live', DREH='22'); soll('Automatik: Aufsitzen und einmal Einfedern reicht nicht', c == 0 and not live(o)[0]['rec'], o)
    neu(); c, o = sim(*los, 'post=/auto?an=1', 'warte=11', 'schuettel=60,5,30', 'warte=12', 'taste=0,2300', 'warte=30', 'live', 'files', 'warte=30', 'schuettel=40,6,30', 'warte=12', 'live', DREH='22'); l = live(o)
    soll('Automatik: von Hand beendet bleibt beendet, bis das Rad stand', c == 0 and [x['rec'] for x in l] == [False, True] and len(liste(o)) == 1, o)
    neu(); c, o = sim(*los, 'post=/auto?an=1', 'post=/start', 'warte=150', 'live', DREH='22'); soll('Automatik: von Hand gestartet endet auch von Hand', c == 0 and live(o)[0]['rec'] and live(o)[0]['aul'] == 0, o)
    neu(); c, o = sim('post=/auto?an=1', 'warte=11', 'schuettel=40,5,30', 'warte=30', 'live', DREH='22'); soll('Automatik: ohne Nullpunkt startet nichts', c == 0 and not live(o)[0]['rec'], o)
    neu(); c, o = sim(*los, 'post=/auto?an=1', 'fahrt=2900', 'warte=11', 'schuettel=300,5,30', 'warte=300', 'files', DREH='22'); soll('Automatik: voller Speicher führt nicht zu lauter Kurzaufnahmen', c == 0 and len(liste(o)) <= 2, liste(o))


@teil
def uebersetzen():
    # Reihenfolge der Typen: die Prototypen stehen vor der ersten Funktion, dort müssen alle Typen aus den Köpfen schon bekannt sein
    d = os.path.dirname(os.path.abspath(FW)) if FW else os.path.abspath('../fahrwerk_logger'); z = '/tmp/fw/arduino.cpp'; n = wie_arduino(z)
    r = subprocess.run(['g++', '-std=gnu++20', '-fsyntax-only', '-w', '-I.', '-I' + d, z], capture_output=True, text=True); soll(f'Sketch mit den {n} Prototypen der Arduino-Werkzeuge übersetzbar', n > 60 and r.returncode == 0, r.stderr[:1500])
    # Auf dem ESP32 ist uint32_t "unsigned long", hier "unsigned int". Mit dem anderen Typ übersetzen findet mehrdeutige Aufrufe
    os.makedirs('/tmp/fw/typ', exist_ok=True)
    open('/tmp/fw/typ/stdint.h', 'w').write('#pragma once\n#include_next <stdint.h>\n')
    r = subprocess.run(['g++', '-std=gnu++20', '-fsyntax-only', '-w', '-I.', '-I' + d, '-include', 'typprobe.h', z], capture_output=True, text=True); soll('auch mit uint32_t als unsigned long wie auf dem ESP32', r.returncode == 0, r.stderr[:1500])


@teil
def seiten():
    r = subprocess.run([sys.executable, '../../tools/seiten_bauen.py', '--pruefen'], capture_output=True, text=True); soll('eingebettete Seiten passen zum Quelltext', r.returncode == 0, r.stdout + r.stderr)


if __name__ == '__main__':
    nur = sys.argv[1:]
    for t in TEILE:
        if not nur or any(w in t.__name__ for w in nur):
            t()
    print('FEHLER GESAMT', F)
    sys.exit(F > 0)
