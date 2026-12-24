"""Druckbarkeit: je Schicht schwebende Inseln und Ueberhaenge (mm ueber der Schicht darunter)"""
import sys,numpy as np,trimesh
from shapely.ops import unary_union
from shapely.geometry import Polygon
def schicht(m,z):
    s=m.section(plane_origin=[0,0,z],plane_normal=[0,0,1])
    if s is None: return Polygon()
    p,_=s.to_2D(to_2D=np.eye(4)) if 'to_2D' in s.to_2D.__code__.co_varnames else s.to_planar(to_2D=np.eye(4)); return unary_union(p.polygons_full)
for f in sys.argv[1:]:
    m=trimesh.load(f); H=.2; n=int(round(m.bounds[1][2]/H)); alt=None; aus=[]
    for i in range(n):
        q=schicht(m,(i+.5)*H)
        if alt is not None and not q.is_empty:
            frei=q.difference(alt.buffer(.25)).buffer(-.05).buffer(.05)
            for g in getattr(q,'geoms',[q]):
                if g.area>.15 and g.intersection(alt).area<.05: aus.append(f'  INSEL z {i*H:.1f} {g.area:.1f} mm2 bei {g.centroid.x:.0f},{g.centroid.y:.0f}')
            for g in getattr(frei,'geoms',[frei]):
                if g.is_empty or g.area<1.2: continue
                r=g.minimum_rotated_rectangle.exterior.coords; a=[np.hypot(r[k][0]-r[k+1][0],r[k][1]-r[k+1][1]) for k in (0,1)]
                auf=g.buffer(.4).intersection(alt).area/ max(g.exterior.length*.4,1e-6)      # Anteil des Randes mit Auflage
                if auf<.35 or min(a)>7: aus.append(f'  frei z {i*H:.1f} {g.area:.0f} mm2, {min(a):.1f} x {max(a):.1f}, Rand aufgelegt {auf*100:.0f} % bei {g.centroid.x:.0f},{g.centroid.y:.0f}')
        alt=q
    print(f.split('/')[-1],'ok' if not aus else ''); print('\n'.join(aus[:12])) if aus else None
