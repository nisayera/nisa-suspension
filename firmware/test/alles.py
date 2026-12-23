"""Lässt die echte Firmware in einem ESP32-Nachbau laufen: Fahrten, voller Speicher, Stromausfälle, Neustarts.
Aufruf: python3 alles.py   (braucht g++ und node). Der Nachbau hat virtuelle Zeit, ein AS5600-Modell und Flash, der nur Bits löschen kann."""
import subprocess,os,random,re,sys
os.chdir(os.path.dirname(os.path.abspath(__file__))); os.makedirs('/tmp/fw',exist_ok=True)
subprocess.run(['g++','-std=c++17','-O1','-w','-I.','sim.cpp','-o','/tmp/fw/sim'],check=True)
S='/tmp/fw/st.bin'
def sim(*a,**env):
    e={**os.environ,**{k:str(v) for k,v in env.items()}}; r=subprocess.run(['/tmp/fw/sim',S,*a],capture_output=True,text=True,env=e,timeout=300); return r.returncode,r.stdout+r.stderr
def neu(voll=True):
    open(S,'wb').write((os.urandom(0x260000) if voll else b'\xff'*0x260000)+b'\0\0\0\0'); open('/tmp/fw/wahr.txt','w').close()
def js(*n): r=subprocess.run(['node','pruef.js',*n],capture_output=True,text=True); return r.returncode,r.stdout+r.stderr
F=0
def soll(n,ok,t=''):
    global F
    print(('ok     ' if ok else 'FEHLER ')+n, '' if ok else '\n'+t); F+=not ok
# 1 normale Fahrten, Neustart mit Vorlast
neu(); c,o=sim('nullen','fahrt=120','dl=/RUN_0001.BIN'); c2,j=js('RUN_0001.BIN'); soll('erste Fahrt 120 s, altes Dateisystem im Speicher',c==0 and c2==0,o+j); print('   ',j.strip())
for last in (0,10,30,55):
    c,o=sim('fahrt=40',LAST=last); n=re.search(r'/(RUN_\d+\.BIN)',o)[1]; sim('dl=/'+n); c2,j=js(n); soll(f'Neustart mit {last} mm Vorlast',c==0 and c2==0,o+j)
# 1b Schnur beim Einschalten ausgehaengt (190 mm eingezogen), danach eingehaengt
for last in (186,190,194):
    c,o=sim('live','halt=0','live','fahrt=40',LAST=last); n=re.search(r'/(RUN_\d+\.BIN)',o)[1]; sim('dl=/'+n); c2,j=js(n); lv=re.findall(r'"mm":(-?[\d.]+)',o)
    soll(f'Einschalten mit ausgehaengter Schnur ({last} mm), dann einhaengen: Anzeige {lv[2:4]}',c==0 and c2==0 and len(lv)>3 and all(abs(float(v))<1 for v in lv[2:4]),o+j)
