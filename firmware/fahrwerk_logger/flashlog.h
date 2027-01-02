/*
  Aufnahmen im internen Flash, ohne Löschpausen während der Fahrt.

  Warum kein Dateisystem: LittleFS löscht beim Schreiben etwa alle 2 s einen Sektor. Dabei steht der ganze ESP32 rund 45 ms
  still. Federt die Gabel in dieser Zeit mehr als eine halbe Rollenumdrehung (38 mm), verzählt sich der Seilzug.
  Hier wird nur gelöscht, wenn gerade nicht aufgenommen wird (beim Löschen einer Aufnahme und beim ersten Start).
  Während der Aufnahme wird nur in leere Seiten geschrieben, das dauert höchstens etwa 3 ms.

  Aufbau: Die Partition ist in Sektoren zu 4 KB geteilt. Jede Aufnahme beginnt an einer Sektorgrenze und liegt am Stück.
  Erste 256 Byte: Kopf (Kennung, Nummer, Länge, Dauer). Danach der Inhalt der Datei, genau so wie sie heruntergeladen wird.
  Länge und Dauer kommen erst beim Beenden hinein. Fehlen sie (Strom weg), werden sie aus dem Inhalt wieder ermittelt.
*/
#pragma once
#include <stdint.h>
#include <string.h>
#include <vector>
#include <esp_partition.h>

class FlashLog {
 public:
  static const uint32_t SEC = 4096, KOPF = 256, STUECK = 128;
  static const uint32_t MAGIC0 = 0x4153494EUL, MAGIC1 = 0x31434552UL;   // "NISA" "REC1"
  struct Eintrag { uint32_t sektor; uint32_t laenge; uint16_t nr; uint32_t dauerMs; };   // laenge = Bytes der Datei

  uint16_t geborgen = 0; uint32_t geborgenMs = 0;       // höchste Nummer, die begin() nach einem Abbruch gerettet hat, und ihre Dauer
  // Einlesen, abgebrochene Aufnahmen retten, alles Unbekannte (z. B. altes LittleFS) löschen. pause() lässt andere Tasks laufen.
  bool begin(const esp_partition_t* part, void (*pause)(), void (*meldung)(const char*) = nullptr) {
    p = part; warte = pause;
    if (!p || p->size < 16 * SEC) return false;
    n = p->size / SEC;
    belegt.assign(n, 0);
    liste.clear();
    offen = false;
    uint32_t s = 0, von = 0;
    bool schmutz = false, gemeldet = false;
    auto raeume = [&](uint32_t bis) {
      if (!schmutz) return true;
      if (!gemeldet && meldung) { gemeldet = true; meldung("Speicher wird vorbereitet, das dauert einmalig bis zu 30 s"); }
      schmutz = false;
      return loesche(von, bis - von);
    };
    while (s < n) {
      Eintrag e;
      if (leseKopf(s, e)) {
        if (!raeume(s)) return false;
        liste.push_back(e);
        uint32_t k = sektoren(e.laenge);
        for (uint32_t i = 0; i < k; i++) belegt[s + i] = 1;
        s += k;
      } else {
        if (!leer(s)) { if (!schmutz) { schmutz = true; von = s; } }
        else if (!raeume(s)) return false;
        s++;
      }
    }
    return raeume(n);
  }

  const std::vector<Eintrag>& dateien() const { return liste; }
  const Eintrag* finde(uint16_t nr) const { for (auto& e : liste) if (e.nr == nr) return &e; return nullptr; }
  uint16_t naechsteNr() const { uint16_t m = 0; for (auto& e : liste) if (e.nr > m) m = e.nr; return m >= 9999 ? 1 : m + 1; }
  // Bytes, die eine neue Aufnahme höchstens fassen kann (größter freier Bereich am Stück)
  uint32_t frei() const { if (offen) return maximal - pos; uint32_t a, l; groessteLuecke(a, l); uint32_t b = l * SEC; return b > KOPF ? b - KOPF : 0; }
  uint32_t geschrieben() const { return offen ? pos : 0; }

