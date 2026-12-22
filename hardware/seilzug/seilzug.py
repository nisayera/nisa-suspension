#!/usr/bin/env python3
"""Seilzug-Messsystem: alle Druckteile, parametrisch (CadQuery).
Achsen im Zusammenbau: z = Laengsrichtung der Box (Schnur geht nach +z raus), y = Tiefe (y=0 Sensorseite, aussen), x = Breite.
Aufruf: python seilzug.py <ausgabeordner>"""
import cadquery as cq, math, sys, os, json

# ---------- Masse (mm) ----------
D_MAIN, D_SPR = 24.0, 8.0          # Rillen: Hauptschnur, Gummischnur
SCHNUR = 0.25
FLANSCH = 28.0
SEAT_D, BEAR_T = 16.1, 5.0         # Sitz fuer 688ZZ (8x16x5) oder gedrucktes Gleitlager
JOURNAL = 7.9
MAG_D, MAG_T = 4.2, 2.7            # Magnet 3,9 mm, einkleben
INS_D, INS_T = 4.0, 5.8            # M3-Gewindeeinsatz
SCR = 3.4
PCB, PITCH = 23.5, 15.9
WALL = 2.0
W = 15.5                           # halbe Innenbreite
TOP = 16.0                         # Innenkante oben
SPLIT = 13.6                       # Trennebene Gehaeuse / Deckel
DEPTH = 26.6                       # Gesamttiefe
FLOOR = 6.3                        # Innenflaeche des dicken Bereichs
Y_SPR, Y_MAIN = 10.9, 16.7         # Mitten der Rillen
X_SPR, X_MAIN = D_SPR/2 + SCHNUR/2, D_MAIN/2 + SCHNUR/2
SL_TOP = -16.0                     # Schlitten-Oberkante, Schnur ganz herausgezogen
POST = 12.0                        # Schlitten-Oberkante bis Gummizapfen

VARIANTS = {
    # slide: Schlittenweg, hooks: Haken-Positionen, zi: Innenkante unten, ties: Kabelbinder-Fuehrungen
    'gabel':    dict(slide=66.0, hooks=[-139.0, -130.0, -121.0, -112.0], zi=-146.0, ties=[-36.0, -122.0]),
    'daempfer': dict(slide=28.0, hooks=[-100.0, -91.0, -82.0, -73.0], zi=-107.0, ties=[-36.0, -84.0]),
}

def cylY(d, y0, y1, x=0, z=0):
    return cq.Workplane('XZ', origin=(0, y0, 0)).center(x, z).circle(d/2).extrude(-(y1-y0))
def coneY(d0, d1, y0, y1, x=0, z=0):
    s = cq.Solid.makeCone(d0/2, d1/2, y1-y0, cq.Vector(x, y0, z), cq.Vector(0, 1, 0))
    return cq.Workplane(obj=s)
def cylZ(d, z0, z1, x=0, y=0):
    return cq.Workplane('XY', origin=(0, 0, z0)).center(x, y).circle(d/2).extrude(z1-z0)
def coneZ(d0, d1, z0, z1, x=0, y=0):
    return cq.Workplane(obj=cq.Solid.makeCone(d0/2, d1/2, z1-z0, cq.Vector(x, y, z0), cq.Vector(0, 0, 1)))
def box(x0, x1, y0, y1, z0, z1):
    return cq.Workplane('XY').box(x1-x0, y1-y0, z1-z0, centered=False).translate((x0, y0, z0))