# 1c Anschlusstest: jede Verkabelung muss die richtige Meldung geben, ein guter Aufbau keine Warnung
for name,env,muss,nicht in (
    ('alles dran, kein SD-Modul',{},['Sensor Gabel: gefunden','Sensor Dämpfer: gefunden','kein Modul angeschlossen'],['->','FEHLT']),
    ('Gabel nicht angesteckt',dict(SENSOR='10'),['Sensor Gabel: FEHLT','Beide Kabel offen','Sensor Dämpfer: gefunden'],['VERTAUSCHT']),
    ('Gabel SDA/SCL vertauscht',dict(SENSOR='13'),['Sensor Gabel: FEHLT','VERTAUSCHT'],[]),
    ('Dämpfer ohne Strom',dict(SENSOR='21'),['Sensor Dämpfer: FEHLT','keinen Strom','Sensor Gabel: gefunden'],[]),
    ('Dämpfer stumm',dict(SENSOR='41'),['aber der Chip antwortet nicht'],[]),
    ('beide ohne Strom, melden sich scheinbar',dict(SENSOR='77'),['Sensor Gabel: FEHLT','Sensor Dämpfer: FEHLT','keinen Strom','Beide Sensoren fehlen gleichzeitig'],['gefunden']),
    ('beide ohne Strom',dict(SENSOR='22'),['Sensor Gabel: FEHLT','Sensor Dämpfer: FEHLT','Beide Sensoren fehlen gleichzeitig'],['gefunden']),
    ('beide abgezogen',dict(SENSOR='00'),['Beide Kabel offen','Beide Sensoren fehlen gleichzeitig'],['gefunden']),
    ('Gabel nur mit alten Einstellungen',dict(SENSOR='15'),['Antwortet mit anderen Einstellungen (200 kHz','Sensor Dämpfer: gefunden'],['Beide Sensoren']),
    ('Platinen ohne Widerstände, Gabel ab',dict(SENSOR='60'),['Alle vier Kabel','Sensor Dämpfer: gefunden'],['Beide Kabel offen']),
    ('SD-Modul dran, Karte stumm',dict(SDM='1111',SDA_='FF'),['SD-Modul:','Keine Antwort'],['kein Modul']),
    ('SD-Modul ohne Karte',dict(SDM='1111'),['0xFF','Karte einrasten'],['sind vertauscht']),
    ('SD-Karte zieht MISO auf 0',dict(SDM='1111',SDA_='00'),['0x00','MISO berührt'],['sind vertauscht']),
    ('SD-Karte zieht den Strom herunter',dict(SDM='1111',SDZIEHT=1),['Sensor Gabel: gefunden','ACHTUNG: Seit die SD-Karte'],[]),
    ('SD-Karte exFAT',dict(SDM='1111',SDA_='01'),['über SPI: 0x01','FAT32'],['sind vertauscht']),
    ('SD-Karte in Ordnung',dict(MITSD=1),['SD-Karte: gefunden'],['->','ACHTUNG']),
    ('Strom eingebrochen',dict(RESET=9),['EINGEBROCHEN'],[])):
    neu(False); c,o=sim('test',**env); soll('Anschlusstest: '+name,c==0 and all(x in o for x in muss) and not any(x in o for x in nicht),o)
neu(False); c,o=sim('live',SENSOR='13'); soll('Gabel vertauscht: Dämpfer misst weiter',c==0 and '"rear":{"on":true' in o and '"front":{"on":false' in o,o)
neu(False); c,o=sim('nullen','fahrt=40','dl=/RUN_0001.BIN',SENSOR='15'); c2,j=js('RUN_0001.BIN'); soll('Gabel nur mit langer Wartezeit: Aufnahme stimmt trotzdem',c==0 and c2==0,o+j)
# 1d SD-Kabel in jeder der 24 Reihenfolgen: der Logger muss die Karte finden und die richtigen Pins nennen
import itertools; schlecht=[]
for q in itertools.permutations((5,18,19,23)):
    neu(False); c,o=sim('test',MITSD=1,SDV=','.join(map(str,q))); vt=f'CS steckt an GPIO {q[0]}, CLK an {q[1]}, MISO an {q[2]}, MOSI an {q[3]}.' in o
    if c or 'SD-Karte: gefunden' not in o or vt==(q==(5,18,19,23)): schlecht.append((q,o))
soll('SD-Kabel: alle 24 Reihenfolgen erkannt',not schlecht,str(schlecht[:1]))
# 1e Chips, die sich anders verhalten: Werte und Aufnahme muessen trotzdem stimmen
for z,was in (('8','obere Bits gesetzt'),('9','Zeiger wandert')):
    neu(False); c,o=sim('nullen','live','fahrt=40','dl=/RUN_0001.BIN','test',SENSOR=z+z); c2,j=js('RUN_0001.BIN'); soll('Chip mit Eigenheit ('+was+'): Aufnahme stimmt',c==0 and c2==0 and o.count('"on":true')>=2,o+j)
