#pragma once
#include "Arduino.h"
extern std::map<std::string, double> NVS;
extern std::vector<double> NVSLOG;                              // Zeitpunkte aller Schreibzugriffe
struct Preferences {
  bool begin(const char*, bool) { return true; }
  double g(const char* k, double d) { auto i = NVS.find(k); return i == NVS.end() ? d : i->second; }
  bool getBool(const char* k, bool d) { return g(k, d); } uint8_t getUChar(const char* k, uint8_t d) { return g(k, d); } uint16_t getUShort(const char* k, uint16_t d) { return g(k, d); } int8_t getChar(const char* k, int8_t d) { return g(k, d); } float getFloat(const char* k, float d) { return g(k, d); }
  uint32_t getUInt(const char* k, uint32_t d) { return g(k, d); } void putUInt(const char* k, uint32_t v) { p(k, v); }
  void p(const char* k, double v) { NVSLOG.push_back(NOW); if (strlen(k) > 15) abort(); NVS[k] = v; NOW += 1000; }   // Namen dürfen höchstens 15 Zeichen haben
  void putBool(const char* k, bool v) { p(k, v); } void putUChar(const char* k, uint8_t v) { p(k, v); } void putUShort(const char* k, uint16_t v) { p(k, v); } void putChar(const char* k, int8_t v) { p(k, v); } void putFloat(const char* k, float v) { p(k, v); }
};