# ---------- Rolle ----------
def rolle():
    r = cylY(JOURNAL, 0.7, 6.6)
    r = r.union(cylY(10, 6.5, 7.05)).union(cylY(12, 7.0, 7.6)).union(coneY(12, D_SPR, 7.6, 9.6))
    r = r.union(cylY(D_SPR, 9.5, 12.3)).union(cylY(FLANSCH, 12.2, 12.8)).union(coneY(FLANSCH, D_MAIN, 12.8, 14.8))
    r = r.union(cylY(D_MAIN, 14.7, 18.7)).union(cylY(FLANSCH, 18.6, 19.8))
    r = r.cut(cylY(MAG_D, 0.6, 0.7+MAG_T))
    r = r.cut(coneY(MAG_D+0.7, MAG_D, 0.69, 1.04))
    r = r.cut(cylY(8.1, 15.2, 19.9)).cut(coneY(8.1, 10.4, 18.66, 19.81))
    # Hauptschnur: radial aus der Rille in eine Knotentasche (Seite zum Deckel offen)
    r = r.cut(cylY(4.2, 15.4, 19.9, x=9.0))
    r = r.cut(cq.Workplane('YZ', origin=(9, 0, 0)).center(Y_MAIN, 0).circle(0.85).extrude(5))
    # Gummischnur: laengs durch, Knotentasche ebenfalls zum Deckel
    r = r.cut(cylY(1.7, 12, 19.9, x=-7.4)).cut(cylY(3.6, 17.0, 19.9, x=-7.4))
    for a in (60, 120, 240, 300):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        r = r.cut(cylY(5.0, 12.1, 19.9, x=8.3*c, z=8.3*s))
    return r
def achsstift():
    # Kegel zentriert den Stift in der Rolle; Druck mit dem Steckende nach unten
    p = cylY(7.95, 15.4, 19.0).edges('<Y').chamfer(0.5).union(coneY(7.95, 10, 18.875, 19.9)).union(cylY(10, 19.85, 20.3))
    return p.union(cylY(JOURNAL, 20.2, 25.2).edges('>Y').chamfer(0.4))
def gleitlager():
    g = cylY(15.95, 0, BEAR_T-0.1).edges('<Y or >Y').chamfer(0.4)
    return g.cut(cylY(8.25, -1, 6)).cut(coneY(9.0, 8.25, -0.01, 0.4)).cut(coneY(8.25, 9.0, BEAR_T-0.5, BEAR_T-0.09))

# ---------- Schlitten (Oberkante bei z=0) ----------
def schlitten():
    x0, x1 = X_SPR-5, X_SPR+5
    s = box(x0, x1, 6.6, 13.6, -7, 0).edges('|Y').chamfer(0.6)
    s = s.union(box(x0+1, x1-1, 6.6, 8.6, -16, -6.5).edges('|Y and <Z').chamfer(1.5))
    s = s.union(cylY(4, 8.5, 13.6, x=X_SPR, z=-POST))
    s = s.cut(cylZ(1.8, -8, 1, x=X_SPR, y=Y_SPR)).cut(coneZ(1.8, 3.2, -0.7, 0.01, x=X_SPR, y=Y_SPR))
    return s

# ---------- Gehaeuse ----------
def umriss(zi, y0, y1, fins):
    zb, zt = zi-WALL, TOP+WALL
    b = box(-W-WALL, W+WALL, y0, y1, zb, zt).edges('|Y').fillet(3)
    for z in (zt-6.5, zb+6.5):
        for s in (-1, 1):
            b = b.union(box(min(s*(W+0.5), s*(W+10.5)), max(s*(W+0.5), s*(W+10.5)), y0, y1, z-5, z+5).edges('|Y').edges('>X' if s > 0 else '<X').fillet(3))
    for z in fins:
        for s in (-1, 1):
            for d in (-6, 6):
                b = b.union(box(min(s*(W+1), s*(W+4.5)), max(s*(W+1), s*(W+4.5)), y0, y1, z+d-1, z+d+1))
    return b
def lugs(zi):
    zb, zt = zi-WALL, TOP+WALL
    return [(s*(W+5.8), z) for z in (zt-6.5, zb+6.5) for s in (-1, 1)]

