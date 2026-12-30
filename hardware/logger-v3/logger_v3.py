#!/usr/bin/env python3
"""Logger V3: Haube, Zwischenplatte, Boden, Klemmreiter. XIAO ESP32S3 + LiPo 503040 + 2 Julet-Schwaenze.
Lage wie gedruckt: z=0 ist die sichtbare Oberseite (liegt auf dem Druckbett), z waechst zum Rohr hin.
x=0 USB-Kante der Platine, USB und Kabel zeigen nach -x. Von oben gesehen, USB links: BOOT oben (y<0), RESET unten (y>0).
Stockwerke: Elektronik (z 1,4..7,6), Zwischenplatte, Akku (8,6..14,6), Boden mit Leisten.
(G) gemessen/Zeichnung  (F) aus Foto  (N) nachmessen"""
import cadquery as cq, math, sys, os, itertools
from schrift import GL, gravur
GL.update({'C':(.62,[[(.6,.8),(.5,.95),(.33,1),(.13,.92),(.02,.7),(0,.5),(.02,.3),(.13,.08),(.33,0),(.5,.05),(.6,.2)]]),'T':(.6,[[(0,1),(.6,1)],[(.3,1),(.3,0)]]),'I':(.02,[[(.01,0),(.01,1)]]),
 'U':(.62,[[(0,1),(0,.3),(.08,.08),(.31,0),(.54,.08),(.62,.3),(.62,1)]]),'O':(.68,[[(.34,0),(.13,.08),(.02,.3),(0,.5),(.02,.7),(.13,.92),(.34,1),(.55,.92),(.66,.7),(.68,.5),(.66,.3),(.55,.08),(.34,0)]])})
# ---- Kaufteile
XL,XB,XT=21.15,17.78,1.2               # Umriss (G), Dicke (N)
USB_B,USB_H,USB_UE,USB_L=8.94,3.2,1.4,7.35
KN_X,KN_Y,KN_H=1.65,5.65,1.5           # Tasten: x (G), y (F), Hoehe (N)
LED_X,LED_Y=3.9,5.8                    # (F)
AK_L,AK_B,AK_H=42.0,30.5,5.4           # 503040 mit Schutzschaltung, groesstes Mass
KD=3.7                                 # Kabel der Julet-Schwaenze (N), Klemmreiter fuer 3,3 / 3,7 / 4,1
KL=4.3                                 # Kabeloeffnung: laesst bis 4,1 durch, den Rest fuellt Silikon
# ---- Gehaeuse
TOP=1.4; WV=1.4; W=1.6; R=3.4
X0=-0.2; YI=15.65; YA=YI+W; XA=X0-WV
Z_PCB=TOP+.3+USB_H; Z_PCBH=Z_PCB+XT    # Bauteilseite, Rueckseite
Z_ZW=Z_PCBH+1.5; ZW=1.0                # Zwischenplatte: Unterkante, Dicke
Z_AK=Z_ZW+ZW; Z_RA=Z_AK+6.0; BO=1.4    # Akkuraum, Rand, Boden
BX,BY=47.4,YA-R; BR=3.2; INS_D,INS_T=4.0,5.8
XE=BX+R-W; XEA=BX+R                    # Innen- / Aussenkante hinten
RH=3.4                                 # Leisten am Boden
KY=12.83; KZ=3.9; YR0,YR1=9.2,10.0     # Kabelmitte, Rippe neben der Platine
def b(x0,x1,y0,y1,z0,z1): return cq.Workplane('XY').box(x1-x0,y1-y0,z1-z0,centered=False).translate((x0,y0,z0))
def by(s,x0,x1,y0,y1,z0,z1): return b(x0,x1,min(s*y0,s*y1),max(s*y0,s*y1),z0,z1)
def zz(d,z0,z1,x,y): return cq.Workplane('XY',origin=(x,y,z0)).circle(d/2).extrude(z1-z0)
def zx(d,x0,x1,y,z): return cq.Workplane('YZ',origin=(x0,y,z)).circle(d/2).extrude(x1-x0)
def py(p,y0,y1): return cq.Workplane('XZ',origin=(0,y1,0)).polyline(p).close().extrude(y1-y0)
def px(p,x0,x1): return cq.Workplane('YZ',origin=(x0,0,0)).polyline(p).close().extrude(x1-x0)
def aussen(z0,z1): return b(XA,XEA,-YA,YA,z0,z1).edges('|Z').fillet(R)
def hohl(z0,z1,d=0.0,saeulen=True):
    h=b(X0+d,XE-d,-YI+d,YI-d,z0,z1).edges('|Z').fillet(1.8)
    if saeulen:
        for s in(1,-1): h=h.cut(zz(2*(BR+d),z0-1,z1+1,BX,s*BY)).cut(by(s,BX,99,BY-BR-d,99,z0-1,z1+1)).cut(by(s,BX-BR-d,99,BY,99,z0-1,z1+1))
    return h
