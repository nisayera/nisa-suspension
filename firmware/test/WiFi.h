#pragma once
#include "Arduino.h"
#define WIFI_AP 2
#define WIFI_OFF 0
extern int HANDY, WLAN;   // verbundene Handys, 1 = WLAN läuft
struct IPAddress { String toString() { return String("192.168.4.1"); } };
extern long NETZWEG;   // Handy geht nach so vielen Bytes aus der Reichweite: write() hängt dann 10 s und gibt auf
struct WiFiClient {
  std::vector<uint8_t>* o; bool verbunden = true; long n = 0;
  size_t write(const uint8_t* b, size_t k) {
    if (!verbunden) return 0;
    if (NETZWEG >= 0 && n + (long)k > NETZWEG) { hostWait(NOW + 10e6); verbunden = false; return 0; }
    o->insert(o->end(), b, b + k); n += k; hostWait(NOW + k * 1.0); return k;   // etwa 1 MB/s
  }
  uint8_t connected() { return verbunden; }
};
struct WiFiClass { int getMode() { return WLAN ? WIFI_AP : WIFI_OFF; } void mode(int m) { WLAN = m == WIFI_AP; } void softAPdisconnect(bool) {} bool softAP(const char*, const char* p) { if (strlen(p) < 8) abort(); return hostHeap(45000); } void setSleep(bool) {} IPAddress softAPIP() { return {}; } int softAPgetStationNum() { return WLAN ? HANDY : 0; } };
extern WiFiClass WiFi;
