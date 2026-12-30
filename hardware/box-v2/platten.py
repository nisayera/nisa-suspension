"""Druckplatten V2 als 3MF fuer 256 x 256 mm, Teile richtig herum, jedes Objekt mit Namen."""
import sys,os,zipfile,numpy as np
from xml.sax.saxutils import escape
from export import TE,lage
OUT=sys.argv[1] if len(sys.argv)>1 else os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','..','web','druck'); os.makedirs(OUT,exist_ok=True)
PL={
 'A-Gehaeuse-und-Halter':[('Gehaeuse',2),('Sattel',1),('Daempfersattel',1),('Kronenhalter',1),('Schnurhalter',1)],
 'B-Feder-13mm':[('Federdeckel-13',2),('Rotor-13',2),('Schutzring',3),('Perle',3),('Federlehre-13',1)],
 'B-Feder-10mm':[('Federdeckel-10',2),('Rotor-10',2),('Schutzring',3),('Perle',3),('Federlehre-10',1)],
}
GAP,B,M=6,256,14
def netz(n):
    w=lage(n,TE[n]()); V=[];F=[];k=0
    for s in w.solids().vals():
        v,t=s.tessellate(0.02,0.12); a=np.round(np.array([p.toTuple() for p in v]),4); u,inv=np.unique(a,axis=0,return_inverse=True); f=inv.reshape(-1)[np.array(t)]
        f=f[(f[:,0]!=f[:,1])&(f[:,1]!=f[:,2])&(f[:,0]!=f[:,2])]; V.append(u); F.append(f+k); k+=len(u)
    V=np.vstack(V);F=np.vstack(F)
    # dicht? jede Kante genau zweimal, gegenlaeufig
    e=np.vstack([F[:,[0,1]],F[:,[1,2]],F[:,[2,0]]]); h=e[:,0].astype(np.int64)*len(V)+e[:,1]; r=e[:,1].astype(np.int64)*len(V)+e[:,0]
    offen=len(np.setxor1d(h,r)); assert offen==0,(n,'offene Kanten',offen); return V,F
N={}
for pn,ts in PL.items():
    it=[]
    for n,c in ts:
        if n not in N: N[n]=netz(n)
        it+=[(n if c==1 else f'{n} {i+1}',*N[n]) for i in range(c)]
    occ=np.zeros((B,B),bool); occ[:M]=occ[B-M:]=occ[:,:M]=occ[:,B-M:]=True; res=[]
    # moeglichst nah an die Plattenmitte
    for n,V,F in sorted(it,key=lambda i:-np.prod(np.ptp(i[1][:,:2],axis=0))):
        w,d=np.ceil(np.ptp(V[:,:2],axis=0)).astype(int); ii=np.pad(occ,((1,0),(1,0))).cumsum(0).cumsum(1); f=ii[w:,d:]-ii[:-w,d:]-ii[w:,:-d]+ii[:-w,:-d]==0
        c=np.argwhere(f); m=c+np.array([w,d])/2-128; x,y=c[np.argmin(np.abs(m).max(1)*1.0+0.35*np.abs(m).sum(1))]
        res.append((n,V,F,x-V[:,0].min(),y-V[:,1].min())); occ[max(0,x-GAP):x+w+GAP,max(0,y-GAP):y+d+GAP]=True
    objs=build=''
    for i,(n,V,F,dx,dy) in enumerate(res,1):
        objs+=f'<object id="{i}" name="{escape(n)}" type="model"><mesh><vertices>'+''.join('<vertex x="%.4f" y="%.4f" z="%.4f"/>'%tuple(p) for p in V)+'</vertices><triangles>'+''.join('<triangle v1="%d" v2="%d" v3="%d"/>'%tuple(f) for f in F)+'</triangles></mesh></object>'
        build+=f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 {dx:.4f} {dy:.4f} 0"/>'
    xml=f'<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="de-DE" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><metadata name="Title">Seilzug-Sensor V2 {pn}</metadata><resources>{objs}</resources><build>{build}</build></model>'
    with zipfile.ZipFile(f'{OUT}/V2-Platte-{pn}.3mf','w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels','<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model',xml)
    r=[(dx+V[:,0].min(),dy+V[:,1].min(),dx+V[:,0].max(),dy+V[:,1].max()) for _,V,_,dx,dy in res]; ov=sum(a[0]<b[2] and b[0]<a[2] and a[1]<b[3] and b[1]<a[3] for i,a in enumerate(r) for b in r[:i])
    print(pn,len(res),'Teile, Ueberlappung',ov,'belegt x %.0f-%.0f y %.0f-%.0f'%(min(q[0] for q in r),max(q[2] for q in r),min(q[1] for q in r),max(q[3] for q in r)),flush=True)
