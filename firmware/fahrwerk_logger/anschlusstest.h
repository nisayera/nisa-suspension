#pragma once
// Anschlusstest beim Einschalten: misst jede Leitung einzeln und sagt im Klartext, was fehlt.
// Trick: Module haben Widerstände nach 3V3 an ihren Datenleitungen. Zieht der ESP32 die Leitung schwach nach unten
// und sie bleibt trotzdem oben, dann ist das Kabel dran und das Modul hat Strom.
#include <Arduino.h>
#include <Wire.h>
#include <SPI.h>
#include <esp_system.h>

struct Anschlusstest {
  enum Lage { OFFEN, OBEN, UNTEN };
  String text;                                           // steht auch unter http://192.168.4.1/test

  void zeile(const String& s) { Serial.println(s.c_str()); text += s; text += "\n"; }

  static Lage leitung(int pin) {
    pinMode(pin, INPUT_PULLUP);   delay(3);
    if (digitalRead(pin) == LOW) { pinMode(pin, INPUT); return UNTEN; }
    pinMode(pin, INPUT_PULLDOWN); delay(3);
    Lage l = digitalRead(pin) == HIGH ? OBEN : OFFEN;
    pinMode(pin, INPUT);
    return l;
  }
  static const char* wort(Lage l) { return l == OBEN ? "verbunden" : l == OFFEN ? "OFFEN" : "LIEGT AUF 0"; }
  static String teil(const char* name, int pin, Lage l) { return String(name) + " (GPIO " + String(pin) + "): " + wort(l); }

  void neustart() {
    esp_reset_reason_t r = esp_reset_reason();
    zeile(r == ESP_RST_BROWNOUT ? "Strom: EINGEBROCHEN, deshalb neu gestartet. Anderes USB-Kabel oder Netzteil nehmen, Module einzeln abziehen."
        : r == ESP_RST_PANIC || r == ESP_RST_TASK_WDT || r == ESP_RST_INT_WDT || r == ESP_RST_WDT ? "Neustart nach einem Absturz der Firmware. Bitte diesen Text weitergeben."
        : "Strom: in Ordnung");
  }

  // Vor Wire.begin() aufrufen
  Lage sda[2], scl[2];
  void leitungenSensor(int i, int pSda, int pScl) { sda[i] = leitung(pSda); scl[i] = leitung(pScl); }

  static bool da(TwoWire& w, uint8_t a) { w.beginTransmission(a); return w.endTransmission() == 0; }

  static void bus(TwoWire& w, int a, int b, uint32_t hz, int ms) { w.end(); w.begin(a, b, hz); w.setTimeOut(ms); }

