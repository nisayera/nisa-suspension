#!/usr/bin/env python3
"""Seilzug-Sensorbox V2 (CadQuery, parametrisch).
Achsen im Zusammenbau: z = Drehachse (z- = Rohr/Sensorseite, z+ = aussen/Deckel), y = Schnurrichtung (Schnur geht nach +y raus), x = quer.
z = 0 ist der Boden der Rollenkammer. Aufruf: python box.py <ausgabeordner>"""
import cadquery as cq, math, sys, os

# ---------- Kaufteile ----------
LAG_D, LAG_d, LAG_B = 12.0, 8.0, 3.5          # MR128ZZ
MAG_D, MAG_T = 3.9, 2.5                       # Magnet, diametral
PCB, PCB_T, PITCH, CHIP_H = 23.5, 1.6, 15.9, 1.75
INS_D, INS_T = 4.0, 5.8                       # Gewindeeinsatz M3
SCR, SCR_G = 3.4, 3.2
HUELLE_D = 5.2                                # Buchse fuer Bremszughuelle 5 mm

# ---------- Rolle ----------
SCHNUR = 0.25
D_MAIN, STEIG, RILLE = 24.0, 0.8, 0.35        # Wickeldurchmesser wie V1: 76,2 mm je Umdrehung
RA = D_MAIN/2 + SCHNUR/2 - 0.177 + RILLE      # Aussenradius der Rille, Schnurmitte liegt auf 12,125 mm
R_FL = 13.2                                   # Bordscheiben
Z_R0 = 0.4                                    # Unterseite Rotor
UMD = 4.0                                     # Laenge der Rille in Umdrehungen (305 mm Schnur, nutzbar 290)
Z_N0 = 1.35                                   # Mitte der ersten Windung (Knoten)
Z_N1 = Z_N0 + UMD*STEIG                       # Mitte der letzten Windung
Z_FO = Z_N1 + 0.35                            # Beginn der oberen Bordscheibe (45 Grad)
R_FO = 12.7                                   # obere Bordscheibe: klein und tief, darueber liegt der stehende Schutzring
Z_R1 = 5.4                 # Oberseite der oberen Bordscheibe
Z_SCH = (Z_N0+Z_N1)/2                         # Hoehe des Schnuraustritts
X_SCH = 12.125

# ---------- Lager / Zapfen ----------
SITZ = 12.1                                   # Bohrung im Rotor fuer MR128
ZAPFEN = 7.9
Z_LAG = 3.4                                   # Anfang des ersten Lagers
Z_LAGE = Z_LAG + 2*LAG_B

# ---------- Feder ----------
FEDER_B = 12.9                                # Kammerhoehe minus 0,6 (Maßband 13 mm: Feder 10,4 bis 13 breit)
R_KERN = 8.5                                  # Federkern am Rotor (gross = weniger Biegewechsel)
R_TOPF, TOPF_W = 16.0, 1.4                    # Federtopf innen, Wand

# ---------- Gehaeuse ----------
H = 18.5; ECK = 5.5                           # halbe Kantenlaenge, Eckradius
BODEN, BODEN_M = 1.0, 0.6                     # Boden, in der Mitte duenner (Magnet -> Chip)
Z_T0 = -BODEN                                 # Trennebene Sattel / Gehaeuse
Z_RING = 6.2                                  # Oberkante Innenring = Auflage der Feder
Z_G = Z_SCH + 1.65                            # Auflage Deckel (liegt tiefer, Deckel greift ueber den Innenring)
R_KAMMER = R_FL + 0.55
S = 14.5                                      # Schraubenecken (+-S, +-S)
R_FLA = 18.5                                  # Deckelrand
FLA_H = 0.9
R_AUS = R_TOPF + TOPF_W                       # Aussenradius Federtopf
R_RING = R_TOPF - 0.2                         # Innenring zentriert den Deckel
Z_KEG = Z_G + FLA_H                           # Beginn 45-Grad-Kegel
R_KOPF = S*math.sqrt(2) - 2.75                 # so weit reicht der Schraubenkopf nach innen (0,3 mm Luft zum Topf)
Z_KOPF = Z_KEG + (R_FLA - R_KOPF)             # Unterseite Schraubenkopf
ECKEN = [(-S, S), (-S, -S), (S, -S)]          # (S,S) gehoert dem Schnuraustritt
BU_Y0, BU_Y1 = 16.0, 22.0                     # Buchse fuer die Zughuelle

