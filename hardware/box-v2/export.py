"""Alle V2-Teile als STEP und STL in Drucklage"""
import sys,os; from halter import *; from lehre import federlehre
HIER=os.path.dirname(os.path.abspath(__file__)); OUT=sys.argv[1] if len(sys.argv)>1 else HIER
TE={'Schutzring':schutzring,'Gehaeuse':gehaeuse,'Rotor-13':lambda:rotor(12.9),'Federdeckel-13':lambda:deckel(12.9),'Rotor-10':lambda:rotor(9.9),'Federdeckel-10':lambda:deckel(9.9),'Sattel':sattel,'Perle':perle,'Kronenhalter':kronenhalter,'Daempfersattel':daempfersattel,'Schnurhalter':schnurhalter,'Federlehre-13':lambda:federlehre(12.9),'Federlehre-10':lambda:federlehre(9.9)}
def lage(n,w):
    if n.startswith(('Federdeckel','Schutzring','Perle','Kronenhalter')): w=w.rotate((0,0,0),(1,0,0),180)
    b=w.val().BoundingBox(); return w.translate((-(b.xmin+b.xmax)/2,-(b.ymin+b.ymax)/2,-b.zmin))
if __name__=='__main__':
    for u in ('step','stl'): os.makedirs(f'{OUT}/{u}',exist_ok=True)
    for n,f in TE.items():
        w=lage(n,f()); assert w.solids().size()==1 and w.val().isValid(),n
        cq.exporters.export(w,f'{OUT}/step/{n}.step'); cq.exporters.export(w,f'{OUT}/stl/{n}.stl',tolerance=0.02,angularTolerance=0.12)
        b=w.val().BoundingBox(); print(f'{n:16s} {b.xlen:5.1f} x {b.ylen:5.1f} x {b.zlen:5.1f}  {w.val().Volume()/1000:5.2f} cm3',flush=True)
