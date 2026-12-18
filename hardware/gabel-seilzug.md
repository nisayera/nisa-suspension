# Gabelsensor: Seilzug-Box (Entwurf)

Stand: Entwurf vor dem Bau in SolidCraft. Maße der Fox 38 fehlen noch (siehe unten).

## Prinzip

- Oben: **Ausleger auf der Luft-Topcap** (linker Holm). Er sitzt mit einer Sechskant-Tasche auf dem 32er-Sechskant und wird von der normalen Ventilkappe gehalten. Am äußeren Ende sitzt die Öse für die Hauptschnur.
- Unten: **Box am Casting**, mit zwei Schellen um das Tauchrohr.
- In der Box: **Stufenrolle** auf zwei Kugellagern 688ZZ. Die Hauptschnur liegt auf der großen Rille (24 mm), die Federschnur auf der kleinen (8 mm). Übersetzung 3 : 1.
- Die Federschnur zieht einen **Schlitten**, eine **Zugfeder** zieht den Schlitten nach unten und hält beide Schnüre gespannt.
- **Messung:** Magnet (diametral, Ø 4 mm) mittig im gedruckten Achszapfen der Rolle, AS5600 außen an der Gehäusewand davor, Abstand 1 bis 1,5 mm. Firmware und Webseite brauchen keine Änderung: mehrere Umdrehungen werden mitgezählt.

## Parameter

| Name | Wert | Bedeutung |
|---|---|---|
| `D_main` | 24 mm | Rillendurchmesser Hauptschnur (Umfang 75,4 mm) |
| `D_spring` | 8 mm | Rillendurchmesser Federschnur |
| `travel` | 180 mm | maximaler Federweg (Fox 38) |
| `slide` | travel · D_spring / D_main = 60 mm | Weg des Schlittens |
| `bearing` | 688ZZ, 8 × 16 × 5 mm | zwei Stück, Sitze 16,05 mm |
| `axle_d` | 8 mm | gedruckte Achszapfen der Rolle (keine Stahlachse, Stahl verfälscht das Magnetfeld) |
| `mag_d` × `mag_h` | 4,3 × 2,6 mm Tasche | für den mitgelieferten AS5600-Magneten |
| `pcb_pitch` | 15,9 mm | Lochabstand des AS5600-Boards |
| `insert` | M3-Gewindeeinsatz, Loch 4,0 mm | Gehäusehälften |
| Box außen | ca. 34 × 140 × 32 mm | wird an die Fox-38-Maße angepasst |
| `hex` | 32 mm SW, Tasche 32,3 mm | Topcap |
| `plate` | 1,5 mm | Dicke unter der Ventilkappe |
| `arm_t` | 5 mm | Dicke des Auslegers neben der Kappe |
| `hex_angle` | offen | Lage der Sechskantflächen zur Krone, aus Foto von oben |

## Feder (Zugfeder statt Druckfeder)

Eine Druckfeder müsste für 60 mm Schlittenweg plus Vorspannung über 115 mm lang sein, weil sie sonst auf Block geht. Eine Zugfeder hat das Problem nicht.

Anforderung, gerechnet mit Einfedern bis 4 m/s, Rolle ca. 2 g:

- Kraft am Schlitten mindestens **4 bis 6 N** bei voll eingefederter Gabel (Schlitten unten, Feder am kürzesten)
- höchstens etwa **18 N** bei voll ausgefederter Gabel
- Federweg der Zugfeder mindestens **60 mm plus Vorspannung**, also zulässiger Federweg **80 mm oder mehr**
- Federrate etwa **0,1 bis 0,2 N/mm**, Außendurchmesser bis 8 mm

Der untere Federhaken bekommt mehrere Löcher, damit die Vorspannung einstellbar ist.

## Fehlende Maße (Fox 38)

1. Sechskant der Topcap: Schlüsselweite, Maß über Ecken, Höhe über der Krone
2. Ventil: Gewindelänge über dem Sechskant, wie weit die Ventilkappe aufschraubt
3. Foto genau von oben auf die Krone (Lage der Sechskantflächen)
4. Abstand Ventilmitte bis Außenkante der Krone in Richtung Box
5. Durchmesser des linken Tauchrohrs, wo die Box sitzen soll
6. Abstand Krone bis Oberkante Casting bei voll ausgefederter Gabel
7. Foto der Gabel von der Seite, mit Schutzblech und Bremssattel
