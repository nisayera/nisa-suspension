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
  // Auf dem XIAO steht D4 statt GPIO 5
  static String pinName(int pin) {
#if LOGGER_V3
    static const int8_t D[] = {1, 2, 3, 4, 5, 6, 43, 44, 7, 8, 9};
    for (int i = 0; i < 11; i++) if (D[i] == pin) return String("D") + String(i);
#endif
    return String("GPIO ") + String(pin);
  }
  static String teil(const char* name, int pin, Lage l) { return String(name) + " (" + pinName(pin) + "): " + wort(l); }
  bool kurz[2] = {false, false};                         // nur V3: Rot und Schwarz dieses Sensors berühren sich, sein Strom ist abgeschaltet
#if LOGGER_V3
  static const char* vcc(int i) { return i ? "Rot an D3" : "Rot an D10"; }
#else
  static const char* vcc(int) { return "VCC an 3V3"; }
#endif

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

  // Ein Register wirklich lesen. da() allein reicht nicht: eine Leitung auf 0 sieht wie eine Antwort aus
  static bool liest(TwoWire& w, uint8_t a, uint8_t reg) {
    for (int i = 0; i < 3; i++) {
      w.beginTransmission(a); w.write(reg);
      if (w.endTransmission(false) == 0 && w.requestFrom((int)a, 1) == 1) { w.read(); return true; }
    }
    return false;
  }

  static void bus(TwoWire& w, int a, int b, uint32_t hz, int ms) { w.end(); w.begin(a, b, hz); w.setTimeOut(ms); }

  // Nach der Suche: Klartext, was fehlt. Findet er den Sensor mit den Einstellungen der ersten Firmware, bleiben diese aktiv.
  // Rückgabe: Sensor ist (jetzt) da
  bool ohneWiderstand = false;                           // ein gefundener Sensor zeigt "OFFEN": seine Platine hat keine Widerstände, die Messung sagt dann nichts
  bool sensor(int i, const char* name, TwoWire& w, int pSda, int pScl, uint32_t hz, uint8_t adr, uint8_t reg, bool gefunden) {
    if (gefunden) { zeile(String("Sensor ") + name + ": gefunden"); return true; }
    zeile(String("Sensor ") + name + ": FEHLT");
    if (kurz[i]) { zeile(String("  -> KURZSCHLUSS: Rot und Schwarz dieses Sensors berühren sich. Der Strom ist abgeschaltet. Lötstellen an ") + (i ? "D3" : "D10") + " und GND ansehen, dann den Stecker."); return false; }
    zeile(String("  ") + teil("SDA", pSda, sda[i]) + ", " + teil("SCL", pScl, scl[i]));
    if (sda[i] == UNTEN || scl[i] == UNTEN) {
      zeile(String("  -> Der Sensor hat keinen Strom, oder die Leitung berührt GND. ") + vcc(i) + " und GND prüfen.");
      return false;                                      // auf einem blockierten Bus zu suchen dauert nur lange
    }
    const uint32_t tempo[] = {hz, 100000, 400000};
    for (uint32_t t : tempo) {
      bus(w, pSda, pScl, t, 50);
      if (liest(w, adr, reg)) { zeile(String("  -> Antwortet mit anderen Einstellungen (") + String((int)(t / 1000)) + " kHz, lange Wartezeit). Läuft jetzt damit. Bitte diesen Text weitergeben."); return true; }
    }
    bus(w, pSda, pScl, hz, 20);
    if (da(w, adr)) { zeile("  -> Der Chip meldet sich, liefert aber keine Werte. SDA, GND und VCC dieses Sensors prüfen."); return false; }
    String andere;
    for (uint8_t a = 0x08; a < 0x78; a++) if (a != adr && da(w, a)) { andere += andere.length() ? ", 0x" : "0x"; char h[4]; snprintf(h, sizeof h, "%02X", a); andere += h; }
    if (andere.length()) { zeile("  -> An diesen Leitungen antwortet ein anderer Baustein: " + andere); return false; }
    bus(w, pScl, pSda, hz, 20);
    bool tausch = liest(w, adr, reg);
    bus(w, pSda, pScl, hz, 20);
    if (tausch) zeile("  -> SDA und SCL sind VERTAUSCHT. Die beiden Kabel tauschen.");
    else if (ohneWiderstand) zeile(String("  -> Keine Antwort. Alle vier Kabel dieses Sensors prüfen: ") + vcc(i) + ", GND, SDA, SCL.");
    else if (sda[i] == OFFEN && scl[i] == OFFEN) zeile(String("  -> Beide Kabel offen: nicht angeschlossen, oder der Sensor hat keinen Strom (") + vcc(i) + ", GND an GND).");
    else if (sda[i] == OFFEN || scl[i] == OFFEN) zeile("  -> Ein Kabel ist ab oder steckt in der falschen Reihe.");
    else zeile("  -> Kabel sind dran und haben Strom, aber der Chip antwortet nicht. GND prüfen, Sensor gegen den anderen tauschen.");
    return false;
  }
  void beide(bool vorne, bool hinten) {
    if (vorne || hinten) return;
#if LOGGER_V3
    zeile("Beide Sensoren fehlen. Stecken die Julet-Stecker ganz drin? Gemeinsam ist beiden nur Schwarz: die Lötstelle der drei schwarzen Adern und GND prüfen.");
    return;
#endif
    zeile("Beide Sensoren fehlen gleichzeitig. Sie haben getrennte Datenleitungen, gemeinsam ist nur der Strom:");
    zeile("  1. SD-Karte herausnehmen und neu einschalten. Sind die Sensoren dann da, zieht die Karte den Strom herunter: Karte defekt oder Modul falsch angeschlossen.");
    zeile("  2. 3V3 und GND vom ESP32 zum Steckbrett prüfen. Die Stromschienen sind oft in der Mitte unterbrochen.");
  }

  // Nach der SD-Karte noch einmal: sind die Sensoren noch da?
  void nachSd(bool vorne, bool hinten, TwoWire& wVorne, TwoWire& wHinten, uint8_t adr, uint8_t reg) {
    bool weg = (vorne && !liest(wVorne, adr, reg)) || (hinten && !liest(wHinten, adr, reg));
    if (weg) zeile("ACHTUNG: Seit die SD-Karte angesprochen wurde, antwortet ein Sensor nicht mehr. Die Karte zieht den Strom herunter. Karte herausnehmen.");
  }

  // Vor SPI.begin() aufrufen. false = kein Modul dran
  bool leitungenSd(int cs, int sck, int miso, int mosi) {
    sdCs = cs; sdSck = sck; sdMiso = miso; sdMosi = mosi;
    Lage a = leitung(cs), b = leitung(sck), c = leitung(miso), d = leitung(mosi);
    if (a == OFFEN && b == OFFEN && c == OFFEN && d == OFFEN) { zeile("SD-Karte: kein Modul angeschlossen. Das ist in Ordnung, Aufnahmen gehen in den internen Speicher."); return false; }
    zeile("SD-Modul:");
    zeile(String("  ") + teil("CS", cs, a) + ", " + teil("CLK", sck, b) + ", " + teil("MISO", miso, c) + ", " + teil("MOSI", mosi, d));
    return true;
  }

  // Fragt die Karte zu Fuß mit CMD0, ohne SPI-Hardware. Ausgänge ziehen nur nach unten (Open Drain), nach oben zieht der
  // Widerstand am Modul. So passiert auch bei vertauschten Kabeln nichts. 0x01 = Karte lebt, 0xFF = keine Antwort
  static uint8_t frag(int cs, int sck, int miso, int mosi) {
    auto takt = [&](int bit) {
      digitalWrite(mosi, bit); delayMicroseconds(8);
      digitalWrite(sck, HIGH); delayMicroseconds(8);
      int r = digitalRead(miso);
      digitalWrite(sck, LOW);
      return r;
    };
    pinMode(miso, INPUT_PULLUP);
    for (int p : {cs, sck, mosi}) { pinMode(p, OUTPUT_OPEN_DRAIN); digitalWrite(p, p == sck ? LOW : HIGH); }
    for (int i = 0; i < 100; i++) takt(1);
    digitalWrite(cs, LOW);
    for (int i = 0; i < 8; i++) takt(1);
    for (uint8_t b : {0x40, 0, 0, 0, 0, 0x95}) for (int k = 7; k >= 0; k--) takt(b >> k & 1);
    int r = 1, n = 0;
    while (n < 80 && (r = takt(1))) n++;                 // die Antwort beginnt mit einer 0
    uint8_t antwort = 0xFF;
    if (!r) { antwort = 0; for (int k = 0; k < 7; k++) antwort = antwort << 1 | takt(1); }
    digitalWrite(cs, HIGH);
    for (int i = 0; i < 8; i++) takt(1);
    return antwort;
  }

  int sdCs = 5, sdSck = 18, sdMiso = 19, sdMosi = 23;    // so nutzt der Logger die Karte
  uint8_t sdAntwort = 0xFF;                              // Antwort zu Fuß, zum Vergleich mit dem SPI
  // Probiert alle 24 Reihenfolgen der vier Kabel. Vor SPI.begin() aufrufen
  void sdSuche() {
    const int p[4] = {sdCs, sdSck, sdMiso, sdMosi};
    for (int i = 0; i < 3 && sdAntwort != 0x01; i++) sdAntwort = frag(p[0], p[1], p[2], p[3]);
    for (int a = 0; a < 4 && sdAntwort != 0x01; a++) for (int b = 0; b < 4 && sdAntwort != 0x01; b++) for (int c = 0; c < 4 && sdAntwort != 0x01; c++) {
      if (a == b || a == c || b == c) continue;
      int d = 6 - a - b - c;
      frag(p[a], p[b], p[c], p[d]);                      // der erste Befehl kann verloren gehen
      if (frag(p[a], p[b], p[c], p[d]) != 0x01 || frag(p[a], p[b], p[c], p[d]) != 0x01) continue;
      sdAntwort = 0x01; sdCs = p[a]; sdSck = p[b]; sdMiso = p[c]; sdMosi = p[d];
      zeile(String("  -> Kabel sind vertauscht: CS steckt an GPIO ") + String(sdCs) + ", CLK an " + String(sdSck) + ", MISO an " + String(sdMiso) + ", MOSI an " + String(sdMosi) + ".");
      zeile("     Der Logger nutzt sie jetzt so. Du musst nichts umstecken.");
    }
    for (int x : p) pinMode(x, INPUT);
  }

  // Karte lässt sich nicht öffnen: warum?
  void sdFehler() {
    if (sdAntwort != 0x01) {
      char h[48]; snprintf(h, sizeof h, "  Antwort der Karte: 0x%02X", sdAntwort); zeile(h);
      zeile(sdAntwort == 0xFF ? "  -> Keine Antwort, auch nicht mit vertauschten Kabeln. Karte einrasten lassen, GND am Modul prüfen. Hilft das nicht, ist die Karte oder das Modul defekt."
          : sdAntwort == 0x00 ? "  -> Sobald die Karte angesprochen wird, geht MISO auf 0: MISO berührt CS oder CLK, oder die Karte ist defekt."
                              : "  -> Gestörte Antwort: Kabel kürzer machen, Stecker prüfen.");
    } else {
      pinMode(sdCs, OUTPUT); digitalWrite(sdCs, HIGH);
      SPI.beginTransaction(SPISettings(200000, MSBFIRST, SPI_MODE0));
      for (int i = 0; i < 12; i++) SPI.transfer(0xFF);
      digitalWrite(sdCs, LOW);
      for (uint8_t b : {0x40, 0, 0, 0, 0, 0x95}) SPI.transfer(b);
      uint8_t r = 0xFF;
      for (int i = 0; i < 16 && (r & 0x80); i++) r = SPI.transfer(0xFF);
      digitalWrite(sdCs, HIGH); SPI.transfer(0xFF);
      SPI.endTransaction();
      char h[64]; snprintf(h, sizeof h, "  Antwort der Karte: 0x01, über SPI: 0x%02X", r); zeile(h);
      zeile(r == 0x01 ? "  -> Karte und Kabel sind in Ordnung, nur das Format passt nicht. Sie muss FAT32 sein, am Mac im Festplattendienstprogramm: MS-DOS (FAT). Karten ab 64 GB sind ab Werk exFAT."
                      : "  -> Die Karte lebt, aber der SPI-Anschluss der Firmware liest sie nicht. Bitte diesen Text weitergeben.");
    }
    zeile("  Eine Karte ist nicht nötig, Aufnahmen gehen in den internen Speicher.");
  }
};
