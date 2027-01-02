"""Härtetest für den Logger V3: Alles, was unterwegs schiefgehen kann, zufällig gemischt. Keine Fahrt darf dabei verloren gehen.

Aufruf:  python3 dauer.py [Zahl der Zufallsfahrten]"""
import os, random, re, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
q = open('v3.py', encoding='utf8').read(); __file__ = os.path.abspath('v3.py'); exec(q[:q.index('neu(True);')])
N = int(sys.argv[1]) if len(sys.argv) > 1 else 60
def liste(o): m = re.findall(r'^files 200 (\{.*\})$', o, re.M); return json.loads(m[-1])['files']
def neustart(o): m = re.search(r'NEUSTART (\w+) bei ([\d.]+)', o); return m and (m[1], float(m[2]))
GRUND = {'selbst': 3, 'Watchdog': 6}

# ---- Hänger: jeder Programmteil bleibt für immer stehen
for i, wer in enumerate(('Messtakt', 'Schreib-Task')):
    neu(); c, o = sim('nullen', 'post=/start', 'warte=20', f'klemmt={i},1', 'warte=60'); n = neustart(o)
    soll(f'{wer} hängt in der Fahrt: Neustart nach höchstens 12 s', n and n[1] < 36, o)
    c, o2 = sim('warte=10', 'live', 'post=/stop', 'files', RESET=GRUND[n[0]] if n else 3, AKKU=3900); f = liste(o2)
    soll(f'{wer}: danach läuft die Aufnahme von selbst weiter, der Anfang ist gerettet', live(o2)[0]['rec'] and 'abgebrochen' in live(o2)[0]['hin'] and len(f) == 2 and f[1]['d'] >= 18, o2)
neu(); c, o = sim('nullen', 'klemmt=0,5', 'warte=60'); soll('Messtakt hängt im Leerlauf: Neustart', neustart(o), o)
c, o = sim('warte=20', 'live', RESET=6); soll('ohne Aufnahme davor startet danach auch keine', not live(o)[0]['rec'], o)
neu(); c, o = sim('nullen', 'post=/start', 'warte=5', 'klemmt=2,1', 'tasteab=0,600,2300', 'warte=1000'); n = neustart(o); c, o2 = sim('files', RESET=3)
soll('Seite hängt: Fahrt läuft ungestört weiter, Taste beendet sie, erst danach Neustart', n and 720 < n[1] < 740 and 595 < liste(o2)[0]['d'] < 612, o + o2)
neu(); c, o = sim('nullen', 'post=/start', 'warte=5', 'klemmt=1,1', 'warte=5.5', 'led=2'); m = re.search(r'led an (\d+)% wechsel (\d+)', o); soll('nichts kommt im Speicher an: LED flackert statt Dauerlicht', m and int(m[2]) > 10, o)
neu(); c, o = sim('wlanweg', 'warte=6', 'wlan', 'nullen', 'handy=0', 'post=/start', 'warte=5', 'wlanweg', 'warte=6', 'wlan', 'live'); soll('WLAN fällt aus: nach 5 s wieder da, im Leerlauf und in der Fahrt', re.findall(r'wlan (\d)', o) == ['1', '1'] and live(o)[0]['rec'], o)

# ---- Strom kurz weg
def strom(*a, **e): neu(); sim('nullen', 'post=/start', 'schuettel=60', 'warte=60', WEG=40); return sim(*a, 'files', **e)
c, o = strom('warte=8', 'live', 'schuettel=30', 'warte=30', 'live'); l = live(o); soll('Strom kurz weg: nimmt beim nächsten Hub weiter auf, im Stand nicht', not l[0]['rec'] and l[1]['rec'], o)
c, o = strom('warte=12', 'schuettel=30', 'warte=30', 'warte=130', 'warte=5', 'live', 'warte=12', 'schuettel=20', 'warte=20', 'live'); l = live(o); soll('danach 2 Minuten Pause: endet, der nächste Hub startet wieder', not l[0]['rec'] and l[1]['rec'], o)
c, o = strom('post=/start', 'warte=3', 'post=/stop', 'warte=12', 'schuettel=30', 'warte=30', 'live'); soll('wer selbst startet und beendet, hat Ruhe', not live(o)[0]['rec'], o)
c, o = strom('warte=12', 'schuettel=30', 'warte=20', 'post=/stop', 'warte=30', 'schuettel=30', 'warte=30', 'live'); soll('Weiteraufnahme von Hand beendet: bleibt aus', not live(o)[0]['rec'], o)
neu(); sim('nullen', 'post=/start', 'warte=20', 'post=/stop'); c, o = sim('warte=12', 'schuettel=30', 'warte=30', 'live', RESET=6); soll('sauber beendete Fahrt: nichts startet von selbst', not live(o)[0]['rec'], o)
neu(); sim('nullen', 'post=/start', WEG=8); z = 0
for k in range(6): c, o = sim('warte=1', RESET=6, WEG=6.5); z += 1
c, o = sim('warte=10', 'live', 'files', RESET=6); soll('stürzt immer wieder sofort ab: füllt den Speicher nicht mit Schnipseln', len(liste(o)) < 12, o)

