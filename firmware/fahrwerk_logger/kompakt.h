/*
  Verlustfreie Kompression der Federwege für den internen Speicher.

  Der nächste Messwert liegt fast genau dort, wo man ihn aus den beiden davor erwartet. Gespeichert wird deshalb nur die
  Abweichung von dieser Erwartung, mit so vielen Bit wie nötig (Rice-Code). Statt 16 Bit bleiben etwa 3 Bit je Wert:
  rund 50 Minuten mit 1000 Hz statt 20 Minuten mit 500 Hz.

  Ein Stück (Typ 2) steht für sich allein, ein kaputtes stört die anderen nicht:
    uint32 Zeit des ersten Werts in µs | uint16 Anzahl n | uint16 2 | uint16 Bytes | uint16 Prüfsumme | Bitstrom
  Bitstrom, höchstes Bit zuerst: erst n Werte hinten, dann n Werte vorne. Je 64 Werte steht vorweg der Parameter k (4 Bit),
  k = 15 heißt: alle 64 fehlen, es folgt nichts. Sonst je Wert:
    Erwartung e = 2 * a - b (a, b = letzter und vorletzter Wert, am Anfang beide 16384)
    z = Abweichung im Zickzack (0, -1, 1, -2 ... -> 0, 1, 2, 3 ...), q = z >> k
    q < 12:  q Einsen, eine Null, dann die unteren k Bit von z
    sonst:   zwölf Einsen, dann der Wert selbst mit 16 Bit (auch 0xFFFF = fehlt)
  Danach: fehlt der Wert, gilt b = a. Lag er mehr als 2048 neben der Erwartung, gilt a = b = Wert. Sonst b = a, a = Wert.
  Prüfsumme: CRC-16/CCITT-FALSE über die ersten 10 Byte und den Bitstrom.
*/
#pragma once
#include <stddef.h>
#include <stdint.h>
#include <string.h>

namespace kompakt {
static const size_t KOPF = 12, TEIL = 64;
static const uint16_t FEHLT = 0xFFFF;
static const int GRENZE = 12, KMAX = 11;

struct Bits {
  uint8_t* d;
  size_t max, o;
  uint32_t a;
  int n;
  Bits(uint8_t* ziel, size_t platz) : d(ziel), max(platz), o(0), a(0), n(0) {}
  void put(uint32_t v, int bits) {                      // höchstens 16 Bit auf einmal
    a = (a << bits) | v;
    n += bits;
    while (n >= 8) { n -= 8; if (o < max) d[o] = (uint8_t)(a >> n); o++; }
  }
  void ende() { if (n) put(0, 8 - n); }
};

inline uint16_t crc(uint16_t c, const uint8_t* d, size_t n) {
  while (n--) {
    c ^= (uint16_t)(*d++ << 8);
    for (int i = 0; i < 8; i++) c = (c & 0x8000) ? (uint16_t)((c << 1) ^ 0x1021) : (uint16_t)(c << 1);
  }
  return c;
}

inline void kanal(Bits& b, const uint16_t* x, size_t n) {
  int32_t p1 = 16384, p2 = 16384;
  uint32_t z[TEIL];
  for (size_t s = 0; s < n; s += TEIL) {
    size_t m = n - s < TEIL ? n - s : TEIL, fehlen = 0;
    for (size_t i = 0; i < m; i++) {
      uint16_t w = x[s + i];
      if (w == FEHLT) { z[i] = 0xFFFFFFFFUL; p2 = p1; fehlen++; continue; }
      int32_t r = (int32_t)w - (2 * p1 - p2);
      z[i] = r >= 0 ? (uint32_t)r * 2 : (uint32_t)(-r) * 2 - 1;
      if (r > 2048 || r < -2048) p1 = p2 = w; else { p2 = p1; p1 = w; }
    }
    if (fehlen == m) { b.put(15, 4); continue; }
    int k = 0;
    uint32_t beste = 0xFFFFFFFFUL;
    for (int q = 0; q <= KMAX; q++) {
      uint32_t kosten = 0;
      for (size_t i = 0; i < m; i++) { uint32_t u = z[i] >> q; kosten += z[i] != 0xFFFFFFFFUL && u < (uint32_t)GRENZE ? u + 1 + q : GRENZE + 16; }
      if (kosten < beste) { beste = kosten; k = q; }
    }
    b.put((uint32_t)k, 4);
    for (size_t i = 0; i < m; i++) {
      uint32_t u = z[i] >> k;
      if (z[i] != 0xFFFFFFFFUL && u < (uint32_t)GRENZE) {
        b.put((1UL << (u + 1)) - 2, (int)u + 1);
        if (k) b.put(z[i] & ((1UL << k) - 1), k);
      } else { b.put(0xFFF, GRENZE); b.put(x[s + i], 16); }
    }
  }
}

// Schreibt ein Stück nach ziel. Rückgabe: Länge in Byte, 0 = passt nicht
inline size_t stueck(uint8_t* ziel, size_t platz, uint32_t tUs, const uint16_t* hinten, const uint16_t* vorne, uint16_t n) {
  if (platz <= KOPF || !n) return 0;
  Bits b(ziel + KOPF, platz - KOPF);
  kanal(b, hinten, n);
  kanal(b, vorne, n);
  b.ende();
  if (b.o > b.max || b.o > 0xFFFF) return 0;
  uint16_t typ = 2, bytes = (uint16_t)b.o;
  memcpy(ziel, &tUs, 4); memcpy(ziel + 4, &n, 2); memcpy(ziel + 6, &typ, 2); memcpy(ziel + 8, &bytes, 2);
  uint16_t c = crc(crc(0xFFFF, ziel, 10), ziel + KOPF, b.o);
  memcpy(ziel + 10, &c, 2);
  return KOPF + b.o;
}
}  // namespace kompakt
