"""Einhaengen und Aushaengen nachfahren: Schnur (1 mm dick) und Einhaenger mit Schraube duerfen auf dem Weg nirgends anstossen."""
from seilzug import *
def vol(a,b):
    try: return sum(q.Volume() for q in a.intersect(b).solids().vals())
    except Exception: return 0.0
E=einhaenger().union(cylZ(7,EH_H,EH_H+.5,x=8)).union(cylZ(5.5,EH_H+.5,EH_H+3.5,x=8)).cut(cylZ(1.7,-9,20)); S=cylZ(1.0,-30,-EH_N)
def fahr(name,teil,lage,hoch,quer,lang):
    """lage: Einhaenger -> Teil; hoch/quer: Richtung im Einhaenger-System"""
    schlecht=0; n=0
    for h,q in [(0,0),(.3*hoch,0),(.7*hoch,0),(hoch,0)]+[(hoch,lang*k/14) for k in range(1,15)]:
        for w,wn in((E,'Einhaenger'),(S,'Schnur')):
            v=vol(lage(w.translate((quer[0]*q,quer[1]*q,h))),teil); n+=1
            if v>.02: schlecht+=1; print('   ',name,wn,'Hub %.1f quer %.1f: %.2f mm3'%(h,q,v))
    print(('ok     ' if not schlecht else 'FEHLER ')+name,n,'Stellungen',flush=True); return schlecht
F=0; t=topcap_halter()
for x in KERBEN:
    for d in(0,180): F+=fahr(f'Gabelhalter Kerbe {x:.0f}, Einhaenger {"aussen" if d==0 else "innen"}',t,lambda w:w.rotate((0,0,0),(0,0,1),d).translate((x,0,TH_T+.02)),EH_N+.2,(0,1 if d==0 else -1),24)
F+=fahr('Reverse-Schnurteil',reverse_schnur(),lambda w:w.rotate((0,0,0),(1,0,0),180).translate((0,0,RS_B-.02)),EH_N+.2,(1,0),24)
a=anker()
for z,d in((13.0,180),(20.5,0),(28.0,0)): F+=fahr(f'Anker Kerbe {z}, Einhaenger {"nach oben" if d else "nach unten"}',a,lambda w:w.rotate((0,0,0),(0,0,1),d).rotate((0,0,0),(0,1,0),90).translate((6.52,0,z)),EH_N+.2,(math.sin(math.radians(45))*(1 if d else -1),math.cos(math.radians(45))*(-1 if d else 1)),26)
print('FEHLER GESAMT',F); sys.exit(F>0)
