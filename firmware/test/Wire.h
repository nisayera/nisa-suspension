#pragma once
#include "Arduino.h"
// AS5600 am I2C-Bus. art: 7 meldet sich, liefert aber nichts; 8 obere vier Bit gesetzt; 9 Zeiger springt nach dem Lesen nicht zurück
struct TwoWire {
  int nr, adr = 0; std::vector<uint8_t> tx, rx; size_t rp = 0; int reg = 0; long lesen = 0; int art = 0;
  double fehlerAb = 1e18, fehlerBis = 0;                        // Wackelkontakt: keine Antwort, kommt sofort zurück
  double haengtAb = 1e18, haengtBis = 0;                        // Leitung liegt auf 0: jeder Zugriff läuft in die Zeitgrenze
  int agc = 64, status = 0x20, pinA = 0, ms = 50;
  TwoWire(int n) : nr(n) {}
  bool begin(int a, int, uint32_t) { pinA = a; return true; } bool end() { while (WIREZU) hostWait(NOW + 1e6); return true; }   // Core 4.0.0 wartet hier ohne Zeitgrenze auf die Sperre
  void setTimeOut(uint16_t m) { ms = m; } uint16_t getTimeOut() { return ms; }
  bool da(); bool still() { return NOW >= fehlerAb && NOW < fehlerBis; } bool haengt() { return NOW >= haengtAb && NOW < haengtBis; }
  void beginTransmission(int a) { adr = a; tx.clear(); } size_t write(uint8_t b) { tx.push_back(b); return 1; }
  // Wie im Core 4.0.0: endTransmission(false) merkt sich nur das Register und meldet immer Erfolg, übertragen wird erst bei requestFrom()
  uint8_t endTransmission(bool stop = true) {
    if (!stop) { if (tx.size()) reg = tx[0]; return 0; }
    if (haengt()) { hostWait(NOW + ms * 1000.0); return 5; }
    NOW += 30 + 45 * tx.size(); if (!da() || adr != 0x36 || still()) return 2;
    if (tx.size()) reg = tx[0];
    return art == 7 && tx.size() ? 2 : 0;
  }
  int requestFrom(int a, int n); int read() { return rp < rx.size() ? rx[rp++] : -1; }
};
extern TwoWire Wire, Wire1;
