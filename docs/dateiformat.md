# Dateiformat der Aufnahmen

Der Logger legt Dateien `RUN_0001.BIN`, `RUN_0002.BIN` usw. an (Little Endian), auf der SD-Karte oder im internen Speicher. Die Webseite und `tools/auswertung.py` lesen Version 1 bis 3. Aktuell ist Version 3.

## Version 3 (Seilzug-Box)

Der Kopf ist 32 Byte lang. Byte 0 bis 14 wie unten beschrieben, dazu:

| Offset | Typ | Inhalt |
|---|---|---|
| 15 | uint8 | Bit 0: Kanal hinten enthält Position statt Winkel, Bit 1: Kanal vorne ebenso |
| 16 | uint16 | Weg je Umdrehung hinten in 1/100 mm (üblich 7620) |
| 18 | uint16 | Weg je Umdrehung vorne in 1/100 mm |
| 20 | uint8 | 0 = Datensätze wie Version 2 (16 Byte), 1 = kompakt |
| 21 | 11 Byte | reserviert |

**Position:** `Weg in mm = (Wert - 16384) / 4096 * Weg je Umdrehung`, 0 = ausgefedert, Einfedern positiv. Die Umdrehungen sind mitgezählt. `0xFFFF` = fehlt. Hinten ist das der Dämpferhub, nicht der Radweg.

**Kompakt** (interner Flash, 500 Hz): Stücke aus `uint32 Zeit in µs | uint16 Anzahl | uint16 Typ`. Typ 0: danach Anzahl × (`uint16` hinten, `uint16` vorne) im festen Takt. Typ 1: Pin, Anzahl ist die Nummer, keine weiteren Daten. Nach einer Zeitlücke beginnt ein neues Stück. War der Strom während der Aufnahme weg, ist das letzte Stück hinten mit `0xFFFF` gefüllt.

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

Ein Lauf von 10 Minuten ist etwa 9,6 MB groß.

## Version 1 (ältere Firmware)

Je Messwert 8 Byte: uint32 Zeit in µs, uint16 Rohwinkel hinten, uint16 Rohwinkel vorne.
