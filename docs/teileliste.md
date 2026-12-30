# Teileliste

Elektronik für Gabel und Dämpfer. Schrauben, Lager und Schnur stehen in der [Einkaufsliste](https://nisayera.github.io/nisa-suspension/bauen.html#einkauf).

## Logger V3

| Teil | Menge | Hinweis |
|---|---|---|
| Seeed XIAO ESP32S3 oder baugleich | 1 | 21 × 17,8 mm, 8 MB Flash, mit Antenne, ohne Stiftleisten. Laderegler ist drauf |
| LiPo-Akku 503040, 3,7 V, 600 mAh | 1 | mit Schutzschaltung. Größer passt nicht ins Gehäuse |
| AS5600 Magnetsensor-Modul | 1 je Box | 23,5 × 23,5 mm, diametral magnetisierter Magnet liegt bei |
| Julet-Stecker, 4-polig, mit Kabel | 1 Paar je Box | Kabel 3,3 bis 4,1 mm dick, dafür liegen drei Klemmen auf der Druckplatte |
| Widerstände, zwei gleiche von 100 bis 470 kΩ | 2 | freiwillig, für Akkustand und Restzeit |

## Logger V1 und V2

| Teil | Menge | Hinweis |
|---|---|---|
| ESP32-DevKit (ESP32-WROOM, 4 MB Flash) | 1 | Für das kleine Gehäuse muss die Platine 51,5 × 28,4 mm groß sein |
| AS5600 Magnetsensor-Modul (I²C, 12 Bit) | 1 je Box | Platine 23,5 × 23,5 mm. Der diametral magnetisierte Magnet (etwa 4 × 2,5 mm) liegt bei. Ein normaler Neodym-Magnet (Nord oben, Süd unten) funktioniert **nicht** |
| Kabel, 4 Adern | 1 je Box, etwa 80 cm | Ein altes USB-Kabel ohne Stecker geht auch. Unter 1 m bleiben. Bei Lesefehlern je 4,7 kΩ von SDA und SCL nach 3V3 |
| USB-Powerbank | 1 | Eine, die bei kleinem Verbrauch nicht abschaltet |

Eine SD-Karte und ein Taster sind nicht nötig.

## Freiwillige Erweiterungen, nur V1 und V2

| Teil | Wofür | Hinweis |
|---|---|---|
| microSD-Modul (SPI) und Karte (FAT32, bis 128 GB erkannt) | Aufnahmen über 50 Minuten | Voraussetzung für die drei Sensoren darunter |
| MPU-6050 Modul (GY-521) | Beschleunigung, Vibration, Schläge | MPU-6500 oder MPU-9250 funktionieren auch |
| GPS-Modul NEO-6M oder NEO-M8N mit Keramikantenne | Strecke, Tempo, GPX-Export | Einfacher: die GPX-Datei einer Handy-App |
| Hall-Schalter A3144 und kleiner Neodym-Magnet | Raddrehzahl, genaues Tempo, Bremsphasen | Alternativ ein Reedkontakt vom Fahrradtacho |
| Taster | Start, Pins und Ende ohne Handy | Nicht nötig, die BOOT-Taste auf dem ESP32 kann das schon. Ein eigener kommt an GPIO 4 gegen GND |

## Werkzeug

- 3D-Drucker, PETG, Lötkolben (auch für die Gewindeeinsätze), Innensechskant 2,5 mm
- Sekundenkleber, Messschieber, Seitenschneider

## Nicht empfohlen

- **VL53L0X / VL53L1X (Laser-Abstand):** zu langsam und zu verrauscht für Geschwindigkeitsauswertung
- **SS49E-Hallsensor mit Magnet:** nur wenige Millimeter Messbereich, stark nichtlinear
- **PLA:** wird in der Sonne weich