# Tasten: Kappe haengt an vier duennen Armen, der Spalt wird mit Silikon gefuellt
KX0,KX1,KB=.75,6.9,3.7; SP=1.6; KYM=5.75
def taste_loch(s): return by(s,KX0-.95,KX1+SP,KYM-KB/2-1.35,KYM+KB/2+1.35,-1,TOP+.01).edges('|Z').fillet(1.6)
def taste(s,reset=False):
    y0,y1=KYM-KB/2,KYM+KB/2
    k=by(s,KX0,KX1,y0,y1,0,TOP).edges('|Z').fillet(.9)
    k=k.union(zz(1.8,TOP-.1,Z_PCB-KN_H-.3,KN_X,s*KN_Y))
    k=k.cut(by(s,LED_X-.7,LED_X+1.3,LED_Y-.9,LED_Y+.9,.6,9))           # duenne Stelle: LED scheint durch
    for yk,r in((y1,1),(y0,-1)):                                         # Arme laufen im Spalt laengs, 0,4 dick
        ym=yk+r*.68
        k=k.union(by(s,KX1-1.5,KX1-.95,min(yk-.2*r,ym+.25*r),max(yk-.2*r,ym+.25*r),0,.4)).union(by(s,1.6,KX1-.95,ym-.25,ym+.25,0,.4)).union(by(s,1.6,2.15,min(ym-.25*r,ym+1.0*r),max(ym-.25*r,ym+1.0*r),0,.4))
    return k