# ---- Lange Fahrt, voller Speicher
neu(); c, o = sim('nullen', 'post=/start', *['schuettel=600', 'warte=600'] * 24, AKKU=3900); aus = 'SCHLAF' in o; c, o = sim('live', 'files', AKKU=3900); f = liste(o); soll(f'Dauerfahrt bis der Speicher voll ist: {f[0]["d"] / 60:.0f} min am Stück, gespeichert', len(f) == 1 and f[0]['d'] > 5400 and aus and not live(o)[0]['rec'], o[-1500:])

# ---- Zufall
for k in range(N):
    z = random.Random(k); neu(); rest = z.randint(300, 1500); soll_s = rest; stuecke = []; reset = 1; log = ''; erst = True; brueche = 0
    while rest > 0:
        a, env = (['nullen', 'post=/start'] if erst else []), dict(AKKU=z.choice((-1, 2600, 3150, 3250, 3500, 3900)), RESET=reset)
        if reset == 9 and env['AKKU'] in (-1, 3150, 3250): env['AKKU'] = 3900      # leerer Akku schläft zu Recht
        lauf = z.randint(60, 600) if z.random() < .7 else rest; lauf = min(lauf, rest); t = 0
        if not erst: a.append('warte=3')
        while t < lauf:
            d = z.randint(5, 40); t += d
            a += [f'schuettel={d},{z.randint(1, 999)}']
            e = z.random()
            if e < .15: a.append(f'stoer={z.uniform(0, 3):.2f},{z.choice((.01, .06, .5, 4))}')
            elif e < .25: a.append(f'haengt={z.choice("vh")},{z.uniform(0, 3):.2f},{z.choice((.02, .3, 3))}')
            elif e < .45 and env['AKKU'] > 0: a.append(f'akku={env["AKKU"] + z.randint(-150, 150)}')
            elif e < .55: a.append(f'handy={z.randint(0, 1)}')
            elif e < .62: a.append('wlanweg')
            elif e < .7: a.append('taste=0,300')
            elif e < .78: a += ['live', 'files']
            elif e < .82: a.append('get=/dl?f=/RUN_0001.BIN')
            a.append(f'warte={d}')
        ende = lauf >= rest; art = z.choice(('weg', 'weg', 'klemmt0', 'klemmt1', 'brown'))
        if ende: a += ['taste=0,2500', 'warte=3', 'live', 'files']
        elif art.startswith('klemmt'): a += [f'klemmt={art[-1]},0', 'warte=60']
        c, o = sim(*a, **env) if ende or art.startswith('klemmt') else sim(*a, WEG=lauf * .9, **env)
        log += o[-700:]; rest -= lauf; erst = False; brueche += not ende; reset = {'weg': 1, 'brown': 9}.get(art) or GRUND[(neustart(o) or ('selbst',))[0]]
    if 'SCHLAF' not in o: soll_rec = live(o)[-1]['rec']
    else: soll_rec = None                                                   # ging am Ende aus, das darf erst nach der Fahrt sein
    c2, o2 = sim('live', 'files', AKKU=3900)                                # neu eingeschaltet: Was jetzt dasteht, ist wirklich gespeichert
    d = sum(f['d'] for f in liste(o2)); fehlt = soll_s - d
    soll(f'Zufallsfahrt {k}: {soll_s} s gefahren, {brueche} Abbrüche, {d} s gespeichert', not soll_rec and not live(o2)[0]['rec'] and fehlt < 15 + brueche * 75 and c == 0 and 'SCHLAF' not in log, log)
print(f'\n{F} Fehler'); sys.exit(F > 0)
