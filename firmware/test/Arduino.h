#pragma once
// Nachbau von Arduino/FreeRTOS mit virtueller Zeit: immer nur ein Task läuft, blockierende Aufrufe geben ab.
#include <cstdint>
#include <cstdio>
#include <cstdarg>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <deque>
#include <map>
#include <functional>
#include <cstdlib>
#include <cctype>
#include <algorithm>
#include <ucontext.h>
using std::min; using std::max;
typedef bool boolean;
#define PROGMEM
#define PGM_P const char *
#define IRAM_ATTR
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define INPUT 0
#define INPUT_PULLDOWN 3
#define OUTPUT_OPEN_DRAIN 4
#define FALLING 2
#define SERIAL_8N1 0
#define constrain(v,a,b) ((v)<(a)?(a):((v)>(b)?(b):(v)))

// Nur Aufrufe, die es im echten Core genauso gibt (WString.h, Tag 4.0.0). Zahlen gehen dort nur ausdrücklich über String(x).
struct String {
  std::string s;
  String() {} String(const char* c) : s(c ? c : "") {} String(const std::string& x) : s(x) {}
  explicit String(char c) : s(1, c) {} explicit String(int v) : s(std::to_string(v)) {} explicit String(unsigned v) : s(std::to_string(v)) {}
  explicit String(long v) : s(std::to_string(v)) {} explicit String(unsigned long v) : s(std::to_string(v)) {}
  explicit String(long long v) : s(std::to_string(v)) {} explicit String(unsigned long long v) : s(std::to_string(v)) {}
  explicit String(double v, unsigned int d = 2) { char b[40]; snprintf(b, 40, "%.*f", (int)d, v); s = b; }
  explicit String(float v, unsigned int d = 2) : String((double)v, d) {}
  const char* c_str() const { return s.c_str(); } size_t length() const { return s.size(); } char operator[](size_t i) const { return i < s.size() ? s[i] : 0; }
  bool reserve(unsigned n) { s.reserve(n); return true; }
  String& operator+=(const String& o) { s += o.s; return *this; } String& operator+=(const char* c) { s += c; return *this; } String& operator+=(char c) { s += c; return *this; }
  bool operator==(const String& o) const { return s == o.s; } bool operator==(const char* o) const { return s == o; } bool operator!=(const char* o) const { return s != o; }
  String substring(int a) const { return String(s.substr(std::min<size_t>(a, s.size()))); } String substring(int a, int b) const { return String(s.substr(std::min<size_t>(a, s.size()), b - a)); }
  int indexOf(char c, unsigned ab = 0) const { auto p = s.find(c, ab); return p == std::string::npos ? -1 : (int)p; }
  int lastIndexOf(char c) const { auto p = s.rfind(c); return p == std::string::npos ? -1 : (int)p; }
  bool startsWith(const char* c) const { return s.rfind(c, 0) == 0; }
  bool endsWith(const char* c) const { std::string t(c); return s.size() >= t.size() && s.compare(s.size() - t.size(), t.size(), t) == 0; }
  void replace(const char* a, const char* b) { size_t p = 0; std::string A(a), B(b); while ((p = s.find(A, p)) != std::string::npos) { s.replace(p, A.size(), B); p += B.size(); } }
  float toFloat() const { return (float)atof(s.c_str()); } long toInt() const { return atol(s.c_str()); }
};
// Verketten wie im Core: Das Ergebnis ist ein Verweis auf den linken Teil, also auf etwas Vorübergehendes
struct StringSumHelper : String {
  StringSumHelper(const String& x) : String(x) {} StringSumHelper(const char* p) : String(p) {} StringSumHelper(char c) : String(c) {} StringSumHelper(int n) : String(n) {} StringSumHelper(unsigned int n) : String(n) {}
  StringSumHelper(long n) : String(n) {} StringSumHelper(unsigned long n) : String(n) {} StringSumHelper(float n) : String(n) {} StringSumHelper(double n) : String(n) {}
};
inline StringSumHelper& operator+(const StringSumHelper& l, const String& r) { StringSumHelper& a = const_cast<StringSumHelper&>(l); a.s += r.s; return a; }
inline StringSumHelper& operator+(const StringSumHelper& l, const char* r) { StringSumHelper& a = const_cast<StringSumHelper&>(l); a.s += r; return a; }
inline StringSumHelper& operator+(const StringSumHelper& l, char r) { StringSumHelper& a = const_cast<StringSumHelper&>(l); a.s += r; return a; }
inline bool isDigit(char c) { return c >= '0' && c <= '9'; }

