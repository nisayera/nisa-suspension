# Wie die Setup-Hinweise entstehen

Die Hinweise auf der Webseite sind **regelbasiert**. Es gibt kein Modell und keine Statistik hinter einer „perfekten“ Einstellung. Die Schwellen sind meine Richtwerte aus gängiger Fahrwerksabstimmung und noch **nicht mit echten Fahrten abgeglichen**. Wenn ein Hinweis nicht zu deinem Gefühl passt, gewinnt dein Gefühl. Die Regeln stehen in der Funktion `advise()` in [`web/core.js`](../web/core.js).

## Kennzahlen

| Kennzahl | Berechnung |
|---|---|
| Stand-Sag | Mittelwert der längsten ruhigen Stelle (ab 1,5 s) in den ersten zwei Minuten. Also: Aufnahme starten, aufsitzen, kurz stillhalten, losfahren. Hinten zählt der **Dämpferhub**, wie am Sag-Ring und in den Vorgaben der Hersteller, nicht der Radweg |
| Durchschlag | Federweg erreicht 97 % und fällt danach wieder unter 90 % |
| Zeit über 90 % | Anteil der Aufnahme in den letzten 10 % des Federwegs |
| Sprung | Gabel und Dämpfer gleichzeitig mindestens 150 ms unter 4 % Federweg. Die Landung ist der größte Federweg in den folgenden 600 ms. Dabei steht auch, welches Rad zuerst landet |
| Harter Anschlag beim Ausfedern | Das Fahrwerk kommt mit mehr als 0,8 m/s ganz oben an |
| Nullpunkt | Beim Springen federt das Fahrwerk bis zum oberen Anschlag aus. Steht es dort mehrmals am selben Wert, gilt dieser als null, bis 12 mm neben dem eingestellten Nullpunkt. Die Seite meldet das |
| Druck- und Zugstufe | Bewegungsgeschwindigkeit der Radachse. Unter 20 mm/s zählt als Stillstand |
| Low/High-Speed | Grenze einstellbar, Vorgabe 200 mm/s |

## Regeln

| Hinweis | Auslöser |
|---|---|
| Sag zu klein oder zu groß | Mehr als 2 Prozentpunkte außerhalb des eingestellten Ziels (Vorgabe Gabel 15 bis 20 %, Dämpfer 25 bis 32 %) |
| Durchschläge (nur kalibriert oder Seilzug-Box) | Mindestens 3 Durchschläge oder mehr als 3 % der Zeit über 90 %. Ob mehr Highspeed- oder Lowspeed-Druckstufe vorgeschlagen wird, hängt davon ab, ob mehr als 35 % der Druckbewegungen im Highspeed liegen |
| Zu wenig Federweg genutzt | Maximum unter 78 % bei mindestens 20 s Auswertung |
| Sitzt tief im Federweg | Mittelwert über 42 % |
| Arbeitet kaum | Mittelwert unter 15 % bei mindestens 20 s Auswertung |
| Zugstufe zu schnell | Mittlere Zuggeschwindigkeit über dem 1,35-fachen der Druckgeschwindigkeit (ab dem 1,5-fachen als Warnung) |
| Zugstufe zu langsam | Unter dem 0,65-fachen (unter dem 0,55-fachen als Warnung) |
| Balance vorn/hinten | Mittlerer Federweg in Prozent weicht um mehr als 8 Prozentpunkte ab (nur wenn beide Seiten kalibriert sind) |
| Zugstufen-Balance | Auf den Federweg bezogene Zuggeschwindigkeit weicht um mehr als 20 % ab |

## Empfehlungen

Die konkreten Vorschläge („HSC 1 bis 2 Klicks zu“) sind bewusst klein gehalten: **eine Änderung, ein neuer Lauf, vergleichen**. Dafür gibt es den Bereich *Gespeicherte Läufe vergleichen* mit den eingetragenen Setup-Änderungen.

## Zum Ideal

Der Bereich „Zum Ideal“ rechnet aus den Messwerten **und deinem eingetragenen Setup** konkrete neue Werte aus. Er arbeitet in dieser Reihenfolge:

1. **Sag zuerst.** Liegt der Stand-Sag mehr als 0,5 Punkte außerhalb des Zielbereichs, gibt es nur Schritte für Feder oder Luftdruck. Dämpfung wird erst danach angefasst, weil ein falscher Sag alle anderen Messwerte verfälscht.
   - Luft (Gabel, Luftdämpfer): neuer Druck = Druck × (1 + 0,85 × (Ist-Sag ÷ Ziel-Sag − 1)), höchstens ±10 psi oder 10 % pro Schritt.
   - Stahlfeder: neue Rate = Rate × Ist-Sag ÷ Ziel-Sag, auf 25 lb gerundet, höchstens ±75 lb pro Schritt. Ist die Abweichung kleiner als ein Federschritt, wird 0,5 Umdrehung Vorspannung vorgeschlagen. Ist die Feder nicht eingetragen, steht dort nur das Verhältnis, zum Beispiel „etwa 20 % härtere Feder“.
2. **Dämpfung danach**, höchstens drei Schritte auf einmal: Durchschläge (HSC oder LSC zu), zu wenig Federwegnutzung (HSC auf), zu tiefer oder zu flacher Mittelwert (LSC), Zugstufe (LSR, bei vielen schnellen Bewegungen auch HSR) und die Balance zwischen Gabel und Dämpfer. Pro Regler gibt es nur einen Vorschlag.
3. **Tokens** gibt es nur bei passendem Sag, als zweiter Schritt hinter dem Klick-Regler.

Klicks werden von ganz zu gezählt: weniger Klicks heißt mehr Dämpfung. Die Schrittgrößen (1 bis 2 Klicks, 1 Token) sind bewusst klein. Alle Faktoren sind Richtwerte und noch nicht an echten Fahrten geprüft.

## Erkennungen

Grundlage ist die Zerlegung in Hübe: ein Hub ist eine Bewegung in eine Richtung, die erst zählt, wenn sich die Richtung um mindestens den **Mindesthub** (Vorgabe 10 mm) umkehrt und die mindestens die **Mindestdauer** (Vorgabe 20 ms) dauert.

| Erkennung | Regel | Vorschlag in „Zum Ideal“ |
|---|---|---|
| Pack-down | Druckhübe kommen in weniger als 0,5 s Abstand, und mindestens vier davon beginnen nacheinander jeweils tiefer, insgesamt um mindestens 12 % des Federwegs | ab 2 Ereignissen: LSR 1 Klick auf, bei vielen schnellen Zugbewegungen auch HSR |
| Pogo | Nach einem Druckhub über mindestens 30 % des Federwegs endet der Zughub mehr als 8 Punkte oberhalb der Sag-Lage und ist mindestens 1,3-mal so schnell wie der Druckhub | ab 2 Ereignissen: LSR 1 Klick zu |
| Wippen (nur Hinterbau) | In 4-Sekunden-Fenstern mindestens 5 kleine Druckhübe (3 bis 25 mm, unter 400 mm/s) im Abstand von 0,25 bis 1 s, ohne größere Schläge | ab 10 % der Zeit: LSC 2 Klicks zu, bergauf Climb-Hebel |
| Balance-Steigung | Hauptachsen-Ausgleichsgerade Gabel gegen Heck während der Druckstufe, nur bei erkennbarem Zusammenhang (r² ≥ 0,15) | außerhalb 0,90 bis 1,10: Gabel-HSC 1 Klick |
