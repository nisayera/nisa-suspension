# Seilzug-Box für Gabel und Dämpfer

Bebilderte Bauanleitung mit Druckplatten: <https://nisayera.github.io/nisa-suspension/bauen-v1.html>

## Ordner `seilzug/`

- `seilzug.py`: alle Teile parametrisch (CadQuery). `python seilzug.py out` schreibt STEP und STL, richtig herum für den Druck.
- `platten.py out platten`: packt die Teile als 3MF auf 256 × 256 mm.
- `pruef.py`: setzt beide Boxen mit Schrauben, Platine, Gummi und Rohr zusammen und sucht Überschneidungen in mehreren Schlittenstellungen.
- `dyn.c`: Zeitsimulation der Schnur bei harten Schlägen.
- `step/`, `stl/`: fertige Einzelteile.

## Aufbau (Version 2.3)

Die Hauptschnur liegt in einer Gewinderille (Steigung 1 mm) mit 24,25 mm Wickeldurchmesser: 76,2 mm Weg je Umdrehung, 0,019 mm je Sensorschritt. Die Innenschnur wickelt auf 8 mm und läuft um eine Umlenkrolle am Schlitten. Zusammen ergibt das 5,9 : 1 zwischen Hauptschnur und Schlitten. Jede Schnur endet an einem Querstück aus Filament (1,75 × 3 mm), das in einer Tasche der Rolle oder im Schlitz des Stegs sitzt.

Beim Zusammenbau spannt man die Rolle mit einem 4er-Inbus im Achsstift und stellt sie mit einer M3 × 12 fest, die von der Sensorseite durch das Gehäuse in eines der vier Rollenlöcher greift (Radius 8,3 mm). Danach wickelt das Gummi die Hauptschnur selbst auf.

| | Gabel | Dämpfer |
|---|---|---|
| Schlittenweg | 34 mm | 14,5 mm |
| nutzbarer Schnurweg | 200 mm | 85 mm |
| Gummi gespannt von / bis | 39 / 73 mm | 39 / 53,5 mm |
| Außenmaß mit Stegen und Stutzen, ohne Kappe und Sattel | 36 × 138 × 21 mm | 36 × 118 × 21 mm |
| Version 1 zum Vergleich | 52 × 166 × 27 mm | 52 × 127 × 27 mm |

Am Stahlfederdämpfer ersetzen `Reverse-Huelle` und `Reverse-Schnur` das Teleskop des Reverse Travel & Sag Indicator 2.0, dessen Metallplatten bleiben unter der Feder. Die Plattenmaße sind aus einem Produktfoto bestimmt (etwa ±5 %). Ohne den Indikator gibt es `Huellenhalter` und `Anker`.

An der Gabel klemmt der `Topcap-Halter` unter der originalen Luftkappe (Fox 234-04-554). Die Kappe schraubt sich mittig auf das Autoventil und liegt mit dem Rand auf dem 32er-Sechskant, dazwischen liegt die 3,4 mm dicke Platte des Halters. Der Sechskant steckt in einer Tasche und verhindert das Verdrehen. Das Schnurende sitzt im `Einhaenger`: ein kleiner Block mit Zapfen, der ohne Werkzeug in eine offene Kerbe gehängt wird, an der Gabel, am `Reverse-Schnur`-Teil und am `Anker`. So kann das Gummi nach der Fahrt entspannen, und die Schnurlänge bleibt eingestellt.

Am Dämpfer kann die Schnur durch eine Zughülle laufen. Der `Huellenhalter` stützt das eine Ende am Ausgleichsbehälter ab, der Stutzen am Deckel (5,2 mm) das andere.

## Schnurverhalten (gerechnet, nicht gemessen)

Die Schnur kann nur ziehen. Federt das Rad schneller ein, als das Gummi die Rolle beschleunigt, hängt sie kurz durch, und der Messwert hinkt um diesen Betrag nach. Annahmen: Reibwert der Gleitlager 0,18 bis 0,30, Umlenkrolle und Schlitten 12 % Verlust, Zughülle mit einem halben Kreis Biegung 30 % Verlust. Gummikraft am Schlitten im eingefederten Zustand:

