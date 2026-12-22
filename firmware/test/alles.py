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