# ---------- Sattel ----------
Z_CHIP = Z_T0 - 0.35                          # Oberseite Chip (hoechstens)
Z_P1 = Z_CHIP - CHIP_H; Z_P0 = Z_P1 - PCB_T   # Platine oben / unten
Z_TB = Z_P0 - 2.2                             # Taschenboden (Platz fuer Kabel)
Z_SB = Z_TB - 1.2                             # Unterseite Platte
LEI, LEI_H, LEI_B = 10.0, 3.2, 3.4            # Auflageleisten: innen, Hoehe, Breite unten
Z_S0 = Z_SB - LEI_H
TASCHE = PCB/2 + 0.15
LASCHE, LAS_B, LAS_T = 9.0, 13.4, 3.0         # Laschen fuer die Kabelbinder: Laenge, halbe Breite, Dicke

def cyl(r, z0, z1, x=0, y=0): return cq.Workplane('XY', origin=(x, y, z0)).circle(r).extrude(z1-z0)
def cone(r0, r1, z0, z1, x=0, y=0): return cq.Workplane(obj=cq.Solid.makeCone(r0, r1, z1-z0, cq.Vector(x, y, z0), cq.Vector(0, 0, 1)))
def box(x0, x1, y0, y1, z0, z1): return cq.Workplane('XY').box(x1-x0, y1-y0, z1-z0, centered=False).translate((x0, y0, z0))
def cylY(r, y0, y1, x=0, z=0): return cq.Workplane(obj=cq.Solid.makeCylinder(r, y1-y0, cq.Vector(x, y0, z), cq.Vector(0, 1, 0)))
def coneY(r0, r1, y0, y1, x=0, z=0): return cq.Workplane(obj=cq.Solid.makeCone(r0, r1, y1-y0, cq.Vector(x, y0, z), cq.Vector(0, 1, 0)))
def quad(h, r, z0, z1): return cq.Workplane('XY', origin=(0, 0, z0)).rect(2*h, 2*h).extrude(z1-z0).edges('|Z').fillet(r)
def drehz(w, a): return w.rotate((0, 0, 0), (0, 0, 1), a)

def z_innen(b=FEDER_B): return Z_RING + b + 0.7          # Innenseite Deckel
DECKEL_T = 2.4                                        # FE: bei 1,4 mm gibt der Zapfen zu stark nach
def z_oben(b=FEDER_B): return z_innen(b) + DECKEL_T
def z_kern(b=FEDER_B): return z_innen(b) - 0.4
W_HAKEN = 0.0                                         # Winkel des Schlitzes fuer das innere Federende

# ---------- Rotor ----------
W_KNOTEN = -16.0                                      # Winkel des Knotenlochs vor dem Rillenanfang
KRANZ = 0.95; KERN_W = 1.1
def rille(z0):
    """Kranz mit eingeschnittener Gewinderille, getrennt gerechnet (schont den Speicher)"""
    ring = cyl(RA, Z_R0+0.1, Z_R1-0.1).cut(cyl(RA-KRANZ, 0, 9))
    t = RILLE; pfad = cq.Workplane(obj=cq.Wire.makeHelix(STEIG, (UMD-W_KNOTEN/360)*STEIG, RA, cq.Vector(0, 0, 0), cq.Vector(0, 0, 1)))
    v = cq.Workplane('XZ', origin=(0, 0, 0)).polyline([(RA-t, 0), (RA+0.25, t+0.25), (RA+0.25, -t-0.25)]).close().sweep(pfad, isFrenet=True)
    return ring.cut(drehz(v, W_KNOTEN).translate((0, 0, z0+W_KNOTEN/360*STEIG)))      # Rille beginnt schon am Knotenloch
