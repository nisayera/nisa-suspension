# Verkabelung

- [Logger V3](#logger-v3-xiao-esp32s3) mit XIAO ESP32S3, die aktuelle Version
- [Logger V1 und V2](#logger-v1-und-v2-esp32-devkit) mit ESP32 DevKit, auch mit microSD, GPS, Beschleunigungs- und Radsensor

## Logger V3 (XIAO ESP32S3)

<img src="img/v3-verkabelung.webp" width="620" alt="Verkabelung des Loggers V3, Blick auf die Lötseite">

| AS5600 | Gabel | Dämpfer |
|---|---|---|
| VCC (Rot) | D3, GPIO 4 | D10, GPIO 9 |
| SDA (Grün) | D4, GPIO 5 | D9, GPIO 8 |
| SCL (Weiß) | D5, GPIO 6 | D8, GPIO 7 |
| GND (Schwarz) und DIR | GND | GND |

- Die Sensoren bekommen ihren Strom aus D3 und D10, **nicht** aus 3V3. So kann der Logger sie beim Ausschalten vom Akku trennen und einen Kurzschluss erkennen.
- Der Akku kommt an die zwei eckigen Pads auf der Rückseite, Minus neben D2, Plus neben D3. Die runden Punkte D+ und D− daneben gehören zum USB.
- **Akkuanzeige, freiwillig:** zwei gleiche Widerstände (100 bis 470 kΩ, zum Beispiel 220 kΩ) in Reihe von Akku-Plus nach GND, die Mitte an D0. Der Logger erkennt sie selbst. Ohne sie zeigt er keinen Akkustand und warnt nicht, bevor der Akku leer ist.
- REC ist die BOOT-Taste des Boards (GPIO 0), die LED liegt auf GPIO 21.
- microSD, GPS, Beschleunigungs- und Radsensor gibt es an V3 nicht.

Der Rest dieser Seite, vom Anschlusstest bis zum GPS vom Handy, gilt für alle Logger. Nur die Tabellen mit GPIO-Nummern gehören zum DevKit.

## Logger V1 und V2 (ESP32 DevKit)

![Schaltplan](img/verkabelung.webp)

### Pinout zum Löten

<table><tr>
<td><img src="img/pinout-vorn.webp" alt="Pinout des ESP32 von vorn mit Kabelfarben"></td>
<td><img src="img/pinout-hinten.webp" alt="Pinout des ESP32 von der Lötseite, spiegelverkehrt"></td>
</tr></table>

Gilt für das ESP32-DevKit mit 30 Pins. Maßgeblich ist immer der Aufdruck auf der Platine.

Alle Pins stehen am Anfang von [`firmware/fahrwerk_logger/fahrwerk_logger.ino`](../firmware/fahrwerk_logger/fahrwerk_logger.ino) und lassen sich dort ändern.

## AS5600 hinten (Wire, I²C-Bus 0)

| AS5600 | ESP32 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| SDA | GPIO 21 |
| SCL | GPIO 22 |
| DIR | GND (muss angeschlossen sein) |

## AS5600 Gabel (Wire1, I²C-Bus 1), optional

| AS5600 | ESP32 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| SDA | GPIO 25 |
| SCL | GPIO 26 |
| DIR | GND |

**Altes USB-Kabel nehmen:** Rot = VCC, Schwarz = GND, Grün = SDA, Weiß = SCL. Vorher beide Stecker abschneiden, damit nie 5 V auf den Sensor kommen. DIR mit einem kurzen Draht direkt auf der Platine an GND löten.

Beide Sensoren haben dieselbe I²C-Adresse (0x36). Deshalb hängt jeder an einem eigenen Bus, ein Multiplexer ist nicht nötig. Die Firmware erkennt beim Start automatisch, welche Sensoren angeschlossen sind.

## Beschleunigungssensor MPU-6050 (optional)

Hängt am selben Bus wie der Hinterbau-Sensor. Die Adressen unterscheiden sich (0x68 und 0x36).

| MPU-6050 | ESP32 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| SDA | GPIO 21 |
| SCL | GPIO 22 |
| AD0 | GND (Adresse 0x68) |

Den Sensor fest im Logger-Gehäuse verschrauben, nicht nur kleben, sonst misst er das Wackeln der Platine. Die Achsrichtung ist egal: Die Auswertung nutzt den Betrag der Beschleunigung.

## GPS NEO-6M oder NEO-M8N (optional)

| GPS-Modul | ESP32 |
|---|---|
| VCC | 3V3 (bei Modulen mit eigenem Spannungsregler auch 5V) |
| GND | GND |
| TX | GPIO 16 |
| RX | GPIO 17 |

Die Firmware stellt u-blox-Empfänger auf 5 Positionen pro Sekunde um. Die Antenne braucht freie Sicht nach oben, also mit der Keramikseite nach oben und nicht unter Metall. Vor der Abfahrt auf der Live-Seite warten, bis dort ein Fix steht.

## Radsensor (optional)

Ein Hall-Schalter wie der A3144 (oder ein Reedkontakt) an der Gabel, ein Magnet an einer Speiche oder an der Bremsscheibenschraube.

| Hall-Sensor | ESP32 |
|---|---|
| VCC | 3V3 |
| GND | GND |
| OUT | GPIO 27 (interner Pull-up ist an) |

Auf der Webseite unter *Einstellungen* den Radumfang und die Anzahl der Magnete eintragen. Ohne Radsensor nimmt die Auswertung das Tempo vom GPS.

## microSD-Modul (SPI), optional

Ohne Karte nimmt der Logger verlustfrei gepackt in den internen Speicher auf: 1000 Hz, nur Federwege, rund 50 Minuten (mit 500 Hz rund 80, umstellbar auf der Logger-Seite). Das reicht, du brauchst kein Modul. Eine Karte ist nur für Beschleunigung, GPS und Radsensor nötig.

| Modul | ESP32 |
|---|---|
| CS | GPIO 5 |
| SCK | GPIO 18 |
| MISO | GPIO 19 |
| MOSI | GPIO 23 |
| VCC | **3V3**, wenn am Modul „3V3“ steht (kleine Platine, nur Widerstände darauf). Nur größere Module mit Spannungsregler und Aufdruck „5V“ kommen an 5V/VIN |
| GND | GND |

Achtung: Ein Modul mit Aufdruck 3V3 gibt die angelegte Spannung ungebremst an Karte und ESP32 weiter. An 5V können beide kaputtgehen. Die Karte muss FAT32 sein, Karten ab 64 GB sind ab Werk exFAT.

## Anschlusstest

Beim Einschalten misst der Logger jede Leitung und schreibt im Klartext, was fehlt. Zu sehen im [seriellen Monitor](https://nisayera.github.io/nisa-suspension/monitor.html) oder am Handy im WLAN des Loggers unter `http://192.168.4.1/test`. Nach dem Umstecken den Logger kurz vom Strom nehmen, dann misst er neu.

Vertauschte Datenkabel am SD-Modul (CS, CLK, MISO, MOSI) erkennt der Logger selbst und benutzt sie so. 3V3 und GND müssen stimmen.

## Bedienung

| Bauteil | ESP32 |
|---|---|
| Taster | **BOOT** auf dem DevKit (GPIO 0), nichts anzulöten |
| Zweiter Taster, freiwillig | GPIO 4 gegen GND (interner Pull-up, kein Widerstand nötig) |
| LED | GPIO 2 (Onboard-LED bei den meisten Boards) |

Beide Taster können dasselbe:

- **im Leerlauf kurz drücken:** Aufnahme starten
- **während der Aufnahme kurz drücken:** Pin setzen, z. B. oben am Start und unten im Ziel. Auf der Webseite lässt sich dann mit einem Klick der Abschnitt zwischen zwei Pins auswählen.
- **während der Aufnahme 2 Sekunden halten:** Aufnahme beenden

BOOT nicht beim Einschalten gedrückt halten. Der ESP32 wartet dann auf neue Firmware und der Logger startet nicht.

LED-Zustände:

- **kurzer Blitz alle 3 Sekunden:** bereit, WLAN ist an
- **an:** Aufnahme läuft (kurz aus: Pin gesetzt)
- **an, flackert jede Sekunde:** Aufnahme läuft, aber der Speicher reicht keine 2 Minuten mehr oder ein Sensor liefert nichts
- **schnelles Blinken:** Fehler (kein Sensor gefunden, Magnet fehlt oder sitzt falsch, kein Speicher). Einige Sekunden schnelles Blinken nach dem Drücken: Die Aufnahme konnte nicht starten, meist ist der Speicher voll.

## Magnet und Abstand

Der Magnet sitzt in der Rolle der Seilzug-Box, der Sensor außen am Gehäuse genau darüber, mit **0,5 bis 3 mm Luftspalt**. Der gedruckte Abstandsrahmen ergibt rund 1,3 mm.
Die Logger-Seite bewertet das Signal mit „gut“, „grenzwertig“ oder „zu schwach / zu stark“ und sagt, was zu tun ist. „Grenzwertig“ misst noch richtig, hat aber wenig Reserve. Stahl-Kugellager direkt neben dem Magneten schwächen das Feld etwas, dafür ist die Bewertung mit Absicht nicht zu streng.

## Bedienung übers Handy

Der ESP32 spannt ein eigenes WLAN **Fahrwerk-Logger** auf (Passwort `federweg123`, bitte in der Firmware ändern). Unter <http://192.168.4.1> kannst du:

- die Aufnahme **starten** (roter Knopf), Pins setzen und **beenden** (roten Knopf 1 Sekunde halten)
- den Federweg der letzten 8 Sekunden als Kurve sehen und beide Seilzug-Boxen **einrichten** (Einbau-Check und Nullpunkt)
- Sag messen: aufsitzen, stillhalten, Ergebnis ablesen
- die Zugstufe testen: einmal kräftig einfedern, die Seite zeigt, wie schnell beide Seiten zurückkommen und ob sie nachschwingen
- **automatisch aufnehmen** lassen: Der Logger startet nach drei Hüben über 20 mm in 10 Sekunden und endet nach 2 Minuten Stillstand. Solange die Seite offen ist, startet er nicht von selbst. Ab Werk ist das aus
- nach der Fahrt Maximum, Mittel, Durchschläge und Hübe ablesen
- Magnet und Lesefehler prüfen
- den **Hubzähler** je Achse sehen (Hübe über 20 mm und Schnurweg). Bei der Box V2 erinnert er ab 25.000 Hüben daran, nach der Feder zu sehen
- eine Aufnahme direkt **auswerten**, ohne Internet
- die Aufnahmen **herunterladen oder löschen**

Das WLAN bleibt während der Aufnahme an. Der Messtakt läuft auf dem zweiten Prozessorkern mit hoher Priorität und wird davon nicht gebremst. Ob trotzdem Messwerte fehlen, zeigt die Seite während der Aufnahme als „verlorene Messwerte“.

## GPS vom Handy

Ein GPS-Modul ist nicht nötig. Nimm die Fahrt parallel mit einer Handy-App auf, die GPX exportieren kann (Strava, Komoot oder eine GPS-Logger-App). **Öffne nach dem Einschalten einmal die Logger-Seite am Handy**: Dabei übernimmt der Logger die Uhrzeit und behält sie, bis er aus ist. Danach kannst du über die Seite oder am Taster starten, und die Auswertung ordnet die GPX-Datei sekundengenau zu („GPS vom Handy (GPX) zuordnen“ im Verlauf). War kein Handy verbunden, legt die Auswertung den Anfang der GPX auf den Anfang der Aufnahme. Das ist dann nur ungefähr richtig.
