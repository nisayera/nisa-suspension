# nisa-suspension

Selbstbau-Fahrwerkstelemetrie fürs Mountainbike: ein **ESP32** misst mit **AS5600-Magnetsensoren** den Federweg von Dämpfer und Gabel, die **Webseite** wertet die Aufnahmen aus und gibt Hinweise fürs Setup. Gedacht als günstige Alternative zu ShockWiz, BYB oder Motion Instruments.

**Auswertung im Browser:** <https://nisayera.github.io/nisa-suspension/> (läuft auch offline und lässt sich aufs Handy installieren)

![Verlauf und Kennzahlen](docs/img/auswertung-verlauf.png)

## So läuft eine Messung

1. Bike hinstellen, Logger einschalten, Fahrer steht ruhig auf dem Bike (daraus wird der Sag berechnet).
2. Taster kurz drücken: Aufnahme startet (LED an, WLAN aus).
3. Abfahrt fahren. Kurz drücken setzt einen Pin (z. B. am Start und im Ziel), 2 Sekunden halten beendet die Aufnahme.
4. SD-Karte in den Rechner (oder das Handy) stecken und die Datei `RUN_xxxx.BIN` auf der Webseite öffnen.
5. Abfahrt im Verlauf markieren, Hinweise lesen, **eine** Einstellung ändern, nochmal fahren und die Läufe vergleichen.

## Was die Webseite kann

- Federweg über die Zeit mit Zoom und markierbarem Abschnitt
- Kennzahlen je Seite: maximaler und mittlerer Federweg, Durchschläge, Stand-Sag, Sprünge und Landungen
- Histogramme für Federweg und Geschwindigkeit, getrennt nach Druck- und Zugstufe sowie Low- und Highspeed
- Setup-Hinweise in Klick-Sprache („HSC 1 bis 2 Klicks zu“), siehe [wie sie entstehen](docs/setup-hinweise.md)
- **Zum Ideal:** Du trägst dein aktuelles Setup ein (Druck, Feder, Tokens, Klicks) und bekommt konkrete Zielwerte („HSC 8 → 10 Klicks“), dazu eine Ist/Soll-Übersicht. Erst der Sag, dann die Dämpfung, siehe [Regeln](docs/setup-hinweise.md#zum-ideal)
- Läufe mit Setup (Luftdruck, Tokens, Federrate, Klicks) speichern und zwei Läufe gegenüberstellen, mit Bewertung 0 bis 10
- **Balance** Gabel gegen Heck als Streudiagramm und **Federweg-Nutzung über die Zeit** als Heatmap
- Kalibrierkurven zur Kontrolle deiner Messpunkte, **Bericht drucken oder als PDF**
- **Hübe** zählen und auswerten (Hublänge, Geschwindigkeit je Hub, Mindesthub-Filter) und **Erkennungen** für Pack-down, Pogo und Wippen
- **Bike-Profile** für mehrere Räder, Stichwörter und Filter für gespeicherte Läufe
- **Fahrt** (mit optionalen Sensoren): Tempo, Strecke, Bremsphasen, Beschleunigung, Vibration, GPS-Karte, GPX-Export und Pins zum Markieren von Start und Ziel
- **Läufe sichern und laden** als Datei, **CSV-Export** des markierten Abschnitts
- Alle Daten bleiben im Browser, es wird nichts hochgeladen

![Setup-Hinweise und Histogramme](docs/img/auswertung-hinweise.png)

## Selbst bauen

| | |
|---|---|
| [Teileliste](docs/teileliste.md) | ESP32, AS5600, SD-Modul und Zubehör |
| [Verkabelung](docs/verkabelung.md) | Pins, LED-Zustände, Magnetabstand, Live-Seite |
| [Kalibrierung](docs/kalibrierung.md) | Winkel in Millimeter Radweg umrechnen |
| [Dateiformat](docs/dateiformat.md) | Aufbau der `RUN_xxxx.BIN` |
| [Vergleich mit Profi-Systemen](docs/profi-vergleich.md) | Was BYB, MotionIQ und ShockWiz können und was hier noch fehlt |

**Firmware aufspielen**

1. Arduino IDE öffnen, unter *Einstellungen* bei „Zusätzliche Boardverwalter-URLs“ `https://espressif.github.io/arduino-esp32/package_esp32_index.json` eintragen.
2. Im Boardverwalter „esp32 by Espressif Systems“ installieren.
3. Board „ESP32 Dev Module“ wählen, [`firmware/fahrwerk_logger/fahrwerk_logger.ino`](firmware/fahrwerk_logger/fahrwerk_logger.ino) öffnen und hochladen. Zusätzliche Bibliotheken sind nicht nötig.
4. Serieller Monitor mit 115200 Baud zeigt, ob Sensoren und SD-Karte erkannt wurden.

Eine Aufnahme mit 1000 Hz läuft in einem eigenen Task, die SD-Karte wird über einen Ringpuffer in einem zweiten Task beschrieben. Fehlende Samples werden gezählt und im Seriellen Monitor ausgegeben.

## Zum Ausprobieren ohne Hardware

Auf der Webseite gibt es den Knopf **Demo-Lauf laden**. Im Ordner [`beispiel/`](beispiel/) liegt außerdem `DEMO_RUN.BIN` (150 Sekunden simulierte Daten im Dateiformat Version 2, mit Beschleunigung, Radsensor, GPS und zwei Pins), mit [passender Kalibrierung](beispiel/KALIBRIERUNG_DEMO.md).

## Status und Grenzen

- Die Webseite ist mit simulierten Daten getestet. Mit echten Fahrten noch nicht.
- Die Firmware wird bei jedem Push von GitHub Actions auf Kompilierbarkeit geprüft, ist aber **noch nicht auf echter Hardware gelaufen**. Pins, Magnetabstand und Abtastrate müssen sich im Aufbau erst bewähren.
- Die Schwellen der Setup-Hinweise sind Richtwerte und noch nicht an echten Daten abgeglichen.
- Gemessen wird der Winkel am Wippenlager (hinten) bzw. an einem Knickarm (vorn). Die Genauigkeit hängt an der Kalibrierung und am sauberen Sitz des Magneten.
- Rohdaten werden nicht in den gespeicherten Läufen abgelegt, nur Kennzahlen und Histogramme.

## Ordner

```
firmware/   ESP32-Firmware (Arduino)
web/        Auswertung im Browser (HTML, JavaScript, ohne Build-Schritt)
tools/      auswertung.py, ein Auswertungsskript für die Kommandozeile
docs/       Bauanleitung
beispiel/   Beispielaufnahme
```

`web/` lässt sich lokal mit jedem Webserver öffnen, z. B. `python3 -m http.server -d web`.

## Lizenz

[MIT](LICENSE). Die Schrift Barlow (in `web/fonts/`) steht unter der SIL Open Font License.