// ---- Zeit und Tasks ----
extern double NOW; // µs
inline int64_t esp_timer_get_time() { return (int64_t)NOW; } inline uint32_t millis() { return (uint32_t)(NOW / 1000); } inline uint32_t micros() { return (uint32_t)NOW; }
typedef uint32_t TickType_t; typedef int BaseType_t; typedef void* TaskHandle_t; typedef struct HQ* QueueHandle_t; typedef struct HQ* SemaphoreHandle_t;
#define portMAX_DELAY 0xFFFFFFFFu
#define pdTRUE 1
#define pdMS_TO_TICKS(x) (x)
#define configMAX_PRIORITIES 25
struct HQ { size_t cap, sz; std::deque<std::vector<uint8_t>> d; };
void hostWait(double until, HQ* rx = nullptr, HQ* tx = nullptr); void hostHaengt(int); extern double HAENGT[3];
inline void delay(uint32_t ms) { hostWait(NOW + ms * 1000.0); }
inline TickType_t xTaskGetTickCount() { return millis(); }
inline void vTaskDelayUntil(TickType_t* l, TickType_t p) { *l += p; double t = *l * 1000.0; hostWait(t > NOW ? t : NOW); }
// Arbeitsspeicher: HEAP=Bytes begrenzt ihn, jede Anforderung zieht etwas ab. Ohne Angabe reicht er immer
extern long HEAPFREI; inline bool hostHeap(long n) { if (HEAPFREI < n) return false; HEAPFREI -= n; return true; }
inline void* hostMalloc(size_t n) { return hostHeap((long)n) ? malloc(n) : nullptr; }
inline void hostFree(void* p, size_t n) { free(p); HEAPFREI += n; }
#define pdPASS 1
inline QueueHandle_t xQueueCreate(size_t n, size_t s) { if (!hostHeap(100 + (long)(n * s))) return nullptr; return new HQ{n, s, {}}; }
inline BaseType_t xQueueSend(QueueHandle_t q, const void* p, uint32_t w) { while (q->d.size() >= q->cap) { if (!w) return 0; hostWait(1e18, nullptr, q); } const uint8_t* b = (const uint8_t*)p; q->d.emplace_back(b, b + q->sz); return 1; }
inline BaseType_t xQueueReceive(QueueHandle_t q, void* p, uint32_t w) { while (q->d.empty()) { if (!w) return 0; hostWait(1e18, q); } memcpy(p, q->d.front().data(), q->sz); q->d.pop_front(); return 1; }
// Mutex: eine Marke in einer Warteschlange. Wer sie hat, darf.
inline SemaphoreHandle_t xSemaphoreCreateMutex() { if (!hostHeap(100)) return nullptr; HQ* q = new HQ{1, 1, {}}; q->d.push_back({1}); return q; }
inline BaseType_t xSemaphoreTake(SemaphoreHandle_t q, uint32_t w) { uint8_t b; return xQueueReceive(q, &b, w); }
inline BaseType_t xSemaphoreGive(SemaphoreHandle_t q) { uint8_t b = 1; return xQueueSend(q, &b, 0); }
void hostTask(void (*f)(void*), const char* n, int prio);
inline BaseType_t xTaskCreatePinnedToCore(void (*f)(void*), const char* n, int stapel, void*, int prio, TaskHandle_t* h, int) { if (!hostHeap(stapel + 400)) return -1; hostTask(f, n, prio); if (h) *h = (void*)f; return pdPASS; }
struct portMUX_TYPE {};
#define portMUX_INITIALIZER_UNLOCKED {}
#define portENTER_CRITICAL(x)
#define portEXIT_CRITICAL(x)

