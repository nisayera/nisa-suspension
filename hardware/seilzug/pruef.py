"""Setzt beide Boxen mit Schrauben, Platine, Gummi, Schnur und Rohr zusammen und sucht Ueberschneidungen."""
import cadquery as cq, itertools
from seilzug import *
def solid(w):
    v=w.solids().vals(); return v[0] if len(v)==1 else cq.Compound.makeCompound(v)
def vereinigt(l):
    r=l[0]
    for x in l[1:]: r=r.union(x)
    return r
def baugruppe(v,slide=0.0,hoch=False,leg=25.0):
    p=VARIANTS[v]; a={}; pc=PC0-slide
    a['Gehaeuse']=gehaeuse(v); a['Deckel']=deckel(v); a['Rolle']=rolle(); a['Achsstift']=achsstift()
    a['Lager A']=gleitlager().translate((0,1.02,0)); a['Lager B']=gleitlager().translate((0,16.95,0))
    a['Schlitten']=schlitten().translate((0,0,pc)); a['Umlenkrolle']=umlenkrolle().translate((0,0,pc))
    a['Schrauben Schlitten']=vereinigt([cylY(2.88,5.1,13.1,z=pc+z).union(cylY(5.5,2.1,5.1,z=pc+z)) for z in(0,-POST)])
    a['Rahmen']=rahmen()
    pl=box(-PCB/2,PCB/2,-4.0,-2.4,-PCB/2,PCB/2)
    for sx in(-1,1):
        for sz in(-1,1): pl=pl.cut(cylY(3.5,-5,0,x=sx*7.95,z=sz*7.95))
    a['Platine']=pl; a['Chip']=box(-2.5,2.5,-2.4,-0.65,-3.1,3.1); a['Magnet']=cylY(3.9,0.65,0.6+2.65)
    t=19 if hoch else 4.5
    a['Pins']=box(-5.2,5.2,-4.0-t,-4.0,9,11.5).union(box(-5.2,5.2,-4.0-t,-4.0,-11.5,-9))
    a['Kappe']=kappe(25.0,12,7) if hoch else kappe(9.8,6.5,5.5)
    a['Schrauben Platine']=vereinigt([cylY(3,-4,4,x=sx*7.95,z=sz*7.95).union(cylY(5.5,-7,-4,x=sx*7.95,z=sz*7.95)) for sx in(-1,1) for sz in(-1,1)])
    a['Schrauben Kappe']=vereinigt([cylY(3,-4,4,x=sx*KAPPE_X,z=KAPPE_Z).union(cylY(5.5,-7,-4,x=sx*KAPPE_X,z=KAPPE_Z)) for sx in(-1,1)])
    a['Schrauben Gehaeuse']=vereinigt([cylY(3,SPLIT-7,SPLIT+5.05,x=x,z=z).union(cylY(5.5,SPLIT+5.02,SPLIT+8,x=x,z=z)) for x,z in saeulen(p['zi'])])
    zh=p['hooks'][0]; a['Hakenschraube']=cylY(3,0.7,12.0,z=zh).union(cylY(5.5,12.0,15.0,z=zh))
    zp=pc-POST
    a['Gummi']=box(-2.9,2.9,7.0,10.2,zh-2.7,zp+2.7).cut(box(-1.6,1.6,0,30,zh-1.55,zp+1.55))
    a['Innenschnur']=cylZ(0.4,pc,0,x=X_SPR+0.05,y=Y_SPR).union(cylZ(0.4,pc,-13.5,x=-X_SPR,y=Y_SPR))
    a['Hauptschnur']=cylZ(0.4,0,60,x=X_MAIN+0.3,y=Y_MAIN)
    for i,zt in enumerate(p['ties']): a[f'Sattel {i+1}']=sattel().translate((0,0,zt-10))
    a['Rohr']=cylZ(2*leg,p['zi']-15,TOP+10,y=rohr_y(leg))
    return a
def rohr_y(leg): return DEPTH+SP+SR+math.sqrt(leg**2-(RAIL+1.0)**2)+0.3
def kollision(a,grenze=0.02,erlaubt=()):
    n=0
    for (na,wa),(nb,wb) in itertools.combinations(a.items(),2):
        A,B=solid(wa),solid(wb); p,q=A.BoundingBox(),B.BoundingBox()
        if p.xmin>q.xmax or q.xmin>p.xmax or p.ymin>q.ymax or q.ymin>p.ymax or p.zmin>q.zmax or q.zmin>p.zmax: continue
        vol=A.intersect(B).Volume()
        if vol>grenze and (na,nb) not in erlaubt: n+=1; print(f'   {na} x {nb}: {vol:.2f} mm3')
    return n
if __name__=='__main__':
    for v in VARIANTS:
        S=VARIANTS[v]['slide']
        for s,h,leg in ((0,False,25.0 if v=='gabel' else 18.0),(0,True,28.0 if v=='gabel' else 22.0),(S/2,False,23.0),(S,False,23.0)):
            print(v,'Schlitten',s,'hoch' if h else 'flach','Rohr',2*leg); print('   Kollisionen:',kollision(baugruppe(v,s,h,leg)))
