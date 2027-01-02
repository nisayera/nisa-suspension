"""Prüft die Firmware für den Logger V3 (XIAO ESP32S3) im Nachbau: Pins, Sensorstrom, Taste, Ausschalten, Akku, Fahrt.

Aufruf:  python3 v3.py      (braucht g++ und node). Die gemeinsamen Teile prüft alles.py am alten Board."""
import fcntl, json, os, random, re, struct, subprocess, sys
os.chdir(os.path.dirname(os.path.abspath(__file__)))
os.makedirs('/tmp/fw', exist_ok=True)
SPERRE = open('/tmp/fw/.sperre', 'w'); fcntl.flock(SPERRE, fcntl.LOCK_EX)
subprocess.run(['g++', '-std=c++17', '-O1', '-w', '-DCONFIG_IDF_TARGET_ESP32S3=1', '-I.', 'sim.cpp', '-o', '/tmp/fw/sim3'], check=True)
S, GR, F = '/tmp/fw/st3.bin', 0x5E0000, 0


def sim(*a, **env):
    r = subprocess.run(['/tmp/fw/sim3', S, *a], capture_output=True, text=True, errors='replace', env={**os.environ, **{k: str(v) for k, v in env.items()}}, timeout=600)
    return r.returncode, r.stdout + r.stderr


def neu(voll=False):
    open(S, 'wb').write((os.urandom(GR) if voll else b'\xff' * GR) + b'\0\0\0\0'); open('/tmp/fw/wahr.txt', 'w').close()


def live(o): return [json.loads(m) for m in re.findall(r'^live 200 (\{.*\})$', o, re.M)]


def soll(n, ok, t=''):
    global F
    print(('ok     ' if ok else 'FEHLER ') + n, '' if ok else '\n' + str(t)[:3000]); F += not ok


def js(*n):
    r = subprocess.run(['node', 'pruef.js', *n], capture_output=True, text=True); return r.returncode, r.stdout + r.stderr


# Die Pins stehen auch in der Bauanleitung und im Verkabelungsplan. Wer sie hier ändert, muss alles ändern
q = open('../fahrwerk_logger/fahrwerk_logger.ino', encoding='utf-8').read()
D = {'D0': 1, 'D3': 4, 'D4': 5, 'D5': 6, 'D8': 7, 'D9': 8, 'D10': 9}
teil = q[q.index('#if LOGGER_V3\nstatic const int PIN_VCC0'):q.index('static const uint32_t I2C_HZ')].split('#else')[0]
p = {k: int(v) for k, v in re.findall(r'(PIN_\w+)\s+= (-?\d+)', teil)}
soll('Pins wie im Verkabelungsplan', [p[k] for k in ('PIN_VCC0', 'PIN_SDA0', 'PIN_SCL0', 'PIN_VCC1', 'PIN_SDA1', 'PIN_SCL1', 'PIN_AKKU')] == [D[k] for k in ('D10', 'D9', 'D8', 'D3', 'D4', 'D5', 'D0')], p)
kopf = q[:q.index('*/')]
soll('Beschreibung oben im Sketch nennt dieselben Pins', 'Gabel: VCC=D3, SDA=D4, SCL=D5. Dämpfer: VCC=D10, SDA=D9, SCL=D8.' in kopf)

neu(True); c, o = sim('nullen', 'live', 'test', 'fahrt=120', 'dl=/RUN_0001.BIN', 'files'); c2, j = js('RUN_0001.BIN'); l = live(o)
soll('erste Fahrt 120 s, fremde Daten im 8-MB-Speicher', c == 0 and c2 == 0 and l[0]['front']['on'] and l[0]['rear']['on'] and l[0]['v3'] == 1, o + j)
frei = l[0]['free'] / l[0]['perSec'] / 3600
soll(f'Speicher reicht für mehr als 1,8 Stunden (gerechnet {frei:.1f} h)', frei > 1.8, l[0])
soll('ohne Widerstände keine Akkuanzeige', 'akku' not in l[0] and 'keine Widerstände an D0' in o, o)
c, o = sim('fahrt=40'); n = re.search(r'/(RUN_\d+\.BIN)', o)[1]; sim('dl=/' + n); c2, j = js(n)
soll('zweite Fahrt nach Neustart', c == 0 and c2 == 0, o + j)

for k, name, pin in (('10', 'Dämpfer', 'D10'), ('01', 'Gabel', 'D3')):
    neu(); c, o = sim('live', 'test', KURZ=k, SENSOR='11'); l = live(o)[0]; a, b = ('rear', 'front') if k == '10' else ('front', 'rear')
    soll(f'Kurzschluss {name}: gemeldet, anderer Sensor läuft', c == 0 and f'KURZSCHLUSS' in o and pin in o and not l[a]['da'] and l[b]['on'], o)
