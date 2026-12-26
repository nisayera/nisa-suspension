"""Kollisionen und Abstaende der V2-Box"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'seilzug'))
from gruppe import *; import itertools
def solid(w):
    v=w.solids().vals(); return v[0] if len(v)==1 else cq.Compound.makeCompound(v)
def kollision(a,grenze=0.02,erlaubt=()):
    n=0; S={k:solid(w) for k,w in a.items()}
    for na,nb in itertools.combinations(S,2):
        if (na,nb) in erlaubt or (nb,na) in erlaubt: continue
        A,B=S[na],S[nb]; p,q=A.BoundingBox(),B.BoundingBox()
        if p.xmin>q.xmax or q.xmin>p.xmax or p.ymin>q.ymax or q.ymin>p.ymax or p.zmin>q.zmax or q.zmin>p.zmax: continue
        try: vol=A.intersect(B).Volume()
        except Exception as e: vol=-1
        if vol>grenze or vol<0: n+=1; print(f'   {na} x {nb}: {vol:.2f} mm3',flush=True)
    return n
def abstand(a,na,nb): return solid(a[na]).distance(solid(a[nb]))
if __name__=='__main__':
    a=gruppe(); a.pop('Hauptschnur'); a.pop('Reverse Perle'); a.pop('Feder')
    for k in list(a):
        if k.startswith('Schraube'): pass
    # Einsaetze: Schraubengewinde darf im Loch des Sattels stecken
    print('Kollisionen',kollision(a))
    for p in (('Rolle','Gehaeuse'),('Rolle','Deckel'),('Magnet','Gehaeuse'),('Chip','Gehaeuse'),('Platine','Sattel'),('Platine','Gehaeuse'),('Schraube 1','Deckel'),('Schraube 1','Gehaeuse'),('Lager A','Rolle'),('Lager B','Deckel'),('Deckel','Gehaeuse')): print(p,'%.2f'%abstand(a,*p))
    print('Magnet - Chip %.2f'%abstand(a,'Magnet','Chip'))