def rotor(b=FEDER_B, gewinde=True):
    zk = z_kern(b); ri = RA-KRANZ
    r = cyl(R_FL, Z_R0, Z_R0+0.6).edges('<Z').chamfer(0.25).union(cone(RA-0.3, R_FO, Z_FO-0.3, Z_FO+R_FO-RA)).union(cyl(R_FO, Z_FO+R_FO-RA, Z_R1)).union(cyl(RA-KRANZ+0.2, Z_R0, Z_R1))
    r = r.union(cyl(R_KERN, Z_R1-0.5, zk))
    # leicht machen: ringfoermiger Hohlraum zwischen Nabe und Kranz, Decke traegt sich selbst (Bruecke 3,7 mm)
    rn = SITZ/2+1.3; zd = Z_R1-0.8; m = (ri+rn)/2                    # Hohlraum mit 45-Grad-Dach
    hohl = cq.Workplane('XZ').polyline([(rn, Z_R0+0.6), (ri, Z_R0+0.6), (ri, zd-(ri-m)), (m, zd), (rn, zd-(m-rn))]).close().revolve(360, (0, 0, 0), (0, 1, 0))
    r = r.cut(hohl)
    r = r.union(rille(Z_N0) if gewinde else cyl(RA, Z_R0+0.1, Z_R1-0.1).cut(cyl(ri, 0, 9)))
    # Lager, Magnet, Loecher zum Ausdruecken der Lager
    r = r.cut(cyl(SITZ/2, Z_LAG, zk+1)).cut(cyl(5.65, Z_LAG-0.3, Z_LAG+1))
    r = r.cut(cyl(R_KERN-KERN_W, Z_LAGE+1.4, zk+1)).cut(cone(SITZ/2, R_KERN-KERN_W, Z_LAGE+0.25, Z_LAGE+1.41))      # hinter den Lagern duennwandig: leicht, Lager fallen bis zum Sitz
    # Schlitz fuer das innere Federende, 35 Grad schraeg, oben offen
    sl = box(-0.5, 0.5, -3.2, 4.0, Z_LAGE+0.4, zk+1).rotate((0, 0, 0), (0, 0, 1), -55).translate((R_KERN-0.6, 0, 0))
    r = r.cut(drehz(sl, W_HAKEN))
    r = r.cut(cyl(MAG_D/2+0.15, Z_R0-1, Z_R0+MAG_T-0.5)).cut(cone(MAG_D/2+0.4, MAG_D/2+0.15, Z_R0-0.01, Z_R0+0.25))
    for a in (60, 180, 300): r = r.cut(cyl(0.8, 0, Z_LAG+1, 5.5*math.cos(math.radians(a)), 5.5*math.sin(math.radians(a))))
    # Knoten: Querstueck (Filament 1,75 x 4) kommt von unten in den Hohlraum, die Schnur geht durch ein Loch im Kranz nach aussen
    k = box(ri-2.3, ri-0.05, -2.6, 2.6, 0, Z_R0+1.0).union(cq.Workplane(obj=cq.Solid.makeCylinder(0.55, 4, cq.Vector(ri-1, 0, Z_N0+0.25), cq.Vector(1, 0, 0))))
    k = k.union(cq.Workplane(obj=cq.Solid.makeCone(0.5, 1.1, 0.5, cq.Vector(RA-0.5, 0, Z_N0+0.25), cq.Vector(1, 0, 0))))
    r = r.cut(drehz(k, W_KNOTEN))
    # Rille bis zum Loch verlaengern
    return r

# ---------- Schutzring ----------
RING_O = Z_RING + 0.4                                 # Oberseite = neue Auflage der Feder
def schutzring():
    """Steht still auf dem Innenring des Gehaeuses und trennt die Feder von der drehenden Rolle.
    Rand 0,4 dick auf dem Gehaeuse, Koerper haengt in die Kammer, Schuerze aussen um die Bordscheibe."""
    s = cyl(R_RING-0.15, Z_RING, RING_O).union(cyl(R_KAMMER-0.15, RING_O-0.8, RING_O))
    s = s.union(cyl(R_KAMMER-0.15, 5.0, RING_O-0.5).cut(cyl(R_FO+0.35, 0, 99)))
    return s.cut(cyl(R_KERN+0.35, 0, 99))

