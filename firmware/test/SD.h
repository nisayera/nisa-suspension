#pragma once
// SD-Karte so, wie sie sich über FatFs verhält (Core 4.0.0, sd_diskio.cpp und vfs_api.cpp):
// - Nach einem Aussetzer ist eine offene Datei für immer ungültig, jedes weitere write() liefert 0.
// - SD.open() und andere Zugriffe über den Pfad binden die Karte von selbst neu ein. Das dauert ohne Karte knapp 1 s.
// - Auf der Karte steht nach Stromausfall oder Aussetzer nur, was vor dem letzten flush() geschrieben wurde.
#include "SPI.h"
#include "Arduino.h"
#define FILE_WRITE "w"
#define FILE_APPEND "a"
#define FILE_READ "r"
enum { CARD_NONE, CARD_MMC, CARD_SD, CARD_SDHC, CARD_UNKNOWN };
struct SdDatei { std::vector<uint8_t> v; size_t fest = 0; };
extern std::map<std::string, SdDatei> SDF;
extern bool SDDA, SDOK;                 // Karte steckt; Karte ist eingebunden (status ohne STA_NOINIT)
extern int SDGEN;                       // zählt jedes Einbinden, alte Dateien gehören zu einer alten Nummer
extern double SDWEGAB, SDWEGBIS;        // kein Kontakt in diesem Zeitraum
extern uint64_t SDGROESSE, SDBELEGT;
extern bool SDTEIL;                     // beim Aussetzer steht schon ein Stück des Blocks auf der Karte
extern bool STROMSCHWACH;
inline bool sdKontakt() { return SDDA && !(NOW >= SDWEGAB && NOW < SDWEGBIS); }
inline uint64_t sdVoll() { uint64_t n = SDBELEGT; for (auto& e : SDF) n += e.second.v.size(); return n; }
inline bool sdPfad() { if (!sdKontakt()) { SDOK = false; hostWait(NOW + 950000); return false; } if (!SDOK) { hostWait(NOW + 60000); SDOK = true; SDGEN++; } return true; }

struct File {
  std::string n; bool ok = false, dir = false; std::vector<std::string> l; size_t i = 0, p = 0; int gen = 0; bool schreibt = false;
  operator bool() const { return ok; }
  bool lebt() { if (gen != SDGEN || !SDOK) return false; if (!sdKontakt()) { SDOK = false; hostWait(NOW + 300000); return false; } return true; }
  size_t write(const uint8_t* b, size_t k) {
    if (!ok || !schreibt) return 0;
    auto& f = SDF[n];
    if (gen == SDGEN && SDOK && !sdKontakt() && SDTEIL && k > 4096) { f.v.insert(f.v.end(), b, b + 4096); f.fest = f.v.size(); }   // halber Block, Verzeichniseintrag noch aktualisiert
    if (!lebt()) return 0;
    uint64_t frei = SDGROESSE > sdVoll() ? SDGROESSE - sdVoll() : 0; size_t m = k < frei ? k : (size_t)frei;
    f.v.insert(f.v.end(), b, b + m); NOW += 300; return m;
  }
  void flush() { if (ok && schreibt && lebt()) SDF[n].fest = SDF[n].v.size(); }
  void close() { if (ok && schreibt && !dir) { flush(); SDF[n].v.resize(SDF[n].fest); } ok = false; }
  const char* name() { return n.c_str() + (n[0] == '/' ? 1 : 0); }
  size_t size() { if (dir) return 0; if (schreibt) return sdPfad() ? SDF[n].fest : 0; return SDF[n].fest; }
  bool seek(uint32_t o) { p = o; return o <= SDF[n].fest; }
  size_t read(uint8_t* b, size_t k) { if (!lebt()) return 0; auto& f = SDF[n]; size_t m = p < f.fest ? std::min(k, f.fest - p) : 0; memcpy(b, f.v.data() + p, m); p += m; NOW += 200 + m * 0.6; return m; }
  bool isDirectory() { return dir; }
  File openNextFile() { File f; if (i < l.size()) { f.n = l[i++]; f.ok = true; f.gen = SDGEN; NOW += 800; } return f; }
  String getNextFileName() { return i < l.size() ? String(l[i++]) : String(""); }
};
struct SDFS {
  bool begin(int cs, struct SPIClass& sp, uint32_t) { hostWait(NOW + 200000); if (getenv("SDZIEHT")) STROMSCHWACH = true; if (!(sdKontakt() && cs == KARTE.cs && sp.passt())) return false; if (!SDOK) { SDOK = true; SDGEN++; } return true; }
  void end() { SDOK = false; }
  int cardType() { return SDOK ? CARD_SDHC : SDDA || SDGEN ? CARD_UNKNOWN : CARD_NONE; }
  uint64_t cardSize() { return SDGROESSE; } uint64_t totalBytes() { return sdPfad() ? SDGROESSE : 0; } uint64_t usedBytes() { return sdPfad() ? sdVoll() : 0; }
  bool exists(const String& n) { return sdPfad() && SDF.count(n.s); } bool remove(const String& n) { return sdPfad() && SDF.erase(n.s); }
  File open(const String& n, const char* m = "r") {
    File f; if (!sdPfad()) return f;
    f.gen = SDGEN; f.n = n.s;
    if (n.s == "/") { f.dir = f.ok = true; for (auto& e : SDF) f.l.push_back(e.first); return f; }
    f.ok = m[0] != 'r' || SDF.count(n.s); f.schreibt = m[0] != 'r';
    if (m[0] == 'w') SDF[n.s] = SdDatei(); if (m[0] == 'a') SDF[n.s].v.resize(SDF[n.s].fest);
    NOW += 3000; return f;
  }
};
extern SDFS SD;
