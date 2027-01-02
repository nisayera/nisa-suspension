// Laufzeit des Nachbaus: Tasks als Koroutinen, eine gemeinsame virtuelle Uhr
#include "Arduino.h"
#include "Wire.h"
#include "SPI.h"
#include "SD.h"
#include "WiFi.h"
#include "Preferences.h"
#include "esp_partition.h"
double NOW = 0; long HEAPFREI = 1000000000L; int PIN[64]; int AUSSEN[64]; bool SPIPIN[64]; int SPIMISO = -1; Karte KARTE; bool STROMSCHWACH = false; bool LAUT = false;
std::vector<Druck> DRUCKE; bool PRELL = false; std::vector<std::pair<double, int>> LEDLOG;
HardwareSerial Serial; TwoWire Wire(0), Wire1(1); SPIClass SPI; SDFS SD; WiFiClass WiFi; long NETZWEG = -1; int HANDY = 1, WLAN = 0, AKKUMV = -1, WECKPIN = -1; bool PDADC = false;
#if CONFIG_IDF_TARGET_ESP32S3
#define FLASHAB 0x210000
#define FLASHGR 0x5E0000
#else
#define FLASHAB 0x190000
#define FLASHGR 0x260000
#endif
std::map<std::string, SdDatei> SDF; bool SDDA = false, SDOK = false, SDTEIL = false; int SDGEN = 0; double SDWEGAB = 1e18, SDWEGBIS = 0; uint64_t SDGROESSE = 1ull << 33, SDBELEGT = 0;
std::map<std::string, double> NVS; std::vector<double> NVSLOG; std::vector<uint8_t> FL(FLASHGR, 0xFF); esp_partition_t PART{FLASHAB, FLASHGR}; long SCHLECHT = 0; double LOESCHZEIT = 0, STROMWEG = 1e18;

double WDTAB = -1, WDTZEIT = 1e18, HAENGT[3] = {1e18, 1e18, 1e18};   // HAENGT: ab wann Messtakt, Schreib-Task, loop() für immer stehen
void hostHaengt(int i) { while (NOW >= HAENGT[i]) hostWait(1e18); }
struct T { ucontext_t c; std::vector<char> st; void (*f)(void*); const char* n; int prio; double wake = 0; HQ *rx = nullptr, *tx = nullptr; };
static std::vector<T*> TS; static T* cur = nullptr; static ucontext_t mainc; static bool aus = false;
static void start() { cur->f(nullptr); }
void hostTask(void (*f)(void*), const char* n, int prio) {
  T* t = new T; t->f = f; t->n = n; t->prio = prio; t->wake = NOW; t->st.resize(1 << 20);
  getcontext(&t->c); t->c.uc_stack.ss_sp = t->st.data(); t->c.uc_stack.ss_size = t->st.size(); t->c.uc_link = &mainc; makecontext(&t->c, start, 0); TS.push_back(t);
}
void hostWait(double u, HQ* rx, HQ* tx) { cur->wake = u; cur->rx = rx; cur->tx = tx; swapcontext(&cur->c, &mainc); }
void hostStrom() { aus = true; swapcontext(&cur->c, &mainc); }
bool hostRun(double bis) {   // false = Strom weg
  while (!aus) {
    T* b = nullptr; double nx = 1e18;
    for (T* t : TS) {
      bool r = t->rx ? !t->rx->d.empty() : t->tx ? t->tx->d.size() < t->tx->cap : t->wake <= NOW;
      if (r) { if (!b || t->prio > b->prio) b = t; } else if (!t->rx && !t->tx) nx = min(nx, t->wake);
    }
    if (WDTAB >= 0 && NOW - WDTAB > WDTZEIT) { printf("NEUSTART Watchdog bei %.1f s\n", NOW / 1e6); aus = true; return false; }
    if (!b) { if (nx > bis) { NOW = bis; return true; } NOW = nx; if (NOW > STROMWEG) return false; continue; }
    if (NOW > bis) return true;
    cur = b; b->rx = b->tx = nullptr; swapcontext(&mainc, &b->c);
  }
  return false;
}
