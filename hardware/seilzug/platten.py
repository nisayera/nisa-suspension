"""Druckplatten fuer 256x256 mm als 3MF (mehrere benannte Objekte, richtig herum liegend)."""
import zipfile, sys, os, trimesh, numpy as np
from xml.sax.saxutils import escape
SRC=sys.argv[1]; OUT=sys.argv[2]; os.makedirs(OUT,exist_ok=True)
kern=lambda v:[(f'Gehaeuse-{v}',1),(f'Deckel-{v}',1),('Kappe-flach',1),('Sattel',2),('Rolle',1),('Achsstift',1),('Gleitlager',3),('Schlitten',1),('Umlenkrolle',2),('Rahmen',1),('Schnurhalter',1)]
PL={
 '0-Passungstest':[('Passungstest',1),('Gleitlager',1),('Achsstift',1),('Umlenkrolle',1),('Schlitten',1),('Topcap-Probe',1)],
 '1-Gabel':kern('Gabel')+[('Topcap-Klemme',1)],
 '2-Daempfer':[t for t in kern('Daempfer') if t[0]!='Schnurhalter']+[('Reverse-Huelle',1),('Reverse-Schnur',1)],
 '2b-Daempfer-ohne-Reverse':[('Huellenhalter',1),('Anker',1),('Schnurhalter',1)],
 '3-Logger-klein':[('Mini-unten',1),('Mini-Deckel',1)],
 '4-Logger-mit-Steckbrett':[('Logger-unten',1),('Logger-Deckel',1),('Kappe-hoch',2)],
}
GAP=6; B=256; M=12
def pack(items):
    # groesste zuerst, jeweils an die unterste freie Stelle (Raster 1 mm)
    occ=np.zeros((B,B),bool); occ[:M]=occ[B-M:]=occ[:,:M]=occ[:,B-M:]=True; res=[]
    for n,m in sorted(items,key=lambda i:-i[1].extents[0]*i[1].extents[1]):
        w,d=int(np.ceil(m.extents[0])),int(np.ceil(m.extents[1])); ii=np.pad(occ,((1,0),(1,0))).cumsum(0).cumsum(1)
        f=ii[w:,d:]-ii[:-w,d:]-ii[w:,:-d]+ii[:-w,:-d]==0
        c=np.argwhere(f); assert len(c),(n,'passt nicht')
        x,y=min(c.tolist(),key=lambda q:(q[1]+q[0]*0.6))
        res.append((n,m,x-m.bounds[0][0],y-m.bounds[0][1])); occ[max(0,x-GAP):x+w+GAP,max(0,y-GAP):y+d+GAP]=True
    return res
for pn,ts in PL.items():
    items=[]
    for n,c in ts:
        m=trimesh.load(f'{SRC}/{n}.stl'); m.merge_vertices()
        assert m.is_watertight and abs(m.bounds[0][2])<1e-3,n
        if n.startswith('Anker'): pass
        items+= [(n if c==1 else f'{n} {i+1}',m) for i in range(c)]
    pk=pack(items); objs='';build=''
    for i,(n,m,dx,dy) in enumerate(pk,1):
        v=''.join('<vertex x="%.4f" y="%.4f" z="%.4f"/>'%tuple(p) for p in m.vertices)
        t=''.join('<triangle v1="%d" v2="%d" v3="%d"/>'%tuple(f) for f in m.faces)
        objs+=f'<object id="{i}" name="{escape(n)}" type="model"><mesh><vertices>{v}</vertices><triangles>{t}</triangles></mesh></object>'
        build+=f'<item objectid="{i}" transform="1 0 0 0 1 0 0 0 1 {dx:.4f} {dy:.4f} 0"/>'
    xml=f'<?xml version="1.0" encoding="UTF-8"?><model unit="millimeter" xml:lang="de-DE" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02"><metadata name="Title">nisa-suspension {pn}</metadata><resources>{objs}</resources><build>{build}</build></model>'
    with zipfile.ZipFile(f'{OUT}/Platte-{pn}.3mf','w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr('_rels/.rels','<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr('3D/3dmodel.model',xml)
    # Ueberschneidungen der Grundflaechen
    r=[(dx+m.bounds[0][0],dy+m.bounds[0][1],dx+m.bounds[1][0],dy+m.bounds[1][1]) for _,m,dx,dy in pk]
    ov=sum(a[0]<b[2] and b[0]<a[2] and a[1]<b[3] and b[1]<a[3] for i,a in enumerate(r) for b in r[:i])
    print(pn,len(pk),'Objekte, Ueberlappungen',ov,'belegt bis y=%.0f'%max(q[3] for q in r))