  bool neu(uint16_t nr) {
    if (offen) return false;
    uint32_t a, l;
    groessteLuecke(a, l);
    if (l < 8) return false;                            // unter 32 KB lohnt sich keine Aufnahme
    start = a; maximal = l * SEC - KOPF; pos = 0; aktNr = nr;
    uint32_t h[3] = {MAGIC0, MAGIC1, (uint32_t)nr | ((uint32_t)(uint16_t)~nr << 16)};
    if (esp_partition_write(p, start * SEC, h, sizeof(h)) != ESP_OK) return false;
    offen = true;
    return true;
  }
  // Schreibt in kleinen Stücken. false = passt nicht mehr hinein oder Fehler, dann ist nichts Halbes entstanden.
  bool schreibe(const void* d, uint32_t len) {
    if (!offen || pos + len > maximal) return false;
    const uint8_t* q = (const uint8_t*)d;
    uint32_t ziel = start * SEC + KOPF + pos;
    pos += len;                                         // gilt auch bei einem Fehler als belegt
    while (len) {
      uint32_t k = STUECK - ziel % STUECK;              // nie über eine Seitengrenze
      if (k > len) k = len;
      if (esp_partition_write(p, ziel, q, k) != ESP_OK) return false;
      ziel += k; q += k; len -= k;
      if (len) warte();
    }
    return true;
  }
  void schliesse(uint32_t dauerMs) {
    if (!offen) return;
    offen = false;
    uint32_t l[4] = {pos, ~pos, dauerMs, ~dauerMs};
    esp_partition_write(p, start * SEC + 12, l, sizeof(l));
    uint32_t k = sektoren(pos);
    for (uint32_t i = 0; i < k; i++) belegt[start + i] = 1;
    size_t i = 0;
    while (i < liste.size() && liste[i].sektor < start) i++;
    liste.insert(liste.begin() + i, Eintrag{start, pos, aktNr, dauerMs});
  }
  bool lies(const Eintrag& e, uint32_t ab, void* ziel, uint32_t len) const {
    if (ab + len > e.laenge) return false;
    return esp_partition_read(p, e.sektor * SEC + KOPF + ab, ziel, len) == ESP_OK;
  }
  bool entferne(uint16_t nr) {
    if (offen) return false;
    for (size_t i = 0; i < liste.size(); i++) if (liste[i].nr == nr) {
      uint32_t s = liste[i].sektor, k = sektoren(liste[i].laenge);
      if (!loesche(s, k)) return false;
      for (uint32_t j = 0; j < k; j++) belegt[s + j] = 0;
      liste.erase(liste.begin() + i);
      return true;
    }
    return false;
  }
  bool entferneAlle() {
    if (offen) return false;
    while (!liste.empty()) if (!entferne(liste.back().nr)) return false;
    return true;
  }

 private:
  const esp_partition_t* p = nullptr;
  void (*warte)() = nullptr;
  uint32_t n = 0, start = 0, maximal = 0, pos = 0;
  uint16_t aktNr = 0;
  bool offen = false;
  std::vector<uint8_t> belegt;
  std::vector<Eintrag> liste;

