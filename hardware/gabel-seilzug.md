# Seilzug-Box für Gabel und Dämpfer

Bebilderte Bauanleitung mit Druckplatten: <https://nisayera.github.io/nisa-suspension/bauen.html>

## Ordner `seilzug/`

- `seilzug.py`: alle Teile parametrisch (CadQuery). `python seilzug.py out` schreibt STEP und STL, richtig herum für den Druck.
- `platten.py out platten`: packt die Teile als 3MF auf 256 × 256 mm.
- `pruef.py`: setzt beide Boxen mit Schrauben, Platine, Gummi und Rohr zusammen und sucht Überschneidungen in mehreren Schlittenstellungen.
- `dyn.c`: Zeitsimulation der Schnur bei harten Schlägen.
- `step/`, `stl/`: fertige Einzelteile.

## Aufbau

Die Hauptschnur liegt auf einer Rille mit 24 mm Durchmesser, die Gummischnur auf 8 mm. Mit der Schnurdicke ergibt das eine Übersetzung von 2,94 : 1 und 76,2 mm Weg je Umdrehung. Der Sensor löst 4096 Schritte je Umdrehung auf, also 0,019 mm.

| | Gabel | Dämpfer |
|---|---|---|
| Schlittenweg | 66 mm | 28 mm |
| nutzbarer Schnurweg | 194 mm | 82 mm |
| Gummi gespannt von / bis | 45 / 111 mm | 44 / 72 mm |
| Außenmaß mit Laschen | 52 × 166 × 27 mm | 52 × 127 × 27 mm |

## Schnurverhalten (gerechnet, nicht gemessen)

Die Schnur kann nur ziehen. Federt die Gabel schneller ein, als das Gummi die Rolle beschleunigt, hängt sie kurz durch, und der Messwert hinkt um diesen Betrag nach. Trägheit der Rolle mit Achsstift laut CAD: 3,5e-7 kg m². Werte für gedruckte Gleitlager (Reibwert 0,18 bis 0,30), Gummizug am Schlitten bei voll eingefederter Gabel:

| Einfedergeschwindigkeit | 3 N | 5 N | 8 N |
|---|---|---|---|
| 4 m/s | 1,3 bis 2,0 mm | 0,7 bis 1,2 mm | 0,4 bis 0,6 mm |
| 6 m/s | 4,5 bis 16 mm | 1,7 bis 3,7 mm | 1,0 bis 1,6 mm |
| 8 m/s | 14 bis 30 mm | 3,5 bis 14 mm | 1,9 bis 3,3 mm |

Daraus folgt: **mindestens 5 N** am eingefederten Ende. Prüfen lässt sich das ohne Waage: Die geschlossene Box muss sich an ihrer eigenen Schnur hochziehen.

## Annahmen, die am Rad noch zu prüfen sind

- Der 32er-Sechskant der Topcap ist mindestens 2 bis 3 mm hoch und frei zugänglich. Die Klemme greift ihn seitlich, eine bestimmte Höhe braucht sie nicht.
- Außendurchmesser am Tauchrohr 40 bis 60 mm, am Ausgleichsbehälter 34 bis 45 mm. Der Sattel liegt mit zwei Leisten auf und passt sich an.
- Schnur 38 bis 49 mm von der Holmmitte entfernt, mit gedrehtem Halter ab 31 mm.
