# Box V2

Parametrisches Modell in CadQuery. Aufbau, Einkaufsliste und Druckplatten: [3D-Seite](https://nisayera.github.io/nisa-suspension/v2/).

![Zerlegte Box](../../docs/img/v2-explosion.webp)

| Datei | Inhalt |
|---|---|
| `box.py` | Sattel, Gehäuse, Rotor, Schutzring, Federdeckel, Perle. Alle Maße stehen oben in der Datei |
| `halter.py` | Kronenhalter, Dämpfersattel und Schnurhalter für die Reverse-Platten |
| `lehre.py` | Federlehre zum Zuschneiden und Biegen der Federenden |
| `gruppe.py`, `gabel.py`, `daempfer.py` | Box mit Kaufteilen, an der Gabel, am Dämpfer |
| `pruef.py`, `pruef_gabel.py`, `druckbar.py` | Kollisionen und Abstände, schwebende Stellen beim Drucken |
| `export.py`, `platten.py`, `web3d.py` | STEP und STL, 3MF-Platten, Modelle der 3D-Seite |

```
pip install cadquery trimesh shapely networkx
python export.py          # step/ und stl/ neu
python platten.py         # ../../web/druck/V2-*.3mf
python pruef.py           # erlaubt: 2 Treffer, das sind die Quetschrippen an den Lagern
```

**Schutzring.** Seit dem 28. Dezember 2026 steht zwischen Rotor und Feder ein Ring, der sich nicht mitdreht. Vorher lag die Feder auf dem Rotor und konnte klemmen. Dafür ist die obere Bordscheibe des Rotors kleiner und flacher, alle anderen Teile sind gleich geblieben. Alter Rotor und neuer Ring passen **nicht** zusammen, druck beide neu.

**Feder.** `FEDER_B` ist die größte Federbreite. 12,9 passt zu Maßbändern mit 13 mm, 9,9 zu 10 mm. Andere Breiten: Wert ändern, dann `rotor(b)`, `deckel(b)` und `federlehre(b)` exportieren.

**Kennwerte.** 76,2 mm Schnur je Umdrehung, 4 Umdrehungen Rille, 290 mm nutzbar, 1,4 mm Abstand vom Magneten zum Chip, 0,6 mm Wand dazwischen.

**Festigkeit.** Gerechnet mit 50 N an der Schnur, PETG mit 100 % Füllung: Zapfen am Deckel 2,0-fach, Kronenhalter 1,8-fach, Dämpfersattel 1,9-fach. Geschätzt, nicht gemessen. Ein schlechter Druck hält deutlich weniger.