// ---- Pins ----
extern int PIN[64];
extern int AUSSEN[64];    // 0 offen, 1 Widerstand nach 3V3, 2 auf GND
extern bool SPIPIN[64];   // gehört gerade dem SPI: pinMode trennt die Leitung, wie im echten Core (perimanClearPinBus)
inline void pinMode(int p, int m) { if (p < 0) { fprintf(stderr, "pinMode(-1)\n"); abort(); } SPIPIN[p] = false; if (m == INPUT_PULLUP) PIN[p] = 1; if (m == INPUT_PULLDOWN) PIN[p] = 0; }
struct Karte {            // SD-Karte an den Leitungen: liest MOSI bei steigendem Takt, antwortet auf CMD0
  bool da = false; int cs = 5, sck = 18, miso = 19, mosi = 23, antwort = 0xFF, bit = 1; uint64_t sh = 0; std::deque<int> aus;
  void takt(bool hoch) {
    if (!da) return;
    if (PIN[cs]) { sh = 0; aus.clear(); bit = 1; return; }
    if (hoch) { sh = sh << 1 | (PIN[mosi] & 1); if ((sh & 0xFFFFFFFFFFFFull) == 0x400000000095ull) for (int i = 15; i >= 0; i--) aus.push_back((0xFF00 | antwort) >> i & 1); }
    else { bit = 1; if (aus.size()) { bit = aus.front(); aus.pop_front(); } }
  }
};
extern Karte KARTE;
inline void delayMicroseconds(int us) { NOW += us; }
struct Druck { int pin; double ab, bis; };                       // Taster gegen GND, 6 ms Prellen an jeder Flanke
extern std::vector<Druck> DRUCKE; extern bool PRELL;
extern std::vector<std::pair<double, int>> LEDLOG;               // jeder Wechsel an der LED: 1 = leuchtet
#if CONFIG_IDF_TARGET_ESP32S3
#define HOSTLED 21
#define HOSTLEDAN 0
#else
#define HOSTLED 2
#define HOSTLEDAN 1
#endif
#define RTC_DATA_ATTR
extern int AKKUMV; extern bool PDADC;                            // Spannung am Akku in mV, -1 = keine Widerstände an D0
inline uint32_t analogReadMilliVolts(int) { NOW += 50; if (AKKUMV < 0) return PDADC ? 0 : rand() % 3300; return PDADC ? AKKUMV * 2 / 10 : AKKUMV / 2; }
inline bool WIREZU = getenv("WIREZU") != nullptr;              // die Sperre von Wire kommt nicht mehr frei. So war es auf der Fahrt am 2.1.2027
inline void vTaskSuspend(TaskHandle_t h) { if (h) WIREZU = true; else for (;;) hostWait(1e18); }   // fremden Task mitten im I2C-Zugriff angehalten
inline void digitalWrite(int p, int v) { int a = PIN[p]; PIN[p] = v; if (p == HOSTLED && a != v) LEDLOG.push_back({NOW, v == HOSTLEDAN}); if (p == KARTE.sck && a != v) KARTE.takt(v); }
inline int digitalRead(int p) {
  if (p < 0) { fprintf(stderr, "digitalRead(-1)\n"); abort(); }
  for (auto& d : DRUCKE) if (d.pin == p) {
    bool flanke = PRELL && ((NOW >= d.ab && NOW < d.ab + 6000) || (NOW >= d.bis && NOW < d.bis + 6000));
    if (flanke) return rand() >> 4 & 1;
    if (NOW >= d.ab && NOW < d.bis) return 0;
  }
  if (KARTE.da && p == KARTE.miso && !PIN[KARTE.cs]) return KARTE.bit;
  return AUSSEN[p] == 1 ? 1 : AUSSEN[p] == 2 ? 0 : PIN[p];
}
inline int digitalPinToInterrupt(int p) { return p; } inline void attachInterrupt(int, void (*)(), int) {}
extern bool LAUT;
struct HardwareSerial {
  HardwareSerial(int = 0) {} void begin(int, int = 0, int = 0, int = 0) {} void setRxBufferSize(int) {} int available() { return 0; } int read() { return -1; }
  size_t write(const uint8_t*, size_t n) { return n; } size_t write(uint8_t) { return 1; }
  void print(const char* c) { if (LAUT) printf("%s", c); }
  void println(const char* c) { if (LAUT) printf("      [ESP32] %s\n", c); }
  __attribute__((format(printf, 2, 3))) void printf(const char* f, ...) { if (!LAUT) return; va_list a; va_start(a, f); ::printf("      [ESP32] "); vprintf(f, a); va_end(a); }
};
extern HardwareSerial Serial;

struct EspClass { uint32_t getFreeHeap() { return HEAPFREI > 200000 ? 200000 : (uint32_t)HEAPFREI; } };
static EspClass ESP;
#define malloc(n) hostMalloc(n)