# ---------- Gehaeuse ----------
def gehaeuse():
    saeulen = quad(H, ECK, Z_G-0.1, Z_KEG+0.3).cut(cyl(R_FLA+0.1, 0, 99)).edges('>Z').chamfer(0.5)
    for q in (box(-9.5, 9.5, -99, 99, 0, 99), box(-99, 99, -9.5, 9.5, 0, 99)): saeulen = saeulen.cut(q)
    g = quad(H, ECK, Z_T0, Z_G).edges('<Z').chamfer(0.4).union(saeulen).union(cyl(R_RING, Z_T0+1, Z_RING))
    g = g.cut(cyl(R_KAMMER, 0, 99)).cut(cyl(4.6, BODEN_M-BODEN, 1)).cut(cone(R_KAMMER, R_KAMMER+0.2, Z_RING-0.2, Z_RING+0.01))
    # Schnuraustritt: Buchse fuer ein Stueck Bremszughuelle
    rb = HUELLE_D/2+1.2
    st = cylY(rb, 14, BU_Y1, x=X_SCH, z=Z_SCH).union(box(X_SCH-rb, X_SCH+rb, 14, BU_Y1, Z_T0, Z_SCH)).edges('>Y').chamfer(0.6)
    g = g.union(st.intersect(box(-99, 99, -99, 99, Z_T0, 99)).cut(cyl(R_FLA+0.1, Z_G, 99)))
    g = g.cut(cylY(HUELLE_D/2, BU_Y0, 99, x=X_SCH, z=Z_SCH)).cut(coneY(HUELLE_D/2, HUELLE_D/2+0.5, BU_Y1-0.5, BU_Y1+0.01, x=X_SCH, z=Z_SCH))
    g = g.cut(coneY(1.6, 1.0, 4.0, BU_Y0-0.5, x=X_SCH, z=Z_SCH)).cut(coneY(1.0, 1.5, BU_Y0-0.5, BU_Y0+0.01, x=X_SCH, z=Z_SCH))
    for x, y in ECKEN: g = g.cut(cyl(SCR_G/2, -9, 99, x, y))
    g = g.cut(box(-1.2, 1.2, -H-1, -10, 0, 1.6))                 # Wasserablauf unten
    return g

# ---------- Federdeckel ----------
def spiralgravur(z, tiefe, breite=0.9, r0=3.2, r1=12.6, n=2.25, w0=90):
    """Spirale auf dem Deckel, zeigt mit Pfeil in Aufziehrichtung (im Uhrzeigersinn von aussen)"""
    N = int(n*40)+1; mitte = []
    for i in range(N):
        a = math.radians(w0) - 2*math.pi*n*i/(N-1); r = r0+(r1-r0)*i/(N-1); mitte.append((r, a))
    p = [((r+breite/2)*math.cos(a), (r+breite/2)*math.sin(a)) for r, a in mitte]; q = [((r-breite/2)*math.cos(a), (r-breite/2)*math.sin(a)) for r, a in mitte][::-1]
    w = cq.Workplane('XY', origin=(0, 0, z-tiefe)).polyline(p+q).close().extrude(tiefe+1)
    r, a = mitte[-1]; t = a - math.pi/2; c, s = math.cos(a), math.sin(a); tx, ty = math.cos(t), math.sin(t)
    pf = [(r*c+2.1*c, r*s+2.1*s), (r*c-2.1*c, r*s-2.1*s), (r*c+3.4*tx, r*s+3.4*ty)]
    return w.union(cq.Workplane('XY', origin=(0, 0, z-tiefe)).polyline(pf).close().extrude(tiefe+1))
