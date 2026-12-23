#!/usr/bin/env python3
"""Seilzug-Messsystem Version 2: alle Druckteile, parametrisch (CadQuery).
Achsen im Zusammenbau: z = Laengsrichtung der Box (Schnur geht nach +z raus), y = Tiefe (y=0 Sensorseite, aussen), x = Breite.
Kraftweg: Hauptschnur wickelt auf der Gewinderille (24 mm), die Innenschnur auf 8 mm. Sie laeuft um die Umlenkrolle am
Schlitten und endet am Gehaeuse. Gesamtuebersetzung 5,9 : 1, die Hauptschnur kann nicht rutschen.
Aufruf: python seilzug.py <ausgabeordner>"""
import cadquery as cq, math, sys, os

# ---------- Masse (mm) ----------
D_MAIN, D_SPR = 24.0, 8.0          # Wickeldurchmesser ohne Schnur
SCHNUR = 0.25
STEIG, RILLE = 1.0, 0.4            # Gewinderille: Steigung, Tiefe
FLANSCH = 26.6
SEAT_D, BEAR_T = 12.1, 3.5         # Sitz fuer MR128ZZ (8x12x3,5) oder gedrucktes Gleitlager
JOURNAL = 7.9
MAG_D, MAG_T = 4.2, 2.7            # Magnet 3,9 mm, einkleben
SPERR_R, INBUS = 8.3, 4.2          # Sperre: M3x12 von aussen durch ein Radloch; Inbus 4 mm im Achsstift zum Aufziehen
INS_D, INS_T = 4.0, 5.8            # M3-Gewindeeinsatz
SCR = 3.4
PCB, PITCH = 23.5, 15.9
WALL = 1.8
W = 14.0                           # halbe Innenbreite
TOP = 17.0                         # Innenkante oben
SPLIT = 10.4                       # Trennebene Gehaeuse / Deckel
DEPTH = 21.4                       # Gesamttiefe
FLOOR = 6.3                        # dicker Boden, wo Einsaetze sitzen
Y_SPR, Y_MAIN = 8.5, 13.2          # Mitten der Rillen
X_SPR, X_MAIN = D_SPR/2 + SCHNUR/2, D_MAIN/2 + SCHNUR/2
PC0 = -22.0                        # Mitte Umlenkrolle, Schnur ganz herausgezogen
POST = 9.0                         # Umlenkrolle bis Gummischraube
LANE = 6.7                         # halbe Breite der Schlittenbahn
QUER_D, QUER_L = 1.75, 3.0          # Querstueck aus Filament, an dem jede Schnur festgeknotet ist
Z_STEG = -14.2                     # Auflage des Querstuecks im Steg
X_KNOTEN = 7.8                     # Knotentasche der Innenschnur in der Rolle
KAPPE_Z, KAPPE_X = -23.0, 10.9     # Schrauben der Sensorkappe
EH_H, EH_D, EH_N = 6.6, 4.8, 2.6     # Einhaenger: Hoehe, Zapfen Durchmesser und Laenge
SITZ_D, SITZ_T, KERBE = 5.3, 2.8, 1.6 # Sitz fuer den Zapfen, Breite der offenen Kerbe