def gehaeuse(v):
    p = VARIANTS[v]; zi = p['zi']
    h = umriss(zi, 0, SPLIT, p['ties'])
    lx0, lx1 = X_SPR-5.3, X_SPR+5.3                       # Fuehrungsbahn 10,6 breit
    inner = box(-W, W, WALL, SPLIT+1, zi, TOP).edges('|Y').fillet(1.2)
    solid = box(-W-1, W+1, 0, FLOOR, -24, TOP+1).union(box(lx0-1.8, lx1+1.8, 0, FLOOR, zi-1, -20))
    h = h.cut(inner.cut(solid))
    # Fuehrungen und oberer Anschlag
    zl = SL_TOP - p['slide'] - 18
    for a, b_ in ((lx0-1.8, lx0), (lx1, lx1+1.8)):
        h = h.union(box(a, b_, FLOOR-0.5, 13.0, zl, SL_TOP+1.6))
    h = h.union(box(lx0-0.5, lx0+2.6, FLOOR-0.5, 11.6, SL_TOP, SL_TOP+1.6)).union(box(lx1-2.6, lx1+0.5, FLOOR-0.5, 11.6, SL_TOP, SL_TOP+1.6))
    # Lager, Magnetfenster
    h = h.cut(cylY(SEAT_D, 1.2, FLOOR+1)).cut(coneY(SEAT_D, SEAT_D+0.8, FLOOR-0.4, FLOOR+0.01)).cut(cylY(10.5, -1, 2))
    # Einsaetze: Sensorplatine und Kappe von aussen
    for sx in (-1, 1):
        for sz in (-1, 1): h = h.cut(cylY(INS_D, -1, INS_T, x=sx*PITCH/2, z=sz*PITCH/2))
        h = h.cut(cylY(INS_D, -1, INS_T, x=sx*11, z=-19))
    for x, z in lugs(zi): h = h.cut(cylY(INS_D, SPLIT-7.8, SPLIT+1, x=x, z=z))
    for z in p['hooks']: h = h.cut(cylY(INS_D, FLOOR-INS_T, FLOOR+1, x=X_SPR, z=z))
    h = h.cut(cylZ(3, zi-5, zi+2, x=-9, y=5))              # Wasserablauf
    return h

def deckel(v):
    p = VARIANTS[v]; zi = p['zi']
    d = umriss(zi, SPLIT, DEPTH, p['ties'])
    d = d.cut(box(-W, W, SPLIT-1, DEPTH-WALL+0.4, zi, TOP).edges('|Y').fillet(1.2))
    # Lagersitz
    d = d.union(cylY(SEAT_D+4, 20.4, DEPTH)).cut(cylY(SEAT_D, 20.3, 25.6)).cut(coneY(SEAT_D+0.8, SEAT_D, 20.39, 20.8))
    # Rippen halten Schlitten und Gummi in der Bahn
    zl = SL_TOP - p['slide'] - 18
    for a in (X_SPR-4.4, X_SPR+2.8): d = d.union(box(a, a+1.6, 14.1, DEPTH-1, zl, SL_TOP+0.5))
    # Zentrierrand, greift ins Gehaeuse (nicht auf Hoehe der Rolle)
    c, t = 0.2, 1.3
    rim = box(-W+c, W-c, SPLIT-1.8, SPLIT+0.8, zi+c, TOP-c).edges('|Y').fillet(1.1).cut(box(-W+c+t, W-c-t, 0, 40, zi+c+t, TOP-c-t))
    rim = rim.cut(box(-W-1, W+1, 0, 40, -24, 13.5)).cut(box(8, W+1, 0, 40, 10, TOP+1)).cut(box(-W-1, -W+2, 0, 40, 10, TOP+1))
    d = d.union(rim)
    # Keile tragen den Rand, 45 Grad, ohne Stuetzen druckbar
    q = c+t
    for sg in (-1, 1):
        kx = cq.Workplane('XY', origin=(0, 0, zi+2)).polyline([(sg*(W+0.3), SPLIT-0.5), (sg*(W-q), SPLIT-0.5), (sg*(W-q), SPLIT+0.6), (sg*(W+0.3), SPLIT+0.6+q+0.3)]).close().extrude(-24-zi-2)
        d = d.union(kx.cut(box(-60, 60, 0, SPLIT, -300, 60)))
    for z0, sg, x0, x1 in ((zi, 1, -W+2, W-2), (TOP, -1, -W+2, 8)):
        kz = cq.Workplane('YZ', origin=(x0, 0, 0)).polyline([(SPLIT, z0-sg*0.3), (SPLIT, z0+sg*q), (SPLIT+0.6, z0+sg*q), (SPLIT+0.6+q+0.3, z0-sg*0.3)]).close().extrude(x1-x0)
        d = d.union(kz)
    # Schnuraustritt
    x, y = X_MAIN, Y_MAIN
    d = d.cut(cylZ(2.6, TOP-2, TOP+4, x=x, y=y)).cut(coneZ(5.2, 2.6, TOP-0.01, TOP+0.8, x=x, y=y)).cut(coneZ(2.6, 5.2, TOP+WALL-0.8, TOP+WALL+0.01, x=x, y=y))
    for lx, z in lugs(zi): d = d.cut(cylY(SCR, SPLIT-1, DEPTH+1, x=lx, z=z)).cut(cylY(6.3, SPLIT+5, DEPTH+1, x=lx, z=z))
    return d