Z_BUND = Z_KOPF + 3.4                                 # darunter laufen die Schraubenkoepfe um, darueber ist der Deckel dicker
W_SPALT = 45.0                                        # Lage des Federschlitzes
def deckel(b=FEDER_B, gravur=True):
    """Federtopf, Zapfen und Drehknopf in einem. Das Federband laeuft durch den schraegen Schlitz in der Wand hinein,
    sein umgefalztes Ende bleibt aussen in der Mulde haengen. Eine Wickelhilfe ist nicht noetig."""
    zi, zo = z_innen(b), z_oben(b); rb = R_FLA
    d = cyl(R_FLA, Z_G, Z_KEG).union(cone(R_FLA, R_AUS, Z_KEG, Z_KEG+R_FLA-R_AUS)).union(cyl(R_AUS, Z_G, zo)).union(cyl(rb, Z_BUND, zo)).faces('>Z').edges().chamfer(1.0)
    d = d.cut(cyl(R_TOPF, Z_G-1, zi)).cut(cone(R_TOPF+0.4, R_TOPF, Z_G-0.01, Z_G+0.4))
    d = d.union(cyl(4.5, Z_LAGE, zi+0.2)).union(cone(4.5, 5.3, Z_LAGE+0.8, Z_LAGE+1.6)).union(cyl(5.3, Z_LAGE+1.6, zi+0.2)).union(cone(5.3, 7.3, zi-2.0, zi)).union(cyl(ZAPFEN/2, Z_LAG+0.2, zi))      # Schulter hoechstens 9,0 mm (NSK, MR128ZZ)
    d = d.faces('<Z').edges().chamfer(0.5)
    for a in (90, 210, 330): d = d.union(drehz(cq.Workplane('XY', origin=(ZAPFEN/2-0.15, 0, Z_LAG+0.8)).circle(0.27).extrude(Z_LAGE-Z_LAG-0.8), a))      # drei Quetschrippen halten die Lager
    for i in range(30):
        a = 360*(i+.5)/30
        if abs((a-W_SPALT-7+180) % 360-180) < 17: continue           # glatte Stelle mit der Mulde fuer das Federende
        d = d.cut(cyl(1.3, Z_BUND-0.1, 99, (rb+0.7)*math.cos(math.radians(a)), (rb+0.7)*math.sin(math.radians(a))))
    # Schlitz: aussen bei W_SPALT, nach innen in Wickelrichtung (+) geneigt, 1,2 breit
    sl = box(-0.6, 0.6, -6, 6, Z_RING, zi).rotate((0, 0, 0), (0, 0, 1), 50).translate((R_TOPF+0.7, 0, 0))
    ring = cyl(rb+1, Z_RING, zi).cut(cyl(R_TOPF-0.8, 0, 99))
    d = d.cut(drehz(sl.intersect(ring).intersect(box(R_TOPF-2.5, 30, -6, 6, 0, 99)), W_SPALT))
    p = lambda ra, a: (ra*math.cos(math.radians(a)), ra*math.sin(math.radians(a)))
    mu = cq.Workplane('XY', origin=(0, 0, Z_BUND+0.6)).polyline([p(R_AUS-0.05, a) for a in range(-6, 21, 2)]+[p(rb+1, a) for a in range(22, -9, -2)]).close().extrude(zi-Z_BUND-0.6)
    d = d.cut(drehz(mu, W_SPALT))
    if gravur: d = d.cut(spiralgravur(zo, 0.4, r0=9.6, r1=14.2, n=0.82, w0=200))
    return d

# ---------- Sattel ----------
def profil(y0, y1, b, hl=None):
    """Auflage am Rohr: Trapezrinne zwischen zwei Leisten, aussen 45 Grad bis zur halben Breite b"""
    hl = hl or LEI_H; zu = Z_SB-hl; u = min(LEI+LEI_B, b); zt = max(Z_SB+1.0, zu+(b-u)+0.3)
    pts = [(-u, zu), (-LEI, zu), (-LEI+hl, Z_SB), (LEI-hl, Z_SB), (LEI, zu), (u, zu), (b, zu+(b-u)), (b, zt), (-b, zt), (-b, zu+(b-u))]
    pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i-1]]
    return cq.Workplane('XZ', origin=(0, y1, 0)).polyline(pts).close().extrude(y1-y0)
