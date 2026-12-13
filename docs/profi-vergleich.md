# Vergleich mit den Profi-Systemen

Stand: Dezember 2026. Verglichen habe ich mit der Anleitung von MotionIQ (Motion Instruments), dem Test der BYB-Software V3 Pro bei enduro-mtb.com und der ShockWiz-Beschreibung im App Store. Die Spalte „nisa-suspension“ gilt für den Code im Repo, getestet mit simulierten Daten.

| Funktion | Profi-Systeme | nisa-suspension |
|---|---|---|
| Federweg über der Zeit mit Zoom | MotionIQ: Waveform-Viewer | ja |
| Min, Max, Mittel, 95 %-Wert, Anzahl Bewegungen | MotionIQ | Min/Max/Mittel/95 %: ja, Anzahl Bewegungen: nein |
| Histogramm Federweg (20 Klassen) und Geschwindigkeit | MotionIQ, BYB | ja |
| Low- und Highspeed getrennt | BYB: Auto Tuning | ja, Grenze einstellbar |
| Histogramm der Bewegungslängen (Druck und Zug) | MotionIQ | nein |
| Balance Gabel gegen Heck als Streudiagramm mit Ausgleichsgerade | MotionIQ | ja, Alles/Druck/Zug |
| Federweg-Nutzung über die Zeit („Stack View“) | BYB | ja, als Heatmap |
| Automatische Setup-Vorschläge | BYB: Auto Tuning (Sag, Durchschlag, LS/HS Druck und Zug); MotionIQ: keine, nur Zielwerte im Leitfaden | ja, „Zum Ideal“ mit Zielwerten aus deinem Setup |
| Durchschläge und Sprünge | ShockWiz: Sprungzähler; MotionIQ: über maximale Position | ja, mit Landetiefe |
| Statischer und dynamischer Sag | MotionIQ | ja, Stand-Sag aus den ersten 2 Sekunden |
| Läufe vergleichen (A/B) | MotionIQ, BYB | ja, mit Setup-Änderungen |
| Notizen, Setup, Bewertung 0 bis 10 | MotionIQ | ja (ohne Stichwörter und Diktat) |
| Hebelverhältnis des Hinterbaus | MotionIQ rechnet mit Geometrie und Leverage | über die Kalibriertabelle (Winkel zu Radweg), mit Kurvenansicht |
| Rohdaten-Export | BYB: nur in der Pro-Version | ja, CSV und alle Läufe als JSON |
| Abtastrate | BYB: 500 Hz (V3), 1000 Hz (V3 Pro) | 1000 Hz |
| Bericht drucken oder als PDF | – | ja |
| GPS, Karte, Strava, Geschwindigkeit | MotionIQ | nein, braucht Zusatzhardware |
| Beschleunigung, Vibration, Bremsen | MotionIQ (g-Kräfte, Vibration), BYB V3 Pro (Beschleunigungs- und Drehratensensor) | nein, braucht Zusatzhardware |
| Erkennung von Pogo, Pack-down, Bob | ShockWiz | nein |
| Bike-Profile mit mehreren Rädern | MotionIQ, ShockWiz | nein |
| Cloud und Teilen | MotionIQ | nein, bewusst alles lokal; Teilen per JSON-Datei |

## Was als Nächstes fehlt

In dieser Reihenfolge würde ich es angehen:

1. **Mindesthub und Mindestdauer als Filter** (MotionIQ nutzt 10 mm als Standard), damit Rauschen nicht in die Geschwindigkeits-Histogramme geht.
2. **Histogramme der Bewegungslängen** für Druck- und Zugstufe.
3. **Bike-Profile:** mehrere Räder mit eigener Kalibrierung und eigenem Setup.
4. **Erkennung von Pack-down und Pogo** aus dem Federwegverlauf (Zug langsamer als die Folgeschläge, Schwingung nach einem Schlag).
5. **Beschleunigungssensor** (z. B. MPU-6050 am selben I²C-Bus): g-Kräfte und Vibration, Bremsphasen.
6. **GPS-Modul** (z. B. NEO-6M über UART): Geschwindigkeit und Streckenkarte, Aufnahme zwischen zwei Markierungen.
7. **Radgeschwindigkeit** per Hall-Sensor am Bremsscheiben- oder Speichenmagneten.

Punkt 1 bis 4 sind reine Software und gehen ohne neue Teile. Punkt 5 bis 7 brauchen Hardware und eine neue Version des Dateiformats (Kanalmaske ist dafür schon vorgesehen).

## Quellen

- MotionIQ User Guide, Motion Instruments: <https://cdn.shopify.com/s/files/1/0050/4997/4819/files/MotionIQ_User_Guide_10.pdf>
- BYB Tech Telemetry V3 Pro im Test, enduro-mtb.com: <https://enduro-mtb.com/en/byb-tech-telemetry-v3-pro-test/>
- BYB Telemetry V3 Kaufdetails und Rohdaten-Export: <https://www.vitalmtb.com/comment/647836>
- ShockWiz im App Store: <https://apps.apple.com/us/app/-/id1134836462>