# ---------- Sattel (an der Box und am Rohr), Laenge 24 ----------
def sattel():
    y0 = DEPTH; h = 24.0; w = W+WALL+0.25
    s = box(-w-2.2, w+2.2, y0, y0+2.8, 0, h)
    for q in (-1, 1): s = s.union(box(min(q*w, q*(w+2.2)), max(q*w, q*(w+2.2)), y0-5, y0+2.8, 0, h))
    for q in (-1, 1):
        r = cq.Workplane('XY').polyline([(q*12, y0+2.5), (q*12, y0+7.3), (q*13.2, y0+8.5), (q*16.5, y0+8.5), (q*19.6, y0+2.5)]).close().extrude(h)
        s = s.union(r)
    # Kabelbinder-Rinne in der Mitte: seitliche Lippen dort ausgespart, passt zwischen die Fuehrungen der Box
    for q in (-1, 1): s = s.cut(box(min(q*(w-1), q*(w+5)), max(q*(w-1), q*(w+5)), y0-6, y0+2.0, h/2-7.3, h/2+7.3))
    return s.edges('|Z and <Y').chamfer(0.5)

# ---------- Sensor: Abstandsrahmen und Kappe ----------
def rahmen(t=2.4):
    f = box(-12.5, 12.5, -t, 0, -12.5, 12.5).edges('|Y').fillet(2.5).cut(box(-11.4, 11.4, -t-1, 1, -11.4, 11.4))
    for sx in (-1, 1):
        for sz in (-1, 1):
            f = f.union(cylY(6, -t, 0, x=sx*PITCH/2, z=sz*PITCH/2)).union(box(min(sx*7.95, sx*12), max(sx*7.95, sx*12), -t, 0, sz*PITCH/2-1.2, sz*PITCH/2+1.2))
    for sx in (-1, 1):
        for sz in (-1, 1): f = f.cut(cylY(SCR, -t-1, 1, x=sx*PITCH/2, z=sz*PITCH/2))
    return f
def kappe(hi):
    """hi = Innenhoehe ueber der Boxflaeche"""
    i, w = 12.9, 1.8; o = i+w; zt = TOP+WALL+0.25
    k = box(-o, o, -hi-w, 0, -o, zt+w).edges('|Y').fillet(2.5).edges('<Y').chamfer(0.8)
    k = k.cut(box(-i, i, -hi, 1, -i, i).edges('|Y').fillet(1.5)).cut(box(-i, i, -hi, 1, i-2, TOP-0.5))
    k = k.union(box(-o+2, o-2, -1, 5, zt, zt+w))                       # Haken ueber die Oberkante
    # Schraublaschen gehen bis zur Aussenflaeche durch, damit sie ohne Stuetzen drucken
    for sx in (-1, 1):
        e = box(min(sx*6.2, sx*o), max(sx*6.2, sx*o), -hi-w, 0, -24.5, -o+0.5).edges('|Y and <Z').fillet(2.5)
        k = k.union(e).cut(cylY(SCR, -hi-w-1, 1, x=sx*11, z=-19)).cut(cylY(6.3, -hi-w-1, -4, x=sx*11, z=-19))
    k = k.cut(box(-6, 6, -7, 1, -26, -i+1))                             # Kabelaustritt unten, 12 x 7
    return k