def tasche_innen(s, zt, nase=0.4, dick=0.9):
    """Platinentasche, Zapfen, Federzungen, Einsaetze, Kabelrinne (gleich fuer beide Saettel). zt = Fuss der Zungen"""
    s = s.cut(box(-TASCHE, TASCHE, -TASCHE, TASCHE, Z_TB, 9))
    for x in (-1, 1):
        for y in (-1, 1):
            s = s.union(cyl(2.9, Z_TB-0.1, Z_P0, x*PITCH/2, y*PITCH/2)).union(cone(1.62, 1.35, Z_P0, Z_P1+0.6, x*PITCH/2, y*PITCH/2))
    for q in (-1, 1):
        n = box(min(q*TASCHE, q*(TASCHE+dick+1.0)), max(q*TASCHE, q*(TASCHE+dick+1.0)), -4.2, 4.2, zt+0.4, 9)
        zu = box(min(q*TASCHE, q*(TASCHE+dick)), max(q*TASCHE, q*(TASCHE+dick)), -3.2, 3.2, zt, Z_P1+1.5)
        na = cq.Workplane('XZ', origin=(0, 3.2, 0)).polyline([(q*(TASCHE+0.1), Z_P1+0.05), (q*(TASCHE-nase), Z_P1+0.15), (q*(TASCHE-nase), Z_P1+0.45), (q*(TASCHE+0.1), Z_P1+1.5)]).close().extrude(6.4)
        s = s.cut(n).union(zu).union(na)
    for x, y in ECKEN: s = s.cut(cyl(INS_D/2, Z_T0-INS_T, 9, x, y)).cut(cone(INS_D/2, INS_D/2+0.4, Z_T0-0.4, Z_T0+0.01, x, y))
    s = s.cut(box(-2.3, 2.3, -H-9, -TASCHE+1, Z_T0-3.9, 9))
    for yy in (-16.4, -14.2):
        for q in (-1, 1): s = s.union(cq.Workplane('XY', origin=(0, 0, Z_T0-3.9)).polyline([(q*2.35, yy-0.7), (q*1.7, yy), (q*2.35, yy+0.7)]).close().extrude(3.9))
    return s
def sattel():
    L = H + LASCHE
    k = quad(H, ECK, Z_S0-1, Z_T0)
    s = k.intersect(profil(-H, H, H).union(box(-H, H, -H, H, Z_S0+4.7, Z_T0)))
    la = box(-LAS_B, LAS_B, -L, L, Z_S0-1, Z_SB+LAS_T).edges('|Z').fillet(5).intersect(profil(-L, L, LAS_B).union(box(-LAS_B, LAS_B, -L, L, Z_SB+0.5, 9)))
    for q in (-1, 1): la = la.cut(box(-99, 99, min(q*(H+1.4), q*(H+7.0)), max(q*(H+1.4), q*(H+7.0)), Z_SB+LAS_T-1.2, 9))      # Rinne fuer Kabelbinder bis 5,5 mm
    s = s.union(la)
    return tasche_innen(s, Z_S0+1.0)

# ---------- Schnurperle ----------
def perle():
    """Zapfen 4,8 mm passt in die Sitze von V1 und V2. Querstueck (Filament 1,75 x 5) liegt im Schlitz."""
    p = cyl(4.4, 0, 6.2).faces('>Z').edges().chamfer(1.0).faces('<Z').edges().chamfer(0.4).union(cyl(2.4, -2.6, 0.1)).faces('<Z').edges().chamfer(0.5)
    p = p.cut(cyl(0.7, -5, 9)).cut(cone(1.2, 0.7, -2.61, -2.1)).cut(box(-2.8, 2.8, -1.05, 1.05, 3.4, 9))
    for i in range(10):
        a = 2*math.pi*(i+.5)/10; p = p.cut(cyl(0.8, 0.9, 9, 4.8*math.cos(a), 4.8*math.sin(a)))
    return p

TEILE = {'Rotor': rotor, 'Schutzring': schutzring, 'Gehaeuse': gehaeuse, 'Federdeckel': deckel, 'Sattel': sattel, 'Perle': perle}
def druck(n, w):
    """Drucklage: Unterseite auf z=0"""
    if n in ('Federdeckel', 'Schutzring'): w = w.rotate((0, 0, 0), (1, 0, 0), 180)
    if n == 'Perle': w = w.rotate((0, 0, 0), (1, 0, 0), 180)
    bb = w.val().BoundingBox(); return w.translate((0, 0, -bb.zmin))