neu(); c, o = sim('test', SENSOR='01'); soll('Kabel ab: Meldung nennt D9 und D8', 'SDA (D9): OFFEN' in o and 'SCL (D8): OFFEN' in o and 'Rot an D10' in o, o)
neu(); c, o = sim('test', SENSOR='13'); soll('SDA und SCL vertauscht wird erkannt', 'VERTAUSCHT' in o, o)
neu(); c, o = sim('test', SENSOR='00'); soll('beide fehlen: Text ohne Steckbrett', 'drei schwarzen Adern' in o and 'Steckbrett' not in o and 'SD-Karte' not in o, o)

for prell in ({}, {'PRELL': 1}):
    neu(); c, o = sim('nullen', 'taste=0,150', 'warte=.5', 'live', 'taste=0,150', 'taste=0,2300', 'warte=1', 'live', **prell); l = live(o)
    soll('Taste: starten, Pin, beenden' + (' mit Prellen' if prell else ''), c == 0 and l[0]['rec'] and not l[1]['rec'] and l[1]['pins'] == 1 and 'SCHLAF' not in o, o)
neu(); c, o = sim('nullen', 'taste=0,150', 'warte=1', 'taste=0,9000', 'warte=2', 'live'); soll('Beenden und einfach weiter halten schaltet nicht aus', 'SCHLAF' not in o and not live(o)[0]['rec'], o)
neu(); c, o = sim('live', 'taste=0,4000', 'warte=5'); m = re.search(r'SCHLAF bei ([\d.]+) s, weckt GPIO (-?\d+), Sensorstrom (\d) (\d), LED (\d)', o)
soll('3 s halten schaltet aus: Taste weckt, Sensoren stromlos, LED aus', m and m[2] == '0' and m[3] == m[4] == '0' and m[5] == '0', o)
m = re.search(r'abgetrennt(.*)', o); soll('Tiefschlaf: alle Leitungen nach außen abgetrennt und beim Einschalten wieder freigegeben', m and m[1].split() == ['1', '4', '5', '6', '7', '8', '9', '21'], o)
neu(); c, o = sim('taste=0,2500', 'warte=2', 'live'); soll('2,5 s im Leerlauf: weder Start noch Aus', 'SCHLAF' not in o and not live(o)[0]['rec'], o)
neu(); c, o = sim('taste=0,60000', 'warte=1'); m = re.search(r'weckt GPIO (-?\d+)', o); soll('Taste klemmt: geht trotzdem aus, ohne sich dauernd zu wecken', m and m[1] == '-1', o)
neu(); c, o = sim('warte=2', 'test', 'live', 'taste=0,150', 'warte=.5', 'live', TASTE='0,0,1500'); l = live(o)
soll('Wecken mit langem Druck startet nichts, danach geht der Taster', not l[0]['rec'] and l[1]['rec'], o)
neu(); c, o = sim('post=/aus', 'warte=2'); soll('Ausschalten auf der Seite', 'Logger geht aus' in o and 'SCHLAF' in o, o)
neu(); c, o = sim('post=/start', 'post=/aus', 'warte=2', 'live'); soll('nicht während der Aufnahme', '409' in o and 'SCHLAF' not in o and live(o)[0]['rec'], o)

neu(); c, o = sim('warte=1190', 'live', 'warte=1190', 'live', 'warte=1300'); m = re.search(r'SCHLAF bei (\d+)', o); soll('ohne Bewegung nach 20 Minuten aus, die offene Seite hält wach', m and 3500 < int(m[1]) < 3650, o)
neu(); c, o = sim('post=/strom?nach=5', 'live', 'warte=400'); m = re.search(r'SCHLAF bei (\d+)', o); soll('5 Minuten eingestellt', live(o)[0]['nach'] == 5 and m and 295 < int(m[1]) < 320, o)
c, o = sim('live', 'warte=400'); soll('Einstellung bleibt nach dem Neustart', live(o)[0]['nach'] == 5 and 'SCHLAF' in o, o)
neu(); c, o = sim('post=/strom?nach=0', 'warte=8000', 'live'); soll('nie: bleibt an', c == 0 and 'SCHLAF' not in o and live(o)[0]['nach'] == 0, o)
neu(); c, o = sim('nullen', 'post=/strom?nach=5', 'post=/start', 'warte=900', 'live', 'post=/stop', 'warte=200', 'live'); soll('während der Aufnahme nie', 'SCHLAF' not in o and live(o)[0]['rec'], o)
neu(); c, o = sim('nullen', 'post=/strom?nach=5', *['warte=200', 'halt=60', 'halt=0'] * 4, 'live'); soll('Bewegung hält wach', 'SCHLAF' not in o and len(live(o)) == 1, o)
neu(); c, o = sim('post=/strom?nach=999', 'post=/strom?nach=-3', 'live'); soll('unsinnige Zeiten abgelehnt', o.count(' -> 400') == 2 and live(o)[0]['nach'] == 20, o)