# ---------- Gabel: Klemme auf den 32er-Sechskant der Topcap ----------
def zwoelfkant(af, z0, z1):
    ru = af/math.sqrt(3)
    a = cq.Workplane('XY', origin=(0, 0, z0)).polygon(6, 2*ru).extrude(z1-z0)
    return a.union(a.rotate((0, 0, 0), (0, 0, 1), 30))
def topcap_klemme(af=32.4):
    # z=0 Unterseite, Sechskant steckt von unten in 4,2 mm Tasche, Lippe liegt oben auf den Ecken
    H = 6.0
    k = cylZ(46, 0, H)
    k = k.union(box(18, 54, -8, 8, 0, H).edges('|Z and >X').fillet(4)).union(cq.Workplane('XY').polyline([(12, 19.5), (34, 8), (34, -8), (12, -19.5)]).close().extrude(H))
    k = k.union(box(-31, -15, -7.5, 7.5, 0, H).edges('|Z and <X').fillet(2))
    k = k.cut(zwoelfkant(af, -1, 4.2)).cut(cylZ(30.4, -1, H+1))
    k = k.cut(box(-40, -10, -1.25, 1.25, -1, H+1))                       # Klemmschlitz
    ax = cq.Workplane('XZ', origin=(0, 20, 0)).center(-26.6, H/2)
    k = k.cut(ax.circle(SCR/2).extrude(40))
    k = k.cut(cq.Workplane('XZ', origin=(0, 8, 0)).center(-26.6, H/2).polygon(6, 6.5).extrude(2.6))   # M3-Mutter
    k = k.cut(cq.Workplane('XY').center((29.5+50)/2, 0).slot2D(50-29.5+3.4, 3.5).extrude(H))
    return k

# ---------- Schnurhalter (Gabel und Daempfer) ----------
def schnurhalter():
    """Sitzt auf dem Arm (Auflage z=0), Steg greift in den 3,5er-Schlitz. Schnur kommt bei x=0 von unten."""
    s = box(-4.5, 21, -6, 6, 0, 8).edges('|Z').fillet(2.5)
    s = s.union(box(-2.4, 4, -1.6, 1.6, -2.2, 0.5).edges('|Z').fillet(1.0))
    s = s.cut(cylZ(2.0, -3, 9)).cut(coneZ(2.0, 4.0, 7, 8.01)).cut(coneZ(3.0, 2.0, -2.21, -1.4))
    s = s.cut(cylZ(INS_D, -1, INS_T, x=8.2))                                 # Klemmschraube von unten
    s = s.cut(cylZ(INS_D, 8-INS_T, 9, x=16))                                # Schnurklemme von oben
    return s

# ---------- Daempfer: Anker an der Schwinge ----------
def anker():
    """Grundplatte z=0 liegt an der Schwinge, Schnur zieht nach -x, Halter sitzt hinten (+x) an der stehenden Platte.
    Zwei Kabelbinder bis 7,6 mm laufen vor und hinter der Platte quer ueber den Fuss."""
    a = box(-22, 30, -14, 14, 0, 4).edges('|Z').fillet(3)
    a = a.union(box(0, 6, -9, 9, 0, 36).edges('|X and >Z').fillet(4))
    for y in (-9, 6.5):
        a = a.union(cq.Workplane('XZ', origin=(0, y+2.5, 0)).polyline([(5, 3), (5, 26), (17, 6), (17, 3)]).close().extrude(2.5))
    a = a.cut(cq.Workplane('YZ', origin=(-1, 0, 0)).center(0, (9+32)/2).slot2D(32-9+3.5, 3.5, 90).extrude(8))
    for x in (-17.5, 18.5):
        for y in (-1, 1): a = a.cut(box(x, x+8.4, min(y*8.6, y*11.4), max(y*8.6, y*11.4), -1, 5))
        a = a.cut(box(x, x+8.4, -10, 10, 2.6, 5))                       # Rinne, Binder liegt vertieft
    return a