def haube(text=True):
    g=aussen(0,Z_RA+BO).edges('<Z').chamfer(.7).cut(hohl(TOP,99))
    # Rand: Boden liegt auf, vorn greift er unter eine Schraege
    g=g.cut(b(-.6,99,-99,99,Z_RA,99)).cut(b(XA-1,99,-99,99,Z_RA+BO,99))
    g=g.union(py([(-.7,Z_RA-.01),(-.6,Z_RA-.01),(.6,Z_RA+BO),(-.7,Z_RA+BO)],-YA,YA).intersect(aussen(0,Z_RA+BO)))
    # Dichtfase rundum
    for s in(1,-1):
        g=g.cut(px([(s*(YI-.1),Z_RA-.8),(s*(YI+.7),Z_RA+.01),(s*(YI-.1),Z_RA+.01)],X0+1.5,BX-BR))
    g=g.cut(py([(XE-.1,Z_RA-.8),(XE+.7,Z_RA+.01),(XE-.1,Z_RA+.01)],-BY+BR,BY-BR))
    # USB: Oeffnung, aussen Fase fuer die Silikonraupe
    uz=Z_PCB-USB_H/2; q=lambda d,x0,x1: b(x0,x1,-USB_B/2-.18-d,USB_B/2+.18+d,uz-USB_H/2-.18-d,uz+USB_H/2+.18+d).edges('|X').fillet(1.3+d)
    g=g.cut(q(0,-9,X0+.1)).cut(q(.3,XA-1,XA+.5))
    for s in(1,-1):
        # Kabel: Bohrung, Vergusstasche (x -0,2..4,6), Rippe A, Reiterfach (5,8..10,5), Rippe B
        g=g.cut(zx(KL,-9,X0+.1,s*KY,KZ)).cut(cq.Workplane(obj=cq.Solid.makeCone(KL/2+.6,KL/2,.6,cq.Vector(XA-.01,s*KY,KZ),cq.Vector(1,0,0))))
        g=g.union(by(s,X0-.1,11.7,YR0,YR1,TOP-.1,Z_ZW))
        for x in(4.6,10.5): g=g.union(by(s,x,x+1.2,YR0,YI+.1,TOP-.1,Z_ZW).cut(zx(KL,x-1,x+3,s*KY,KZ)).cut(by(s,x-1,x+3,KY-KL/2,KY+KL/2,KZ,99)))
        g=g.union(by(s,5.7,10.6,YR1-.1,YI+.1,TOP-.1,KZ-KD/2+.1))
        # Auflagen: Platine vorn und hinten, Zwischenplatte an der Wand
        g=g.union(zz(1.6,TOP-.1,Z_PCB,20.0,s*7.6)).union(px([(s*(YR0+.1),1.9),(s*(YR0+.1),Z_PCB),(s*7.2,Z_PCB),(s*7.2,Z_PCB-.6)],.4,1.9))      # vorn als Schraege an der Rippe, darunter ist der Tastenspalt
        for x in(24.0,38.0): g=g.union(by(s,x,x+1.2,YI-2.6,YI+.1,TOP-.1,Z_ZW))
        for x in(15.0,31.0): g=g.union(px([(s*(YI+.1),Z_AK+.05),(s*(YI-.3),Z_AK+.45),(s*(YI-.3),Z_AK+.6),(s*(YI+.1),Z_AK+1.0)],x,x+7))
        g=g.cut(zz(INS_D,Z_RA-INS_T-1.6,99,BX,s*BY)).cut(cq.Workplane(obj=cq.Solid.makeCone(INS_D/2,INS_D/2+.4,.5,cq.Vector(BX,s*BY,Z_RA-.5),cq.Vector(0,0,1))))
        # Taste
        g=g.cut(taste_loch(s)).union(taste(s).intersect(aussen(0,20)))
    if text:
        L=lambda x,y,w=0: (lambda t: t.rotate((0,0,0),(1,0,0),180).translate((x,y,0)))
        for t,h,x,y in(('REC',2.6,13.0,-4.5),('RESET',2.6,15.0,7.1),('NISA',7.4,35.0,-.4),('SUSPENSION',2.3,35.0,4.4),('GABEL',2.3,6.0,14.3),('DÄMPFER',2.3,8.4,-11.9)):
            g=g.cut(gravur(t,h,.4,L(x,y),strich=.9 if h>5 else .55,ab=.4))
    return g
def zwischenplatte():
    p=hohl(Z_ZW,Z_AK,.15).cut(b(BX-BR-.15,99,-99,99,0,99))
    for s in(1,-1):
        for x,y,d in((1.6,7.4,1.6),(19.9,7.5,1.8)): p=p.union(zz(d,Z_PCBH+.1,Z_ZW+.1,x,s*y))
    p=p.union(b(XL+.2,XL+1.4,-8,1.5,Z_PCB+.2,Z_ZW+.1)).union(b(XL+.2,XL+1.4,6.9,8.6,Z_PCB+.2,Z_ZW+.1))     # Anschlag hinter der Platine, frei fuer das Antennenkabel
    p=p.cut(b(39.5,99,-7,7,0,99).edges('|Z').fillet(1.5))                                                          # Durchlass Akkukabel
    return p
