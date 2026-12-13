# Verkabelung

Alle Pins stehen am Anfang von [`firmware/fahrwerk_logger/fahrwerk_logger.ino`](../firmware/fahrwerk_logger/fahrwerk_logger.ino) und lassen sich dort ändern.

## AS5600 hinten (Wire, I²C-Bus 0)

| AS5600 | ESP32 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| SDA | GPIO 21 |
| SCL | GPIO 22 |
| DIR | GND (oder 3V3, um die Drehrichtung umzukehren) |

## AS5600 Gabel (Wire1, I²C-Bus 1), optional

| AS5600 | ESP32 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| SDA | GPIO 25 |
| SCL | GPIO 26 |
| DIR | GND |

Beide Sensoren haben dieselbe I²C-Adresse (0x36). Deshalb hängt jeder an einem eigenen Bus, ein Multiplexer ist nicht nötig. Die Firmware erkennt beim Start automatisch, welche Sensoren angeschlossen sind.

## microSD-Modul (SPI)

| Modul | ESP32 |
|---|---|
| CS | GPIO 5 |
| SCK | GPIO 18 |
| MISO | GPIO 19 |
| MOSI | GPIO 23 |
| VCC | 3V3 (bei Modulen mit eigenem Spannungsregler: 5V) |
| GND | GND |

## Bedienung

| Bauteil | ESP32 |
|---|---|
| Taster | GPIO 4 gegen GND (interner Pull-up, kein Widerstand nötig) |
| LED | GPIO 2 (Onboard-LED bei den meisten Boards) |

LED-Zustände:

- **aus:** bereit, WLAN ist an
- **an:** Aufnahme läuft, WLAN ist aus
- **schnelles Blinken:** Fehler (keine SD-Karte, Magnet nicht erkannt oder kein Sensor gefunden)

## Magnet und Abstand

Der Magnet sitzt auf der drehenden Seite (z. B. Wippe), der Sensor fest am Rahmen genau darüber, mit **0,5 bis 3 mm Luftspalt**.
Die Live-Seite zeigt den Magnetstatus: „kein Magnet“, „zu schwach (zu weit weg)“ oder „zu stark (zu nah)“. Erst bei „OK“ aufnehmen.

## Live-Seite am Parkplatz

Im Leerlauf spannt der ESP32 ein eigenes WLAN **Fahrwerk-Logger** auf (Passwort `federweg123`, bitte in der Firmware ändern).
Unter <http://192.168.4.1> siehst du den Winkel beider Sensoren live und kannst nullen. Das brauchst du zum Kalibrieren und zum Prüfen des Magnetabstands.
