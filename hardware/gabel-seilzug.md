# Seilzug-Box für Gabel und Dämpfer

Bebilderte Bauanleitung mit Druckplatten: <https://nisayera.github.io/nisa-suspension/bauen.html>

## Ordner `seilzug/`

- `seilzug.py`: alle Teile parametrisch (CadQuery). `python seilzug.py out` schreibt STEP und STL, richtig herum für den Druck.
- `platten.py out platten`: packt die Teile als 3MF auf 256 × 256 mm.
- `pruef.py`: setzt beide Boxen mit Schrauben, Platine, Gummi und Rohr zusammen und sucht Überschneidungen in mehreren Schlittenstellungen.
- `dyn.c`: Zeitsimulation der Schnur bei harten Schlägen.
- `step/`, `stl/`: fertige Einzelteile.

## Aufbau (Version 2)

Die Hauptschnur liegt in einer Gewinderille (Steigung 1 mm) mit 24,25 mm Wickeldurchmesser: 76,2 mm Weg je Umdrehung, 0,019 mm je Sensorschritt. Die Innenschnur wickelt auf 8 mm und läuft um eine Umlenkrolle am Schlitten. Zusammen ergibt das 5,9 : 1 zwischen Hauptschnur und Schlitten.

| | Gabel | Dämpfer |
|---|---|---|
| Schlittenweg | 34 mm | 14,5 mm |
| nutzbarer Schnurweg | 200 mm | 85 mm |
| Gummi gespannt von / bis | 40 / 74 mm | 40 / 54,5 mm |
| Außenmaß mit Stegen und Stutzen, ohne Kappe und Sattel | 36 × 138 × 21 mm | 36 × 118 × 21 mm |
| Version 1 zum Vergleich | 52 × 166 × 27 mm | 52 × 127 × 27 mm |

Am Stahlfederdämpfer ersetzen `Reverse-Huelle` und `Reverse-Schnur` das Teleskop des Reverse Travel & Sag Indicator 2.0, dessen Metallplatten bleiben unter der Feder. Die Plattenmaße sind aus einem Produktfoto bestimmt (etwa ±5 %). Ohne den Indikator gibt es `Huellenhalter`, `Anker` und `Schnurhalter`.

Am Dämpfer kann die Schnur durch eine Zughülle laufen. Der `Huellenhalter` stützt das eine Ende am Ausgleichsbehälter ab, der Stutzen am Deckel (5,2 mm) das andere.

## Schnurverhalten (gerechnet, nicht gemessen)

Die Schnur kann nur ziehen. Federt das Rad schneller ein, als das Gummi die Rolle beschleunigt, hängt sie kurz durch, und der Messwert hinkt um diesen Betrag nach. Annahmen: Reibwert der Gleitlager 0,18 bis 0,30, Umlenkrolle und Schlitten 12 % Verlust, Zughülle mit einem halben Kreis Biegung 30 % Verlust. Gummikraft am Schlitten im eingefederten Zustand:

| Fall | 6 N | 10 N | 14 N |
|---|---|---|---|
| Gabel, 4 m/s | 1,8 bis 3,3 mm | 0,9 bis 1,0 mm | 0,6 bis 0,7 mm |
| Gabel, 6 m/s | 14 bis 19 mm | 3,1 bis 6,1 mm | 1,5 bis 1,7 mm |
| Dämpfer mit Hülle, 1,6 m/s | 0,4 bis 1,0 mm | 0,2 mm | 0,1 mm |
| Dämpfer mit Hülle, 2,5 m/s | 4,2 bis 7,6 mm | 0,5 bis 2,4 mm | 0,3 mm |

Daraus folgt: etwa **14 N am Schlitten**. An der Hauptschnur sind das rund 2 N, deshalb der 200-Gramm-Test in der Bauanleitung. Die höchste gerechnete Schnurkraft liegt bei gut 40 N, die Sollbruchstelle mit 6 kg darüber.

## Belastung mit 60 N Schnurzug (gerechnet, nicht gemessen)

Solver von Claudes 3D Builds, gedrucktes PETG, 4 Wände, 25 % Füllung, kurze Last. Ziel war ein Sicherheitsfaktor von mindestens 2.

| Teil | Faktor |
|---|---|
| Topcap-Klemme, 12 mm hoch, mit Kabelbinder um die Krone | 2,6 |
| `Reverse-Schnur` | 3,7 |
| `Reverse-Huelle` | 5,4 |

Die erste Klemme (6 mm hoch, ohne Kabelbinder) kam nur auf 0,35. Ein schlechter Druck kann deutlich unter diesen Werten liegen. Nicht gerechnet: Dauerlast, Wärme, Ermüdung, Schrauben und die übrigen Teile.

## Annahmen, die am Rad noch zu prüfen sind

- Der 32er-Sechskant der Topcap ist mindestens 2 bis 3 mm hoch und frei zugänglich. Die Klemme greift ihn seitlich, eine bestimmte Höhe braucht sie nicht.
- Außendurchmesser am Tauchrohr 44 bis 56 mm, am Ausgleichsbehälter 34 bis 45 mm. Der Sattel liegt mit zwei Leisten auf und passt sich an.
- Schnur 35 bis 42 mm von der Holmmitte entfernt (Tauchrohr 44 bis 56 mm).
- Reibung in der Zughülle bei der tatsächlichen Verlegung.
- Die Setup-Hinweise der Auswertung beruhen auf Richtwerten, nicht auf Fahrten mit diesem Sensor.