# 2 voll
neu(False); c,o=sim('nullen','fahrt=1500','files','fahrt=5','dl=/RUN_0001.BIN','delall','files','fahrt=30','dl=/RUN_0001.BIN'); soll('Speicher voll: stoppt selbst, meldet es, nach Alles-loeschen geht es weiter',c==0 and 'lief noch 0' in o and '500 Interner Speicher voll' in o and '"files":[]' in o,o); print('    '+'\n    '.join(l for l in o.split('\n') if re.match('start|stop|files|del',l))); c2,j=js('RUN_0001.BIN'); soll('  Fahrt danach stimmt',c2==0,j)
neu(False); sim('nullen'); c,o=sim('fahrt=1500'); c,o=sim('dl=/RUN_0001.BIN'); c2,j=js('RUN_0001.BIN'); soll('volle 19-min-Aufnahme stimmt',c==0 and c2==0,o+j); print('   ',j.strip())
# 3 Luecken im Speicher: loeschen in der Mitte, groesster Bereich wird benutzt
neu(False); sim('nullen',*['fahrt=20']*6); c,o=sim('del=/RUN_0002.BIN','del=/RUN_0004.BIN','del=/RUN_0005.BIN','fahrt=25','files'); 
for n in(1,3,6,7): sim(f'dl=/RUN_000{n}.BIN')
c2,j=js(*[f'RUN_000{n}.BIN' for n in(1,3,6,7)]); soll('Loeschen in der Mitte, Rest bleibt heil',c==0 and c2==0,o+j)
# 4 Strom weg waehrend der Aufnahme
bad=0; det=''
random.seed(4)
for k in range(60):
    neu(False); sim('nullen','fahrt=15',SAAT=k); w=random.uniform(6,40); c,o=sim('fahrt=60',WEG=f'{w:.4f}',SAAT=k); c1,o1=sim('files'); fs=re.findall(r'RUN_\d+\.BIN',[l for l in o1.split('\n') if l.startswith('files')][0]); sim(*[f'dl=/{n}' for n in fs]); c2,j=js(*fs)
    d=re.findall(r'(RUN_\d+)\.BIN Dauer ([\d.]+)',j); dau={a:float(b) for a,b in d}; rec=re.search(r'start 200',o); erw=0
    if rec:
        t0=float([l for l in open('/tmp/fw/wahr.txt') if 'RUN_0002' in l][0].split()[1]); erw=w-4.0
    c3,o3=sim('fahrt=12','files'); nn=re.search(r'start 200 ok /(RUN_\d+\.BIN)',o3); sim('dl=/'+nn[1]); c4,j4=js('RUN_0001.BIN',nn[1])
    if c1 or c2 or c3 or c4 or (rec and w>8 and 'RUN_0002' not in dau): bad+=1; det+=f'k={k} w={w:.2f}\n{o}\n{o1}\n{j}\n{o3}\n{j4}\n'
soll('60 x Strom weg waehrend der Aufnahme: Datei gerettet, alte Datei heil, naechste Fahrt geht',bad==0,det[:3000])
# 5 Strom weg beim Loeschen und beim ersten Vorbereiten
bad=0;det=''
for k in range(30):
    neu(False); sim('nullen','fahrt=20','fahrt=60','fahrt=20'); w=random.uniform(4.0,5.6); c,o=sim('del=/RUN_0002.BIN',WEG=f'{w:.4f}'); c1,o1=sim('fahrt=15','files'); fs=re.findall(r'RUN_\d+\.BIN',[l for l in o1.split('\n') if l.startswith('files')][0]); sim(*[f'dl=/{n}' for n in fs]); g=[f for f in fs if f!='RUN_0002.BIN']; c2,j=js(*g)
    if c1 or c2 or len(g)<3: bad+=1; det+=f'k={k} w={w}\n{o}\n{o1}\n{j}\n'
soll('30 x Strom weg beim Loeschen: Nachbardateien heil',bad==0,det[:3000])
bad=0
for k in range(10):
    neu(True); c,o=sim(WEG=random.uniform(3,11)); c1,o1=sim('nullen','fahrt=10','dl=/RUN_0001.BIN'); c2,j=js('RUN_0001.BIN'); bad+= bool(c1 or c2)
soll('10 x Strom weg beim ersten Vorbereiten',bad==0)
# 6 Sensor kurz weg
neu(False); c,o=sim('nullen','stoer=10','fahrt=30','dl=/RUN_0001.BIN'); c2,j=js('RUN_0001.BIN'); print('    60 ms Wackelkontakt in der Fahrt:',j.strip())
# 7 Einrichten
neu(False); c,o=sim('cal=front,100','nullen','halt=5','cal=front,100','halt=100','live','cal=front,98,5','live','cal=front,50','reset=front','live','cal=rear,abc','zeroX'); print('    '+'\n    '.join(l[:330] for l in o.split('\n')))
# 8 SD
neu(False); c,o=sim('nullen','fahrt=40','files',MITSD=1); c2,j=js('RUN_0001.BIN'); soll('mit SD-Karte',c==0 and c2==0 and '"store":"SD"' in o,o+j); print('   ',j.strip())
print('FEHLER GESAMT',F); sys.exit(F>0)
