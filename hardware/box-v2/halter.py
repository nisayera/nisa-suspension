#!/usr/bin/env python3
"""Halter V2: Kronenhalter (Gabel), Daempfersattel + Schnurhalter (Daempfer mit Reverse-Platten)."""
from box import *
SITZ_D, SITZ_T, KERBE_B = 5.3, 2.8, 1.6                 # Sitz fuer den Zapfen der Perle (wie V1)

def kerbe(z0, z1, lang):
    """offene Kerbe nach +y fuer die Schnur, Ende rund, Einlauf weit"""
    k = box(-KERBE_B/2, KERBE_B/2, 0, lang, z0, z1).union(cyl(KERBE_B/2, z0, z1))
    return k.union(cq.Workplane('XY', origin=(0, 0, z0)).polyline([(-KERBE_B/2, lang-2.4), (KERBE_B/2, lang-2.4), (KERBE_B/2+1.0, lang-1.0), (KERBE_B/2+1.0, lang+3), (-KERBE_B/2-1.0, lang+3), (-KERBE_B/2-1.0, lang-1.0)]).close().extrude(z1-z0))
def zwoelfkant(af, z0, z1):
    a = cq.Workplane('XY', origin=(0, 0, z0)).polygon(6, 2*af/math.sqrt(3)).extrude(z1-z0)
    return a.union(a.rotate((0, 0, 0), (0, 0, 1), 30))
def tropfen(r0, x1, r1, z0, z1):
    """Huelle aus Kreis r0 im Ursprung und Kreis r1 bei x1"""
    a = math.acos((r0-r1)/x1); c, s = math.cos(a), math.sin(a)
    p = cq.Workplane('XY', origin=(0, 0, z0)).polyline([(r0*c, r0*s), (x1+r1*c, r1*s), (x1+r1*c, -r1*s), (r0*c, -r0*s)]).close().extrude(z1-z0)
    return p.union(cyl(r0, z0, z1)).union(cyl(r1, z0, z1, x1))

# ---------- Gabel ----------
KH_T, KH_P, KH_U = 2.8, 2.6, 4.2                        # Platte unter der Luftkappe, Tiefe der Sechskanttasche, Unterseite Arm
KH_X = 39.3                                             # Schnur: Abstand von der Holmmitte
def kronenhalter(af=32.2):
    """z=0 = Oberseite Sechskant der Fox-Topcap. Die originale Luftkappe klemmt die Platte fest, die Tasche verhindert das Verdrehen.
    x+ zeigt nach aussen zur Schnur, bei x<-8,5 bleibt unten Platz fuer die Krone."""
    ra = 20.6
    k = tropfen(ra, KH_X, 5.4, -KH_P, KH_T).intersect(box(-8.5, 99, -99, 99, -99, 99)).union(cyl(16.8, 0, KH_T))
    k = k.edges('>Z').chamfer(0.6)
    rippe = tropfen(ra, KH_X, 5.4, -KH_U, -KH_P+0.01).intersect(box(24.6, 99, -99, 99, -99, 99))
    k = k.union(rippe.cut(cone(23.9+(KH_U-KH_P)+0.1, 23.8, -KH_U-0.1, -KH_P)))
    k = k.cut(zwoelfkant(af, -9, 0)).cut(cyl(6.5, -1, 9))
    k = k.cut(cyl(SITZ_D/2, KH_T-SITZ_T, 99, KH_X)).cut(cone(SITZ_D/2, SITZ_D/2+0.4, KH_T-0.4, KH_T+0.01, KH_X))
    return k.cut(kerbe(-9, 9, 5.0).translate((KH_X, 0, 0)))