# ---------- Logger-Gehaeuse (Steckbrett 83 x 55 oder ESP32 + SD-Modul mit Klebeband) ----------
LI, LB, LH = 104.0, 60.0, 40.0
def logger_unten():
    w = 2.2
    g = box(-LI/2-w, LI/2+w, -LB/2-w, LB/2+w, 0, LH+w).edges('|Z').fillet(4)
    g = g.cut(box(-LI/2, LI/2, -LB/2, LB/2, w, LH+w+1).edges('|Z').fillet(2))
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = cylZ(9, 0, LH+w-3, x=sx*(LI/2-2.2), y=sy*(LB/2-2.2)).intersect(box(-LI/2-1, LI/2+1, -LB/2-1, LB/2+1, 0, 60))
            g = g.union(c)
    for sx in (-1, 1):
        for sy in (-1, 1): g = g.cut(cylZ(INS_D, LH+w-3-INS_T-0.7, LH+w+1, x=sx*(LI/2-3.4), y=sy*(LB/2-3.4)))
    # Laschen fuer Klettband 25 mm
    for sy in (-1, 1):
        e = box(-46, 46, min(sy*(LB/2+1), sy*(LB/2+12)), max(sy*(LB/2+1), sy*(LB/2+12)), 0, 4).edges('|Z').fillet(3)
        for x in (-31, 31): e = e.cut(box(x-13.5, x+13.5, min(sy*(LB/2+4.2), sy*(LB/2+8.2)), max(sy*(LB/2+4.2), sy*(LB/2+8.2)), -1, 5))
        g = g.union(e)
    # USB-Oeffnung (eine Stirnseite), Kabel (andere Stirnseite)
    g = g.cut(box(LI/2-1, LI/2+5, -8, 8, 14, LH+5))
    for y in (-14, 0, 14): g = g.cut(box(-LI/2-5, -LI/2+1, y-2.75, y+2.75, LH-9, LH+5))
    return g
def logger_deckel():
    w = 2.2; z = LH+w
    d = box(-LI/2-w, LI/2+w, -LB/2-w, LB/2+w, z, z+2.4).edges('|Z').fillet(4)
    r = box(-LI/2+0.25, LI/2-0.25, -LB/2+0.25, LB/2-0.25, z-2.6, z+0.5).edges('|Z').fillet(2).cut(box(-LI/2+1.9, LI/2-1.9, -LB/2+1.9, LB/2-1.9, 0, 90))
    for sx in (-1, 1):
        for sy in (-1, 1): r = r.cut(box(min(sx*42, sx*60), max(sx*42, sx*60), min(sy*20, sy*40), max(sy*20, sy*40), 0, 90))
    d = d.union(r)
    # Zungen schliessen die Kabelschlitze bis auf 5 mm
    d = d.union(box(LI/2-1.6, LI/2+w, -7.7, 7.7, z-12, z+0.5))
    for y in (-14, 0, 14): d = d.union(box(-LI/2-w, -LI/2+1.6, y-2.45, y+2.45, z-5.5, z+0.5))
    for sx in (-1, 1):
        for sy in (-1, 1): d = d.cut(cylZ(SCR, 0, 90, x=sx*(LI/2-3.4), y=sy*(LB/2-3.4)))
    for sx in (-1, 1):
        for sy in (-1, 1): d = d.union(cylZ(7.4, z-2.8, z+0.1, x=sx*(LI/2-3.4), y=sy*(LB/2-3.4)).cut(cylZ(SCR, 0, 90, x=sx*(LI/2-3.4), y=sy*(LB/2-3.4))).intersect(box(-LI/2+0.25, LI/2-0.25, -LB/2+0.25, LB/2-0.25, 0, 90)))
    return d