def boden():
    d=aussen(Z_RA,Z_RA+BO).cut(py([(-9,Z_RA-1),(-.42-1.2/BO,Z_RA-1),(.78+1.2/BO,Z_RA+BO+1),(-9,Z_RA+BO+1)],-99,99))      # vorn schraeg, greift ueber die ganze Breite unter die Haube
    z=Z_RA+BO
    for s in(1,-1):
        d=d.union(px([(s*10.4,z-.1),(s*10.4,z),(s*(10.4+RH),z+RH),(s*(YA-.6),z+RH),(s*YA,z+RH-.6),(s*YA,z-.1)],2.0,BX-BR-.5).union(by(s,BX-BR-1.1,XEA,BY-3.6,YA,z-.1,z+.3)))
    d=d.intersect(aussen(0,99))
    d=d.cut(b(13.5,34.5,-99,99,z,z+1.9))
    for s in(1,-1): d=d.cut(zz(3.4,0,99,BX,s*BY))
    return d
def reiter(sw=3.3,punkte=2):
    """Klemmt das Kabel: von hinten aufdruecken, das Fach verhindert das Aufspreizen"""
    x0,x1=5.95,10.35; z0=KZ-KD/2+.25; b2=(YI-YR1)/2-.08; ym=(YI+YR1)/2
    r=b(x0,x1,ym-b2,ym+b2,z0,Z_ZW-.1).cut(b(x0-1,x1+1,KY-sw/2,KY+sw/2,z0-1,KZ)).cut(zx(sw,x0-1,x1+1,KY,KZ-.05+ (KD-sw)/2*0))
    r=r.cut(px([(KY-sw/2-.5,z0-.01),(KY+sw/2+.5,z0-.01),(KY+sw/2,z0+.8),(KY-sw/2,z0+.8)],x0-1,x1+1))
    for x in(7.1,9.2): r=r.union(b(x-.25,x+.25,KY-sw/2-.1,KY+sw/2+.1,z0,Z_ZW-1.6).cut(zx(sw-.5,x-1,x+1,KY,KZ)).cut(b(x-1,x+1,KY-sw/2+.25,KY+sw/2-.25,0,KZ)).cut(b(x-1,x+1,KY-sw/2-.2,KY+sw/2+.2,0,z0+.8)))
    for i in range(punkte): r=r.cut(zz(.9,Z_ZW-.5,99,x0+1.1+i*1.1,ym+b2-.75))      # 1, 2, 3 Punkte = Kabel 3,3 / 3,7 / 4,1
    return r
def xiao():
    p=b(0,XL,-XB/2,XB/2,Z_PCB,Z_PCBH).edges('|Z').fillet(1.95).union(b(-USB_UE,-USB_UE+USB_L,-USB_B/2,USB_B/2,Z_PCB-USB_H,Z_PCB).edges('|X').fillet(1.2)).union(b(6.6,18.6,-5.6,5.6,Z_PCB-2.4,Z_PCB)).union(b(18.6,21.6,3.5,6.4,Z_PCB-2.4,Z_PCB))
    for s in(1,-1): p=p.union(b(KN_X-1,KN_X+1,s*KN_Y-1,s*KN_Y+1,Z_PCB-KN_H,Z_PCB))
    return p
def teile():
    a={'Haube':haube(),'Zwischenplatte':zwischenplatte(),'Boden':boden(),'XIAO':xiao(),'Akku':b(1.4,1.4+AK_L,-AK_B/2,AK_B/2,Z_AK+.05,Z_AK+.05+AK_H).edges('|X').fillet(1.0)}
    a['Reiter 1']=reiter(); a['Reiter 2']=reiter().mirror('XZ')
    for i,s in enumerate((1,-1)):
        a[f'Kabel {i+1}']=zx(KD,-26,12.5,s*KY,KZ); a[f'Julet {i+1}']=zx(9.0,-60,-26,s*KY,KZ)
        a[f'Schraube {i+1}']=zz(2.9,Z_RA+BO+.3-8,Z_RA+BO+.3,BX,s*BY).union(zz(5.5,Z_RA+BO+.3,Z_RA+BO+3.3,BX,s*BY))
    a['PH-Stecker']=b(BX-BR+.1,XE-.2,-8,8,Z_AK,Z_AK+5.8)
    return a
