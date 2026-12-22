import cadquery as cq, sys, itertools
from seilzug import *
def solid(w): 
    v=w.solids().vals(); return v[0] if len(v)==1 else cq.Compound.makeCompound(v)
def schraube(d,l,head,hl): return None
def baugruppe(v,slide=0.0,hoch=False,leg=25.0):
    p=VARIANTS[v]; a={}
    a['Gehaeuse']=gehaeuse(v); a['Deckel']=deckel(v); a['Rolle']=rolle(); a['Achsstift']=achsstift()
    a['Lager A']=gleitlager().translate((0,1.2,0)); a['Lager B']=gleitlager().translate((0,20.4,0))
    a['Schlitten']=schlitten().translate((0,0,SL_TOP-0.05-slide))
    a['Rahmen']=rahmen()
    a['Platine']=box(-PCB/2,PCB/2,-4.0,-2.4,-PCB/2,PCB/2).cut(cylY(3.5,-5,0,x=7.95,z=7.95)).cut(cylY(3.5,-5,0,x=-7.95,z=7.95)).cut(cylY(3.5,-5,0,x=7.95,z=-7.95)).cut(cylY(3.5,-5,0,x=-7.95,z=-7.95))
    a['Chip']=box(-2.5,2.5,-2.4,-0.65,-3.1,3.1)
    a['Magnet']=cylY(3.9,0.75,0.7+2.65)
    pins=12 if not hoch else 20
    a['Pins']=box(-5.2,5.2,-4.0-(8 if not hoch else 19),-4.0,9,11.5).union(box(-5.2,5.2,-4.0-(8 if not hoch else 19),-4.0,-11.5,-9))
    a['Kappe']=kappe(25.0 if hoch else 12.5)
    sc=None
    for sx in(-1,1):
        for sz in(-1,1):
            q=cylY(3,-4,4,x=sx*7.95,z=sz*7.95).union(cylY(5.5,-7,-4,x=sx*7.95,z=sz*7.95)); sc=q if sc is None else sc.union(q)
    a['Schrauben Platine']=sc
    sc=None
    for x,z in lugs(p['zi']):
        q=cylY(3,SPLIT-6.9,SPLIT+5.1,x=x,z=z).union(cylY(5.5,SPLIT+5.05,SPLIT+8,x=x,z=z)); sc=q if sc is None else sc.union(q)
    a['Schrauben Gehaeuse']=sc
    z=p['hooks'][0]; a['Hakenschraube']=cylY(3,1,FLOOR+6.5,x=X_SPR,z=z).union(cylY(5.5,FLOOR+6.5,FLOOR+9.5,x=X_SPR,z=z))
    zp=SL_TOP-slide-POST
    g=box(X_SPR-3,X_SPR+3,9.0,12.7,z-2.8,zp+3).cut(box(X_SPR-2.02,X_SPR+2.02,0,30,z-1.6,zp+2.0))
    a['Gummi']=g
    a['Gummischnur']=cylZ(0.5,SL_TOP-slide-7,0,x=X_SPR,y=Y_SPR)
    a['Hauptschnur']=cylZ(0.5,0,60,x=X_MAIN+0.05,y=Y_MAIN)
    for i,zt in enumerate(p['ties']): a[f'Sattel {i+1}']=sattel().translate((0,0,zt-12))
    dc=DEPTH+2.8+5.7+math.sqrt(leg**2-144)
    a['Rohr']=cylZ(2*leg,p['zi']-20,TOP+10,y=dc)
    return a
OK={('Rolle','Achsstift')}
def kollision(a):
    n=0
    for (na,wa),(nb,wb) in itertools.combinations(a.items(),2):
        A,B=solid(wa),solid(wb); ba,bb=A.BoundingBox(),B.BoundingBox()
        if ba.xmin>bb.xmax or bb.xmin>ba.xmax or ba.ymin>bb.ymax or bb.ymin>ba.ymax or ba.zmin>bb.zmax or bb.zmin>ba.zmax: continue
        vol=A.intersect(B).Volume()
        if vol>0.02: n+=1; print(f'   {na} x {nb}: {vol:.2f} mm3')
    return n
if __name__=='__main__':
    for v in VARIANTS:
        for s in (0,VARIANTS[v]['slide']/2,VARIANTS[v]['slide']):
            for h in ((False,True) if s==0 else (False,)):
                for leg in ((25.0,28.0) if v=='gabel' else (18.0,22.0)):
                    if s and leg in (28.0,22.0): continue
                    print(v,'Schlitten',s,'hoch' if h else 'flach','Rohr',2*leg); print('   Kollisionen:',kollision(baugruppe(v,s,h,leg)))