  static uint32_t sektoren(uint32_t laenge) { return (KOPF + laenge + SEC - 1) / SEC; }
  void groessteLuecke(uint32_t& a, uint32_t& l) const {
    a = l = 0;
    for (uint32_t i = 0; i < n;) {
      if (belegt[i]) { i++; continue; }
      uint32_t j = i;
      while (j < n && !belegt[j]) j++;
      if (j - i > l) { a = i; l = j - i; }
      i = j;
    }
  }
  bool leer(uint32_t s) const {
    uint32_t b[64];
    for (uint32_t o = 0; o < SEC; o += sizeof(b)) {
      if (esp_partition_read(p, s * SEC + o, b, sizeof(b)) != ESP_OK) return false;
      for (uint32_t w : b) if (w != 0xFFFFFFFFUL) return false;
    }
    return true;
  }
  bool loesche(uint32_t s, uint32_t k) {
    while (k) {                                         // 64-KB-Blöcke gehen viel schneller als einzelne Sektoren
      uint32_t adr = p->address + s * SEC, m = (adr % 65536 == 0 && k >= 16) ? 16 : 1;
      if (esp_partition_erase_range(p, s * SEC, m * SEC) != ESP_OK) return false;
      s += m; k -= m;
      warte();
    }
    return true;
  }
  // Am Inhalt entlanggehen: 32 Byte Dateikopf, dann Stücke mit eigenem Kopf (Typen siehe docs/dateiformat.md). Liefert das Ende des letzten Stücks und die Dauer
  uint32_t durchlaufe(uint32_t s, uint32_t grenze, uint32_t& dauerMs) const {
    uint32_t o = 0, k[2], vorigeUs = 0, ueberlauf = 0;  // die Zeit läuft nach 71 Minuten über
    dauerMs = 0;
    if (esp_partition_read(p, s * SEC + KOPF, k, 8) != ESP_OK || k[0] != 0x50535553UL) return 0;   // "SUSP"
    uint32_t rate = k[1] >> 16;
    if (!rate) rate = 1000;
    o = 32;
    while (o + 8 <= grenze && esp_partition_read(p, s * SEC + KOPF + o, k, 8) == ESP_OK) {
      uint32_t anzahl = k[1] & 0xFFFF, typ = k[1] >> 16, len = 8, bytes = 0;
      if (typ > 2 || (typ != 1 && anzahl == 0)) break;
      if (typ == 0) len += anzahl * 4;                  // Aufnahme aus älterer Firmware, ungepackt
      if (typ == 2) {
        if (o + 12 > grenze || esp_partition_read(p, s * SEC + KOPF + o + 8, &bytes, 2) != ESP_OK || bytes > SEC + 1024) break;
        len = 12 + bytes;
      }
      if (o + len > grenze) break;
      if (typ != 1) {
        if (k[0] < vorigeUs && vorigeUs - k[0] > 0x80000000UL) ueberlauf += 4294967;
        vorigeUs = k[0];
        dauerMs = ueberlauf + k[0] / 1000 + anzahl * 1000 / rate;
      }
      o += len;
    }
    return o;
  }
  bool leseKopf(uint32_t s, Eintrag& e) {
    uint32_t h[7];
    if (esp_partition_read(p, s * SEC, h, sizeof(h)) != ESP_OK) return false;
    if (h[0] != MAGIC0 || h[1] != MAGIC1) return false;
    uint16_t nr = (uint16_t)h[2];
    if ((uint16_t)~nr != (uint16_t)(h[2] >> 16) || nr == 0 || nr > 9999) return false;
    uint32_t platz = (n - s) * SEC - KOPF;
    e.sektor = s; e.nr = nr;
    if (h[3] == ~h[4] && h[3] <= platz) {
      e.laenge = h[3];
      if (h[5] == ~h[6]) e.dauerMs = h[5]; else durchlaufe(s, e.laenge, e.dauerMs);   // Aufnahme aus älterer Firmware
      return true;
    }
    // Strom weg während der Aufnahme
    e.laenge = durchlaufe(s, platz, e.dauerMs);
    if (!e.laenge) return false;                        // nur Kopf ohne Inhalt: wird gelöscht
    if (nr >= geborgen) { geborgen = nr; geborgenMs = e.dauerMs; }
    if (h[3] == 0xFFFFFFFFUL && h[4] == 0xFFFFFFFFUL) { uint32_t l[4] = {e.laenge, ~e.laenge, e.dauerMs, ~e.dauerMs}; esp_partition_write(p, s * SEC + 12, l, sizeof(l)); }
    return true;
  }
};