neu(); c, o = sim('warte=1500', STATUS='-1,-1', RAUSCH=900); m = re.search(r'SCHLAF bei (\d+)', o); soll('Rauschen ohne Magnet hält nicht wach', m and 1190 < int(m[1]) < 1300, o)
neu(); c, o = sim('nullen', *['warte=300', 'live'] * 20); m = re.search(r'SCHLAF bei (\d+)', o); soll('vergessene Handyseite: spätestens nach 1 Stunde ohne Aufnahme und Taste aus', m and 3550 < int(m[1]) < 3750, o)
neu(); c, o = sim('nullen', 'post=/strom?nach=120', *['warte=300', 'live'] * 20); soll('wer länger einstellt, bekommt länger', 'SCHLAF' not in o, o)
neu(); c, o = sim('nullen', *['warte=300', 'live'] * 8, 'taste=0,150', 'warte=5', 'taste=0,2300', *['warte=300', 'live'] * 8, 'live'); soll('eine Aufnahme setzt die Stunde zurück', 'SCHLAF' not in o, o)
neu(); c, o = sim('warte=5', RESET=9); m = re.search(r'SCHLAF bei ([\d.]+) s, weckt GPIO (-?\d+)', o); soll('Akku am Ende (Spannung eingebrochen): sofort schlafen statt immer neu starten, Taste weckt', m and float(m[1]) < 2 and m[2] == '0', o)

neu(); c, o = sim('live', 'test', AKKU=3950); l = live(o)[0]; soll('Akku 3,95 V', abs(l['akku'] - 3950) < 20 and 78 <= l['akp'] <= 81 and 'Akku: 3,95 V' in o, o)
neu(); c, o = sim('post=/strom?v=4,02', 'live', AKKU=3950); c2, o2 = sim('live', AKKU=3950); soll('Abgleich mit dem Multimeter, bleibt gespeichert', all(abs(live(x)[0]['akku'] - 4020) < 25 for x in (o, o2)), o + o2)
neu(); c, o = sim('post=/strom?v=3,1', 'post=/strom?v=abc', 'live', AKKU=3950); soll('falscher Abgleich abgelehnt', o.count(' -> 400') == 2, o)
neu(); c, o = sim('live', 'warte=900', 'akku=3780', 'warte=60', 'live', 'akku=4100', 'warte=60', 'live', AKKU=3950); l = live(o); soll('Restzeit: merkt Verbrauch und beginnt nach dem Laden neu', l[1]['aka'] - l[1]['akp'] > 20 and l[1]['akt'] > 900 and l[2]['aka'] >= l[2]['akp'] - 3 and l[2]['akt'] < 70, l)
leer = [x for v in range(3290, 3100, -5) for x in (f'akku={v}', 'warte=20')]
neu(); c, o = sim('nullen', 'post=/start', 'warte=20', *leer[:40], 'live', 'post=/stop', 'warte=100', 'live', *[x for v in range(3180, 2950, -5) for x in (f'akku={v}', 'warte=20')], AKKU=3350); c2, o2 = sim('files', AKKU=3700); m = re.search(r'"d":(\d+)', o2)
soll('Akku leer in der Fahrt: nimmt weiter auf, danach noch Zeit zum Herunterladen, dann aus', live(o)[0]['rec'] and 'SCHLAF' in o and m and 390 < int(m[1]) < 440 and len(live(o)) == 2, o + o2)
neu(); c, o = sim('nullen', 'post=/aus', 'warte=20', WIREZU=1); soll('I2C klemmt beim Ausschalten: geht trotzdem aus statt zu hängen', 'SCHLAF' in o, o)
neu(); c, o = sim('taste=0,3500', 'warte=20', WIREZU=1); soll('I2C klemmt, Ausschalten per Taste: geht aus, LED dunkel', 'SCHLAF' in o and 'LED 0' in o, o)
for mv, was in ((3050, 'schwacher Akku'), (3250, 'fast leerer Akku'), (2600, 'Akku abgeklemmt, Rest am Anschluss')):
    neu(); c, o = sim('warte=600', 'live', AKKU=mv); soll(f'Powerbank oder Netzteil, {was} ({mv} mV): läuft weiter', 'SCHLAF' not in o, o)
