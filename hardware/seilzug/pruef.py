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
    a['Schrauben Schlitten']=vereinigt([cylY(2.88,4.9,12.9,z=pc+z).union(cylY(5.6,1.9,4.9,z=pc+z)) for z in(0,-POST)])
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
    zh=p['hooks'][0]; a['Hakenschraube']=cylY(3,0.8,12.8,z=zh).union(cylY(5.5,12.8,15.8,z=zh))
    zp=pc-POST
    def oval(z0,z1,rr,y0,y1): return cylY(2*rr,y0,y1,z=z0).union(cylY(2*rr,y0,y1,z=z1)).union(box(-rr,rr,y0,y1,z0,z1))
    a['Gummi']=oval(zh,zp,4.1,6.9,12.6).cut(oval(zh,zp,1.55,0,30)).cut(cylY(10.6,0,30,z=pc))
    a['Querstueck Steg']=cq.Workplane('YZ',origin=(-X_SPR-QUER_L/2,0,0)).center(Y_SPR,Z_STEG+QUER_D/2+0.02).circle(QUER_D/2).extrude(QUER_L)
    a['Querstueck Rolle innen']=cq.Workplane('YZ',origin=(-X_KNOTEN-QUER_L/2,0,0)).center(13.82+QUER_D/2,0).circle(QUER_D/2).extrude(QUER_L)
    a['Querstueck Rolle aussen']=cylZ(QUER_D,-QUER_L/2,QUER_L/2,x=8.6+1.47-QUER_D/2,y=14.8)
    a['Innenschnur']=cylZ(0.4,pc,0,x=X_SPR+0.05,y=Y_SPR).union(cylZ(0.4,pc,Z_STEG,x=-X_SPR,y=Y_SPR))
    a['Hauptschnur']=cylZ(0.4,0,60,x=X_MAIN+0.3,y=Y_MAIN)
    for i,zt in enumerate(p['ties']): a[f'Sattel {i+1}']=sattel().translate((0,0,zt-10))
    a['Rohr']=cylZ(2*leg,p['zi']-15,TOP+10,y=rohr_y(leg))
    return a
def rohr_y(leg): return DEPTH+SP+SR+math.sqrt(leg**2-(RAIL+1.0)**2)+0.3
def netz(S):
    import manifold3d as m3, numpy as np
    v,t=S.tessellate(0.03,0.2); v=np.array([p.toTuple() for p in v],dtype='float32'); t=np.array(t,dtype='uint32')
    import trimesh; m=trimesh.Trimesh(v,t,process=True); return m3.Manifold(m3.Mesh(m.vertices.astype('float32'),m.faces.astype('uint32')))
SCHNUR_BERUEHRT={('Rolle','Hauptschnur'),('Rolle','Innenschnur'),('Umlenkrolle','Innenschnur')}   # Schnur liegt absichtlich an
def kollision(a,grenze=0.02,erlaubt=()):
    n=0
    for (na,wa),(nb,wb) in itertools.combinations(a.items(),2):
        if (na,nb) in SCHNUR_BERUEHRT or (na,nb) in erlaubt: continue
        A,B=solid(wa),solid(wb); p,q=A.BoundingBox(),B.BoundingBox()
        if p.xmin>q.xmax or q.xmin>p.xmax or p.ymin>q.ymax or q.ymin>p.ymax or p.zmin>q.zmax or q.zmin>p.zmax: continue
        vol=A.intersect(B).Volume()
        if vol>grenze:                                      # Gegenprobe mit Dreiecksnetzen, OCC meldet manchmal ganze Koerper
            vol=(netz(A)^netz(B)).volume()
            if vol>grenze: n+=1; print(f'   {na} x {nb}: {vol:.2f} mm3')
    return n
if __name__=='__main__':
    for v in VARIANTS:
        S=VARIANTS[v]['slide']
        for s,h,leg in ((0,False,25.0 if v=='gabel' else 18.0),(0,True,28.0 if v=='gabel' else 22.0),(S/2,False,23.0),(S,False,23.0),(S+4,False,23.0)):
            print(v,'Schlitten',s,'hoch' if h else 'flach','Rohr',2*leg); print('   Kollisionen:',kollision(baugruppe(v,s,h,leg)))
