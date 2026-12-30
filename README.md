![Gabel mit Sensorbox, Dämpfer mit Sensorbox und der Logger V3](docs/img/titel.webp)

# nisa-suspension

Zwei gedruckte Boxen messen den Federweg von Gabel und Dämpfer. Ein kleiner Logger mit Akku nimmt die Fahrt auf, die Webseite wertet sie aus und sagt dir, welche Einstellung du als Nächstes ändern sollst. Gedacht als günstige Alternative zu ShockWiz, BYB oder Motion Instruments.

**[Auswertung öffnen](https://nisayera.github.io/nisa-suspension/)** · [Selbst bauen](https://nisayera.github.io/nisa-suspension/bauen.html) · [Firmware aufspielen](https://nisayera.github.io/nisa-suspension/flash.html)

![Animation: Die Gabel federt ein, der Rotor in der Box dreht sich, die Kurve läuft mit](docs/img/so-funktionierts.gif)

**So misst die Box:** Federt die Gabel ein, zieht eine Feder die rote Schnur auf den Rotor. Im Rotor sitzt ein Magnet, dahinter ein Winkelsensor. Eine Umdrehung sind 76,2 mm Federweg, der Logger zählt die Umdrehungen mit.

## Neu: Logger V3

![Animation: Der Logger dreht sich und geht auseinander in Boden, Akku, Zwischenplatte und Haube](docs/img/logger-v3.gif)

- **Akku eingebaut.** Keine Powerbank mehr, geladen wird über USB-C.
- **Julet-Stecker vom E-Bike.** Reißt etwas am Kabel, löst sich der Stecker.
- **Schaltet sich selbst aus**, wenn 20 Minuten nichts passiert. Die Zeit ist einstellbar.
- **Zum Abdichten gebaut**, für Regen und Schlamm.

![Logger V1, V2 und V3 im selben Maßstab](docs/img/versionen.webp)

| Logger | **V3, aktuell** | V2 | V1 |
|---|---|---|---|
| Größe in mm | 52 × 35 × 19 | 57 × 31 × 29 | 66 × 33 × 21 |
| Board | XIAO ESP32S3 | ESP32 DevKit | ESP32 DevKit |
| Strom | Akku, 600 mAh | Powerbank | Powerbank |
| Sensorkabel | Julet-Stecker | gedruckter Stecker | fest verlötet |
| Speicher bei 1000 Hz | rund 2 Stunden | rund 50 Minuten | rund 50 Minuten |

> [!NOTE]
> Die Elektronik von V3 läuft mit Akku auf dem Tisch. Im Gehäuse und auf dem Rad war V3 noch nicht. Gefahren ist bisher der V2-Logger mit zwei Sensorboxen V2. Mehr unter [Stand des Projekts](#stand-des-projekts).

## Inhalt

1. [Teile besorgen](#1-teile-besorgen)
2. [Drucken](#2-drucken)
3. [Sensorboxen bauen](#3-sensorboxen-bauen)
4. [Logger bauen](#4-logger-bauen)
5. [Firmware aufspielen](#5-firmware-aufspielen)
6. [Einrichten](#6-einrichten)
7. [Fahren und auswerten](#7-fahren-und-auswerten)
8. [Fehler finden](#8-fehler-finden)
9. [Stand des Projekts](#stand-des-projekts), [Technik und Ordner](#technik-und-ordner)

Du hast noch V1 oder ein ESP32 DevKit? Dafür gibt es die [Anleitung für V1](docs/v1.md).

---

## 1. Teile besorgen

**Logger V3**

| Teil | Menge | Worauf achten |
|---|---|---|
| Seeed XIAO ESP32S3 oder baugleich | 1 | mit Antenne, 8 MB Flash, ohne Stiftleisten |
| LiPo-Akku 503040, 3,7 V, 600 mAh | 1 | mit Schutzschaltung |
| Julet-Stecker, 4-polig, mit Kabel | 2 Paar | Buchse an den Logger, Stifte an die Box |
| M3 × 8 und Gewindeeinsätze M3 | je 2 | |
| Widerstände 220 kΩ | 2 | freiwillig, zeigen Akkustand und Restzeit an |
| USB-C-Stopfen, Klettband 20 mm, neutrales Silikon | | Silikon ohne Essiggeruch |

**Zwei Sensorboxen V2**

| Teil | Menge | Worauf achten |
|---|---|---|
| AS5600-Modul mit Magnet | 2 | Platine 23,5 × 23,5 mm, Magnet **diametral** magnetisiert |
| Kugellager MR128ZZ | 4 | 8 × 12 × 3,5 mm |
| Rollmaßband aus Stahl, 3 m | 1 | Band 13 mm breit, reicht für zwei Federn |
| M3 × 12 und Gewindeeinsätze M3 | je 6 | |
| Geflochtene Angelschnur, etwa 10 kg | 1 m | nicht stärker, sie soll bei einem Hänger zuerst reißen |
| Kabelbinder, Bremszughülle 5 mm, alter Schlauch | | |
| Reverse Travel & Sag Indicator 2.0 | 1 | nur für den Dämpfer mit Stahlfeder |

Werkzeug und Kleinkram stehen in den beiden Bauanleitungen, Näheres zur Elektronik in der [Teileliste](docs/teileliste.md).

## 2. Drucken

| Platte | Inhalt | Zeit und Material |
|---|---|---|
| [**Logger V3**](web/druck/V3-Logger.3mf) | Haube, Zwischenplatte, Boden, Kabelklemmen in 3 Größen | 45 min, 14 g |
| [**Sensorboxen A**](web/druck/V2-Platte-A-Gehaeuse-und-Halter.3mf) | 2 Gehäuse, Sättel, alle Halter | 2 h 44 min, 46 g |
| [**Sensorboxen B 13**](web/druck/V2-Platte-B-Feder-13mm.3mf) | Rotoren, Schutzringe, Deckel. Für Federn über 10 mm Breite | 2 h 33 min, 37 g |
| [**Sensorboxen B 10**](web/druck/V2-Platte-B-Feder-10mm.3mf) | dasselbe für Federn bis 10 mm | 2 h 16 min, 34 g |

**PETG**, Düse 0,4 mm, Schichthöhe 0,2 mm, 4 Wände, **keine Stützen**. Die Sensorboxen mit 100 % Füllung. Druck erst Platte A, miss dann die Feder und nimm die passende Platte B. PLA geht nur zum Anprobieren, es wird in der Sonne weich.

Alle Teile gibt es auch einzeln als STL und STEP: [Logger](hardware/logger-v3), [Sensorbox](hardware/box-v2).

## 3. Sensorboxen bauen

![Einzelteile der Box V2: Sattel, Sensor, Gehäuse, Perle, Rotor, Schutzring, Lager, Feder, Federdeckel und Schrauben](docs/img/v2-explosion.webp)

**[Aufbau in 3D, Schritt für Schritt](https://nisayera.github.io/nisa-suspension/v2/)**. Die Seite zeigt jeden Handgriff, auch das Einhängen an Gabel und Dämpfer.

> [!IMPORTANT]
> **Schon eine Box V2 mit altem Rotor gebaut?** Darin kann die Feder klemmen. Druck den neuen Rotor und den **Schutzring** (türkis). Er steht still zwischen Rotor und Feder. Die übrigen Teile kannst du behalten.

Beim Öffnen des Maßbands Schutzbrille und Lederhandschuhe tragen, die Feder springt heraus.

## 4. Logger bauen

![Einzelteile des Loggers V3 mit Beschriftung](docs/img/v3-explosion.webp)

**[Bauanleitung in zehn Schritten zum Abhaken](https://nisayera.github.io/nisa-suspension/v3/)**. Plane gut zwei Stunden ein. Flash das Board, **bevor** du lötest.

| Ader | Dämpfer | Gabel | am Sensor AS5600 |
|---|---|---|---|
| Rot | D10 | D3 | VCC |
| Grün | D9 | D4 | SDA |
| Weiß | D8 | D5 | SCL |
| Schwarz | GND | GND | GND **und DIR** |

Im Julet-Kabel können die Farben anders sein. Miss jede Ader mit dem Multimeter durch, es zählt der Anschluss.

<details>
<summary><b>Verkabelungsplan ansehen</b></summary>

![Verkabelung des Loggers V3, Blick auf die Lötseite](docs/img/v3-verkabelung.webp)

</details>

> [!WARNING]
> Der Akku kommt zuletzt dran, wenn über USB alles läuft. Miss vorher, welche Ader Plus ist. Verpolt geht das Board kaputt. Akkustecker **eine Ader nach der anderen** abschneiden, nie beide zusammen.

Der Logger gehört auf die **Oberseite** des Unterrohrs. Bind das Gabelkabel etwa alle 10 cm fest. Eine lose Schlaufe kann ins Vorderrad kommen.

## 5. Firmware aufspielen

Am Computer in **Chrome oder Edge** [die Flash-Seite](https://nisayera.github.io/nisa-suspension/flash.html) öffnen, Board per USB anstecken und auf „ESP32 verbinden und flashen“ klicken. Die Seite erkennt selbst, ob ein XIAO ESP32S3 oder ein ESP32 DevKit dranhängt.

Beim Einschalten misst der Logger alle Leitungen und schreibt im Klartext, was fehlt. Das siehst du am Handy unter `http://192.168.4.1/test`.

<details>
<summary>Mit der Arduino IDE, zum Beispiel für ein eigenes WLAN-Passwort</summary>

1. Unter *Einstellungen* bei „Zusätzliche Boardverwalter-URLs“ `https://espressif.github.io/arduino-esp32/package_esp32_index.json` eintragen.
2. Im Boardverwalter „esp32 by Espressif Systems“, Version **4.0.0**, installieren.
3. [`fahrwerk_logger.ino`](firmware/fahrwerk_logger/fahrwerk_logger.ino) öffnen und das Board wählen: „XIAO_ESP32S3“ für V3, „ESP32 Dev Module“ für V1 und V2. Weitere Bibliotheken sind nicht nötig.
4. Nur V3: Damit alle 8 MB genutzt werden, gehört [`partitions_8mb.csv`](firmware/partitions_8mb.csv) als `partitions.csv` neben den Sketch.

</details>

## 6. Einrichten

![Die Seite des Loggers am Handy: Aufnahme, Werte nach der Fahrt, Einrichten, Akku und Strom](docs/img/logger-seite-v3.webp)

1. Handy mit dem WLAN **Fahrwerk-Logger** verbinden (Passwort `federweg123`) und <http://192.168.4.1> öffnen.
2. Auf **Einrichten** tippen und für Gabel und Dämpfer die Schritte durchgehen. Der **Einbau-Check** misst dabei die Schnur und sagt, ob die Box in der richtigen Höhe sitzt.
3. Einmal kräftig einfedern (Gabel mindestens 72 mm, Dämpfer 26 mm), entlasten und 2 Sekunden stillhalten. Daran erkennt der Logger die Drehrichtung. Am Ende steht dort „Fertig eingerichtet, Magnet gut“.
4. In der [Auswertung](https://nisayera.github.io/nisa-suspension/#einst) unter *Einstellungen* Federweg und Dämpferhub deines Rads eintragen.

Der Nullpunkt bleibt gespeichert. Schalte den Logger immer erst ein, **wenn die Schnur eingehängt ist und niemand auf dem Rad sitzt**, sonst kann er sich um eine Umdrehung verzählen. Mehr dazu: [Kalibrierung](docs/kalibrierung.md).

**Tasten am Logger V3**

| Taste | Was passiert |
|---|---|
| REC kurz | Aufnahme starten. Während der Aufnahme: Pin setzen, nur im Stand |
| REC 2 s halten | Aufnahme beenden |
| REC 3 s halten, ohne Aufnahme | ausschalten. Der ESP32 schläft dann, an 3V3 liegt weiter Spannung |
| REC kurz oder RESET, wenn er aus ist | einschalten |

## 7. Fahren und auswerten

1. Ruhig mit Fahrgewicht aufs Rad stellen, daraus wird der Sag berechnet. Dann den **roten Knopf** auf der Logger-Seite tippen oder REC drücken. Wer mag, schaltet unter *Einrichten, Logger* **Automatisch aufnehmen** ein.
2. Abfahren. Zum Beenden den roten Knopf 1 Sekunde halten.
3. Auf der Logger-Seite **Auswerten** tippen, das geht ohne Internet. Oder die Datei `RUN_xxxx.BIN` herunterladen und in der [Auswertung](https://nisayera.github.io/nisa-suspension/) öffnen. Eine GPX-Datei von Strava oder Komoot lässt sich dazuladen.
4. Hinweise lesen, **eine** Einstellung ändern, noch einmal fahren, Läufe vergleichen.

![Verlauf und Kennzahlen in der Auswertung](docs/img/auswertung-verlauf.png)

**Das kann die Webseite:**

- **Setup-Hinweise** in Klicks („HSC 1 bis 2 Klicks zu“) und **Zum Ideal**: Du trägst dein Setup ein und bekommst Zielwerte. [So entstehen sie](docs/setup-hinweise.md)
- Federweg über die Zeit, Sag, Durchschläge, Sprünge und Landungen
- Histogramme für Federweg und Geschwindigkeit, getrennt nach Druck- und Zugstufe
- Balance zwischen Gabel und Heck, Pack-down, Pogo und Wippen
- Läufe speichern, vergleichen und bewerten, Profile für mehrere Räder
- Tempo, Strecke und Karte aus einer GPX-Datei
- CSV-Export, Bericht als PDF, läuft offline und als App auf dem Handy
- Alle Daten bleiben im Browser, es wird nichts hochgeladen

**Das kann die Seite auf dem Logger:**

- Live-Kurve, nach der Fahrt sofort Maximum, Mittel, Durchschläge und Hübe
- **Sag messen** und **Zugstufe testen**: aufsitzen, die Messung startet von selbst
- Akkustand und Restzeit, Zeit bis zum Ausschalten, WLAN bei der Fahrt sparen (nur V3)
- Hubzähler je Achse, der dich daran erinnert, nach der Feder in der Box zu sehen

<details>
<summary>Bild: Setup-Hinweise und Histogramme</summary>

![Setup-Hinweise und Histogramme](docs/img/auswertung-hinweise.png)

</details>

**Ohne Hardware ausprobieren:** Auf der Webseite auf „Demo-Lauf laden“ klicken.

## 8. Fehler finden

| Was du siehst | Was hilft |
|---|---|
| Kein WLAN | RESET drücken und 10 Sekunden warten. Sitzt die Antenne? Klemmt die Taste REC? |
| „Kein Sensor angeschlossen“ | `http://192.168.4.1/test` öffnen, dort steht für jedes Kabel, was fehlt |
| Beide Sensoren fehlen | fast immer die Lötstelle der schwarzen Adern |
| „KURZSCHLUSS“ im Test | Rot und Schwarz berühren sich. Der Logger hat den Strom dort schon abgeschaltet |
| „Kein Magnet“ oder „zu schwach“ | Magnet fehlt, sitzt schief oder die Platine steckt verkehrt herum. Der Chip zeigt zum Rotor |
| Wert springt wild | DIR nicht an GND, oder der Magnet ist nicht diametral magnetisiert |
| Lesefehler steigen | Kabel zu lang oder Wackelkontakt. Sonst je 4,7 kΩ von SDA und SCL nach VCC |
| Weg stimmt um genau 76 mm nicht | beim Einschalten war das Fahrwerk belastet. Entlasten und neu starten |
| Schnur läuft nicht sauber zurück | Feder nachspannen: Schrauben lösen, Deckel im Uhrzeigersinn weiterdrehen. Klemmt sie, fehlt der Schutzring |
| Läuft nur an USB | Lötstellen am Akku prüfen, Spannung am Akku messen |
| Handy verlässt das WLAN | „trotzdem verbunden bleiben“ wählen. Die Aufnahme läuft auch ohne Handy weiter |

## Stand des Projekts

Stand 30. Dezember 2026. Ehrlich, was geprüft ist und was nicht:

| | Stand |
|---|---|
| Sensorbox V2 an Gabel und Dämpfer | gebaut und gefahren. Erste Aufnahme mit beiden: 5 Minuten, 1000 Hz, keine Lücke |
| Neuer Rotor mit Schutzring | gedruckt, Langzeit offen. Der alte Rotor konnte die Feder einklemmen |
| Logger V3, Gehäuse | gedruckt, noch nicht zusammengebaut. Wasserdichtigkeit nicht geprüft |
| Logger V3, Firmware | läuft auf dem Board, auch mit Akku. Ein- und Ausschalten geht. Noch keine Fahrt, Laufzeit geschätzt rund 5 Stunden |
| Setup-Hinweise | Richtwerte, noch nicht an vielen Fahrten abgeglichen |
| Radweg hinten | wird aus dem Dämpferhub berechnet, geschätzt oder über eine selbst gemessene Kurve |

Die Maßbandfeder ist ein Verschleißteil. Prüf vor jeder Fahrt, ob Boxen und Kabel fest sitzen.

## Technik und Ordner

```
firmware/   ESP32-Firmware (Arduino) und Tests, die sie am Rechner laufen lassen
web/        Auswertung, Flash-Seite, Bauanleitungen und Druckplatten (ohne Build-Schritt)
hardware/   logger-v3, box-v2 und seilzug (V1): parametrische Modelle, STEP, STL
docs/       Verkabelung, Kalibrierung, Dateiformat, Setup-Hinweise, Anleitung V1
tools/      auswertung.py für die Kommandozeile
beispiel/   Beispielaufnahme
```

- **Firmware:** Ein Task misst mit 1000 Hz, ein zweiter schreibt aus einem Ringpuffer. Ein Quelltext für beide Boards. `python3 firmware/test/alles.py` und `python3 firmware/test/v3.py` lassen sie am Rechner laufen: Fahrten, voller Speicher, Stromausfälle, leerer Akku, vertauschte Kabel. GitHub macht das bei jeder Änderung.
- **Webseite lokal öffnen:** `python3 -m http.server -d web`
- **Weiterlesen:** [Verkabelung](docs/verkabelung.md) · [Kalibrierung](docs/kalibrierung.md) · [Dateiformat](docs/dateiformat.md) · [Setup-Hinweise](docs/setup-hinweise.md) · [Vergleich mit Profi-Systemen](docs/profi-vergleich.md)

## Lizenz

[MIT](LICENSE). Die Schrift Barlow (in `web/fonts/`) steht unter der SIL Open Font License.