TE={'Haube':haube,'Zwischenplatte':zwischenplatte,'Boden':boden,'Klemmreiter 3,3 (1 Punkt)':lambda: reiter(2.9,1),'Klemmreiter 3,7 (2 Punkte)':reiter,'Klemmreiter 4,1 (3 Punkte)':lambda: reiter(3.7,3)}
def lage(n,w):
    if n=='Zwischenplatte': w=w.rotate((0,0,0),(1,0,0),180)
    if n.startswith('Klemmreiter'): w=w.rotate((0,0,0),(0,1,0),90)
    v=w.val().BoundingBox(); return w.translate((-(v.xmin+v.xmax)/2,-(v.ymin+v.ymax)/2,-v.zmin))
def adern():
    """Nur fuers Bild: Adern Durchmesser 1,2 vom Kabelende zu den Loetaugen"""
    def ader(p):
        e=cq.Edge.makeSpline([cq.Vector(*q) for q in p]); t=e.tangentAt(0)
        return cq.Workplane(cq.Plane(origin=p[0],normal=t.toTuple())).circle(.6).sweep(cq.Workplane(obj=cq.Wire.assembleEdges([e])))
    a={}; zr=Z_PCBH+.75; pad=lambda i:2.96+2.54*i
    for i,s in enumerate((1,-1)):
        for k,(n,f,j) in enumerate((('VCC','Rot',3),('SDA','Gruen',4),('SCL','Weiss',5))):
            a[f'Ader {f} {i}{n}']=ader([(12.3,s*(12.0+k*.8),KZ+.2),(13.6+k*.9,s*(12.0+k*.5),5.6),(pad(j)+.4,s*10.2,zr),(pad(j),s*7.7,zr)])
        a[f'Ader Schwarz {i}']=ader([(12.3,s*13.6,3.2),(19,s*13.2,3.6),(25.5,s*8,4.2),(29.5,s*1.0,4.6)])
    a['Ader Schwarz 2']=ader([(30.5,0,4.6),(26,-3,6.0),(18,-3.5,zr),(pad(1),-7.4,zr)])
    a['Loetstelle GND']=b(28.6,32.6,-1.5,1.5,3.2,6.0).edges('|X').fillet(1.3)
    a['Ader Rot 3']=ader([(10.05,4.2,zr),(17,3.2,zr),(26,5,6.0),(38,4,5.6),(44.6,3,7.2)]); a['Ader Schwarz 3']=ader([(8.05,4.2,zr),(9.2,1.6,zr),(18,.6,zr),(30,7.2,5.0),(40,5.8,5.0),(44.6,5.2,7.2)])
    return a
def pruefe(a):
    n=0
    for m,k in itertools.combinations(a,2):
        try: v=a[m].intersect(a[k]).val(); v=v.Volume() if v else 0
        except Exception as e: v=-1
        if v>.02 or v<0: n+=1; print('  beruehrt sich',m,'/',k,'%.2f mm3'%v)
    return n
def dicht():
    import numpy as np
    h=haube(False); d=boden(); innen=h.val().intersect(b(-99,99,-99,99,Z_RA-.86,Z_RA-.85).val())
    loch=aussen(Z_RA-.86,Z_RA-.85).cut(cq.Workplane(obj=innen)); schatten=loch.translate((0,0,.86)).cut(d.intersect(b(-99,99,-99,99,Z_RA-.5,Z_RA+.3)))
    v=schatten.val().Volume()/.01 if schatten.val() else 0
    return v
if __name__=='__main__':
    a=teile()
    for n in('Haube','Zwischenplatte','Boden','Reiter 1'):
        q=a[n]; v=q.val().BoundingBox(); print(n,'Koerper',q.solids().size(),q.val().isValid(),'%.1f x %.1f x %.1f'%(v.xlen,v.ylen,v.zlen),'%.2f cm3'%(sum(s.Volume() for s in q.solids().vals())/1000),flush=True)
    print('aussen %.1f x %.1f x %.1f, mit Leisten %.1f'%(XEA-XA,2*YA,Z_RA+BO,Z_RA+BO+RH)); pruefe(a)
    print('vom Boden nicht abgedeckte Innenflaeche: %.2f mm2'%dicht())