  // Nach der Suche: Klartext, was fehlt. Findet er den Sensor mit den Einstellungen der ersten Firmware, bleiben diese aktiv.
  // Rückgabe: Sensor ist (jetzt) da
  bool ohneWiderstand = false;                           // ein gefundener Sensor zeigt "OFFEN": seine Platine hat keine Widerstände, die Messung sagt dann nichts
  bool sensor(int i, const char* name, TwoWire& w, int pSda, int pScl, uint32_t hz, uint8_t adr, bool gefunden) {
    if (gefunden) { zeile(String("Sensor ") + name + ": gefunden"); return true; }
    zeile(String("Sensor ") + name + ": FEHLT");
    zeile(String("  ") + teil("SDA", pSda, sda[i]) + ", " + teil("SCL", pScl, scl[i]));
    if (sda[i] == UNTEN || scl[i] == UNTEN) {
      zeile("  -> Der Sensor hat keinen Strom, oder die Leitung berührt GND. VCC an 3V3 und GND prüfen.");
      return false;                                      // auf einem blockierten Bus zu suchen dauert nur lange
    }
    const uint32_t tempo[] = {hz, 100000, 400000};
    for (uint32_t t : tempo) {
      bus(w, pSda, pScl, t, 50);
      if (da(w, adr)) { zeile(String("  -> Antwortet mit anderen Einstellungen (") + String((int)(t / 1000)) + " kHz, lange Wartezeit). Läuft jetzt damit. Bitte diesen Text weitergeben."); return true; }
    }
    bus(w, pSda, pScl, hz, 5);
    String andere;
    for (uint8_t a = 0x08; a < 0x78; a++) if (a != adr && da(w, a)) { andere += andere.length() ? ", 0x" : "0x"; char h[4]; snprintf(h, sizeof h, "%02X", a); andere += h; }
    if (andere.length()) { zeile("  -> An diesen Leitungen antwortet ein anderer Baustein: " + andere); return false; }
    bus(w, pScl, pSda, hz, 5);
    bool tausch = da(w, adr);
    bus(w, pSda, pScl, hz, 5);
    if (tausch) zeile("  -> SDA und SCL sind VERTAUSCHT. Die beiden Kabel tauschen.");
    else if (ohneWiderstand) zeile("  -> Keine Antwort. Alle vier Kabel dieses Sensors prüfen: VCC an 3V3, GND, SDA, SCL.");
    else if (sda[i] == OFFEN && scl[i] == OFFEN) zeile("  -> Beide Kabel offen: nicht angeschlossen, oder der Sensor hat keinen Strom (VCC an 3V3, GND an GND).");
    else if (sda[i] == OFFEN || scl[i] == OFFEN) zeile("  -> Ein Kabel ist ab oder steckt in der falschen Reihe.");
    else zeile("  -> Kabel sind dran und haben Strom, aber der Chip antwortet nicht. GND prüfen, Sensor gegen den anderen tauschen.");
    return false;
  }
  void beide(bool vorne, bool hinten) {
    if (vorne || hinten) return;
    zeile("Beide Sensoren fehlen gleichzeitig. Sie haben getrennte Datenleitungen, gemeinsam ist nur der Strom:");
    zeile("  3V3 und GND vom ESP32 zum Steckbrett prüfen (die Stromschienen sind oft in der Mitte unterbrochen) und das SD-Modul abziehen.");
  }

  // Vor SPI.begin() aufrufen. false = kein Modul dran
  bool leitungenSd(int cs, int sck, int miso, int mosi) {
    Lage a = leitung(cs), b = leitung(sck), c = leitung(miso), d = leitung(mosi);
    if (a == OFFEN && b == OFFEN && c == OFFEN && d == OFFEN) { zeile("SD-Karte: kein Modul angeschlossen. Das ist in Ordnung, Aufnahmen gehen in den internen Speicher."); return false; }
    zeile("SD-Modul:");
    zeile(String("  ") + teil("CS", cs, a) + ", " + teil("CLK", sck, b) + ", " + teil("MISO", miso, c) + ", " + teil("MOSI", mosi, d));
    return true;
  }

  // Erste Antwort der Karte auf den Befehl CMD0: 0x01 = Karte lebt
  void sdFehler(int cs) {
    pinMode(cs, OUTPUT); digitalWrite(cs, HIGH);
    SPI.beginTransaction(SPISettings(200000, MSBFIRST, SPI_MODE0));
    for (int i = 0; i < 12; i++) SPI.transfer(0xFF);
    digitalWrite(cs, LOW);
    const uint8_t cmd0[] = {0x40, 0, 0, 0, 0, 0x95};
    for (uint8_t b : cmd0) SPI.transfer(b);
    uint8_t r = 0xFF;
    for (int i = 0; i < 16 && (r & 0x80); i++) r = SPI.transfer(0xFF);
    digitalWrite(cs, HIGH); SPI.transfer(0xFF);
    SPI.endTransaction();
    char h[48]; snprintf(h, sizeof h, "  Antwort der Karte: 0x%02X", r); zeile(h);
    zeile(r == 0x01 ? "  -> Die Karte lebt, ist aber nicht lesbar. Sie muss FAT32 sein, am Mac im Festplattendienstprogramm: MS-DOS (FAT). Karten ab 64 GB sind ab Werk exFAT."
        : r == 0xFF ? "  -> Keine Antwort: Karte nicht ganz drin, Kabel vertauscht oder Karte defekt."
        : r == 0x00 ? "  -> Sobald die Karte angesprochen wird, geht MISO auf 0: MISO berührt CS oder CLK, oder die Karte ist defekt."
                    : "  -> Gestörte Antwort: Kabel kürzer machen, Stecker prüfen.");
    zeile("  Eine Karte ist nicht nötig, Aufnahmen gehen in den internen Speicher.");
  }
};