neu(); c, o = sim(*['akku=2850', 'warte=5', 'akku=3550', 'warte=5'] * 40, AKKU=3100); soll('Akku abgeklemmt, Ladechip taktet, Spannung springt: läuft weiter', 'SCHLAF' not in o, o)
neu(); c, o = sim('warte=60', *[x for v in range(3060, 3300, 10) for x in (f'akku={v}', 'warte=30')], 'live', AKKU=3050); soll('Akku lädt langsam an der Powerbank: läuft weiter', 'SCHLAF' not in o, o)
neu(); c, o = sim('warte=60', *[x for v in range(3240, 3100, -5) for x in (f'akku={v}', 'warte=30')], AKKU=3250); m = re.search(r'SCHLAF bei (\d+)', o); soll('Start mit fast leerem Akku ohne USB: geht aus, sobald er weiter fällt', m and int(m[1]) < 700, o)
neu(); c, o = sim('warte=300', *[x for v in range(3240, 3100, -5) for x in (f'akku={v}', 'warte=30')], AKKU=3250); m = re.search(r'SCHLAF bei (\d+)', o); soll('Powerbank abgezogen: Schutz greift wieder', m and 300 < int(m[1]) < 940, o)
for spann in (25, 60, 90):
    for saat in range(8):
        z = random.Random(saat); neu(); c, o = sim('nullen', 'post=/start', *[x for _ in range(720) for x in (f'akku={3200 + z.randint(-spann, spann)}', 'warte=5')], 'live', AKKU=3200)
        soll(f'Powerbank, Spannung zappelt um {spann} mV, 1 Stunde Aufnahme: läuft durch ({saat})', 'SCHLAF' not in o and live(o)[0]['rec'], o)
neu(); c, o = sim('warte=5', 'live', RESET=9, AKKU=2600); soll('Einbruch an der Powerbank ohne Akku: startet neu statt zu schlafen', 'SCHLAF' not in o and live(o), o)
neu(); c, o = sim('warte=5', 'live', RESET=9, AKKU=3900); soll('Einbruch bei gutem Akku (Wackelkontakt): startet neu', 'SCHLAF' not in o and live(o), o)
neu(); c, o = sim('warte=5', RESET=9, AKKU=3150); soll('Einbruch bei leerem Akku: schläft', 'SCHLAF' in o, o)
neu(); sim('warte=60', *[x for v in range(3240, 3100, -5) for x in (f'akku={v}', 'warte=30')], AKKU=3250); c, o = sim('test', 'live', AKKU=3900); soll('nach dem Stromziehen steht da, warum er aus war', 'Letztes Mal: aus, Akku leer' in o and 'Akku war leer' in live(o)[0]['hin'], o)
c, o = sim('test', 'live', AKKU=3900); soll('Strom gezogen: steht auch da, das Ende davor bleibt lesbar', 'Letztes Mal: Strom weg' in o and 'Davor: aus, Akku leer' in o and 'Akku war leer' not in live(o)[0]['hin'], o)
neu(); c, o = sim('akku=3200', 'warte=20', 'akku=3700', 'warte=100', 'live', AKKU=3700); soll('kurzer Einbruch schaltet nicht aus', 'SCHLAF' not in o, o)

neu(); c, o = sim('nullen', 'post=/strom?spar=1', 'handy=0', 'taste=0,150', 'warte=30', 'wlan', 'warte=40', 'wlan', 'taste=0,2300', 'warte=2', 'wlan', 'live'); w = re.findall(r'wlan (\d)', o); soll('WLAN sparen: nach 1 min ohne Handy aus, nach der Aufnahme wieder an', w == ['1', '0', '1'] and not live(o)[0]['rec'], o)
neu(); c, o = sim('nullen', 'handy=0', 'taste=0,150', 'warte=200', 'wlan'); soll('ab Werk bleibt das WLAN an', 'wlan 1' in o, o)
neu(); c, o = sim('nullen', 'post=/strom?spar=1', 'taste=0,150', 'warte=200', 'wlan'); soll('mit verbundenem Handy bleibt es an', 'wlan 1' in o, o)
neu(); c, o = sim('led=9', 'taste=0,150', 'warte=.2', 'led=5'); a = [int(x) for x in re.findall(r'led an (\d+)%', o)]; soll('LED: Blitz im Leerlauf, an bei Aufnahme', a[0] < 5 and a[1] > 95, o)
neu(); c, o = sim('post=/sd', 'live'); soll('kein SD-Modul', 'kein SD-Modul' in o, o)
# Partitionstabelle passt in 8 MB und zum Nachbau
z = [[x.strip() for x in l.split(',')] for l in open('../partitions_8mb.csv') if l[0] != '#']; e = 0x9000
for x in z: soll(f'Partition {x[0]} schließt an', int(x[3], 0) == e, x); e = int(x[3], 0) + int(x[4], 0)
soll('Tabelle endet bei 8 MB, Speicher wie im Nachbau', e == 0x800000 and int(z[3][4], 0) == GR and int(z[2][3], 0) % 0x10000 == 0, z)
print(f'\n{F} Fehler'); sys.exit(F > 0)