| Fall | 6 N | 10 N | 14 N |
|---|---|---|---|
| Gabel, 4 m/s | 1,8 bis 3,3 mm | 0,9 bis 1,0 mm | 0,6 bis 0,7 mm |
| Gabel, 6 m/s | 14 bis 19 mm | 3,1 bis 6,1 mm | 1,5 bis 1,7 mm |
| Dämpfer mit Hülle, 1,6 m/s | 0,4 bis 1,0 mm | 0,2 mm | 0,1 mm |
| Dämpfer mit Hülle, 2,5 m/s | 4,2 bis 7,6 mm | 0,5 bis 2,4 mm | 0,3 mm |

Daraus folgt: etwa **14 N am Schlitten**. An der Hauptschnur sind das rund 2 N, deshalb der 200-Gramm-Test in der Bauanleitung. Die höchste gerechnete Schnurkraft liegt bei gut 40 N. Die Sollbruchstelle ist mit 10 kg angegeben, weil Knoten grob ein Drittel bis die Hälfte der Tragkraft kosten: Übrig bleiben etwa 50 bis 65 N, also mehr als die normale Last und weniger, als die Hauptschnur mit 15 kg an ihren Knoten hält.

Als Gummi passt ein Haushaltsgummi mit 40 mm Durchmesser und etwa 3 × 1 mm Querschnitt, dreimal gelegt: gerechnet 14 N eingefedert, 27 N ganz ausgezogen (Dämpfer 20 N).

`hardware/seilzug/weg.py` fährt das Ein- und Aushängen für jede Kerbe in kleinen Schritten nach und meldet jede Berührung.

## Belastung (gerechnet, nicht gemessen)

Solver von Claudes 3D Builds, gedrucktes PETG, 4 Wände, 25 % Füllung, kurze Last. Ziel war ein Sicherheitsfaktor von mindestens 2.

| Teil | Last | Faktor |
|---|---|---|
| `Topcap-Halter`, 100 % Füllung, mittlere / äußere Kerbe | 60 N Schnurzug | 3,0 / 2,3 |
| `Reverse-Schnur` | 60 N | 3,0 |
| `Reverse-Huelle` | 60 N | 5,4 |
| `Einhaenger` | 60 N | 6,4 |
| `Anker`, oberste Kerbe | 60 N | 3,0 |
| `Rolle`, Knotentasche der Hauptschnur | 60 N | 3,3 |
| Steg im Gehäuse | 20 N | 6,7 |
| `Schlitten`, Achse der Umlenkrolle | 26 N | 2,6 |

Steht das Gummi wochenlang voll gespannt, sinkt der Faktor am Schlitten auf 1,2. Deshalb nach der Fahrt die Schnur aushängen. Ein schlechter Druck kann deutlich unter diesen Werten liegen. Nicht gerechnet: Wärme, Ermüdung und Schrauben.

## Annahmen, die am Rad noch zu prüfen sind

- Topcap der Fox 38, aus Fotos am 32er-Sechskant gemessen: blaue Luftkappe 30,2 mm, Flansch 38,5 mm, Sechskant rund 3,5 mm hoch, Kronenarm steigt ab etwa 30 mm neben der Holmmitte an. Das Ventil steht auf dem Servicefoto mindestens 3 mm über den Sechskant, der Gewindehals der Kappe ist nach dem Foto der sehr ähnlichen 34er-Kappe rund 3 mm lang. Damit bleiben mit Halter mindestens zwei bis drei Umdrehungen. Geprüft wird das mit Platte 0.
- Außendurchmesser am Tauchrohr 44 bis 56 mm, am Ausgleichsbehälter 34 bis 45 mm. Der Sattel liegt mit zwei Leisten auf und passt sich an.
- Schnur 35 bis 42 mm von der Holmmitte entfernt (Tauchrohr 44 bis 56 mm).
- Reibung in der Zughülle bei der tatsächlichen Verlegung.
- Die Setup-Hinweise der Auswertung beruhen auf Richtwerten, nicht auf Fahrten mit diesem Sensor.
