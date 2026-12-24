#!/usr/bin/env python3
"""Federlehre: zwei Bahnen fuer die beiden Enden der Massbandfeder (cq). Band kommt von links, Ende rechts. Strich = Filzstift auf der Seite, die im Massband aussen lag (zur Wand).
Rechts: Umriss zeigt, was weg muss (unten ueberstehende Ecke). Mitte: schraeger Schlitz, Tiefe = Laenge des Hakens, Biegung 125 Grad."""
from box import *
LX, TH = 44.0, 5.0                    # Laenge, Dicke
BAHN = 15.0                           # Breite einer Bahn (Band bis 13)
AN, AH = 3.0, 1.2                     # Anschlagleiste: Breite, Hoehe
def zungen(b=FEDER_B):
    """(Zungenbreite, Hakenlaenge, Ausklinklaenge) innen / aussen"""
    return ((7.0 if b > 11 else 4.0), 3.0, 4.5), ((7.0 if b > 11 else 6.0), 4.0, 5.0)
def text(t, h, x, y, z, tief=0.4): return cq.Workplane('XY', origin=(x, y, z-tief)).text(t, h, tief+1, halign='left', valign='center', font='DejaVu Sans', kind='bold', combine=False)
def federlehre(b=FEDER_B, schrift=True):
    hb = BAHN+AN; w = box(0, LX, 0, 2*hb, 0, TH)
    w = w.edges('|Z and <X').fillet(3)
    for i, ((zb, hk, au), name, bauch) in enumerate(zip(zungen(b), ('INNEN', 'AUSSEN'), ('Strich oben', 'Strich unten'))):
        y1 = (2-i)*hb-AN                                  # Anschlagkante (Deckelseite des Bands)
        w = w.union(box(3, LX, y1, y1+AN, TH-1, TH+AH).edges('>Z and |X').chamfer(0.4))
        w = w.cut(box(LX-au, LX+1, y1-BAHN-(1 if i else 0), y1-zb, -1, TH+9))          # nur die Zunge liegt auf
        sx, a = 27.0, math.radians(55)                                      # Biegeschlitz: vom Punkt sx nach unten links
        n = (math.sin(a)*0.45, -math.cos(a)*0.45); d = (-math.cos(a), -math.sin(a))
        P = [(sx+n[0]-d[0], TH+n[1]-d[1]), (sx-n[0]-d[0], TH-n[1]-d[1]), (sx-n[0]+d[0]*hk, TH-n[1]+d[1]*hk), (sx+n[0]+d[0]*hk, TH+n[1]+d[1]*hk)]
        s = cq.Workplane('XZ', origin=(0, y1, 0)).polyline(P).close().extrude(BAHN-1.2 if i == 0 else BAHN+1)      # XZ extrudiert nach -y
        w = w.cut(s)
        if schrift:
            w = w.cut(text(name, 5.0, 2.2, y1-4.2, TH)).cut(text(bauch, 2.9, 2.2, y1-10.2, TH))
    return w.clean()
