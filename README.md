![Gabel mit Sensor-Box, Stahlfederdämpfer mit Schnurzug und die Box in Einzelteilen](docs/img/titel.webp)

# nisa-suspension

Zwei gedruckte Boxen messen über eine Schnur den Federweg von Gabel und Dämpfer. Ein **ESP32** nimmt die Fahrt auf, die **Webseite** wertet sie aus und sagt dir, welche Einstellung du als Nächstes ändern sollst. Gedacht als günstige Alternative zu ShockWiz, BYB oder Motion Instruments.

**[Auswertung öffnen](https://nisayera.github.io/nisa-suspension/)** · [Firmware aufspielen](https://nisayera.github.io/nisa-suspension/flash.html) · [Serieller Monitor](https://nisayera.github.io/nisa-suspension/monitor.html) · [Bauanleitung als Webseite](https://nisayera.github.io/nisa-suspension/bauen.html)

![Animation: Die Gabel federt ein, die Rolle in der Box dreht sich, die Kurve in der Auswertung läuft mit](docs/img/so-funktionierts.gif)

**So misst die Box:** Federt die Gabel ein, zieht ein Gummi die rote Schnur ein und die Rolle dreht sich. Auf der Rolle sitzt ein Magnet, darüber ein Winkelsensor (AS5600). Eine Umdrehung sind 76,2 mm Federweg, die Firmware zählt die Umdrehungen mit. Im Inneren braucht das nur 34 mm Platz für 200 mm Schnur, deshalb bleibt die Box kurz.

## Neu: Box V2

![Links die alte und die neue Box im gleichen Maßstab, in der Mitte die neue Box, rechts am Dämpfer](docs/img/v2-titel.webp)

Gleiche Messung, gut ein Drittel vom Platz. Eine Feder aus einem Rollmaßband ersetzt Gummi, Schlitten und Umlenkrolle, zwei Kugellager MR128ZZ tragen den Rotor, drei Schrauben halten alles.

**[Aufbau in 3D, Schritt für Schritt](https://nisayera.github.io/nisa-suspension/v2/)** · [Einkaufsliste und Druckplatten](https://nisayera.github.io/nisa-suspension/v2/#liste) · [Konstruktion](hardware/box-v2/)

| Gabel | V1 | V2 |
|---|---|---|
| Höhe am Tauchrohr | 138 mm | 55 mm |
| Platz (kleinster Quader) | 194 cm³ | 68 cm³ |
| Gedruckte Teile | 14 | 6 |
| Schrauben und Gewindeeinsätze pro Box | 15 und 13 | 3 und 3 |

**Noch nicht gedruckt und nicht gefahren.** Maße, Druckbarkeit und Festigkeit sind am Rechner geprüft, die Federkraft ist geschätzt. Die Maßbandfeder ist ein Verschleißteil. Firmware, Logger und Webseite sind für beide Boxen gleich, die Drehrichtung erkennt der Logger selbst. Die Anleitung ab hier beschreibt V1, die schon läuft.

![Die Box V2 zerlegt: Schrauben, Deckel, Feder, Lager, Rotor, Gehäuse, Platine und Sattel](docs/img/v2-explosion.webp)

| Auf einen Blick | |
|---|---|
| Messung | 1000 Hz, Gabel und Dämpfer gleichzeitig |
| Speicher | rund 50 Minuten im ESP32, mit microSD-Karte viele Stunden, beides mit 1000 Hz |
| Federweg | Gabel bis 180 mm, Dämpfer bis 65 mm Hub |
| Bedienung | Handy über das WLAN des Loggers, keine App nötig |
| Druck | ohne Stützen, jede Platte passt auf 256 × 256 mm |

## Inhalt

1. [Teile besorgen](#1-teile-besorgen)
2. [Drucken](#2-drucken)
3. [Box zusammenbauen](#3-box-zusammenbauen)
4. [An die Gabel](#4-an-die-gabel)
5. [An den Dämpfer](#5-an-den-dämpfer)
6. [Verkabeln](#6-verkabeln)
7. [Firmware aufspielen](#7-firmware-aufspielen)
8. [Einrichten](#8-einrichten)
9. [Fahren und auswerten](#9-fahren-und-auswerten)
10. [Fehler finden](#10-fehler-finden)
11. [Stand des Projekts](#stand-des-projekts), [Technik und Ordner](#technik-und-ordner)

---

## 1. Teile besorgen

Mengen für **beide** Boxen. Baust du nur eine, reicht jeweils die Hälfte.

**Elektronik**

| Teil | Menge | Worauf achten |
|---|---|---|
| ESP32-DevKit (WROOM, 30 Pins) | 1 | fürs kleine Gehäuse höchstens 51,8 × 29 mm |
| AS5600-Modul mit Magnet | 2 | Platine 23,5 × 23,5 mm. Der Magnet muss **diametral** magnetisiert sein, wie der beiliegende |
| Kabel mit 4 Adern | 2 × 80 cm | ein altes USB-Kabel geht auch |
| USB-Powerbank | 1 | darf bei kleinem Verbrauch nicht abschalten |

**Mechanik**

| Teil | Menge | Worauf achten |
|---|---|---|
| Geflochtene Angelschnur 0,25 mm, ab 15 kg | 3 m | kein Nylon, kein Fluorocarbon |
| Geflochtene Schnur, etwa 10 kg | 20 cm | Sollbruchstelle |
| Haushaltsgummi, 40 mm Durchmesser, 3 mm breit | 2 | plus Reserve |
| M3-Gewindeeinsätze, höchstens 5,7 mm lang | 30 | großer Logger: 32 |
| M3 × 8 | 20 | Zylinderkopf, Kopf höchstens 5,7 mm |
| M3 × 12 | 12 | |
| M3 × 10 | 4 | nur großer Logger |
| Unterlegscheiben M3 | 2 | |
| Kabelbinder 4,8 bis 7,6 mm breit, 300 mm | 6 | mit Platte 2b vier mehr |
| Bremszughülle, 5 mm außen | 30 bis 40 cm | nur Dämpfer |
| Reverse Travel & Sag Indicator 2.0 | 1 | nur Stahlfederdämpfer. Ohne ihn: Platte 2b |

Dazu ein Stück 1,75-mm-Filament, alter Schlauch, Sekundenkleber, eine Wäscheklammer, etwas PTFE- oder Silikonfett, Filz und Klettband. Kugellager brauchst du nicht. Mehr zur Elektronik und zu freiwilligen Sensoren (GPS, Beschleunigung, Radsensor) steht in der [Teileliste](docs/teileliste.md).

## 2. Drucken

![Alle sechs Druckplatten](docs/img/druckplatten.webp)

| Platte | Inhalt | Gewicht | Füllung |
|---|---|---|---|
| [**0**](web/druck/Platte-0-Passungstest.3mf) | Gabelhalter und Passungstest, **zuerst drucken** | 23 g | **100 %** |
| [**1**](web/druck/Platte-1-Gabel.3mf) | Box für die Gabel | 68 g | 25 % |
| [**2**](web/druck/Platte-2-Daempfer.3mf) | Box für den Dämpfer mit Reverse-Haltern | 68 g | 25 % |
| [**2b**](web/druck/Platte-2b-Daempfer-ohne-Reverse.3mf) | andere Halter, nur ohne Reverse-Indikator | 20 g | 25 % |
| [**3**](web/druck/Platte-3-Logger-klein.3mf) | kleines Logger-Gehäuse für angelötete Kabel | 22 g | 25 % |
| [**4**](web/druck/Platte-4-Logger-mit-Steckbrett.3mf) | großes Logger-Gehäuse für das Steckbrett | 120 g | 25 % |

Du brauchst Platte 3 **oder** 4. Einstellungen: **PETG**, Düse 0,4 mm, Schichthöhe 0,2 mm, 4 Wände, Gyroid, **keine Stützen**, Brim automatisch. PLA wird in der Sonne weich.

**Erst testen, dann den Rest drucken.** Mit Platte 0 prüfst du:

- Gleitlager lässt sich von Hand in den großen Sitz drücken, der Achsstift dreht sich darin leicht.
- Der Magnet passt in das Loch mit **drei** Punkten (4,2 mm).
- M3-Einsatz passt in das 4-mm-Loch, die Zughülle stramm in das 5,2-mm-Loch.
- Der Gabelhalter sitzt unter der originalen Luftkappe, und die Kappe greift noch **mindestens zwei volle Umdrehungen**.

Ist alles zu eng oder zu weit: X-Y-Lochkompensation in Schritten von 0,05 mm ändern.

<details>
<summary><b>Alle Einzelteile ansehen</b></summary>

![Übersicht der 24 gedruckten Teile](docs/img/teile.webp)

Jedes Teil gibt es als [STL](hardware/seilzug/stl) und [STEP](hardware/seilzug/step). Klickst du bei GitHub auf eine STL-Datei, kannst du sie direkt im Browser drehen. Das Modell ist parametrisch: [`hardware/seilzug/seilzug.py`](hardware/seilzug/seilzug.py) (CadQuery).

</details>

## 3. Box zusammenbauen

![Explosionszeichnung der Box](web/bauen/explosion.webp)

*Von links: Sättel, Deckel mit Lager, Achsstift, Rolle, Lager, Schlitten mit Umlenkrolle und Gummi, Gehäuse, Abstandsrahmen, Platine, Kappe.*

### Vorbereiten

1. **Gewindeeinsätze** bei etwa 230 °C bündig einschmelzen: außen am Gehäuse 4 um das runde Fenster und 2 darunter, innen 5 in die Schraubsäulen und 1 in das **unterste** Loch der Schlittenbahn. In den Einhänger einen in das große Loch.
2. **Magnet** bündig und mittig in den Zapfen der Rolle kleben, mit einem winzigen Tropfen.
3. **Achsstift** mit dem Kegel voran in die Rolle kleben.
4. **Schlitten:** zwei M3 × 8 von der Seite mit den Senkungen eindrehen. Die Umlenkrolle auf die Schraube mit dem kleinen Absatz stecken, sie muss frei drehen.

### Schnüre anknoten

![Rolle von beiden Seiten mit den Knotentaschen](web/bauen/rolle.webp)

Jedes Schnurende kommt an ein **Querstück**: 3 mm Filament, Schnur zweimal herum, dreimal verknotet, ein winziger Tropfen Sekundenkleber.

1. **Hauptschnur** (Gabel 70 cm, Dämpfer 70 cm plus Länge der Zughülle): durch die Knotentasche mit dem **seitlichen Loch** nach außen in die Gewinderille ziehen.
2. **Innenschnur** (25 cm): in die zweite Tasche stecken, sie kommt unten an der dünnen Rille heraus. Am anderen Ende auch ein Querstück. Abstand von Querstück zu Querstück: **Gabel 130 mm, Dämpfer 90 mm**, höchstens 2 mm daneben.

### Einlegen

<img src="web/bauen/innen.webp" width="380" alt="Offene Box, links ausgefedert, rechts eingefedert">

1. Je ein Gleitlager in Gehäuse und Deckel drücken, innen dünn fetten. Rolle mit dem Magnetzapfen ins Gehäuse stecken.
2. M3 × 12 als Haken in das unterste Loch drehen, bis unter dem Kopf **6,5 mm** Platz sind. Nicht tiefer.
3. Innenschnur **oben herum** nach links und nach unten legen, das Querstück rechts in den Schlitz im kleinen Steg hängen.
4. Schlitten in die Bahn legen, die Schlaufe um die Umlenkrolle. Gummi dreimal legen und zwischen Schlitten und Haken spannen.
5. **Spannen:** Hauptschnur lose lassen. Finger auf den Schlitten, Rolle **im Uhrzeigersinn** drehen, bis er oben anschlägt (Gabel etwa 2,5 Umdrehungen, Dämpfer gut eine). Als Kurbel passt ein 4er-Inbus in den Achsstift.
6. **Feststellen:** Ein Stück zurück, bis eines der großen Rollenlöcher genau oben steht. Eine **M3 × 12 von der Sensorseite** durch das kleine Loch über dem runden Fenster stecken. Die Rolle hält jetzt von allein.
7. Hauptschnur vom Knotenloch im Uhrzeigersinn nach links, dort gerade hoch und durch das Loch im Deckel fädeln. Deckel mit 5 × M3 × 12 handfest zuschrauben.
8. **Einziehen lassen:** Ans lose Ende quer einen Zahnstocher knoten. Schnur leicht festhalten, Sperrschraube herausziehen und langsam nachlassen. Das Gummi wickelt sie selbst in die Rillen.
9. Nur Gabel: einen Filzstopfen (5 mm rund, 6 mm lang) auf die Schnur ziehen und in das Loch drücken.

> [!IMPORTANT]
> **Der Test, der zählt:** Die Schnur muss sich mindestens **190 mm** (Gabel) oder **75 mm** (Dämpfer) herausziehen lassen. Häng dann **200 g** daran, etwa zwei Tafeln Schokolade: Das Gummi muss sie ganz hochziehen. Schafft es das nicht, leg das Gummi einmal mehr. Zieht es über 400 g hoch, einmal weniger.

### Sensor

Abstandsrahmen auflegen, Platine mit dem **Chip zur Box** darauf, 4 × M3 × 8 leicht anziehen. Kabel nach unten herausführen, Kappe oben einhaken und mit 2 × M3 × 8 festschrauben. Lötstellen auf der Chipseite bündig abknipsen.

## 4. An die Gabel

![Halter unter der Luftkappe: zerlegt, eingehängt und beim Aushängen](web/bauen/klemme.webp)

*1: Kappe ab, Halter auf den Sechskant, Kappe wieder drauf. 2: Schnur eingehängt. 3: Aushängen.*

1. Gabel ganz ausfedern. Blaue Luftkappe am **linken** Holm von Hand abschrauben. Das Ventil bleibt zu, es entweicht keine Luft.
2. Halter mit der Tasche nach unten auf den Sechskant stecken, **Arm nach außen**. Kappe **handfest** aufschrauben, ohne Zange. Der Halter darf nicht wackeln.
3. Zwei Sättel hinten auf die Box stecken, Schlauch darunter. Box außen an das Tauchrohr halten, **Oberkante knapp unter dem Abstreifer**, und mit zwei Kabelbindern zwischen den Stegen festziehen. Ein dritter sichert.
4. Schnur ganz herausziehen, **6 mm zurücklassen**, Klammer an den Stutzen setzen und die Schnur 4 cm unter dem Arm abschneiden.
5. **Sollbruchstelle:** ein 6 mm langes Querstück anknoten und daran die 10-kg-Schnur. Diese durch den Zapfen des Einhängers fädeln, gerade straff ziehen und unter der M3 × 8 mit Scheibe festklemmen. Bleibt ein Ast hängen, reißt nur die dünne Schnur.
6. **Prüfen:** Lenker ganz nach links und rechts drehen, dann voll einfedern. Nichts darf anstoßen, das Querstück bleibt über der Box.

<table>
<tr>
<td width="46%"><img src="web/bauen/gabel.webp" alt="Gabel mit Box, ausgefedert und eingefedert"></td>
<td><img src="docs/img/einhaenger.webp" alt="Einhänger aufgeschnitten und eingehängt"></td>
</tr>
</table>

**Nach jeder Fahrt aushängen:** Logger aus, Einhänger 3 mm anheben, Schnur seitlich aus der Kerbe ziehen und langsam zur Box laufen lassen. Sonst leiert das Gummi aus. **Vor der Fahrt** in dieselbe Kerbe zurück und erst dann den Logger einschalten. Nie mit ausgehängter Schnur fahren.

## 5. An den Dämpfer

### Stahlfeder mit Reverse-Indikator

![Dämpfer mit Reverse-Platten, gedruckten Haltern, Schnur und Zughülle](web/bauen/reverse.webp)

Die zwei Metallplatten des Reverse Travel & Sag Indicator bleiben unter der Feder. Nur das Teleskop kommt ab, dafür kommen zwei gedruckte Teile (türkis) hin.

1. Teleskop abschrauben: unten die M5, oben die zwei M3.
2. **Schnurteil** (lang, mit Fenster) von der Federseite an die untere Platte, M5 von hinten handfest eindrehen. Im Langloch ganz nach außen schieben, die offene Kerbe zeigt **weg von der Feder**.
3. **Hüllenteil** (kurz, zwei Ohren) von der Federseite an die obere Platte, mit den originalen M3.
4. Zughülle ablängen und entgraten, zwei Tropfen Silikonöl hinein, durch das große Plattenloch in das Hüllenteil stecken. Schnur mit einem alten Schaltzug durchziehen, das andere Ende kommt in die Box.
5. Box mit zwei Sätteln und drei Kabelbindern an den Rahmen. Hülle in weitem Bogen verlegen: Radius mindestens 5 cm, zusammen höchstens ein halber Kreis.
6. Schnur ganz herausziehen, 5 mm zurücklassen, durch den Einhänger fädeln und festklemmen.
7. **Prüfen:** Ausgefedert müssen zwischen den gedruckten Teilen **10 mm mehr Platz sein als der Dämpferhub**, bei 65 mm Hub also 75 mm. Dann langsam voll einfedern, nichts darf Feder oder Rahmen berühren.

### Luftdämpfer oder ohne Reverse-Indikator

![Dämpfer mit Hüllenhalter, Zughülle, Box am Rahmen und Anker an der Schwinge](web/bauen/daempfer.webp)

Dafür ist Platte 2b: Der **Hüllenhalter** kommt mit Schlauch und zwei Kabelbindern an den Ausgleichsbehälter, der **Anker** auf die Schwinge dicht hinter dem Dämpferauge, die Box an eine freie Stelle am Rahmen. Die Schnur soll zwischen Halter und Anker parallel zum Dämpfer laufen, das Ende wie an der Gabel mit Sollbruchstelle. Alle Schritte stehen in der [Bauanleitung](https://nisayera.github.io/nisa-suspension/bauen.html#daempfer).

## 6. Verkabeln

![Schaltplan: ESP32 mit zwei AS5600 und freiwilligem microSD-Modul](docs/img/verkabelung.webp)

*Die Reihenfolge der Pins ist nicht bei jedem ESP32 gleich. Maßgeblich ist der Aufdruck.*

| AS5600 | Gabel | Dämpfer | altes USB-Kabel |
|---|---|---|---|
| VCC | 3V3 | 3V3 | Rot |
| GND und DIR | GND | GND | Schwarz |
| SDA | GPIO 25 | GPIO 21 | Grün |
| SCL | GPIO 26 | GPIO 22 | Weiß |

<details>
<summary><b>Pinout zum Löten, von vorn und von hinten</b></summary>

<table><tr>
<td><img src="docs/img/pinout-vorn.webp" alt="Pinout des ESP32 von vorn mit Kabelfarben"></td>
<td><img src="docs/img/pinout-hinten.webp" alt="Pinout des ESP32 von der Lötseite, spiegelverkehrt"></td>
</tr></table>

</details>

- **DIR muss an GND**, sonst springt der Wert. Ein kurzer Draht direkt auf der Platine reicht.
- Nimmst du ein USB-Kabel: **erst beide Stecker abschneiden**, damit nie 5 V auf den Sensor kommen.
- Kabel unter 1 m halten und zur Gabel eine Schlaufe am Steuerrohr lassen.
- **microSD ist freiwillig.** Module mit Aufdruck 3V3 nur an 3V3 anschließen, 5 V können Karte und ESP32 zerstören. Die Karte muss **FAT32** sein, große Karten sind ab Werk exFAT.

![Beide Logger-Gehäuse mit ESP32](docs/img/logger.webp)

Taster, GPS, Beschleunigungs- und Radsensor: [Verkabelung im Detail](docs/verkabelung.md).

## 7. Firmware aufspielen

Am Computer in **Chrome oder Edge** [die Flash-Seite](https://nisayera.github.io/nisa-suspension/flash.html) öffnen, ESP32 per USB anstecken und auf „ESP32 verbinden und flashen“ klicken. GitHub baut die Firmware bei jeder Änderung neu.

Beim Einschalten misst der Logger alle Leitungen und schreibt im Klartext, was fehlt. Zu sehen im [seriellen Monitor](https://nisayera.github.io/nisa-suspension/monitor.html) oder am Handy unter `http://192.168.4.1/test`.

<details>
<summary>Mit der Arduino IDE, zum Beispiel für ein eigenes WLAN-Passwort</summary>

1. Unter *Einstellungen* bei „Zusätzliche Boardverwalter-URLs“ `https://espressif.github.io/arduino-esp32/package_esp32_index.json` eintragen.
2. Im Boardverwalter „esp32 by Espressif Systems“, Version **4.0.0**, installieren.
3. Board „ESP32 Dev Module“ wählen, [`fahrwerk_logger.ino`](firmware/fahrwerk_logger/fahrwerk_logger.ino) öffnen und hochladen. Weitere Bibliotheken sind nicht nötig.

</details>

## 8. Einrichten

![Die Seite des Loggers am Handy: Live-Kurve, Aufnahme, Werte nach der Fahrt, Einrichten](docs/img/logger-seite.webp)

1. Handy mit dem WLAN **Fahrwerk-Logger** verbinden (Passwort `federweg123`) und <http://192.168.4.1> öffnen.
2. Auf **Einrichten** tippen und für Gabel und Dämpfer die Schritte durchgehen. Der **Einbau-Check** misst dabei die Schnur und sagt, ob die Box in der richtigen Höhe sitzt.
3. Sitzt die Box schon richtig, reicht: Rad anheben, bis es ganz ausgefedert ist, und **Nur Nullpunkt setzen**.
4. Nach Schritt 3 einmal kräftig einfedern (Gabel mindestens 72 mm, Dämpfer 26 mm), entlasten und 2 Sekunden stillhalten. Beide Werte müssen dabei steigen und auf etwa 0 zurückgehen. Daran erkennt der Logger die Drehrichtung. Fehlt noch etwas, steht es auf der Seite. Am Ende steht dort „Fertig eingerichtet, Magnet gut“.
5. In der [Auswertung](https://nisayera.github.io/nisa-suspension/#einst) unter *Einstellungen* Federweg und Dämpferhub deines Rads eintragen.

Der Nullpunkt bleibt gespeichert. Schalte den Logger immer erst ein, **wenn die Schnur eingehängt ist und niemand auf dem Rad sitzt**, sonst kann er sich um eine Umdrehung verzählen. Mehr dazu: [Kalibrierung](docs/kalibrierung.md).

## 9. Fahren und auswerten

1. Ruhig mit Fahrgewicht aufs Rad stellen, daraus wird der Sag berechnet. Auf der Logger-Seite den **roten Knopf** tippen. Oder unter *Einrichten, Logger* **Automatisch aufnehmen** einschalten, dann startet und endet der Logger von selbst.
2. Abfahren. Pins für Start und Ziel setzt du auf der Seite oder mit der BOOT-Taste am ESP32. Zum Beenden den roten Knopf 1 Sekunde halten.
3. Auf der Logger-Seite **Auswerten** tippen, das geht ohne Internet. Oder die Datei `RUN_xxxx.BIN` herunterladen und in der [Auswertung](https://nisayera.github.io/nisa-suspension/) öffnen. Eine GPX-Datei von Strava oder Komoot lässt sich dazuladen.
4. Hinweise lesen, **eine** Einstellung ändern, noch einmal fahren, Läufe vergleichen.

![Verlauf und Kennzahlen in der Auswertung](docs/img/auswertung-verlauf.png)

**Das kann die Webseite:**

- **Setup-Hinweise** in Klicks („HSC 1 bis 2 Klicks zu“) und **Zum Ideal**: Du trägst dein Setup ein und bekommst Zielwerte. [So entstehen sie](docs/setup-hinweise.md)
- Federweg über die Zeit, Sag, Durchschläge, Sprünge und Landungen
- Histogramme für Federweg und Geschwindigkeit, getrennt nach Druck- und Zugstufe
- Balance zwischen Gabel und Heck, Pack-down, Pogo und Wippen
- Läufe speichern, vergleichen und mit 0 bis 10 bewerten, Profile für mehrere Räder
- Tempo, Strecke, Bremsphasen und Karte aus GPS oder GPX
- CSV-Export, Bericht als PDF, läuft offline und als App auf dem Handy
- Alle Daten bleiben im Browser, es wird nichts hochgeladen

**Das kann die Seite auf dem Logger:**

- **Live-Kurve** von Gabel und Dämpfer, direkt nach der Fahrt Maximum, Mittel, Durchschläge und Hübe
- **Sag messen** und **Zugstufe testen**: aufsitzen, die Messung startet von selbst
- **Automatisch aufnehmen**: startet beim Fahren, endet nach 2 Minuten Stillstand
- Hubzähler je Achse, mit Erinnerung an die Feder der Box V2
- Auswertung ohne Internet, helle Darstellung für die Sonne

<details>
<summary>Bild: Setup-Hinweise und Histogramme</summary>

![Setup-Hinweise und Histogramme](docs/img/auswertung-hinweise.png)

</details>

**Ohne Hardware ausprobieren:** Auf der Webseite auf „Demo-Lauf laden“ klicken. Die Beispieldatei liegt in [`beispiel/`](beispiel/).

## 10. Fehler finden

| Was du siehst | Was hilft |
|---|---|
| „Kein Sensor angeschlossen“ | `http://192.168.4.1/test` öffnen, dort steht für jedes Kabel, was fehlt |
| „Kein Magnet“ oder „zu schwach“ | Magnet sitzt zu tief oder die Platine verkehrt herum. Der Chip zeigt zur Box |
| Wert springt wild | DIR nicht an GND, oder der Magnet ist nicht diametral magnetisiert |
| Lesefehler steigen | Kabel zu lang oder Wackelkontakt. Sonst je 4,7 kΩ von SDA und SCL nach 3V3 |
| Weg stimmt um genau 76 mm nicht | beim Einschalten war das Fahrwerk belastet. Entlasten und neu starten |
| Weg bleibt vor dem Ende stehen | zu wenig Schnurreserve: ganz herausziehen, 6 mm zurücklassen, neu festklemmen |
| Schnur hängt nach Schlägen durch | Gummi zu schwach, 200-g-Test wiederholen |
| SD-Karte wird nicht erkannt | FAT32? Eingerastet? An 3V3? Sonst sagt `/test` den Grund |
| Logger geht nach kurzer Zeit aus | Die Powerbank schaltet bei kleinem Verbrauch ab, andere nehmen |
| Handy verlässt das WLAN | „trotzdem verbunden bleiben“ wählen. Die Aufnahme läuft auch ohne Handy weiter |

## Stand des Projekts

Das Projekt ist im Aufbau. Ehrlich, was geprüft ist und was nicht:

- **Auf echter Hardware gelaufen:** ESP32, WLAN-Seite, beide Sensoren und eine 128-GB-Karte werden erkannt.
- **Nur am Rechner geprüft:** Umdrehungen mitzählen, interner Speicher, Auswertung mit simulierten Fahrten.
- **Gerade im Bau:** Die Seilzug-Box ist konstruiert, simuliert und wird gedruckt, aber noch nicht gefahren.
- Die Schwellen der Setup-Hinweise sind Richtwerte und noch nicht an echten Fahrten abgeglichen.
- Der Radweg hinten wird aus dem Dämpferhub berechnet, geschätzt oder über eine selbst gemessene Kurve.

## Technik und Ordner

```
firmware/   ESP32-Firmware (Arduino) und ein Test, der sie am Rechner laufen lässt
web/        Auswertung, Flash-Seite, Monitor, Bauanleitung und Druckplatten (ohne Build-Schritt)
hardware/   Seilzug-Box V1 (seilzug) und V2 (box-v2): parametrisches Modell, STEP, STL
docs/       Verkabelung, Kalibrierung, Dateiformat, Setup-Hinweise
tools/      auswertung.py für die Kommandozeile
beispiel/   Beispielaufnahme
```

- **Firmware:** Ein Task misst mit 1000 Hz, ein zweiter schreibt aus einem Ringpuffer. `python3 firmware/test/alles.py` lässt die echte Firmware am Rechner laufen: Fahrten, voller Speicher, Stromausfälle, vertauschte Kabel. GitHub macht das bei jeder Änderung.
- **Webseite lokal öffnen:** `python3 -m http.server -d web`
- **Weiterlesen:** [Verkabelung](docs/verkabelung.md) · [Kalibrierung](docs/kalibrierung.md) · [Dateiformat](docs/dateiformat.md) · [Setup-Hinweise](docs/setup-hinweise.md) · [Konstruktion der Gabelhalterung](hardware/gabel-seilzug.md) · [Vergleich mit Profi-Systemen](docs/profi-vergleich.md)

## Lizenz

[MIT](LICENSE). Die Schrift Barlow (in `web/fonts/`) steht unter der SIL Open Font License.
