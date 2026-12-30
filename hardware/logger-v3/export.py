"""Alle Druckteile als STEP und STL, so gedreht wie auf der Platte."""
import os,sys,cadquery as cq
from logger_v3 import TE,lage
OUT=sys.argv[1] if len(sys.argv)>1 else os.path.dirname(os.path.abspath(__file__))
for u in('step','stl'): os.makedirs(f'{OUT}/{u}',exist_ok=True)
for n,f in TE.items():
    w=lage(n,f()); b=w.val().BoundingBox(); d=n.replace(',','.').replace(' (','_').replace(')','').replace(' ','_')
    print(f'{n:28s} {b.xlen:5.1f} x {b.ylen:5.1f} x {b.zlen:5.1f}  gueltig',w.val().isValid(),flush=True)
    cq.exporters.export(w,f'{OUT}/step/{d}.step'); cq.exporters.export(w,f'{OUT}/stl/{d}.stl',tolerance=0.02,angularTolerance=0.12)
