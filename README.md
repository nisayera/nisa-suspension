# nisa-suspension

Selbstbau-Fahrwerkstelemetrie fürs Mountainbike: ein **ESP32** misst mit **AS5600-Magnetsensoren** den Federweg von Dämpfer und Gabel, die **Webseite** wertet die Aufnahmen aus und gibt Hinweise fürs Setup. Gedacht als günstige Alternative zu ShockWiz, BYB oder Motion Instruments.

**Auswertung im Browser:** <https://nisayera.github.io/nisa-suspension/> (läuft auch offline und lässt sich aufs Handy installieren)

![Verlauf und Kennzahlen](docs/img/auswertung-verlauf.png)

## So läuft eine Messung

1. Logger einschalten, mit dem Handy ins WLAN **Fahrwerk-Logger** und <http://192.168.4.1> öffnen. Optional eine GPS-App (Strava, Komoot) mitlaufen lassen.
2. Ruhig mit Fahrgewicht aufs Bike stellen (daraus wird der Sag berechnet) und auf der Seite **Aufnahme starten**. Alternativ kurz auf den Taster am Logger drücken.
3. Abfahrt fahren. Pins für Start und Ziel setzt du auf der Seite oder per kurzem Tastendruck. Beendet wird auf der Seite oder mit 2 Sekunden Halten.
4. Die Datei `RUN_xxxx.BIN` auf der Logger-Seite herunterladen und in der Auswertung öffnen. Die GPX der Handy-App mit „GPS vom Handy (GPX) zuordnen“ dazuladen.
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
- **Fahrt** (mit optionalen Sensoren oder der GPX-Datei einer Handy-App): Tempo, Strecke, Bremsphasen, Beschleunigung, Vibration, GPS-Karte, GPX-Export und Pins zum Markieren von Start und Ziel
- **Läufe sichern und laden** als Datei, **CSV-Export** des markierten Abschnitts
- Alle Daten bleiben im Browser, es wird nichts hochgeladen

![Setup-Hinweise und Histogramme](docs/img/auswertung-hinweise.png)

## Selbst bauen

| | |
|---|---|
| [**Seilzug-Sensor bauen**](https://nisayera.github.io/nisa-suspension/bauen.html) | Druckplatten und bebilderte Anleitung für Gabel und Dämpfer |
| [Teileliste](docs/teileliste.md) | ESP32, AS5600 und Zubehör |
| [Verkabelung](docs/verkabelung.md) | Pins, LED-Zustände, Magnetabstand, Live-Seite |
| [Kalibrierung](docs/kalibrierung.md) | Nullpunkt der Seilzug-Box, Tabelle für Winkelsensoren |
| [Dateiformat](docs/dateiformat.md) | Aufbau der `RUN_xxxx.BIN` |
| [Vergleich mit Profi-Systemen](docs/profi-vergleich.md) | Was BYB, MotionIQ und ShockWiz können und was hier noch fehlt |

**Firmware aufspielen**

Am einfachsten im Browser: <https://nisayera.github.io/nisa-suspension/flash.html> in Chrome oder Edge am Computer öffnen, ESP32 per USB anstecken, auf „ESP32 verbinden und flashen“ klicken. GitHub baut die Firmware bei jeder Änderung automatisch neu.

Alternativ mit der Arduino IDE, z. B. um das WLAN-Passwort zu ändern:

1. Arduino IDE öffnen, unter *Einstellungen* bei „Zusätzliche Boardverwalter-URLs“ `https://espressif.github.io/arduino-esp32/package_esp32_index.json` eintragen.
2. Im Boardverwalter „esp32 by Espressif Systems“ installieren.
3. Board „ESP32 Dev Module“ wählen, [`firmware/fahrwerk_logger/fahrwerk_logger.ino`](firmware/fahrwerk_logger/fahrwerk_logger.ino) öffnen und hochladen. Zusätzliche Bibliotheken sind nicht nötig.
4. Serieller Monitor mit 115200 Baud zeigt, ob die Sensoren erkannt wurden und wie viel Speicher frei ist.

Gemessen wird mit 1000 Hz in einem eigenen Task, ein zweiter schreibt aus einem Ringpuffer in den Speicher. Ohne SD-Karte ist das der interne Flash: 500 Hz, knapp 20 Minuten. Er wird nur im Stand gelöscht, denn beim Löschen steht der ESP32 rund 45 ms still, und in dieser Zeit kann sich die Rolle mehr als eine halbe Umdrehung drehen ([flashlog.h](firmware/fahrwerk_logger/flashlog.h)).

`python3 firmware/test/alles.py` lässt die echte Firmware am Rechner laufen: Fahrten, voller Speicher, Stromausfall während der Aufnahme und beim Löschen, Neustarts. GitHub führt das bei jeder Änderung aus.

## Zum Ausprobieren ohne Hardware

Auf der Webseite gibt es den Knopf **Demo-Lauf laden**. Im Ordner [`beispiel/`](beispiel/) liegt außerdem `DEMO_RUN.BIN` (150 Sekunden simulierte Daten im Dateiformat Version 2, mit Beschleunigung, Radsensor, GPS und zwei Pins), mit [passender Kalibrierung](beispiel/KALIBRIERUNG_DEMO.md).

## Status und Grenzen

- Die Webseite ist mit simulierten Daten getestet. Mit echten Fahrten noch nicht.
- Die Firmware wird bei jedem Push von GitHub Actions kompiliert. Sensoren und Weboberfläche liefen schon auf einem ESP32. Das Mitzählen der Umdrehungen und der neue interne Speicher sind nur am Rechner geprüft, die SD-Karte ist noch nicht erfolgreich getestet.
- Der Seilzug-Sensor ist konstruiert und simuliert, aber noch nicht gebaut und gefahren.
- Die Schwellen der Setup-Hinweise sind Richtwerte und noch nicht an echten Daten abgeglichen.
- Gemessen wird mit einer Seilzug-Box der Schnurweg an Gabel und Dämpfer. Hinten rechnet die Webseite den Dämpferhub in Radweg um, über eine geschätzte Progression oder über eine Kurve aus selbst gemessenen Punkten.
- Rohdaten werden nicht in den gespeicherten Läufen abgelegt, nur Kennzahlen und Histogramme.

## Ordner

```
firmware/   ESP32-Firmware (Arduino), Test am Rechner
web/        Auswertung im Browser (HTML, JavaScript, ohne Build-Schritt) und Flash-Seite
hardware/   Seilzug-Box: parametrisches Modell, STEP, STL
tools/      auswertung.py, ein Auswertungsskript für die Kommandozeile
docs/       Bauanleitung
beispiel/   Beispielaufnahme
```

`web/` lässt sich lokal mit jedem Webserver öffnen, z. B. `python3 -m http.server -d web`.

## Lizenz

[MIT](LICENSE). Die Schrift Barlow (in `web/fonts/`) steht unter der SIL Open Font License.
