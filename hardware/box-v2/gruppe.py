"""Baugruppe V2 mit Kaufteilen"""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'seilzug')); import math
from box import *
def spirale(b, r0, r1, t, n, z0, w0=0.0):
    """Feder als Archimedes-Spirale, n Windungen von r0 nach r1"""
    N=int(n*48)+1; pts=[]
    for i in range(N):
        a=2*math.pi*n*i/(N-1); r=r0+(r1-r0)*i/(N-1); pts.append((r,a+w0))
    aussen=[((r+t/2)*math.cos(a),(r+t/2)*math.sin(a)) for r,a in pts]; innen=[((r-t/2)*math.cos(a),(r-t/2)*math.sin(a)) for r,a in pts][::-1]
    return cq.Workplane('XY',origin=(0,0,z0)).polyline(aussen+innen).close().extrude(b)
def lager(z):
    ri=cyl(4.55,z,z+LAG_B).cut(cyl(LAG_d/2,z-1,z+9)); ra=cyl(LAG_D/2,z,z+LAG_B).cut(cyl(5.45,z-1,z+9)); d=cyl(5.5,z+.15,z+LAG_B-.15).cut(cyl(4.5,z,z+9))
    return ri.union(ra).union(d)
def schraube(x,y,z,l): return cyl(1.45,z-l,z+0.1,x,y).union(cyl(2.75,z,z+3,x,y)).cut(cq.Workplane('XY',origin=(x,y,z+1.4)).polygon(6,2.5/math.cos(math.pi/6)).extrude(3))
def platine():
    p=box(-PCB/2,PCB/2,-PCB/2,PCB/2,Z_P0,Z_P1)
    for x in(-1,1):
        for y in(-1,1): p=p.cut(cyl(1.75,Z_P0-1,Z_P1+1,x*PITCH/2,y*PITCH/2))
    return p
def gruppe(b=FEDER_B, teile=None):
    a={'Sattel':sattel(),'Gehaeuse':gehaeuse(),'Rolle':rotor(b),'Schutzring':schutzring(),'Deckel':deckel(b),
       'Lager A':lager(Z_LAG),'Lager B':lager(Z_LAG+LAG_B),'Magnet':cyl(MAG_D/2,-0.1,-0.1+MAG_T),'Platine':platine(),
       'Chip':box(-2.5,2.5,-3.1,3.1,Z_P1,Z_P1+1.6),'Zughuelle':cylY(2.5,BU_Y1-6,BU_Y1+1.5,x=X_SCH,z=Z_SCH).cut(cylY(1.1,0,99,x=X_SCH,z=Z_SCH)),
       'Feder':spirale(b,8.2,15.4,0.12,9,RING_O+0.1)}
    for i,(x,y) in enumerate(ECKEN): a[f'Schraube {i+1}']=schraube(x,y,Z_KOPF,12)
    a['Hauptschnur']=cylY(0.2,0,55,x=X_SCH,z=Z_SCH); a['Reverse Perle']=perle().rotate((0,0,0),(1,0,0),-90).translate((X_SCH,BU_Y1+1.5+2.6,Z_SCH))
    return {k:v for k,v in a.items() if teile is None or k in teile}
