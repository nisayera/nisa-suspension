# Wie die Setup-Hinweise entstehen

Die Hinweise auf der Webseite sind **regelbasiert**. Es gibt kein Modell und keine Statistik hinter einer „perfekten“ Einstellung. Die Schwellen sind meine Richtwerte aus gängiger Fahrwerksabstimmung und noch **nicht mit echten Fahrten abgeglichen**. Wenn ein Hinweis nicht zu deinem Gefühl passt, gewinnt dein Gefühl. Die Regeln stehen in der Funktion `advise()` in [`web/core.js`](../web/core.js).

## Kennzahlen

| Kennzahl | Berechnung |
|---|---|
| Stand-Sag | Mittlerer Federweg der **ersten 2 Sekunden** der Aufnahme, nur wenn dort Ruhe herrscht. Also: Aufnahme starten, ruhig mit Fahrgewicht auf dem Bike stehen, dann losfahren |
| Durchschlag | Federweg erreicht 97 % und fällt danach wieder unter 90 % |
| Zeit über 90 % | Anteil der Aufnahme in den letzten 10 % des Federwegs |
| Sprung | Mindestens 120 ms lang unter 3 % Federweg. Die Landung ist der größte Federweg in den folgenden 600 ms |
| Druck- und Zugstufe | Bewegungsgeschwindigkeit der Radachse. Unter 20 mm/s zählt als Stillstand |
| Low/High-Speed | Grenze einstellbar, Vorgabe 200 mm/s |

## Regeln

| Hinweis | Auslöser |
|---|---|
| Sag zu klein oder zu groß | Mehr als 2 Prozentpunkte außerhalb des eingestellten Ziels (Vorgabe Gabel 15 bis 20 %, Dämpfer 25 bis 32 %) |
| Durchschläge | Mindestens 3 Durchschläge oder mehr als 3 % der Zeit über 90 %. Ob mehr Highspeed- oder Lowspeed-Druckstufe vorgeschlagen wird, hängt davon ab, ob mehr als 35 % der Druckbewegungen im Highspeed liegen |
| Zu wenig Federweg genutzt | Maximum unter 78 % bei mindestens 20 s Auswertung |
| Sitzt tief im Federweg | Mittelwert über 42 % |
| Arbeitet kaum | Mittelwert unter 15 % bei mindestens 20 s Auswertung |
| Zugstufe zu schnell | Mittlere Zuggeschwindigkeit über dem 1,35-fachen der Druckgeschwindigkeit (ab dem 1,5-fachen als Warnung) |
| Zugstufe zu langsam | Unter dem 0,65-fachen (unter dem 0,55-fachen als Warnung) |
| Balance vorn/hinten | Mittlerer Federweg in Prozent weicht um mehr als 8 Prozentpunkte ab (nur wenn beide Seiten kalibriert sind) |
| Zugstufen-Balance | Auf den Federweg bezogene Zuggeschwindigkeit weicht um mehr als 20 % ab |

## Empfehlungen

Die konkreten Vorschläge („HSC 1 bis 2 Klicks zu“) sind bewusst klein gehalten: **eine Änderung, ein neuer Lauf, vergleichen**. Dafür gibt es den Bereich *Gespeicherte Läufe vergleichen* mit den eingetragenen Setup-Änderungen.
