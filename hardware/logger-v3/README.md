# Logger V3

Gehäuse für XIAO ESP32S3, LiPo-Akku 503040 und zwei Julet-Kabel. 52,4 × 34,5 × 16 mm, mit den Leisten für das Klettband 19,4 mm hoch. Zum Bauen: [Anleitung in zehn Schritten](https://nisayera.github.io/nisa-suspension/v3/) und [Druckplatte](../../web/druck/V3-Logger.3mf).

![Einzelteile des Loggers V3](../../docs/img/v3-explosion.webp)

| Datei | Inhalt |
|---|---|
| `logger_v3.py` | Haube, Zwischenplatte, Boden, Kabelklemmen. Alle Maße stehen oben in der Datei |
| `schrift.py` | Buchstaben für die Gravur |
| `export.py`, `platte.py` | STEP und STL, 3MF-Platte |
| `step/`, `stl/` | fertige Teile, so gedreht wie auf der Platte |

```
pip install cadquery shapely
python export.py          # step/ und stl/ neu
python platte.py          # ../../web/druck/V3-Logger.3mf
python logger_v3.py       # Maße und Kollisionen
```

**Kabelklemmen.** Drei Größen für Kabel um 3,3, 3,7 und 4,1 mm, am Rücken mit 1, 2 oder 3 Punkten. Nimm die, die sich mit kräftigem Daumendruck aufdrücken lässt.

**Angenommene Maße.** Platinendicke 1,2 mm, Tastenhöhe 1,5 mm und Kabel 3,7 mm sind nicht nachgemessen. Passt es bei dir nicht: `XT`, `KN_H` und `KD` ändern und neu exportieren.

**Stand.** Gedruckt am 30. Dezember 2026, noch nicht zusammengebaut. Wasserdichtigkeit nicht geprüft.
