"""Daempfer-Szene: V2-Box direkt an der oberen Reverse-Platte. Boxkoordinaten; Daempferachse parallel y bei z=Z_DA."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'seilzug'))
from gruppe import *; from halter import *
def platte(R,oben,t=1.5):
    C=lambda d,z0,z1,x=0,y=0: cyl(d/2,z0,z1,x,y)
    ra=R*1.235; g=cq.Workplane('XY').circle(ra).extrude(t)
    if oben:
        xh=R*1.869; g=g.union(cq.Workplane('XY').polyline([(0,-ra*.98),(xh-3,-R*.72),(xh+4,-R*.55),(xh+R*.42,-R*.25),(xh+R*.42,R*.25),(xh+4,R*.55),(xh-3,R*.72),(0,ra*.98)]).close().extrude(t))
        g=g.cut(C(R*.55,-1,5,xh))
        for q in(-1,1): g=g.cut(C(3.3,-1,5,xh-R*.112,q*R*.523))
    else:
        xh=R*1.709; g=g.union(box(0,xh,-R*.25,R*.25,0,t)).union(C(R*.5,0,t,xh)); g=g.cut(cq.Workplane('XY',origin=(xh,0,-1)).slot2D(7.3,5.3).extrude(5))
    g=g.cut(C(2*R,-1,5)); w=cq.Workplane('XY',origin=(0,0,-1)).polyline([(0,0),(-60,-25),(-60,25)]).close().extrude(5); return g.cut(w)
def lage(w): 
    """Daempfer-Koordinaten (z laengs von oberer Platte zur unteren, x radial zur Box) -> Boxkoordinaten"""
    # x->z, z->y, y->x
    return w.rotate((0,0,0),(1,1,1),-120).translate((0,DS_Y,Z_DA))
def szene(L=150.0,hub=0.0,b=FEDER_B):
    a=gruppe(b); a.pop('Reverse Perle'); a.pop('Hauptschnur'); a.pop('Feder'); a['Sattel']=daempfersattel()
    Lz=L-hub; ang=math.degrees(math.atan2(X_SCH,Z_SCH-Z_DA)); rs=math.hypot(X_SCH,Z_SCH-Z_DA)
    a['Platte oben']=lage(platte(RV_R,True).translate((0,0,-1.5)))
    u=lambda w: lage(w.rotate((0,0,0),(0,0,1),ang))
    a['Platte unten']=u(platte(RV_R,False).translate((0,0,Lz)))
    t=lambda w: u(w.rotate((0,0,0),(1,0,0),180).translate((RV_M5+0.0,0,Lz)))
    a['Schnurhalter']=t(schnurhalter()); a['Schraube M5']=t(cyl(2.1,-2,13).union(cyl(4.25,-7,-1.6)))
    a['Perle']=t(perle().rotate((0,0,0),(1,0,0),180).translate((SU_X,0,-0.04)))
    a['Hauptschnur']=cylY(.3,0,DS_Y+Lz,x=X_SCH,z=Z_SCH)
    a['Federraum']=lage(cyl(30.5,0.05,Lz-.05).cut(cyl(17.5,-1,Lz+1)))
    for q in(-1,1): a[f'Schraube M3 {q}']=lage(cyl(1.45,-1.6,6.5,RV_M3,q*RV_R*.523).union(cyl(2.75,-4.6,-1.55,RV_M3,q*RV_R*.523)))
    return a,rs
if __name__=='__main__':
    from pruef import kollision
    for L,h in ((150,0),(150,65)):
        a,rs=szene(L,h); a.pop('Hauptschnur'); print('L',L,'Hub',h,'Schnurradius %.1f, Halter bei %.1f'%(rs,RV_M5+SU_X),'Kollisionen',kollision(a,.05),flush=True)
