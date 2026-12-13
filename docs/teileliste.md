# Teileliste

Grundausstattung für **einen** Sensor am Hinterbau. Für die Gabel kommt ein zweiter Sensor mit Halter dazu.
Preise habe ich bewusst weggelassen, sie schwanken stark. Die Sensormodule kosten einzeln nur wenige Euro.

| Teil | Menge | Hinweis |
|---|---|---|
| ESP32-DevKit (ESP32-WROOM) | 1 | Board in der Arduino IDE: „ESP32 Dev Module“ |
| AS5600 Magnetsensor-Modul (I²C, 12 Bit) | 1 bis 2 | Hinten 1, Gabel optional 1. Suchbegriff: „AS5600 magnetischer Encoder 12 Bit“ |
| Diametral magnetisierter Magnet, ca. 6 mm | 1 bis 2 | Meist beim Modul dabei. Ein normaler Neodym-Magnet (Nord oben, Süd unten) funktioniert **nicht** |
| microSD-Kartenmodul (SPI) | 1 | Möglichst mit 3,3-V-tauglichem Pegel |
| microSD-Karte | 1 | Kleine Marken-Karte (8 bis 32 GB), Format **FAT32** |
| Taster | 1 | Start/Stop der Aufnahme, gegen GND |
| LED | optional | Der ESP32 hat meist schon eine auf GPIO 2 |
| Stromversorgung | 1 | Anfangs eine kleine USB-Powerbank. Später 1S-LiPo (1000 bis 2000 mAh) mit Lademodul **mit Schutzschaltung** |
| Gehäuse | 1 | IP65-Abzweigdose (ca. 100 × 60 × 30 mm) oder gedrucktes Gehäuse mit Dichtung |
| Kabel | | Pro Sensor 4 Adern (3,3 V, GND, SDA, SCL), möglichst unter 50 cm, bei Störungen abgeschirmt |
| Steckverbinder | optional | M8 (4-polig) oder GX12, damit der Sensor abnehmbar ist |
| Halter | | Gedruckt aus PETG oder ASA, **nicht** PLA (wird in der Sonne weich und spröde) |

## Werkzeug und Kleinteile
- Lötkolben, Schrumpfschlauch, Kabelbinder, Spiralschlauch
- Sekundenkleber oder Zweikomponentenkleber für den Magneten (er muss **genau mittig** auf der Drehachse sitzen)
- Distanzscheiben, um den Luftspalt zwischen Magnet und Sensor einzustellen (0,5 bis 3 mm)

## Nicht empfohlen
- **VL53L0X / VL53L1X (Laser-Abstand):** zu langsam und zu verrauscht für Geschwindigkeitsauswertung
- **SS49E-Hallsensor mit Magnet:** nur wenige Millimeter Messbereich, stark nichtlinear
- **PLA-Halter:** hält draußen nicht lange
