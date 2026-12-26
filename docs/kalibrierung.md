# Kalibrierung

**Seilzug-Box:** Keine Tabelle nötig. Auf der Logger-Seite unter „Einrichten“ den Einbau-Check machen: Schnur einziehen lassen, „Perle liegt an“, einhängen, ausgefedert „Nullpunkt setzen“. Die Seite sagt, ob die Box in der richtigen Höhe sitzt. Danach einmal kräftig einfedern (Gabel mindestens 72 mm, Dämpfer 26 mm), entlasten und 2 Sekunden stillhalten: Daran erkennt der Logger die Drehrichtung. Solange das fehlt, steht es auf der Seite. 76,2 mm je Umdrehung sind für Box V1 und V2 schon eingetragen. Nur wenn der angezeigte Weg mehr als 3 mm vom gemessenen abweicht, trägst du dort den gemessenen Weg ein. Der Rest dieser Seite gilt nur für einen **Winkelsensor direkt am Lager**.

Die Sensoren messen einen **Winkel**. Die Webseite rechnet ihn über eine Tabelle in **Millimeter Radweg** um. Diese Tabelle misst du einmal pro Bike (und neu, wenn du etwas am Hinterbau oder Sensor änderst).

## Hinterbau

1. Die Feder ausbauen (Stahlfeder) oder die Luft ablassen (Luftdämpfer), damit der Hinterbau frei durchfedert.
2. Den ESP32 einschalten, mit dem WLAN **Fahrwerk-Logger** verbinden und <http://192.168.4.1> öffnen. Dort steht der Winkel des Sensors.
3. Das Rad ganz ausgefedert halten. Winkel notieren und **Radweg = 0 mm** eintragen.
4. Den Hinterbau in Schritten von etwa 20 mm einfedern. Pro Schritt den Winkel von der Live-Seite und den Radweg notieren. Der Radweg ist die senkrechte Verschiebung der Hinterachse gegenüber dem Rahmen bei aufrecht stehendem Bike (z. B. Abstand Achse bis zu einem festen Punkt am Rahmen, gemessen mit Zollstock oder Messschieber).
5. Bis zum vollen Federweg (am Decoy 160 mm) weitermachen. Mindestens 5 bis 6 Punkte, mehr ist besser, weil die Kurve nicht linear ist.
6. In der Webseite unter *Einstellungen und Kalibrierung* je Punkt eine Zeile „Winkel, Radweg“ eintragen:

```
212.0, 0
206.6, 30
201.3, 60
196.2, 90
191.4, 120
185.0, 160
```

Das sind Beispielzahlen. Deine Werte sehen anders aus.

Wenn der Winkel beim Einfedern über 0° / 360° läuft (z. B. von 3° auf 350°), ist das kein Problem, die Seite rechnet das heraus.

## Gabel

Gleiches Vorgehen mit dem Knickarm oder dem Gabelsensor. Weil sich ein Gabelweg gleichmäßig abwickelt, reichen oft 3 bis 4 Punkte. Der Federweg wird entlang der Gabel gemessen, z. B. mit einem Kabelbinder auf dem Standrohr.

## Genauigkeit

Der AS5600 liefert 4096 Schritte pro Umdrehung, also etwa 0,088° pro Schritt. Wie viel Millimeter das am Hinterbau sind, hängt vom Drehwinkelbereich deiner Wippe ab. Bei einigen Dutzend Grad über den ganzen Federweg liegt ein Schritt grob im Bereich eines halben Millimeters. Das reicht für Histogramme und Sag. Die Geschwindigkeit wird deshalb über ein kleines Zeitfenster (20 ms) geglättet.

## Ohne Kalibrierung

Ohne Tabelle verteilt die Webseite den gemessenen Winkelbereich linear auf den eingestellten Federweg. Das ist nur eine grobe Schätzung zum Ausprobieren, die Seite markiert solche Kanäle als „unkalibriert“. Für Setup-Entscheidungen immer kalibrieren.
