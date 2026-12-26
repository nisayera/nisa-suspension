# Dateiformat der Aufnahmen

Der Logger legt Dateien `RUN_0001.BIN`, `RUN_0002.BIN` usw. an (Little Endian), auf der SD-Karte oder im internen Speicher. Die Webseite und `tools/auswertung.py` lesen alle Versionen. Aktuell schreibt der Logger Version 3 auf die SD-Karte und Version 4 in den internen Speicher.

## Version 3 und 4 (Seilzug-Box)

Der Kopf ist 32 Byte lang. Byte 0 bis 14 wie unten beschrieben, dazu:

| Offset | Typ | Inhalt |
|---|---|---|
| 15 | uint8 | Bit 0: Kanal hinten enthält Position statt Winkel, Bit 1: Kanal vorne ebenso |
| 16 | uint16 | Weg je Umdrehung hinten in 1/100 mm (üblich 7620) |
| 18 | uint16 | Weg je Umdrehung vorne in 1/100 mm |
| 20 | uint8 | 0 = Datensätze wie Version 2 (16 Byte), 1 = Stücke ungepackt (Version 3, ältere Firmware), 2 = Stücke gepackt (Version 4) |
| 21 | uint16 | Federweg der Gabel, wie am Logger eingetragen, in 1/10 mm (0 = unbekannt) |
| 23 | uint16 | Dämpferhub in 1/10 mm |
| 25 | uint16 | ausgezogene Schnurlänge vorne bei ausgefederter Gabel aus dem Einbau-Check in 1/10 mm (0 = kein Check) |
| 27 | uint16 | ausgezogene Schnurlänge hinten |
| 29 | uint8 | Box: untere 4 Bit vorne, obere 4 Bit hinten. 0 = unbekannt, 1 = V2, 2 = V1 |
| 30 | uint8 | Bit 7: die beiden folgenden Bits gelten. Bit 0: Drehrichtung hinten steht fest (durch tiefes Einfedern bestätigt), Bit 1: vorne. Nicht gesetzt = nur vorläufig, die Auswertung prüft sie an der Form der Bewegung |
| 31 | 1 Byte | reserviert |

**Position:** `Weg in mm = (Wert - 16384) / 4096 * Weg je Umdrehung`, 0 = ausgefedert, Einfedern positiv. Die Umdrehungen sind mitgezählt. `0xFFFF` = fehlt. Hinten ist das der Dämpferhub, nicht der Radweg.

**Stücke** (interner Speicher, nur Federwege): `uint32 Zeit in µs | uint16 Anzahl | uint16 Typ`, die Werte liegen im festen Takt der Abtastrate. Nach einer Zeitlücke beginnt ein neues Stück.

- Typ 0 (Version 3, 500 Hz): danach Anzahl × (`uint16` hinten, `uint16` vorne). War der Strom während der Aufnahme weg, ist das letzte Stück hinten mit `0xFFFF` gefüllt.
- Typ 1: Pin, Anzahl ist die Nummer, keine weiteren Daten.
- Typ 2 (Version 4, 1000 oder 500 Hz): danach `uint16 Bytes | uint16 Prüfsumme`, dann der gepackte Bitstrom.

**Gepackt** wird verlustfrei: Gespeichert ist je Wert nur die Abweichung von dem, was die beiden Werte davor erwarten lassen. Der Bitstrom beginnt mit dem höchsten Bit und enthält erst alle Werte hinten, dann alle vorne, in Gruppen zu 64. Vor jeder Gruppe steht `k` (4 Bit), `k = 15` heißt: alle fehlen, es folgt nichts. Sonst je Wert:

1. Erwartung `e = 2a - b`, dabei sind a und b der letzte und vorletzte Wert (am Anfang beide 16384).
2. Abweichung im Zickzack: 0, -1, 1, -2, 2 … wird zu 0, 1, 2, 3, 4 …, das ist `z`. `q = z >> k`.
3. `q < 12`: q Einsen, eine Null, die unteren k Bit von z. Sonst zwölf Einsen und der Wert selbst mit 16 Bit.
4. Danach: Fehlt der Wert (`0xFFFF`), gilt `b = a`. War die Abweichung größer als 2048, gilt `a = b = Wert`. Sonst rückt alles eins weiter.

Prüfsumme: CRC-16/CCITT-FALSE über die ersten 10 Byte des Stücks und den Bitstrom. Ein beschädigtes Stück fällt weg, alle anderen bleiben lesbar. Fertige Umsetzungen: `kompakt.h` (Firmware), `entpacke()` in `web/core.js` und in `tools/auswertung.py`.

## Kopf (Version 1 und 2: 16 Byte)

| Offset | Typ | Inhalt |
|---|---|---|
| 0 | 4 Byte | `SUSP` |
| 4 | uint16 | Version |
| 6 | uint16 | Abtastrate in Hz (1000) |
| 8 | uint8 | Kanalmaske: Bit 0 hinten, Bit 1 vorne, Bit 2 Beschleunigung, Bit 3 GPS, Bit 4 Radsensor-Eingang |
| 9 | uint32 | Startzeit in Unix-Sekunden (0 = unbekannt). Bekannt, sobald seit dem Einschalten einmal ein Handy die Logger-Seite offen hatte |
| 13 | uint16 | Millisekunden der Startzeit |
| 15 | 1 Byte | reserviert |

## Version 2: Datensätze zu 16 Byte

**Messwert** (1000 pro Sekunde)

| Offset | Typ | Inhalt |
|---|---|---|
| 0 | uint32 | Zeit in Mikrosekunden seit Aufnahmestart (läuft nach 71 Minuten über, die Auswertung rechnet das heraus) |
| 4 | uint16 | Rohwinkel hinten, 0 bis 4095 (0° bis 360°), `0xFFFF` = fehlt |
| 6 | uint16 | Rohwinkel vorne, gleiche Bedeutung |
| 8 | int16 × 3 | Beschleunigung x, y, z in 1/2048 g (Messbereich ±16 g), wird mit 500 Hz aktualisiert |
| 14 | uint16 | Radimpulse seit dem Einschalten, läuft über |

**GPS-Position** (bis zu 5 pro Sekunde, gehört zeitlich zum Messwert davor)

| Offset | Typ | Inhalt |
|---|---|---|
| 0 | uint32 | `0xFFFFFFFF` |
| 4 | int32 | Breite in 1e-7 Grad |
| 8 | int32 | Länge in 1e-7 Grad |
| 12 | uint16 | Tempo in cm/s |
| 14 | uint8 | Anzahl Satelliten |
| 15 | uint8 | Bit 0: gültiger Fix |

**Pin** (Taster kurz gedrückt während der Aufnahme)

| Offset | Typ | Inhalt |
|---|---|---|
| 0 | uint32 | `0xFFFFFFFE` |
| 4 | uint16 | Nummer des Pins ab 1 |
| 6 | 10 Byte | 0 |

Ein Lauf von 10 Minuten ist auf der SD-Karte etwa 9,6 MB groß, im internen Speicher rund 0,45 MB.

## Version 1 (ältere Firmware)

Je Messwert 8 Byte: uint32 Zeit in µs, uint16 Rohwinkel hinten, uint16 Rohwinkel vorne.