VARIANTS = {
    # slide: Schlittenweg, hooks: Haken-Positionen, zi: Innenkante unten, ties: Kabelbinder-Fuehrungen
    'gabel':    dict(slide=34.0, hooks=[-104.0, -95.5], zi=-109.5, ties=[-39.0, -94.0]),
    'daempfer': dict(slide=14.5, hooks=[-84.5, -76.0], zi=-90.0, ties=[-39.0, -75.0]),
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

def kopf(d, D, y, tiefe, auf, x=0, z=0):
    """Kopfsenkung, die ohne Stuetzen druckt: ueber der Senkung erst Schlitz, dann Quadrat, dann Loch. auf = Druckrichtung in y (+1/-1)"""
    y0 = y-auf*tiefe; c = cylY(D, min(y0, y), max(y0, y), x=x, z=z)
    a, b = sorted((y-auf*0.05, y+auf*0.2)); c = c.union(cylY(D, a, b, x=x, z=z).intersect(box(x-d/2, x+d/2, a, b, z-D, z+D)))
    a, b = sorted((y+auf*0.15, y+auf*0.4)); return c.union(box(x-d/2, x+d/2, a, b, z-d/2, z+d/2))

# ---------- Rolle ----------
def rolle(gewinde=True):
    r = cylY(JOURNAL, 0.6, 4.9).union(cylY(10, 4.8, 5.35)).union(cylY(11, 5.3, 5.8)).union(coneY(11, D_SPR, 5.8, 7.3))
    ra = D_MAIN/2 + SCHNUR/2 - 0.177 + RILLE                    # Schnurmitte bleibt auf 24,25 mm Durchmesser
    r = r.union(cylY(D_SPR, 7.2, 9.8)).union(cylY(FLANSCH, 9.7, 10.2)).union(coneY(FLANSCH, 2*ra, 10.2, 10.2+FLANSCH/2-ra))
    r = r.union(cylY(2*ra, 11.0, 15.5)).union(cylY(FLANSCH, 15.4, 16.4))
    if gewinde:                                                 # V-Rille 90 Grad, rechtsgaengig ab Knotenloch Richtung Sensorseite
        h = 3.4*STEIG
        pfad = cq.Workplane(obj=cq.Wire.makeHelix(STEIG, h, ra, cq.Vector(0, 0, 0), cq.Vector(0, 0, 1)))
        t = RILLE
        v = cq.Workplane('XZ', origin=(0, 0, 0)).polyline([(ra-t, 0), (ra+0.25, t+0.25), (ra+0.25, -t-0.25)]).close().sweep(pfad, isFrenet=True)
        # Helix entlang +z -> entlang -y, Start bei x=+ra, y=14.8
        v = v.rotate((0, 0, 0), (1, 0, 0), 90).translate((0, 14.8, 0))
        r = r.cut(v)
    r = r.cut(cylY(MAG_D, 0.5, 0.6+MAG_T)).cut(coneY(MAG_D+0.7, MAG_D, 0.59, 0.94))
    r = r.cut(cylY(8.1, 11.9, 16.5)).cut(coneY(8.1, 10.4, 15.26, 16.41))
    # Hauptschnur: radial aus der Rille in eine Knotentasche (Seite zum Deckel offen)
    r = r.cut(cylY(4.2, 13.6, 16.5, x=8.6)).cut(cq.Workplane('YZ', origin=(8.6, 0, 0)).center(14.8, 0).circle(0.8).extrude(5))
    # Innenschnur: laengs durch, Knotentasche ebenfalls zum Deckel
    r = r.cut(cylY(1.7, 9.5, 16.5, x=-X_KNOTEN)).cut(kopf(1.7, 4.2, 13.8, 2.7, -1, x=-X_KNOTEN))
    for a in (60, 120, 240, 300):
        c, q = math.cos(math.radians(a)), math.sin(math.radians(a))
        r = r.cut(cylY(5.0, 9.6, 16.5, x=8.3*c, z=8.3*q))
    return r
def achsstift():
    # Kegel zentriert den Stift in der Rolle; Druck mit dem Steckende nach unten
    p = cylY(7.85, 12.1, 15.6).edges('<Y').chamfer(0.5).union(coneY(7.85, 10, 15.425, 16.5)).union(cylY(10, 16.45, 16.8))
    p = p.union(cylY(JOURNAL, 16.7, 20.1).edges('>Y').chamfer(0.4))
    sk = cq.Workplane('XZ', origin=(0, 20.2, 0)).polygon(6, INBUS/math.cos(math.pi/6)).extrude(2.9)      # Inbus als Kurbel, zeigt zum Deckel
    return p.cut(sk)
def gleitlager():
    t = BEAR_T-0.1
    g = cylY(11.9, 0, t).edges('<Y or >Y').chamfer(0.3)
    return g.cut(cylY(8.25, -1, 6)).cut(coneY(8.9, 8.25, -0.01, 0.32)).cut(coneY(8.25, 8.9, t-0.32, t+0.01))

# ---------- Schlitten mit Umlenkrolle (Rollenmitte bei z=0) ----------
def umlenkrolle():
    g = cylY(10, 7.0, 10.0)
    v = coneY(10.02, 8.0, 7.49, 8.5).union(coneY(8.0, 10.02, 8.5, 9.51))
    ring = cylY(11, 7.49, 9.51).cut(v)
    return g.cut(ring).cut(cylY(3.45, 6, 11))
def schlitten():
    s = box(-LANE+0.4, LANE-0.4, 1.9, 6.5, -POST-3.4, 5.1).edges('|Y').chamfer(1.0).union(cylY(5.0, 6.4, 6.8))   # stoesst selbst am Steg an, nicht die Rolle
    for z in (0, -POST):
        s = s.cut(cylY(2.9, 0, 9, z=z)).cut(kopf(2.9, 5.8, 4.9, 5, 1, z=z))   # M3x8 von hinten, Kopf sitzt stramm und haelt den Schaft gerade
    return s

# ---------- Gehaeuse ----------
def umriss(zi, y0, y1, fins):
    b = box(-W-WALL, W+WALL, y0, y1, zi-WALL, TOP+WALL).edges('|Y').fillet(3)
    for z in fins:
        for q in (-1, 1):
            for d in (-6, 6): b = b.union(box(min(q*(W+1), q*(W+WALL+2)), max(q*(W+1), q*(W+WALL+2)), y0, y1, z+d-0.9, z+d+0.9))
    return b
def saeulen(zi):
    return [(-10.7, -15.0), (10.7, -15.0), (-10.7, zi+4.2), (10.7, zi+4.2), (-10.9, 14.6)]

def gehaeuse(v):
    p = VARIANTS[v]; zi = p['zi']; zl = PC0 - p['slide'] - 20
    h = umriss(zi, 0, SPLIT, p['ties'])
    inner = box(-W, W, WALL, SPLIT+1, zi, TOP).edges('|Y').fillet(1.2)
    oben = box(-W-1, W+1, 0, FLOOR, -27.5, TOP+1).cut(box(-LANE, LANE, WALL, FLOOR+1, -40, -13.6))
    unten = box(-LANE, LANE, 0, FLOOR, zi-1, max(p['hooks'])+5)
    innen = inner.cut(oben).cut(unten)
    for x, z in saeulen(zi): innen = innen.cut(cylY(7.2, 0, SPLIT, x=x, z=z)).cut(box(min(x, x*1.5), max(x, x*1.5), 0, SPLIT, z-3.6, z+3.6))
    h = h.cut(innen)
    for q in (-1, 1): h = h.union(box(min(q*LANE, q*(LANE+1.3)), max(q*LANE, q*(LANE+1.3)), 1.0, 8.0, zl, -17.2))
    # Fester Punkt der Innenschnur und oberer Anschlag: offener Schlitz, das Querstueck der fertig geknoteten Schnur wird nur eingehaengt
    h = h.union(box(-7.9, 1.5, 1.0, SPLIT, -16.8, -13.9)).union(box(-7.9, 1.5, 1.0, 9.3, -16.8, -12.6))
    h = h.cut(box(-X_SPR-0.65, -X_SPR+0.65, Y_SPR+0.2, SPLIT+1, -18, -12)).cut(cylZ(1.3, -18, -12, x=-X_SPR, y=Y_SPR+0.25)).cut(box(-X_SPR-1.9, -X_SPR+1.9, Y_SPR-1.0, SPLIT+1, Z_STEG, -12))
    h = h.cut(cylY(SEAT_D, 1.0, FLOOR+1)).cut(coneY(SEAT_D, SEAT_D+0.8, FLOOR-0.4, FLOOR+0.01)).cut(cylY(10.2, -1, 2))
    for sx in (-1, 1):
        for sz in (-1, 1): h = h.cut(cylY(INS_D, -1, INS_T, x=sx*PITCH/2, z=sz*PITCH/2))
        h = h.cut(cylY(INS_D, -1, INS_T, x=sx*KAPPE_X, z=KAPPE_Z))
    for x, z in saeulen(zi): h = h.cut(cylY(INS_D, SPLIT-7.6, SPLIT+1, x=x, z=z))
    for z in p['hooks']: h = h.cut(cylY(INS_D, FLOOR-INS_T, FLOOR+1, z=z))
    h = h.cut(cylY(3.2, -1, FLOOR+1, z=SPERR_R)).cut(coneY(4.0, 3.2, -0.01, 0.4, z=SPERR_R))      # Sperre: haelt die Rolle fest, solange der Deckel offen ist
    return h.cut(cylZ(2.5, zi-5, zi+2, x=0, y=8.2))              # Wasserablauf

def deckel(v):
    p = VARIANTS[v]; zi = p['zi']; zl = PC0 - p['slide'] - 20
    d = umriss(zi, SPLIT, DEPTH, p['ties'])
    innen = box(-W, W, SPLIT-1, DEPTH-WALL, zi, TOP).edges('|Y').fillet(1.2)
    for x, z in saeulen(zi): innen = innen.cut(cylY(8.6, 0, DEPTH, x=x, z=z)).cut(box(min(x, x*1.5), max(x, x*1.5), 0, DEPTH, z-4.3, z+4.3))
    d = d.cut(innen)
    d = d.union(cylY(SEAT_D+3.6, 17.0, DEPTH)).cut(cylY(SEAT_D, 16.5, 20.4)).cut(coneY(SEAT_D+0.8, SEAT_D, 16.99, 17.4))
    for q in (-1, 1):
        d = d.union(box(min(q*4.4, q*6.35), max(q*4.4, q*6.35), 10.4, DEPTH-1, zl, -17.0))      # halten die Umlenkrolle auf der Achse
        d = d.union(box(min(q*5.5, q*6.35), max(q*5.5, q*6.35), 6.8, 11.0, zl, -17.0))          # fuehren den Schlitten von oben
    d = d.union(box(-1.2, 1.2, 13.6, DEPTH-1, zl, -17.0))                                      # davor kann der Gummi nicht von der Schraube springen
    d = d.union(box(-7.9, -1.2, SPLIT+0.2, DEPTH-1, -16.8, -14.5))                             # verschliesst den Schlitz der Innenschnur
    # Dichtrand, greift ins Gehaeuse; Keile tragen ihn ohne Stuetzen
    c, t = 0.2, 1.2; q = c+t; z0, z1 = zi+9.5, -28.5
    for g in (-1, 1):
        d = d.union(box(min(g*(W-c), g*(W-q)), max(g*(W-c), g*(W-q)), SPLIT-1.6, SPLIT+0.6, z0, z1))
        d = d.union(cq.Workplane('XY', origin=(0, 0, z0)).polyline([(g*(W+0.3), SPLIT), (g*(W-q), SPLIT), (g*(W-q), SPLIT+0.6), (g*(W+0.3), SPLIT+0.9+q)]).close().extrude(z1-z0))
    for zz, g, x0, x1 in ((zi, 1, -5.8, 5.8), (TOP, -1, -5.5, 7.8)):
        a, b = sorted((zz+g*c, zz+g*q))
        d = d.union(box(x0, x1, SPLIT-1.6, SPLIT+0.6, a, b))
        d = d.union(cq.Workplane('YZ', origin=(x0, 0, 0)).polyline([(SPLIT, zz-g*0.3), (SPLIT, zz+g*q), (SPLIT+0.6, zz+g*q), (SPLIT+0.9+q, zz-g*0.3)]).close().extrude(x1-x0))
    # Schnuraustritt mit Aufnahme 5,2 mm: Schaltzughuelle (Daempfer) oder Filzstopfen (Gabel)
    x, y, zt = X_MAIN, Y_MAIN, TOP+WALL
    st = box(x-4.1, W+WALL, SPLIT-1.2, DEPTH, zt-0.5, zt+7.5).edges('|Y and >Z').chamfer(1.0)
    d = d.union(st.cut(box(-60, 60, 0, SPLIT, -99, zt+0.15)))
    d = d.cut(cylZ(5.2, zt+1.0, zt+9, x=x, y=y)).cut(cylZ(2.0, TOP-1, zt+2, x=x, y=y)).cut(coneZ(5.6, 2.0, TOP-0.01, TOP+1.8, x=x, y=y)).cut(coneZ(5.2, 6.0, zt+7.1, zt+7.51, x=x, y=y))
    for lx, z in saeulen(zi): d = d.cut(cylY(SCR, SPLIT-2, DEPTH+1, x=lx, z=z)).cut(kopf(SCR, 6.2, SPLIT+5, 8, -1, x=lx, z=z))
    return d

# ---------- Sattel ----------
RAIL, SP, SR = 10.0, 2.0, 3.6                                   # halber Leistenabstand, Plattendicke, Leistenhoehe
def leisten(y0, h):
    r = None
    for q in (-1, 1):
        a = cq.Workplane('XY').polyline([(q*RAIL, y0-0.3), (q*RAIL, y0+SR-1.0), (q*(RAIL+1.0), y0+SR), (q*(RAIL+3.4), y0+SR), (q*(RAIL+5.4), y0-0.3)]).close().extrude(h)
        r = a if r is None else r.union(a)
    return r
def sattel(h=20.0):
    y0 = DEPTH; w = W+WALL+0.25
    s = box(-w-1.8, w+1.8, y0, y0+SP, 0, h)
    for q in (-1, 1): s = s.union(box(min(q*w, q*(w+1.8)), max(q*w, q*(w+1.8)), y0-4.5, y0+SP, 0, h))
    s = s.union(leisten(y0+SP, h))
    for q in (-1, 1): s = s.cut(box(min(q*(w-1), q*(w+5)), max(q*(w-1), q*(w+5)), y0-6, y0+1.2, h/2-7.2, h/2+7.2)).cut(cq.Workplane('YZ', origin=(q*w-(5 if q < 0 else 1), 0, 0)).polyline([(y0+1.2, h/2+7.1), (y0+1.2, h/2+7.2), (y0-5.8, h/2+14.2), (y0-5.8, h/2+7.1)]).close().extrude(6))
    return s

# ---------- Halter fuer die Schaltzughuelle am Daempfer ----------
def huellenhalter():
    """Leisten liegen am Rohr (y+), Huelle steckt von z=0 her, die Schnur tritt bei z=30 aus."""
    L = 30.0
    b = cq.Workplane('XY').polyline([(-13.5, 0), (13.5, 0), (13.5, -2.5), (6, -10.6), (-6, -10.6), (-13.5, -2.5)]).close().extrude(L).union(leisten(0, L))
    b = b.cut(cylZ(5.2, -1, 22, y=-5.6)).cut(coneZ(6.2, 5.2, -0.01, 0.6, y=-5.6)).cut(cylZ(2.0, 20, L+1, y=-5.6)).cut(coneZ(2.0, 5.0, L-1.6, L+0.01, y=-5.6))
    for z in (7.5, 22.5):                                       # Rinnen fuer zwei Kabelbinder bis 5 mm
        def rinne(t, z0, z1):                                   # t = Tiefe; oben laeuft sie unter 45 Grad aus
            i = cq.Workplane('XY', origin=(0, 0, z0-0.01)).polyline([(-13.5+t, 1), (13.5-t, 1), (13.5-t, -2.5+0.4*t), (6-0.5*t, -10.6+t), (-6+0.5*t, -10.6+t), (-13.5+t, -2.5+0.4*t)]).close().extrude(z1-z0+0.02)
            return box(-20, 20, -12, 0, z0, z1).cut(i)
        b = b.cut(rinne(1.2, z-2.8, z+2.8))
        for k in range(1, 6): b = b.cut(rinne(1.2-0.2*k, z+2.8+0.2*(k-1), z+2.8+0.2*k))
    return b

# ---------- Daempfer mit Reverse Travel & Sag Indicator 2.0: zwei Teile statt Teleskop ----------
# Masse der Reverse-Platten aus dem Produktfoto bestimmt (+-5 %), deshalb Langloecher. Schnurachse = z, Feder liegt bei x < -8.
RV_PITCH, RV_IN = 22.0, 2.4                                     # Abstand der M3-Loecher; so weit liegen sie naeher an der Feder als das grosse Loch
def reverse_huelle():
    """Sitzt auf der Federseite der oberen Platte (z=0), Huelle kommt durch das grosse Plattenloch von z<0."""
    b = None
    for q in (-1, 1):
        e = cq.Workplane('XY', origin=(-RV_IN, q*RV_PITCH/2, 0)).slot2D(9.0+3.4, 9.0, 90).extrude(4.0)
        b = e if b is None else b.union(e)
    b = b.union(box(-RV_IN-4.5, 4.6, -RV_PITCH/2, RV_PITCH/2, 0, 4.0)).edges('|Z').fillet(1.0).union(cylZ(14.4, 0, 4.0)).union(cylZ(10.4, 0, 14)).union(coneZ(14.4, 10.4, 4.0, 6.0))
    b = b.cut(box(-20, -RV_IN-4.5, -20, 20, -1, 20)).edges('>Z').chamfer(0.6)
    b = b.cut(cylZ(5.2, -1, 9)).cut(coneZ(6.4, 5.2, -0.01, 0.8)).cut(coneZ(5.2, 2.0, 9, 10.6)).cut(cylZ(2.0, 10, 15)).cut(coneZ(2.0, 4.2, 12.9, 14.01))
    for q in (-1, 1): b = b.cut(cq.Workplane('XY', origin=(-RV_IN, q*RV_PITCH/2, -1)).slot2D(3.5+3.4, 3.5, 90).extrude(6))
    return b
RS_K = 16.0; RS_B = RS_K+0.9+EH_H+EH_N+0.3; RS_L = RS_B+SITZ_T+2.0   # Oberseite des M5-Klotzes, Unterseite der Bruecke, Gesamtlaenge
def reverse_schnur():
    """Ersetzt die Skala an der unteren Platte (z=0): M5 von z<0, Schnur kommt von z>31. Der Einhaenger sitzt unter der Bruecke,
    zum Aushaengen 3 mm Richtung Schraube ziehen und nach x+ (weg von der Feder) herausnehmen. Druckt mit der Bruecke nach unten."""
    b = box(-4.0, 5.2, -7.8, 7.8, 0, RS_L).edges('|Z and >X').fillet(2.0).edges('|Z and <X').fillet(1.0)
    b = b.cut(box(-9, 9, -5.2, 5.2, RS_K, RS_B)).cut(cylZ(SITZ_D, RS_B-1, RS_B+SITZ_T))
    b = b.cut(kerbe(RS_B-1, RS_L+1, 6.2).rotate((0, 0, 0), (0, 0, 1), -90)).cut(coneZ(KERBE, KERBE+1.6, RS_L-0.8, RS_L+0.01))
    return b.cut(cylZ(4.4, -1, 14.4)).cut(coneZ(5.6, 4.4, -0.01, 0.7))

# ---------- Sensor: Abstandsrahmen und Kappe ----------
def rahmen(t=2.4):
    f = box(-12.5, 12.5, -t, 0, -12.5, 12.5).edges('|Y').fillet(2.5).cut(box(-11.4, 11.4, -t-1, 1, -11.4, 11.4))
    for sx in (-1, 1):
        for sz in (-1, 1):
            f = f.union(cylY(6, -t, 0, x=sx*PITCH/2, z=sz*PITCH/2)).union(box(min(sx*7.95, sx*12), max(sx*7.95, sx*12), -t, 0, sz*PITCH/2-1.2, sz*PITCH/2+1.2))
    for sx in (-1, 1):
        for sz in (-1, 1): f = f.cut(cylY(SCR, -t-1, 1, x=sx*PITCH/2, z=sz*PITCH/2))
    return f
def kappe(hi, kw, kh):
    """hi = Innenhoehe ueber der Boxflaeche, kw x kh = Kabelausgang"""
    i, w = 12.8, 1.8; o = i+w; zt = TOP+WALL+0.25; ze = KAPPE_Z-4.2
    k = box(-o, o, -hi-w, 0, -o, zt+w).edges('|Y').fillet(2.5).edges('<Y').chamfer(0.8)
    k = k.cut(box(-i, i, -hi, 1, -i, i).edges('|Y').fillet(1.5))
    k = k.union(box(-o+2, o-2, -1, 5, zt, zt+w))                       # Haken ueber die Oberkante
    for q in (-1, 1):                                                  # Schraublaschen gehen durch, drucken ohne Stuetzen
        e = box(min(q*6.4, q*o), max(q*6.4, q*o), -hi-w, 0, ze, -o+0.5).edges('|Y and <Z').fillet(2.5)
        k = k.union(e).cut(cylY(SCR, -hi-w-1, 1, x=q*KAPPE_X, z=KAPPE_Z)).cut(kopf(SCR, 6.2, -4, hi+w, 1, x=q*KAPPE_X, z=KAPPE_Z))
    return k.cut(box(-kw/2, kw/2, -kh, 1, -o-1, -i+1))

# ---------- Gabel: Halter unter der originalen Luftkappe ----------
def zwoelfkant(af, z0, z1):
    ru = af/math.sqrt(3)
    a = cq.Workplane('XY', origin=(0, 0, z0)).polygon(6, 2*ru).extrude(z1-z0)
    return a.union(a.rotate((0, 0, 0), (0, 0, 1), 30))
TH_T, TH_P, TH_U = 3.4, 2.6, 4.2     # Topcap-Halter: Platte unter der Luftkappe, Tiefe der Sechskanttasche, Unterseite des Arms
KERBEN = (32.0, 37.0, 42.0)          # moegliche Schnurpositionen am Arm, fuer Tauchrohre von 44 bis 56 mm
def topcap_halter(af=32.4, r=24.0):
    """Die originale Luftkappe (Fox 234-04-554, 30,2 mm) klemmt diese Platte fest. Sie schraubt sich mittig auf das Autoventil
    und liegt mit dem Rand auf dem Sechskant, dazwischen kommt diese Platte. z=0 ist die Oberseite des Sechskants.
    Die Tasche greift aussen um den Sechskant und verhindert das Verdrehen. x+ = Arm (nach aussen), innen bleibt Platz fuer die Krone."""
    k = cylZ(2*r, -TH_P, TH_T).intersect(box(-8.5, 60, -40, 40, -9, 9)).union(cylZ(33.6, 0, TH_T))
    arm = box(16, 46.5, -10, 8, -TH_U, TH_T).edges('|Z and >X').fillet(4)
    arm = arm.union(cq.Workplane('XY', origin=(0, 0, -TH_U)).polyline([(6, r-0.8), (29.4, 9.2), (29.4, 8), (37, 0), (38, -10), (6, 0.8-r)]).close().extrude(TH_U+TH_T))
    k = k.union(arm.cut(coneZ(47.8+2*(TH_U-TH_P)+0.2, 47.6, -TH_U-0.1, -TH_P)))                                 # ueber Flansch (38,5 mm) und Holmkopf (46,6 mm) bleibt Luft, auch wenn beide gleich hoch sind
    k = k.cut(zwoelfkant(af, -9, 0)).cut(cylZ(13.0, -1, 9))                      # Loch fuer den Gewindehals der Kappe (10,5 mm)
    k = k.cut(cq.Workplane('XY', origin=(0, 0, TH_T-SITZ_T)).center((KERBEN[0]+KERBEN[-1])/2, 0).slot2D(KERBEN[-1]-KERBEN[0]+SITZ_D, SITZ_D).extrude(9))
    for x in KERBEN: k = k.cut(kerbe(-9, 9, 9).translate((x, 0, 0)))
    return k
def kerbe(z0, z1, lang):
    """Offene Kerbe in +y fuer die Schnur, Ende rund, Einlauf weit"""
    return box(-KERBE/2, KERBE/2, 0, lang, z0, z1).union(cylZ(KERBE, z0, z1)).union(cq.Workplane('XY', origin=(0, 0, z0)).polyline([(-KERBE/2, lang-2.4), (KERBE/2, lang-2.4), (KERBE/2+1.0, lang-1.0), (KERBE/2+1.0, lang), (-KERBE/2-1.0, lang), (-KERBE/2-1.0, lang-1.0)]).close().extrude(z1-z0))

# ---------- Einhaenger: Schnellverschluss am Schnurende (Gabel und Daempfer) ----------
def einhaenger():
    """Liegt mit z=0 auf, der Zapfen steckt im Sitz. Schnur kommt von unten durch den Zapfen und klemmt oben unter M3 x 8 mit Scheibe.
    Aushaengen: 3 mm anheben, seitlich aus der Kerbe ziehen."""
    s = box(-2.9, 12.8, -4.7, 4.7, 0, EH_H).edges('|Z and >X').fillet(3).edges('|Z and <X').fillet(1.5)
    for x in (3.4, 5.8, 10.6):
        for q in (-1, 1): s = s.cut(cylZ(1.2, -1, 9, x=x, y=q*4.9))              # Rillen zum Greifen
    s = s.union(cylZ(EH_D, 0.6-EH_N, 0.1)).union(coneZ(EH_D-1.0, EH_D, -EH_N, 0.61-EH_N))
    s = s.cut(cylZ(1.6, -5, 9)).cut(coneZ(1.6, 4.2, EH_H-1.0, EH_H+0.01)).cut(coneZ(2.8, 1.6, -EH_N-0.01, 0.6-EH_N))
    return s.cut(cylZ(INS_D, EH_H-INS_T, 9, x=8.0))

# ---------- Daempfer: Anker an der Schwinge ----------
def anker():
    """Grundplatte z=0 liegt an der Schwinge, Schnur zieht nach -x, der Einhaenger sitzt hinten (+x) an der stehenden Platte.
    Zwei Kabelbinder bis 7,6 mm laufen vor und hinter der Platte quer ueber den Fuss."""
    a = box(-22, 30, -14, 14, 0, 4).edges('|Z').fillet(3)
    a = a.union(box(0, 6.5, -13, 8, 0, 40).edges('|X and >Z').fillet(3))
    for y, d in ((-13, 7.8),):                                            # Rippe nur links, rechts geht der Einhaenger raus
        a = a.union(cq.Workplane('XZ', origin=(0, y+d, 0)).polyline([(5, 3), (5, 33), (10, 33), (15.5, 10), (18.4, 4.3), (18.4, 3)]).close().extrude(d))
        a = a.union(cq.Workplane('XZ', origin=(0, y+d, 0)).polyline([(1, 3), (1, 36), (-1.5, 36), (-6.5, 12), (-9.0, 4.3), (-9.0, 3)]).close().extrude(d))
    for z in (13.0, 20.5, 28.0):                                       # Kerben steigen unter 45 Grad an, so drucken die Zaehne ohne Stuetzen
        a = a.cut(kerbe(-9, 9, 13).rotate((0, 0, 0), (0, 1, 0), 90).rotate((0, 0, 0), (1, 0, 0), 45).translate((0, 0, z)))
        a = a.cut(cq.Workplane('YZ', origin=(6.5-SITZ_T, 0, 0)).center(0, z).circle(SITZ_D/2).extrude(9))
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

# ---------- Kleines Logger-Gehaeuse: nur ESP32 DevKit (51,5 x 28,4 mm), angeloetete Kabel, ohne SD-Karte ----------
EL, EB = 51.5, 28.4
KX0, KX1, KY0, KY1, KH = -0.4, 62.0, -0.5, 28.9, 19.6           # Innenraum, Platine liegt bei z 12,0 bis 13,6
KS = [(57.6, 3.6), (57.6, 24.8)]
def mini_unten():
    w = 1.9
    g = box(KX0-w, KX1+w, KY0-w, KY1+w, 0, KH).edges('|Z').fillet(2.5).cut(box(KX0, KX1, KY0, KY1, w, KH+1))
    for x0, x1 in ((KX0-0.5, 3.3), (48.6, 53.6)):
        for y0, y1 in ((KY0-0.5, 3.4), (EB-3.4, KY1+0.5)):
            g = g.union(box(x0, x1, y0, y1, 0, 12.0))
            if x0 > 40: g = g.union(box(EL+0.4, 53.6, y0, y1, 11, 14.6))
    for x, y in KS: g = g.union(cylZ(7.4, 0, KH, x=x, y=y)).union(box(x, KX1+0.5, y-3.7, y+3.7, 0, KH).intersect(box(0, KX1+w, KY0-w, KY1+w, 0, 99)))
    for x, y in KS: g = g.cut(cylZ(INS_D, KH-6.5, KH+1, x=x, y=y))
    g = g.cut(box(KX0-w-1, KX0+0.1, 14.2-6.2, 14.2+6.2, 11.4, 19.0-0.0)).cut(box(KX0-w-1, KX0+0.1, 14.2-6.2, 14.2+6.2, 18.9, KH+1))
    for y in (11.0, 17.4): g = g.cut(box(KX1-1, KX1+w+1, y-2.4, y+2.4, KH-6, KH+1))
    for y in (3.5, 24.9): g = g.cut(box(KX0-1.3, KX0+0.1, y-3, y+3, KH-3.4, KH-1.6))              # Schlitze fuer die Deckelnasen
    for q, y0, y1 in ((-1, KY0-w-7, KY0-w+1), (1, KY1+w-1, KY1+w+7)):
        e = box(14, 44, y0, y1, 0, 3.2).edges('|Z').edges('<Y' if q < 0 else '>Y').fillet(2.5)
        sy0 = y0+2 if q < 0 else y1-5.2
        g = g.union(e.cut(box(18, 40, sy0, sy0+3.2, -1, 5)))
    return g
def mini_deckel():
    w = 1.9
    d = box(KX0-w, KX1+w, KY0-w, KY1+w, KH, KH+1.8).edges('|Z').fillet(2.5)
    d = d.union(box(KX0-w, KX0-0.2, 14.2-5.9, 14.2+5.9, KH-0.6, KH+0.5))
    for y in (3.5, 24.9):                                          # Nasen: kurzer Steg mit Haken nach aussen
        d = d.union(box(KX0+0.2, KX0+1.8, y-2.7, y+2.7, KH-3.2, KH+0.5)).union(cq.Workplane('XZ', origin=(0, y+2.7, 0)).polyline([(KX0+0.3, KH-3.2), (KX0-0.9, KH-3.2), (KX0-0.9, KH-2.9), (KX0+0.3, KH-1.7)]).close().extrude(5.4))
    for x, y in ((50.0, 1.7), (50.0, EB-1.7)): d = d.union(cylZ(3.0, 13.8, KH+0.5, x=x, y=y))        # halten die Platine unten
    for y in (11.0, 17.4): d = d.union(box(KX1+0.2, KX1+w, y-2.2, y+2.2, KH-1.4, KH+0.5))
    for x, y in KS: d = d.cut(cylZ(SCR, KH-1, KH+5, x=x, y=y))
    return d

# ---------- Passungstest ----------
def passungstest():
    p = box(0, 58, 0, 20, 0, 6.3).edges('|Z').fillet(3)
    p = p.cut(cylZ(SEAT_D, 1.0, 7, x=9.5, y=10)).cut(cylZ(10.2, -1, 3, x=9.5, y=10))
    p = p.cut(cylZ(INS_D, 6.3-INS_T, 7, x=22, y=5.5)).cut(cylZ(5.2, 1.0, 7, x=22, y=14))
    for i, dd in enumerate((4.0, 4.1, 4.2, 4.3)):
        p = p.cut(cylZ(dd, 3.6, 7, x=32+i*6.8, y=5.5))
        for j in range(i+1): p = p.cut(cylZ(1.0, 5.7, 7, x=32+i*6.8-1.8+j*1.2, y=9.6))
    return p.cut(cylZ(8.1, 1.0, 7, x=36, y=15)).cut(cylZ(3.3, -1, 7, x=48, y=15))

X90, X_90, X180 = ((1, 0, 0), 90), ((1, 0, 0), -90), ((1, 0, 0), 180)
# Druckausrichtung: Drehung (Achse, Winkel), damit die gewuenschte Flaeche unten liegt
PRINT = {'Rolle': X_90, 'Achsstift': X90, 'Gleitlager': X90, 'Umlenkrolle': X90, 'Schlitten': X90, 'Gehaeuse': X90, 'Deckel': X_90, 'Sattel': None,
    'Reverse-Huelle': None, 'Reverse-Schnur': X180, 'Huellenhalter': None, 'Rahmen': X90, 'Kappe': X90, 'Topcap-Halter': X180, 'Einhaenger': X180, 'Anker': None, 'Logger-unten': None,
    'Logger-Deckel': X180, 'Mini-unten': None, 'Mini-Deckel': X180, 'Passungstest': None}
def teile():
    return {
        'Rolle': rolle(), 'Achsstift': achsstift(), 'Gleitlager': gleitlager(), 'Umlenkrolle': umlenkrolle(), 'Schlitten': schlitten(),
        'Gehaeuse-Gabel': gehaeuse('gabel'), 'Deckel-Gabel': deckel('gabel'),
        'Gehaeuse-Daempfer': gehaeuse('daempfer'), 'Deckel-Daempfer': deckel('daempfer'),
        'Sattel': sattel(), 'Reverse-Huelle': reverse_huelle(), 'Reverse-Schnur': reverse_schnur(), 'Huellenhalter': huellenhalter(), 'Rahmen': rahmen(), 'Kappe-flach': kappe(9.8, 6.5, 5.5), 'Kappe-hoch': kappe(25.0, 12, 7),
        'Topcap-Halter': topcap_halter(), 'Einhaenger': einhaenger(), 'Anker': anker(),
        'Mini-unten': mini_unten(), 'Mini-Deckel': mini_deckel(), 'Logger-unten': logger_unten(), 'Logger-Deckel': logger_deckel(), 'Passungstest': passungstest(),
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
