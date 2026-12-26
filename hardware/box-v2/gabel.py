"""Gabel-Szene: V2-Box am Tauchrohr, Halter unter der Luftkappe. Koordinaten der Box; Schnur nach +y, Rohrachse parallel y bei z=ZR(R)."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'seilzug'))
from gruppe import *
import seilzug as v1
def zr(R): return Z_S0-math.sqrt(R*R-(LEI)**2) if R>=LEI else None
def zumrohr(w,R,ang):
    """Teil in Rohrkoordinaten (Achse z, x+ = Richtung Schnur) in die Boxkoordinaten drehen"""
    # Rohrachse z -> y ; x (Richtung Schnur) -> Winkel ang in der x/z-Ebene der Box
    return w.rotate((0,0,0),(1,0,0),-90).rotate((0,0,0),(0,1,0),-ang).translate((0,0,zr(R)))
def szene(weg,R=25.0,luft=185.0,hex_h=3.5,rand=2.0,halter=None,b=FEDER_B,unten=None):
    a=gruppe(b); a.pop('Reverse Perle'); a.pop('Hauptschnur'); a.pop('Feder')
    r=math.hypot(X_SCH,Z_SCH-zr(R)); ang=math.degrees(math.atan2(Z_SCH-zr(R),X_SCH))
    wiper=unten if unten is not None else H+LASCHE+6
    kr=wiper+luft-weg; zt=kr+45; f0=zt-rand; zs=zt+hex_h
    t=lambda w: zumrohr(w,R,ang)
    c=lambda d,z0,z1,x=0,y=0: v1.cylZ(d,z0,z1,x=x,y=y)
    a['Tauchrohr']=t(c(2*R,-60,wiper)); a['Standrohr']=t(c(38,wiper-5,zt-30))
    arm=cq.Workplane('XZ',origin=(0,22,0)).polyline([(0,f0-0.6),(-24.7,f0-0.6),(-28.7,f0+0.8),(-32.2,f0+3.8),(-35.7,f0+7),(-39.1,f0+10),(-42.6,f0+13),(-50,f0+19),(-60,f0+27),(-75,f0+27),(-75,f0-10),(-45,f0-22),(-22,f0-32),(0,f0-32)]).close().extrude(44)
    a['Krone']=t(c(46.6,kr,f0).union(arm).cut(c(38.2,kr-1,f0-20)))
    TH=v1.TH_T
    kappe=c(30.2,zs+TH+.02,zs+TH+2).union(v1.coneZ(30,14,zs+TH+2,zs+TH+6)).union(c(10.5,zs+TH-3.3,zs+TH+1)).cut(c(7.8,zs-3,zs+TH+4))
    a['Sechskant']=t(c(38.5,f0,zt).union(cq.Workplane('XY',origin=(0,0,zt)).polygon(6,32/math.cos(math.pi/6)).extrude(hex_h)).cut(c(28.5,zt-1,zs+1)))
    a['Ventil']=t(c(7.7,zt-1,zs+3.5)); a['Luftkappe']=t(kappe)
    kerben=v1.KERBEN if halter is None else halter[1]; x=min(kerben,key=lambda q:abs(q-r))
    h=v1.topcap_halter() if halter is None else halter[0]
    a['Topcap-Halter']=t(h.translate((0,0,zs+.02)))
    sitz=zs+TH+.04 if halter is None else zs+halter[2]+.04
    a['Perle']=t(perle().translate((x,0,sitz)))
    p1=t(cq.Workplane('XY').box(.1,.1,.1).translate((x,0,sitz+3))).val().Center(); p0=cq.Vector(X_SCH,BU_Y1,Z_SCH)
    a['Hauptschnur']=cq.Workplane(obj=cq.Solid.makeCylinder(.3,(p1-p0).Length,p0,p1-p0)).union(cylY(.4,0,BU_Y1,x=X_SCH,z=Z_SCH))
    return a,r,x
if __name__=='__main__':
    a,r,x=szene(0); print('Schnurradius %.1f Kerbe %.1f'%(r,x))