# ---------- Daempfer: direkt an die Reverse-Platten ----------
RV_R = 21.0                                             # Innenradius der Platten (Produktfoto, +-5 %)
RV_FED = 30.5+2.0                                       # Federradius plus Luft
RV_LO = RV_R*1.869                                      # grosses Loch der oberen Platte, Abstand von der Daempferachse
RV_M3, RV_P = RV_LO-2.35, 22.0                          # M3-Loecher: Abstand von der Achse, Abstand zueinander
RV_M5 = RV_R*1.709                                      # M5-Langloch der unteren Platte
DS_Y = -25.0                                            # Auflage an der oberen Platte
Z_DA = Z_SB - RV_FED                                    # Daempferachse in Boxkoordinaten
def daempfersattel():
    """Ersetzt den Sattel: sitzt zwischen den zwei M3-Loechern der oberen Reverse-Platte, Kabel geht durch das grosse Loch.
    M3-Muttern (auch Stopmuttern) stecken seitlich in zwei Fuehrungen, +-1,7 mm verschiebbar."""
    hl = 1.5; zu = Z_SB-hl                                              # Leisten bleiben hinter dem Federkreis
    s = quad(H, ECK, Z_S0-2, Z_T0).union(box(-H, H, DS_Y, 0, Z_S0-2, Z_T0)).intersect(profil(DS_Y, H, H, hl).union(box(-H, H, DS_Y, H, zu+4.8, Z_T0)))
    s = s.union(box(-H, H, DS_Y, -H-0.1, Z_T0-1, 1.6).edges('|Y and >Z').fillet(2.4))
    s = tasche_innen(s, zu+0.9, nase=0.4, dick=0.9)
    zl = Z_DA+RV_M3; e = RV_P/2
    for q in (-1, 1):
        s = s.cut(cq.Workplane('XZ', origin=(q*e, DS_Y+8.6, zl)).slot2D(3.4+3.4, 3.4, 0).extrude(12))
        s = s.cut(box(min(q*(e-3.4-1.7), q*30), max(q*(e-3.4-1.7), q*30), DS_Y+2.0, DS_Y+6.3, zl-2.9, zl+2.9))
        s = s.cut(box(min(q*5.9, q*30), max(q*5.9, q*30), DS_Y+6.0, -H, Z_T0, zl+2.9))      # sonst bliebe hier eine 0,1 mm duenne Haut
    s = s.cut(box(-3.4, 3.4, DS_Y-1, -H+0.5, -6.4, 9)).cut(box(-2.3, 2.3, -H-1, -H+2, Z_T0-3.9, 9))
    return s
SU_X = 9.9                                              # Schnur: so weit ausserhalb der M5-Schraube
def schnurhalter():
    """Untere Reverse-Platte liegt bei z=0, M5 kommt von unten. x+ zeigt weg von der Feder. Die Perle haengt von unten im Sitz,
    zum Aushaengen 3 mm nach unten ziehen und nach aussen schwenken."""
    p = box(-4.0, 6.0, -6.5, 6.5, 0, 15.0).edges('|Z and >X').fillet(3.0).edges('|Z and <X').fillet(1.5).edges('>Z').chamfer(0.8)
    a = tropfen(6.5, SU_X, 5.2, 0, 6.5).intersect(box(-4.0, 99, -99, 99, -1, 99))
    a = a.union(cq.Workplane('XZ', origin=(0, 3.0, 0)).polyline([(5, 6), (12.0, 6), (5.5, 13.5), (5, 13.5)]).close().extrude(6.0))
    k = p.union(a)
    k = k.cut(cyl(2.2, -1, 14.0)).cut(cone(2.8, 2.2, -0.01, 0.7))
    k = k.cut(cyl(SITZ_D/2, -1, SITZ_T, SU_X)).cut(cone(SITZ_D/2+0.4, SITZ_D/2, -0.01, 0.4, SU_X))
    return k.cut(kerbe(-9, 99, 8.0).rotate((0, 0, 0), (0, 0, 1), -90).translate((SU_X, 0, 0)))
HALTER = {'Kronenhalter': kronenhalter, 'Daempfersattel': daempfersattel, 'Schnurhalter': schnurhalter}
