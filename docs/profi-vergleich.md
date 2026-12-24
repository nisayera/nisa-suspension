# Vergleich mit den Profi-Systemen

Stand: Dezember 2026. Verglichen habe ich mit der Anleitung von MotionIQ (Motion Instruments), dem Test der BYB-Software V3 Pro bei enduro-mtb.com und der ShockWiz-Beschreibung im App Store. Die Spalte „nisa-suspension“ gilt für den Code im Repo, getestet mit simulierten Daten.

| Funktion | Profi-Systeme | nisa-suspension |
|---|---|---|
| Federweg über der Zeit mit Zoom | MotionIQ: Waveform-Viewer | ja |
| Min, Max, Mittel, 95 %-Wert, Anzahl Bewegungen | MotionIQ | ja, Hübe gezählt mit Mindesthub und Mindestdauer |
| Histogramm Federweg (20 Klassen) und Geschwindigkeit | MotionIQ, BYB | ja |
| Low- und Highspeed getrennt | BYB: Auto Tuning | ja, Grenze einstellbar |
| Histogramm der Bewegungslängen und Geschwindigkeit je Hub (Druck und Zug) | MotionIQ | ja |
| Balance Gabel gegen Heck als Streudiagramm mit Ausgleichsgerade | MotionIQ | ja, Alles/Druck/Zug |
| Federweg-Nutzung über die Zeit („Stack View“) | BYB | ja, als Heatmap |
| Automatische Setup-Vorschläge | BYB: Auto Tuning (Sag, Durchschlag, LS/HS Druck und Zug); MotionIQ: keine, nur Zielwerte im Leitfaden | ja, „Zum Ideal“ mit Zielwerten aus deinem Setup |
| Durchschläge und Sprünge | ShockWiz: Sprungzähler; MotionIQ: über maximale Position | ja, mit Landetiefe |
| Statischer und dynamischer Sag | MotionIQ | ja, Stand-Sag aus der längsten ruhigen Stelle am Anfang der Aufnahme, dazu live am Logger |
| Läufe vergleichen (A/B) | MotionIQ, BYB | ja, mit Setup-Änderungen |
| Notizen, Setup, Bewertung 0 bis 10, Stichwörter | MotionIQ | ja, mit Filter (ohne Diktat) |
| Hebelverhältnis des Hinterbaus | MotionIQ rechnet mit Geometrie und Leverage | aus gemessenen Punkten (Dämpferhub zu Radweg) oder geschätzter Progression, mit Kurvenansicht |
| Rohdaten-Export | BYB: nur in der Pro-Version | ja, CSV und alle Läufe als JSON |
| Abtastrate | BYB: 500 Hz (V3), 1000 Hz (V3 Pro) | 1000 Hz, auch ohne SD-Karte (mit Karte dazu 500 Hz Beschleunigung, 5 Hz GPS) |
| Pins setzen und Abschnitt zwischen Pins auswerten | MotionIQ (per App oder Lenkertaste) | ja, auf der Logger-Seite am Handy oder per Taster |
| Bericht drucken oder als PDF | – | ja |
| GPS, Karte, Geschwindigkeit | MotionIQ (mit Export als GPX, KML, Strava) | ja, mit GPS-Modul oder Radsensor; Karte ohne Kartenhintergrund, Export als GPX |
| Beschleunigung, Vibration, Bremsen | MotionIQ (g-Kräfte, Vibration), BYB V3 Pro (Beschleunigungs- und Drehratensensor) | ja, mit MPU-6050 (ohne Drehrate); Bremsphasen aus dem Tempo |
| Erkennung von Pogo, Pack-down, Bob | ShockWiz | ja, mit Sprung zur Stelle im Verlauf |
| Bike-Profile mit mehreren Rädern | MotionIQ, ShockWiz | ja, je Bike Kalibrierung, Federwege und Setup |
| Cloud und Teilen | MotionIQ | nein, bewusst alles lokal; Teilen per JSON-Datei |

## Was noch fehlt

- **Kartenhintergrund:** Die Strecke wird ohne Karte darunter gezeichnet, weil die Seite keine Daten an fremde Server schicken soll. Die GPX-Datei lässt sich in jeder Karten-App öffnen.
- **Drehrate (Gyroskop):** Der MPU-6050 könnte sie liefern, sie wird aber noch nicht aufgezeichnet.
- **Strava-Segmente und Cloud:** bewusst nicht eingebaut.
- **Bremsdruck oder Bremshebel-Sensor:** gibt es bei keinem der drei Systeme als Standard. Bremsphasen kommen hier aus dem Tempo.

## Quellen

- MotionIQ User Guide, Motion Instruments: <https://cdn.shopify.com/s/files/1/0050/4997/4819/files/MotionIQ_User_Guide_10.pdf>
- BYB Tech Telemetry V3 Pro im Test, enduro-mtb.com: <https://enduro-mtb.com/en/byb-tech-telemetry-v3-pro-test/>
- BYB Telemetry V3 Kaufdetails und Rohdaten-Export: <https://www.vitalmtb.com/comment/647836>
- ShockWiz im App Store: <https://apps.apple.com/us/app/-/id1134836462>
