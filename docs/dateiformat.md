# Dateiformat der Aufnahmen

Der Logger legt auf der SD-Karte Dateien `RUN_0001.BIN`, `RUN_0002.BIN` usw. an (Little Endian). Die Webseite und `tools/auswertung.py` lesen Version 1 und 2.

## Kopf (16 Byte)

| Offset | Typ | Inhalt |
|---|---|---|
| 0 | 4 Byte | `SUSP` |
| 4 | uint16 | Version (aktuell 2) |
| 6 | uint16 | Abtastrate in Hz (1000) |
| 8 | uint8 | Kanalmaske: Bit 0 hinten, Bit 1 vorne, Bit 2 Beschleunigung, Bit 3 GPS, Bit 4 Radsensor-Eingang |
| 9 | uint32 | Startzeit in Unix-Sekunden (0 = unbekannt). Wird gesetzt, wenn die Aufnahme über die Logger-Seite am Handy gestartet wurde |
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