# ---------- Passungstest ----------
def passungstest():
    p = box(0, 58, 0, 22, 0, 6.3).edges('|Z').fillet(3)
    p = p.cut(cylZ(SEAT_D, 1.2, 7, x=11, y=11)).cut(cylZ(10.5, -1, 3, x=11, y=11))
    p = p.cut(cylZ(INS_D, 6.3-INS_T, 7, x=26, y=6)).cut(cylZ(SCR, -1, 7, x=26, y=16))
    for i, d in enumerate((4.0, 4.1, 4.2, 4.3)): p = p.cut(cylZ(d, 3.6, 7, x=34+i*6.5, y=6))
    for i in range(4):                                                       # Punkte zaehlen: 1 = 4,0 ... 4 = 4,3
        for j in range(i+1): p = p.cut(cylZ(1.0, 5.7, 7, x=34+i*6.5-1.8+j*1.2, y=10.2))
    p = p.cut(cylZ(2.6, -1, 7, x=36, y=16.5)).cut(cylZ(8.1, 1.2, 7, x=48, y=16))
    return p

# Druckausrichtung: Drehung (Achse, Winkel) damit die gewuenschte Flaeche unten liegt
PRINT = {
    'Rolle': ((1, 0, 0), -90), 'Achsstift': ((1, 0, 0), 90), 'Gleitlager': ((1, 0, 0), 90), 'Schlitten': ((1, 0, 0), 90),
    'Gehaeuse': ((1, 0, 0), 90), 'Deckel': ((1, 0, 0), -90), 'Sattel': None, 'Rahmen': ((1, 0, 0), 90), 'Kappe': ((1, 0, 0), 90),
    'Topcap-Klemme': ((1, 0, 0), 180), 'Schnurhalter': ((1, 0, 0), 180), 'Anker': None, 'Logger-unten': None, 'Logger-Deckel': ((1, 0, 0), 180), 'Passungstest': None,
}
def teile():
    return {
        'Rolle': rolle(), 'Achsstift': achsstift(), 'Gleitlager': gleitlager(), 'Schlitten': schlitten(),
        'Gehaeuse-Gabel': gehaeuse('gabel'), 'Deckel-Gabel': deckel('gabel'),
        'Gehaeuse-Daempfer': gehaeuse('daempfer'), 'Deckel-Daempfer': deckel('daempfer'),
        'Sattel': sattel(), 'Rahmen': rahmen(), 'Kappe-flach': kappe(12.5), 'Kappe-hoch': kappe(25.0),
        'Topcap-Klemme': topcap_klemme(), 'Schnurhalter': schnurhalter(), 'Anker': anker(),
        'Logger-unten': logger_unten(), 'Logger-Deckel': logger_deckel(), 'Passungstest': passungstest(),
    }
def druck(name, w):
    key = next(k for k in sorted(PRINT, key=len, reverse=True) if name.startswith(k))
    s = w.val() if len(w.vals()) == 1 else cq.Compound.makeCompound(w.vals())
    if PRINT[key]: s = s.rotate(cq.Vector(0, 0, 0), cq.Vector(*PRINT[key][0]), PRINT[key][1])
    b = s.BoundingBox()
    return s.translate(cq.Vector(-(b.xmin+b.xmax)/2, -(b.ymin+b.ymax)/2, -b.zmin))

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else 'out'; os.makedirs(out, exist_ok=True)
    for n, w in teile().items():
        so = w.solids().vals(); b = druck(n, w); bb = b.BoundingBox()
        print(f'{n:20s} Koerper {len(so)}  gueltig {all(s.isValid() for s in so)}  {sum(s.Volume() for s in so)/1000:6.2f} cm3  Druck {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f}')
        cq.exporters.export(cq.Workplane(obj=b), f'{out}/{n}.step')
        cq.exporters.export(cq.Workplane(obj=b), f'{out}/{n}.stl', tolerance=0.02, angularTolerance=0.12)
