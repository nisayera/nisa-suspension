# Dateiformat der Aufnahmen

Der Logger legt auf der SD-Karte Dateien `RUN_0001.BIN`, `RUN_0002.BIN` usw. an (Little Endian).

**Kopf (16 Byte)**

| Offset | Typ | Inhalt |
|---|---|---|
| 0 | 4 Byte | `SUSP` |
| 4 | uint16 | Version (aktuell 1) |
| 6 | uint16 | Abtastrate in Hz (1000) |
| 8 | uint8 | Kanalmaske: Bit 0 = hinten, Bit 1 = vorne |
| 9 | 7 Byte | reserviert |

**Danach je Messwert 8 Byte**

| Offset | Typ | Inhalt |
|---|---|---|
| 0 | uint32 | Zeit in Mikrosekunden seit Aufnahmestart |
| 4 | uint16 | Rohwinkel hinten, 0 bis 4095 (entspricht 0° bis 360°), `0xFFFF` = ungültig |
| 6 | uint16 | Rohwinkel vorne, gleiche Bedeutung |

Ein Lauf von 10 Minuten ist bei 1000 Hz etwa 4,8 MB groß.
