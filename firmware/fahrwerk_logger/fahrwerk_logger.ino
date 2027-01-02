/*
  nisa-suspension – Fahrwerks-Logger für ESP32 und ESP32-S3
  ---------------------------------------------------------
  Zwei Boards, eine Firmware. Welche Pins gelten, entscheidet das Board beim Übersetzen:
  - Logger V3 : XIAO ESP32S3 mit LiPo, alles fest verlötet. Gabel: VCC=D3, SDA=D4, SCL=D5. Dämpfer: VCC=D10, SDA=D9, SCL=D8.
                Die Sensoren bekommen ihren Strom aus D3 und D10, damit sie im ausgeschalteten Zustand den Akku nicht leeren.
                BOOT 3 s halten schaltet aus, kurz drücken wieder ein (RESET geht immer). Ohne Bewegung schaltet er sich selbst aus.
                Wahlweise Akkuanzeige: zwei gleiche Widerstände (100 bis 470 kOhm) von BAT+ nach D0 und von D0 nach GND.
                Kein SD-Modul, kein GPS, kein Radsensor. Flash 8 MB, Tabelle in partitions_8mb.csv.
  - V1 und V2 : ESP32 DevKit, siehe unten.

  Pflicht ist nur einer der beiden Sensoren, alles andere ist freiwillig:
  - Dämpfer   : Seilzug-Box mit AS5600 an Wire  (I2C0)  SDA=21, SCL=22
  - Gabel     : Seilzug-Box mit AS5600 an Wire1 (I2C1)  SDA=25, SCL=26
  - microSD   : SPI  CS=5, SCK=18, MISO=19, MOSI=23 (Modul mit Aufdruck 3V3: nur an 3V3)
  - Taster    : BOOT auf dem DevKit (GPIO 0). Wer will, lötet einen zweiten an GPIO 4 gegen GND, beide können dasselbe
  - LED       : GPIO 2 (Onboard-LED bei den meisten DevKits)

  Ohne SD-Karte nimmt der Logger verlustfrei gepackt in den internen Flash auf (1000 Hz, nur Federwege, rund 50 Minuten,
  mit 500 Hz rund 80 Minuten, siehe kompakt.h). Eine Karte ist also nur für Beschleunigung, GPS und Radsensor nötig.
  Gelöscht wird der Speicher nur im Stand, damit der Messtakt während der Fahrt nicht stockt (siehe flashlog.h).

  Seilzug: Die Schnur dreht die Rolle mehrmals (Gabel gut 2,3 Umdrehungen). Die Firmware zählt die Umdrehungen mit.
  Einmal pro Montage auf der Handy-Seite einrichten: ausgefedert "Nullpunkt setzen", dann einmal kräftig einfedern. Daran
  erkennt der Logger die Drehrichtung (Box V1 und V2 laufen entgegengesetzt), siehe pruefeRichtung().
  Der Nullpunkt bleibt gespeichert. Beim Einschalten sollte die Schnur eingehängt sein und muss das Rad unbelastet stehen
  (weniger als etwa 55 mm eingefedert),
  sonst kann die Umdrehung nicht eindeutig erkannt werden.

  Optional, wird beim Start automatisch erkannt:
  - Beschleunigung: MPU-6050 (oder MPU-6500/9250) am selben Bus wie hinten (Wire, Adresse 0x68)
  - GPS       : NEO-6M / NEO-M8N an UART2, GPS-TX -> GPIO 16, GPS-RX -> GPIO 17 (9600 Baud)
  - Raddrehzahl: Hall-Sensor (z. B. A3144) an GPIO 27 gegen GND, Magnet an Speiche oder Bremsscheibe

  Taster (BOOT oder GPIO 4):
    im Leerlauf kurz drücken     -> Aufnahme starten
    während der Aufnahme kurz    -> Markierung (Pin) setzen, z. B. Start und Ende einer Abfahrt
    während der Aufnahme 2 s halten -> Aufnahme beenden
    BOOT nicht beim Einschalten gedrückt halten: dann startet der ESP32 zum Flashen, nicht den Logger.

  Handy: WLAN "Fahrwerk-Logger" verbinden, http://192.168.4.1 öffnen. Dort Aufnahme starten, Pins setzen,
  beenden und Dateien herunterladen. War die Seite seit dem Einschalten einmal offen, kennt der Logger die Uhrzeit. Dann
  lässt sich eine GPX-Datei einer Handy-App (Strava, Komoot …) später zuordnen, auch wenn am Taster gestartet wurde.

  LED:
    kurzer Blitz alle 3 s = bereit (Seite unter http://192.168.4.1)
    an                    = Aufnahme läuft (kurz aus = Pin gesetzt)
    an, flackert jede Sekunde = Aufnahme läuft, aber der Speicher ist fast voll oder ein Sensor fehlt
    schnell blinken       = Fehler (kein Sensor gefunden, Magnet fehlt oder sitzt falsch, kein Speicher, Start ging nicht)

  Dateiformat /RUN_xxxx.BIN, Version 3 (SD-Karte) und 4 (intern): siehe docs/dateiformat.md

  Board: "ESP32 Dev Module" oder "XIAO_ESP32S3" (Arduino-ESP32 Core 3.x oder neuer), keine zusätzlichen Bibliotheken.
  Für das XIAO vorher partitions_8mb.csv über partitions.csv kopieren, sonst bleibt die Hälfte des Speichers ungenutzt.
*/

#include <Arduino.h>
#include <Wire.h>
#include <SPI.h>
#include <SD.h>
#include <WiFi.h>
#include <WebServer.h>
#include <Preferences.h>
#include <esp_partition.h>
#include <driver/gpio.h>
#include <vector>
#include <algorithm>
#if CONFIG_IDF_TARGET_ESP32S3
#define LOGGER_V3 1
#include <driver/rtc_io.h>
#include <esp_sleep.h>
#include <esp_task_wdt.h>
#else
#define LOGGER_V3 0
#endif
#include "flashlog.h"
#include "kompakt.h"
#if LOGGER_V3
#define NEU_EINSCHALTEN "Am Logger RESET drücken"
#else
#define NEU_EINSCHALTEN "Logger kurz vom Strom nehmen"
#endif
#include "anschlusstest.h"
#include "seiten.h"

// ---------- Einstellungen ----------
static const char*    FW_VERSION     = "2.6, " __DATE__;
static const uint16_t SAMPLE_RATE_HZ = 1000;            // 1 kHz
static const char*    AP_SSID        = "Fahrwerk-Logger";
static const char*    AP_PASS        = "federweg123";   // bitte ändern, min. 8 Zeichen

// Ein Pin mit -1 gibt es auf dem Board nicht
#if LOGGER_V3
static const int PIN_VCC0 = 9, PIN_SDA0 = 8, PIN_SCL0 = 7;    // Dämpfer: D10, D9, D8
static const int PIN_VCC1 = 4, PIN_SDA1 = 5, PIN_SCL1 = 6;    // Gabel: D3, D4, D5
static const int PIN_SD_CS = -1, PIN_GPS_RX = -1, PIN_GPS_TX = -1, PIN_WHEEL = -1, PIN_BTN = -1;
static const int PIN_BOOT  = 0;
static const int PIN_LED   = 21, LED_AN = LOW;
static const int PIN_AKKU  = 1;                          // D0
#else
static const int PIN_VCC0 = -1, PIN_SDA0 = 21, PIN_SCL0 = 22;
static const int PIN_VCC1 = -1, PIN_SDA1 = 25, PIN_SCL1 = 26;
static const int PIN_SD_CS = 5;
static const int PIN_BOOT  = 0;                          // Taste auf dem DevKit
static const int PIN_BTN   = 4;                          // wahlweise ein eigener Taster
static const int PIN_LED   = 2, LED_AN = HIGH;
static const int PIN_GPS_RX = 16, PIN_GPS_TX = 17;      // aus Sicht des ESP32
static const int PIN_WHEEL = 27;
#endif
static const uint32_t I2C_HZ = 200000;                   // 200 kHz: verträgt längere Kabel als 400 kHz
static const uint32_t WHEEL_DEBOUNCE_US = 2000;         // kürzester Abstand zweier Radimpulse

// AS5600
static const uint8_t AS5600_ADDR     = 0x36;
static const uint8_t REG_CONF_H      = 0x07;
static const uint8_t REG_CONF_L      = 0x08;
static const uint8_t REG_STATUS      = 0x0B;
static const uint8_t REG_RAW_ANGLE_H = 0x0C;
static const uint8_t REG_AGC         = 0x1A;
// CONF_H: SF=2x (schnell), FTH=0. Nur im RAM, wird nicht dauerhaft gebrannt.
static const uint8_t CONF_H_VALUE = 0b00000011;
static const uint8_t CONF_L_VALUE = 0x00;

// MPU-6050
static const uint8_t MPU_ADDR = 0x68;

// ---------- Datentypen ----------
struct __attribute__((packed)) Rec {
  uint32_t t_us;
  uint16_t rear;
  uint16_t front;
  int16_t  ax, ay, az;
  uint16_t wheel;
};
static_assert(sizeof(Rec) == 16, "Datensatz muss 16 Byte groß sein");

static const uint32_t TAG_GPS = 0xFFFFFFFFUL;
static const uint32_t TAG_PIN = 0xFFFFFFFEUL;

static const size_t RECS_PER_BLOCK = 512;               // 8 KB pro Block
static const size_t NUM_BLOCKS     = 8;                 // 64 KB Puffer, gut 4 s Reserve
struct Block {
  Rec r[RECS_PER_BLOCK];
  size_t n;
};

static QueueHandle_t freeQ;
static QueueHandle_t fullQ;

static volatile bool     recording      = false;
static volatile bool     stopRequested  = false;
static volatile uint32_t droppedSamples = 0;
static volatile bool     fileOpen       = false;
static volatile uint16_t pinRequests    = 0;            // vom Taster und von der Seite hochgezählt
static volatile uint16_t pinCount       = 0;
static volatile uint32_t pinFlashUntil  = 0;
static volatile bool     startWunsch    = false;        // Taster gedrückt, loop() legt die Datei an
static volatile bool     ausWunsch      = false;        // nur V3: Taste lange gehalten oder auf der Seite ausgeschaltet
static volatile uint32_t geschriebenMs  = 0;            // wann zuletzt Messwerte im Speicher ankamen, siehe waechter()
static volatile uint32_t loopMs         = 0;            // wann loop() zuletzt lief
static bool autoEnde = false;                           // die letzte Aufnahme endete von selbst
static volatile bool     messHalt = false, messSteht = false;   // Ausschalten: Der Messtakt soll stehen bleiben, und er tut es
static volatile uint32_t ledFehlerBis   = 0;            // Start ging nicht oder die Aufnahme musste enden: eine Weile schnell blinken

// Live-Werte für die Webseite (nur vom Sampler geschrieben)
static volatile uint16_t liveRear = 0xFFFF, liveFront = 0xFFFF;
static volatile int16_t  liveAx = 0, liveAy = 0, liveAz = 0;
static volatile int      rearStatus = -1, frontStatus = -1;
static volatile int      rearAgc = -1, frontAgc = -1;
static volatile uint32_t lateTicks = 0;                  // Messtakt verpasst, sollte während der Fahrt 0 bleiben

static bool hasRear = false, hasFront = false, hasSD = false, hasIMU = false;
// ---------- Seilzug-Kanäle ----------
static const int32_t  POS_OFFSET = 16384;               // Nullpunkt in der Datei
static const float    MM_PER_TURN_DEFAULT = 76.2f;      // Rille 24 mm + Schnur 0,25 mm
// Bewertung des Magnetfelds, siehe bewerteMagnet(). Steht hier oben, weil die Arduino-Werkzeuge die Prototypen aller Funktionen
// vor die erste Funktion setzen: Alle Typen aus Funktionsköpfen müssen davor bekannt sein.
enum Signal { SIG_KEINS, SIG_SCHWACH, SIG_KNAPP, SIG_GUT, SIG_NAH, SIG_STARK, SIG_SPRINGT };
// Sensor-Boxen: nutzbarer Schnurweg und was davon an beiden Enden frei bleiben soll (mm). Die erste ist die Vorgabe
// und ab wie vielen Hüben die Seite ans Nachsehen der Feder erinnert (0 = nie, die V1 hat keine). 25.000 ist eine vorsichtige
// Schätzung für die Feder aus Maßband, gemessen hat ihre Lebensdauer noch niemand.
struct BoxArt { const char* name; float schnur, freiEingefedert, freiAusgefedert; uint32_t federAb; };
static const BoxArt BOXEN[] = {
  {"V2", 290, 10, 5, 25000},
  {"V1", 200, 5, 5, 0},
};
static const uint8_t BOX_ANZAHL = sizeof(BOXEN) / sizeof(BOXEN[0]);
struct Channel {
  TwoWire* bus;
  const char* key;                                      // Präfix im Einstellungsspeicher
  // Einstellungen
  bool     zeroed = false;
  uint16_t zeroRaw = 0;
  int8_t   dir = -1;                                    // Drehrichtung beim Einfedern: Box V1 -1 (Winkel fällt), Box V2 +1
  bool     dirOk = true;                                // steht fest: tiefes Einfedern hat sie bestätigt, siehe pruefeRichtung()
  float    mmPerTurn = MM_PER_TURN_DEFAULT;
  float    hub = 0;                                     // Federweg der Gabel bzw. Hub des Dämpfers in mm
  uint8_t  box = 0;                                     // Index in BOXEN
  float    tief = 0;                                    // so viele mm lässt sich die Schnur weiter ausziehen als am Nullpunkt: Rad war belastet
  float    auszug = 0;                                  // so weit ist die Schnur bei ausgefedertem Rad ausgezogen (Einbau-Check), 0 = nie gemessen
  // Laufzeit (nur Sampler)
  bool     tracking = false;
  bool     fresh = false;                               // seit dem Einschalten noch kein Nullpunkt gesetzt: Umdrehung darf nachträglich korrigiert werden
  uint16_t lastRaw = 0;
  bool     pointerSet = false;
  uint8_t  sincePointer = 0;
  uint16_t fails = 0;
  uint16_t still = 0;                                   // so viele ms steht der Wert schon eine ganze Umdrehung neben null
  uint32_t pauseBis = 0;                                // nach einer Zeitüberschreitung erst dann wieder lesen
  uint16_t pauseMs = 0;
  volatile int32_t counts = 0;                          // Umdrehungen mitgezählt, 4096 je Umdrehung, relativ zum Nullpunkt
  volatile int32_t roh = 0;                             // wie counts, aber ohne Nullpunkt, Vorzeichen und Korrekturen
  int32_t  rohMarke = 0;                                // Stand von roh bei ganz eingezogener Schnur
  volatile bool marke = false;
  volatile uint16_t spruenge = 0;                       // unmögliche Sprünge, klingt ab: DIR-Anschluss offen
  volatile uint32_t errors = 0;
  uint32_t lastUs = 0;
  float    vel = 0;                                     // Tempo in Schritten je ms, nur zum Überbrücken von Lücken
  // Richtung erkennen, siehe pruefeRichtung()
  bool     pruefe = false, scharf = false;
  bool     dirVor = false;                              // vorläufig: es gab eine erste klare Bewegung
  bool     zuWeit = false;                              // die Schnur lief seit dem Nullpunkt weiter, als der Federweg erlaubt
  bool     grob = false;                                // Basis ist nur irgendeine Ruhelage
  bool     nullBasis = false;                           // Basis ist der eben gesetzte Nullpunkt, seitdem ohne Unterbrechung gemessen
  uint16_t ruhe = 0;                                    // so lange (in 10 ms) steht die Schnur schon bei ruhBei
  int32_t  ruhBei = 0, basis = 0;
  uint16_t fernPlus = 0, fernMinus = 0;                 // längste Ruhe weit weg von der Basis
  int32_t  plus = 0, minus = 0, h1 = 0, h2 = 0;
  volatile uint8_t erkannt = 0;                         // zählt Erkennungen, loop() speichert sie und die Seite meldet sie
  // Hubzähler, siehe zaehleHub()
  volatile uint32_t huebe = 0, wegM = 0;                // Hübe über 20 mm und Schnurweg in Metern, seit die Feder neu ist
  uint32_t huebeFest = 0, wegFest = 0;                  // Stand im Einstellungsspeicher (nur loop)
  uint32_t geprueft = 0;                                // Stand, bei dem jemand die Feder zuletzt angesehen hat
  int8_t   zLauf = -2;                                  // -2 = neu beginnen, -1 / +1 = Laufrichtung der Schnur, 0 = noch unbekannt
  bool     zHalb = false;                               // erst hin, noch nicht zurück
  int32_t  zTief = 0, zHoch = 0, zWeg = 0;
  uint32_t wegRest = 0;
};
struct Fahrtwert { uint32_t n, summe, huebeAb, huebe; float max; uint16_t unten; bool drin; };   // Kennwerte einer Aufnahme, siehe fahrtTakt()
static Channel chRear, chFront;
static Preferences prefs;
static volatile uint8_t zeroRequest = 0;                // Bit0 hinten, Bit1 vorne: Sampler übernimmt den Nullpunkt
static volatile uint8_t retrack = 0;
static volatile uint8_t flipRequest = 0;
static volatile uint8_t markeRequest = 0;               // Einbau-Check: Schnur ist ganz eingezogen
static volatile uint8_t zaehlerRequest = 0;             // Hubzähler auf 0

// Speicher für Aufnahmen: SD-Karte, sonst der interne Flash (Partition "spiffs", siehe flashlog.h)
static FlashLog flashLog;
static bool flashReady = false;
static bool storeIsFlash = false;
static volatile bool storageFull = false;
static volatile uint16_t sdAussetzer = 0;               // so oft wurde die Karte während dieser Aufnahme neu geöffnet
static const char* volatile hinweis = "";               // steht auf der Seite, bis die nächste Aufnahme startet
static const char* startFehler = "";                    // Arbeitsspeicher reichte beim Einschalten nicht: steht auf der Seite, bis der Strom weg war
static bool messTakt = false, wlanFehlt = false;
static void led(bool an) { digitalWrite(PIN_LED, an ? LED_AN : !LED_AN); }
static bool storeOk() { return hasSD || flashReady; }
static bool aufnahmeOk() { return storeOk() && !*startFehler; }
static volatile bool hasGPS = false;
static File logFile;
static TaskHandle_t samplerTask = nullptr, writerTask = nullptr;
static WebServer server(80);
static bool wifiOn = false;
static char currentFile[20] = "";
static int64_t uhrVersatz = 0;        // Unix-Millisekunden minus millis(), 0 = noch kein Handy verbunden gewesen
static uint32_t recStartMs = 0;
static volatile bool automatik = false, autoLaeuft = false;   // Aufnahme startet und endet von selbst, siehe autoTakt()
static uint32_t seiteZuletzt = 0;                       // wann das Handy zuletzt nachgefragt hat
static SemaphoreHandle_t flashSperre = nullptr;         // Liste der Aufnahmen: loop() liest sie, der Schreib-Task ergänzt sie

// ---------- Raddrehzahl ----------
static volatile uint32_t wheelPulses = 0;
static volatile uint32_t wheelLastUs = 0;
static volatile uint32_t wheelPeriodUs = 0;
static void IRAM_ATTR wheelIsr() {
  uint32_t now = (uint32_t)esp_timer_get_time();
  uint32_t d = now - wheelLastUs;
  if (d < WHEEL_DEBOUNCE_US) return;
  wheelPeriodUs = d;
  wheelLastUs = now;
  wheelPulses = wheelPulses + 1;
}

// ---------- GPS ----------
struct GpsFix {
  int32_t  lat = 0, lon = 0;   // 1e-7 Grad
  uint16_t speedCms = 0;
  uint8_t  sats = 0;
  bool     fix = false;
  uint32_t seq = 0;            // zählt bei jeder neuen Position hoch
};
static GpsFix gps;
static portMUX_TYPE gpsMux = portMUX_INITIALIZER_UNLOCKED;
static HardwareSerial GPSSerial(2);

static void ubxSend(uint8_t cls, uint8_t id, const uint8_t* payload, uint16_t len) {
  uint8_t hdr[6] = {0xB5, 0x62, cls, id, (uint8_t)(len & 0xFF), (uint8_t)(len >> 8)};
  uint8_t ca = 0, cb = 0;
  for (int i = 2; i < 6; i++) { ca += hdr[i]; cb += ca; }
  for (uint16_t i = 0; i < len; i++) { ca += payload[i]; cb += ca; }
  GPSSerial.write(hdr, 6);
  if (len) GPSSerial.write(payload, len);
  GPSSerial.write(ca);
  GPSSerial.write(cb);
}

// u-blox: 5 Positionen pro Sekunde, unnötige NMEA-Sätze aus. Andere Empfänger ignorieren das einfach.
static void gpsConfigure() {
  const uint8_t off[][3] = {{0xF0, 0x01, 0}, {0xF0, 0x02, 0}, {0xF0, 0x03, 0}, {0xF0, 0x05, 0}};  // GLL, GSA, GSV, VTG
  for (auto& m : off) { ubxSend(0x06, 0x01, m, 3); delay(30); }
  const uint8_t rate[6] = {0xC8, 0x00, 0x01, 0x00, 0x01, 0x00};  // 200 ms, GPS-Zeit
  ubxSend(0x06, 0x08, rate, 6);
}

// NMEA-Koordinate "ddmm.mmmm" -> 1e-7 Grad
static bool nmeaCoord(const char* s, char hemi, int32_t& out) {
  if (!s || !*s) return false;
  const char* dot = strchr(s, '.');
  if (!dot || dot - s < 3) return false;
  int degDigits = (int)(dot - s) - 2;
  int32_t deg = 0;
  for (int i = 0; i < degDigits; i++) { if (s[i] < '0' || s[i] > '9') return false; deg = deg * 10 + (s[i] - '0'); }
  double minutes = atof(s + degDigits);
  double v = deg + minutes / 60.0;
  if (hemi == 'S' || hemi == 'W') v = -v;
  out = (int32_t)lround(v * 1e7);
  return true;
}

static void gpsHandleSentence(char* line) {
  // Prüfsumme
  char* star = strrchr(line, '*');
  if (!star || line[0] != '$') return;
  uint8_t sum = 0;
  for (char* p = line + 1; p < star; p++) sum ^= (uint8_t)*p;
  if (strtol(star + 1, nullptr, 16) != sum) return;
  *star = 0;

  char* f[20];
  int nf = 0;
  for (char* p = line; nf < 20; ) {
    f[nf++] = p;
    char* c = strchr(p, ',');
    if (!c) break;
    *c = 0;
    p = c + 1;
  }
  const char* type = f[0] + 3;   // "$GPRMC" / "$GNRMC" -> "RMC"
  if (!strcmp(type, "GGA") && nf > 7) {
    uint8_t sats = (uint8_t)atoi(f[7]);
    portENTER_CRITICAL(&gpsMux);
    gps.sats = sats;
    portEXIT_CRITICAL(&gpsMux);
  } else if (!strcmp(type, "RMC") && nf > 7) {
    bool valid = f[2][0] == 'A';
    int32_t lat = 0, lon = 0;
    bool ok = valid && nmeaCoord(f[3], f[4][0], lat) && nmeaCoord(f[5], f[6][0], lon);
    float knots = atof(f[7]);
    portENTER_CRITICAL(&gpsMux);
    gps.fix = ok;
    if (ok) {
      gps.lat = lat;
      gps.lon = lon;
      gps.speedCms = (uint16_t)constrain(lroundf(knots * 51.4444f), 0L, 65535L);
      gps.seq++;
    }
    portEXIT_CRITICAL(&gpsMux);
  }
}

static void gpsPoll() {
  static char line[100];
  static size_t len = 0;
  if (PIN_GPS_RX < 0) return;
  while (GPSSerial.available()) {
    char c = (char)GPSSerial.read();
    if (c == '$') { len = 0; hasGPS = true; }
    if (c == '\r') continue;
    if (c == '\n') { line[len] = 0; if (len > 6) gpsHandleSentence(line); len = 0; continue; }
    if (len < sizeof(line) - 1) line[len++] = c; else len = 0;
  }
}

// ---------- I2C-Sensoren ----------
static bool i2cPresent(TwoWire& w, uint8_t addr) {
  w.beginTransmission(addr);
  return w.endTransmission() == 0;
}
static bool i2cWrite(TwoWire& w, uint8_t addr, uint8_t reg, uint8_t val) {
  w.beginTransmission(addr);
  w.write(reg);
  w.write(val);
  return w.endTransmission() == 0;
}
static int i2cRead8(TwoWire& w, uint8_t addr, uint8_t reg) {
  w.beginTransmission(addr);
  w.write(reg);
  if (w.endTransmission(false) != 0) return -1;
  if (w.requestFrom((int)addr, 1) != 1) return -1;
  return w.read();
}

// Rohwinkel lesen, 12 Bit. Die oberen vier Bit des ersten Bytes sind laut Datenblatt nicht belegt. Manche Chips liefern dort
// Einsen, also ausblenden und NICHT als Fehler werten (das hat am 22.12.2026 alle Messwerte verworfen).
// Die Registeradresse wird jedes Mal mitgesendet. Nur mit Beschleunigungssensor am selben Bus reicht die Zeit dafür nicht,
// dann bleibt sie bis zu 50 Werte stehen.
static uint16_t as5600RawAngle(Channel& c) {
  TwoWire& w = *c.bus;
  if (!hasIMU || !c.pointerSet || c.sincePointer >= 50) {
    w.beginTransmission(AS5600_ADDR);
    w.write(REG_RAW_ANGLE_H);
    if (w.endTransmission(false) != 0) { c.pointerSet = false; c.errors = c.errors + 1; return 0xFFFF; }
    c.pointerSet = true;
    c.sincePointer = 0;
  }
  if (w.requestFrom((int)AS5600_ADDR, 2) != 2) { c.pointerSet = false; c.errors = c.errors + 1; return 0xFFFF; }
  c.sincePointer++;
  uint16_t hi = w.read();
  uint16_t lo = w.read();
  return ((hi << 8) | lo) & 0x0FFF;
}

static void as5600Einstellen(Channel& c) {
  i2cWrite(*c.bus, AS5600_ADDR, REG_CONF_H, CONF_H_VALUE);
  i2cWrite(*c.bus, AS5600_ADDR, REG_CONF_L, CONF_L_VALUE);
  c.pointerSet = false;
}
// Liegt eine Leitung auf 0 (gequetschtes Kabel), läuft jeder Zugriff in die Zeitgrenze von 20 ms. Der andere Sensor käme dann
// nur noch auf 50 Werte je Sekunde und würde sich verzählen. Deshalb nach einer Zeitüberschreitung Pause machen: erst 5, 10 und
// 20 ms, denn meist ist es nur ein kurzer Hänger, dann viermal so lang bis 2 s. Nachgefragt wird mit 4 ms Zeitgrenze, so weit
// kommt das Rad in der Zeit nie (halbe Umdrehung = 38 mm).
static uint16_t messe(Channel& c, bool da) {
  if (!da) return 0xFFFF;
  uint32_t t = micros();
  uint16_t raw = 0xFFFF;
  if (!c.pauseMs || (int32_t)(t - c.pauseBis) >= 0) {
    uint16_t grenze = c.bus->getTimeOut();
    if (c.pauseMs) c.bus->setTimeOut(4);
    raw = as5600RawAngle(c);
    c.bus->setTimeOut(grenze);
    uint32_t dauer = micros() - t;
    if (raw != 0xFFFF) {
      c.pauseMs = 0;
      if (c.fails > 20) as5600Einstellen(c);            // Strom am Sensor war weg: Filter wieder schnell stellen
    } else if (dauer > 3000) {
      c.pauseMs = !c.pauseMs ? 5 : c.pauseMs < 20 ? c.pauseMs * 2 : c.pauseMs < 500 ? c.pauseMs * 4 : 2000;
      c.pauseBis = micros() + c.pauseMs * 1000UL;
    }
  }
  if (raw != 0xFFFF) c.fails = 0; else if (c.fails < 60000) c.fails++;
  return raw;
}

// kürzester Weg zwischen zwei 12-Bit-Winkeln, -2048..2047
static int32_t wrapDiff(int32_t d) { d &= 0x0FFF; return d >= 2048 ? d - 4096 : d; }

// Umdrehungen mitzählen. Beim ersten gültigen Wert wird die Umdrehung so gewählt, dass die Position
// zwischen -1/4 und +3/4 Umdrehung ab Nullpunkt liegt (Rad steht unbelastet). Solange die Drehrichtung nicht feststeht,
// sagt das Vorzeichen nichts: dann die nächstgelegene Umdrehung.
// Fehlen Werte (Wackelkontakt, Stillstand), hilft das letzte Tempo, die richtige Umdrehung zu finden. Lange taugt das nicht, ein
// Hub dauert nur etwa 100 ms. Nachgerechnet an simulierten harten Fahrten mit bis zu 5,4 m/s an der Gabel: Bei 20 ms Lücke liegt
// die Umdrehung in 1 % der Fälle falsch, bei 40 ms in 3 %, bei 60 ms in 11 %, ab etwa 120 ms ist die nächstgelegene besser als
// das Tempo. Ab 20 ms gilt sie deshalb als unsicher, und es kommen nur Umdrehungen in Frage, die in den Federweg passen.
static const float LUECKE_SICHER = 20, LUECKE_TEMPO = 120;                  // ms
static void unsicher(Channel& c) {
  c.fresh = c.zeroed;
  if (!c.pruefe) return;
  if (c.dirOk) c.pruefe = false; else { c.scharf = false; c.ruhe = 0; }     // was vorher gemessen wurde, zählt nicht mehr
}
static void trackPosition(Channel& c, uint16_t raw, uint32_t us) {
  if (raw == 0xFFFF) return;
  if (!c.tracking) {
    int32_t d = c.zeroed ? (int32_t)c.dir * ((int32_t)raw - (int32_t)c.zeroRaw) : 0;
    d &= 0x0FFF;                                        // 0..4095
    if (d >= (c.dirOk ? 3072 : 2048)) d -= 4096;        // -1024..3071
    c.counts = d;
    c.marke = false;                                    // zwischendurch war der Sensor weg, die Länge stimmt nicht mehr
    c.tracking = true;
    c.fresh = c.zeroed;
    c.vel = 0;
    c.pruefe = c.zeroed && !c.dirOk;                    // Strom war weg, bevor das Rad nach dem Nullpunkt bewegt wurde
    c.scharf = false;
    c.ruhe = 0;
  } else {
    int32_t d = (int32_t)c.dir * wrapDiff((int32_t)raw - (int32_t)c.lastRaw);
    float ms = (uint32_t)(us - c.lastUs) / 1000.0f;
    if (ms < 0.2f) ms = 0.2f;
    if (ms < 3.0f && (d > 800 || d < -800) && c.spruenge < 60000) c.spruenge = c.spruenge + 1;   // 15 mm in 1 ms gibt es nicht
    if (ms > 6.0f) {
      bool ruhig = ms < 300 && c.vel < 1 && c.vel > -1 && d < 110 && d > -110;   // stand vorher und nachher still
      if (!ruhig) {
        if (ms < LUECKE_TEMPO) d += 4096 * (int32_t)lroundf((c.vel * ms * 0.75f - d) / 4096.0f);
        if (ms > LUECKE_SICHER) {
          if (c.zeroed && c.dirOk) {
            int32_t rand = 806, voll = (int32_t)(c.hub / c.mmPerTurn * 4096) + rand;       // 15 mm Luft
            while (c.counts + d < -rand) d += 4096;
            while (c.counts + d > voll) d -= 4096;
          }
          unsicher(c);
          c.marke = false;
        }
      }
      c.vel = d / ms;
    } else {
      c.vel += (d / ms - c.vel) * 0.25f;
    }
    c.counts = c.counts + d;
    c.roh = c.roh + c.dir * d;
  }
  c.lastRaw = raw;
  c.lastUs = us;
}
// Umdrehung richtigstellen, solange sie unsicher ist (nach dem Einschalten oder einem langen Ausfall, bis zum nächsten
// Nullpunkt). Nur im Leerlauf.
// - War die Schnur beim Einschalten ausgehängt, steht die Box um bis zu vier ganze Umdrehungen falsch, und beim Einhängen läuft
//   der Wert weit unter null. Weiter als ein paar Millimeter lässt sich die Schnur nie herausziehen, also fehlt eine Umdrehung.
// - Steht der Wert 2 s lang genau eine oder mehrere Umdrehungen neben null, ist das Rad in Wahrheit entlastet. Stimmt das
//   nicht, läuft er beim nächsten Ausfedern unter null, und die erste Regel stellt ihn wieder richtig.
static void fixUnhooked(Channel& c) {
  if (!c.fresh || !c.dirOk || !c.tracking || !c.zeroed) return;
  if (c.counts < -1200) c.counts = c.counts + 4096;     // -22 mm
  int32_t nah = wrapDiff(c.counts);
  if (c.counts == nah || nah < -110 || nah > 110) c.still = 0;                 // 2 mm
  else if (++c.still >= 2000) { c.counts = nah; c.still = 0; }
}
// ---------- Drehrichtung ----------
static void dreheUm(Channel& c) {
  c.dir = -c.dir; c.counts = -c.counts; c.vel = -c.vel;
  int32_t p = c.plus; c.plus = c.minus; c.minus = p;
  c.h1 = -c.h1; c.h2 = -c.h2; c.basis = -c.basis; c.ruhBei = -c.ruhBei;
  uint16_t f = c.fernPlus; c.fernPlus = c.fernMinus; c.fernMinus = f;
}
// Ab hier zählen Ausschläge, gemessen ab basis. grob = die Basis ist irgendeine Ruhelage, nicht der Nullpunkt
static void schaerfe(Channel& c, int32_t basis, bool grob) {
  c.pruefe = c.scharf = true; c.basis = basis; c.grob = grob;
  c.plus = c.minus = c.h1 = c.h2 = 0; c.fernPlus = c.fernMinus = 0; c.nullBasis = false;
}
// Welche Seite ist "Einfedern"? Box V1 und V2 laufen entgegengesetzt. Nach dem Nullpunkt gibt der erste klare Ausschlag (12 mm,
// 30 ms gehalten) die Richtung vorläufig vor (dirVor), der klar größere stellt sie um. Das reicht für die Anzeige.
// Sicher ist das nicht: War das Rad beim Nullpunkt belastet, ist der erste Ausschlag das Anheben. Fest (dirOk) wird die Richtung
// deshalb erst, wenn das Rad um 40 % des Federwegs eingefedert ist und danach wieder oben zur Ruhe kommt. So tief steht es unter
// dem Fahrer nie (Ziel-Sag bis 32 %), ein Anheben reicht also nicht. Oben ruht es doppelt so lang wie unten, sonst wäre auch
// denkbar, dass die Basis selbst tief eingefedert war (Rad gehalten, verzurrt, Schnur in der Hand). Nur eine feste Richtung gilt über das Ausschalten hinaus
// und steht so im Kopf der Aufnahme. Bis dahin wird weiter geprüft, danach auch noch, solange die Messung nicht abreißt.
// Nach dem Einschalten ist offen, wo das Rad gerade steht, und die Schnur kann noch ausgehängt sein. Ruht sie nahe am Nullpunkt,
// geht es weiter wie nach dem Nullsetzen, nur muss das Rad zur Bestätigung 2 s ruhen. Sonst zählt die Ruhelage als Basis, dann
// entscheidet nur noch tiefes Einfedern.
// Läuft die Schnur weiter, als der Federweg lang ist, wird sie ein- oder ausgehängt. Das sagt nichts über die Richtung, danach muss
// sie länger ruhen, denn beim Einhängen hält man sie auch mal kurz in der Hand.
static const int32_t RICHTUNG_AB = 645, RUHE_BAND = 161;         // 12 und 3 mm in Sensorschritten
static const float RICHTUNG_FEST = 0.4f;                         // Anteil am Federweg
static int32_t schritte(const Channel& c, float mm) { return (int32_t)(mm / c.mmPerTurn * 4096); }
static void pruefeRichtung(Channel& c, bool leerlauf) {           // alle 10 ms
  if (!c.pruefe || !c.tracking || !c.zeroed) return;
  int32_t x = c.counts, d = x - c.ruhBei;
  if (d > RUHE_BAND || d < -RUHE_BAND) { c.ruhBei = x; c.ruhe = 0; } else if (c.ruhe < 60000) c.ruhe++;
  if (!c.scharf) {
    int32_t nah = wrapDiff(x), da = wrapDiff(c.ruhBei);
    if (leerlauf && c.ruhe >= (c.zuWeit ? 200 : 50) && nah > -430 && nah < 430 && da > -430 && da < 430) { c.counts = nah; c.ruhBei += nah - x; schaerfe(c, 0, false); }   // 8 mm
    else if (c.ruhe >= (c.zuWeit ? 500 : 200)) schaerfe(c, x, true);
    return;
  }
  if (leerlauf && !c.dirOk && c.ruhe >= 200) {          // steht seit 2 s eine oder mehrere ganze Umdrehungen neben null
    int32_t nah = wrapDiff(x);
    if (nah != x && nah > -430 && nah < 430) { c.counts = nah; c.ruhBei += nah - x; schaerfe(c, 0, false); return; }
  }
  x -= c.basis;
  auto kl = [](int32_t a, int32_t b, int32_t d) { int32_t m = a < b ? a : b; return m < d ? m : d; };
  if (x > 0 && c.h1 > 0 && c.h2 > 0) { int32_t m = kl(x, c.h1, c.h2);    if (m > c.plus)  c.plus  = m; }
  if (x < 0 && c.h1 < 0 && c.h2 < 0) { int32_t m = kl(-x, -c.h1, -c.h2); if (m > c.minus) c.minus = m; }
  c.h2 = c.h1; c.h1 = x;
  int32_t weit = schritte(c, c.hub + 8), fest = schritte(c, c.hub * RICHTUNG_FEST);
  if (c.plus + c.minus > weit) {
    if (c.dirOk) c.pruefe = false; else { c.scharf = false; c.ruhe = 0; c.zuWeit = true; }
    return;
  }
  if (x > fest * 9 / 10 && c.ruhe > c.fernPlus) c.fernPlus = c.ruhe;
  if (x < -fest * 9 / 10 && c.ruhe > c.fernMinus) c.fernMinus = c.ruhe;
  bool um = c.minus > c.plus + RICHTUNG_AB, tiefGenug = um ? c.minus > fest : c.plus > fest && c.plus > c.minus + RICHTUNG_AB;
  int32_t oben = um ? -x : x;
  bool bestaetigt = tiefGenug && c.ruhe >= (c.nullBasis ? 50 : 200) && c.ruhe > 2 * (um ? c.fernMinus : c.fernPlus) && oben < fest / 2 && oben > -fest;
  if (um && (!c.grob || bestaetigt)) {                  // minus ist hier immer über 12 mm
    if (!leerlauf) return;                              // mitten in der Aufnahme nicht umdrehen, das macht die Auswertung
    dreheUm(c);
    c.dirOk = false; c.dirVor = true; c.erkannt = c.erkannt + 1;
  } else if (!um && !c.grob && !c.dirVor && c.plus > RICHTUNG_AB) { c.dirVor = true; c.erkannt = c.erkannt + 1; }
  if (!c.dirOk && bestaetigt) { c.dirOk = c.dirVor = true; c.zuWeit = false; c.erkannt = c.erkannt + 1; }
  float tief = c.minus / 4096.0f * c.mmPerTurn;
  if (c.dirOk && !c.grob && !c.fresh && tief > 8 && tief > c.tief + 1) { c.tief = tief; c.erkannt = c.erkannt + 1; }
}
// ---------- Hubzähler ----------
// Die Feder der Box ist ein Verschleißteil. Gezählt wird jedes Mal, wenn die Schnur um mehr als 20 mm hin und wieder um mehr als
// 20 mm zurück gelaufen ist, dazu ihr ganzer Weg. Grundlage ist der Drehwinkel ohne Nullpunkt und Drehrichtung, beides darf sich
// also ändern. Bewegungen unter 1 mm zählen nicht zum Weg, sonst käme im Stand allein vom Messrauschen Weg zusammen.
static const int32_t HUB_AB = 1075, WEG_AB = 54, METER = 53753;   // 20 mm, 1 mm und 1 m in Sensorschritten
static void zaehleHub(Channel& c) {
  int32_t x = c.roh;
  if (c.zLauf == -2 || c.spruenge > 3) { c.zLauf = 0; c.zHalb = false; c.zTief = c.zHoch = c.zWeg = x; return; }   // springende Werte sind keine Bewegung
  int32_t d = x > c.zWeg ? x - c.zWeg : c.zWeg - x;
  if (d >= WEG_AB) {
    c.zWeg = x;
    c.wegRest += d;
    if (c.wegRest >= (uint32_t)METER) { c.wegRest -= METER; c.wegM = c.wegM + 1; }
  }
  if (x < c.zTief) c.zTief = x;
  if (x > c.zHoch) c.zHoch = x;
  int8_t neu = c.zLauf != 1 && x - c.zTief >= HUB_AB ? 1 : c.zLauf != -1 && c.zHoch - x >= HUB_AB ? -1 : 0;
  if (!neu) return;                                     // läuft weiter in dieselbe Richtung oder steht
  c.zLauf = neu;
  c.zTief = c.zHoch = x;
  if (c.zHalb) c.huebe = c.huebe + 1;
  c.zHalb = !c.zHalb;
}
static bool federFaellig(const Channel& c) { uint32_t ab = BOXEN[c.box].federAb; return ab && c.huebe >= (c.geprueft ? c.geprueft + 10000 : ab); }

static float channelMm(const Channel& c) { return c.counts / 4096.0f * c.mmPerTurn; }
// Wert für die Datei: mit Nullpunkt Position + Versatz, sonst der reine Winkel
static uint16_t fileValue(const Channel& c, uint16_t raw) {
  if (raw == 0xFFFF) return 0xFFFF;
  if (!c.zeroed) return raw;
  return (uint16_t)constrain(c.counts + POS_OFFSET, (int32_t)0, (int32_t)65534);
}

// ---------- Live-Kurve und Fahrtwerte für die Seite ----------
// Beide Wege mit 50 Hz aus den letzten 5 s. Die Seite fragt nur alle 0,1 bis 0,5 s und holt mit /live?ab=... nach, was seitdem dazukam.
static const uint16_t KURVE_N = 256, KURVE_TAKT = 20;    // Werte, ms
static const int16_t  KURVE_LEER = -32768;
static int16_t kurveV[KURVE_N], kurveH[KURVE_N];         // 1/10 mm
static volatile uint32_t kurveSeq = 0;                   // so viele Werte gab es seit dem Einschalten
static int16_t kurvenWert(const Channel& c, uint16_t raw) {
  if (raw == 0xFFFF || !c.zeroed) return KURVE_LEER;
  return (int16_t)lroundf(constrain(channelMm(c), -999.0f, 999.0f) * 10);
}
// Kennwerte der laufenden oder letzten Aufnahme, gleiche Regeln wie in der Auswertung (web/core.js, channelStats): Ein Durchschlag
// zählt ab 97 % Federweg und erst wieder, wenn der Weg unter 90 % war. Die Auswertung rechnet genauer, das hier ist der schnelle Blick.
static Fahrtwert fahrtV, fahrtH;
static volatile uint32_t fahrtMs = 0;
static volatile uint16_t fahrtNr = 0;                    // 0 = seit dem Einschalten noch keine
static void fahrtStart(Fahrtwert& f, const Channel& c) { f = Fahrtwert(); f.huebeAb = c.huebe; }
static void fahrtTakt(Fahrtwert& f, const Channel& c, uint16_t raw, bool mittel) {
  if (raw == 0xFFFF || !c.zeroed) return;
  float mm = channelMm(c);
  if (mm > f.max) f.max = mm;
  if (mm < 0.9f * c.hub) f.drin = false;
  else if (!f.drin && mm >= 0.97f * c.hub) { f.drin = true; f.unten++; }
  if (mittel) { f.n++; f.summe += mm > 0 ? (uint32_t)(mm * 10) : 0; }   // mit 50 Hz reicht das 13 Stunden
  f.huebe = c.huebe - f.huebeAb;
}

static Anschlusstest anschluss;
static bool as5600Setup(Channel& c) {
  c.pointerSet = false;
  c.fails = 0;
  c.pauseMs = 0;
  if (!i2cPresent(*c.bus, AS5600_ADDR)) return false;
  as5600Einstellen(c);
  // Liegt SDA auf 0, sieht das wie eine Antwort aus. Da ist der Sensor erst, wenn er auch Werte liefert.
  return Anschlusstest::liest(*c.bus, AS5600_ADDR, REG_STATUS);
}

static void loadChannel(Channel& c, TwoWire& w, const char* key, float hubVorgabe) {
  c.bus = &w; c.key = key;
  String k(key);
  c.zeroed    = prefs.getBool((k + "z").c_str(), false);
  c.zeroRaw   = prefs.getUShort((k + "raw").c_str(), 0) & 0x0FFF;
  c.dir       = prefs.getChar((k + "dir").c_str(), -1) >= 0 ? 1 : -1;
  c.dirOk     = prefs.getBool((k + "ok").c_str(), true);   // fehlt bei Einstellungen aus älterer Firmware: gilt als erkannt
  c.mmPerTurn = prefs.getFloat((k + "mm").c_str(), MM_PER_TURN_DEFAULT);
  if (!(c.mmPerTurn > 5 && c.mmPerTurn < 600)) c.mmPerTurn = MM_PER_TURN_DEFAULT;
  c.hub       = prefs.getFloat((k + "hub").c_str(), hubVorgabe);
  if (!(c.hub >= 20 && c.hub <= 300)) c.hub = hubVorgabe;
  c.box       = prefs.getUChar((k + "box").c_str(), 0);
  if (c.box >= BOX_ANZAHL) c.box = 0;
  c.auszug    = prefs.getFloat((k + "aus").c_str(), 0);
  if (!(c.auszug > 0 && c.auszug < 600)) c.auszug = 0;
  c.tief      = prefs.getFloat((k + "tf").c_str(), 0);
  if (!(c.tief > 0 && c.tief < 200)) c.tief = 0;
  c.huebe     = c.huebeFest = prefs.getUInt((k + "hz").c_str(), 0);
  c.wegM      = c.wegFest   = prefs.getUInt((k + "wg").c_str(), 0);
  c.geprueft  = prefs.getUInt((k + "gp").c_str(), 0);
}
static void saveZaehler(Channel& c) {
  String k(c.key);
  uint32_t h = c.huebe, w = c.wegM;
  if (h != c.huebeFest) prefs.putUInt((k + "hz").c_str(), h);
  if (w != c.wegFest) prefs.putUInt((k + "wg").c_str(), w);
  c.huebeFest = h; c.wegFest = w;
}
static void saveChannel(const Channel& c) {
  String k(c.key);
  prefs.putBool((k + "z").c_str(), c.zeroed);
  prefs.putUShort((k + "raw").c_str(), c.zeroRaw);
  prefs.putChar((k + "dir").c_str(), c.dir);
  prefs.putBool((k + "ok").c_str(), c.dirOk);
  prefs.putFloat((k + "mm").c_str(), c.mmPerTurn);
  prefs.putFloat((k + "hub").c_str(), c.hub);
  prefs.putUChar((k + "box").c_str(), c.box);
  prefs.putFloat((k + "aus").c_str(), c.auszug);
  prefs.putFloat((k + "tf").c_str(), c.tief);
}

// ---------- Magnet ----------
// Status: Bit5 MD = Magnet erkannt, Bit4 ML = zu schwach, Bit3 MH = zu stark. Dazu die Verstärkung (AGC): an 3,3 V läuft sie von
// 0 (starkes Feld) bis 128 (schwaches Feld), am besten liegt sie in der Mitte (Datenblatt AS5600). Stahl-Kugellager neben dem
// Magneten schwächen das Feld etwas, der Wert steigt dann.
static const int AGC_MAX = 128;
static Signal bewerteMagnet(int st, int agc) {
  if (st < 0 || !(st & 0x20)) return SIG_KEINS;
  if ((st & 0x10) || agc >= AGC_MAX - 2) return SIG_SCHWACH;
  if ((st & 0x08) || (agc >= 0 && agc <= 2)) return SIG_STARK;
  if (agc > 105) return SIG_KNAPP;
  if (agc >= 0 && agc < 15) return SIG_NAH;
  return SIG_GUT;
}
static const char* signalWort(Signal s) {
  switch (s) {
    case SIG_SCHWACH: return "zu schwach";
    case SIG_KNAPP:   return "grenzwertig, etwas schwach";
    case SIG_GUT:     return "gut";
    case SIG_NAH:     return "grenzwertig, etwas stark";
    case SIG_STARK:   return "zu stark";
    case SIG_SPRINGT: return "Wert springt";
    default:          return "kein Magnet";
  }
}
static const char* signalRat(Signal s) {
  switch (s) {
    case SIG_KEINS:   return "Zeigt der Chip auf der Platine zur Box? Ist der Magnet in der Rolle?";
    case SIG_SCHWACH: return "Abstand zwischen Magnet und Chip um 0,5 bis 1 mm verkleinern. Platine flach andrücken, Magnet bis vorn an die Wand setzen.";
    case SIG_KNAPP:   return "Misst noch richtig. Besser den Magneten 0,3 bis 0,5 mm näher an den Chip bringen, vor allem mit Stahl-Kugellagern.";
    case SIG_NAH:     return "Misst noch richtig. Besser 0,3 bis 0,5 mm mehr Abstand, zum Beispiel ein Blatt Karton unter die Platine.";
    case SIG_STARK:   return "Abstand zwischen Magnet und Chip um 0,5 bis 1 mm vergrößern.";
    case SIG_SPRINGT: return "Der Anschluss DIR am Sensor ist offen. DIR auf der Platine an GND löten.";
    default:          return "";
  }
}
// Fehler im Sinn der LED: grenzwertig ist noch keiner
static bool statusOk(int st, int agc) { Signal s = bewerteMagnet(st, agc); return s == SIG_GUT || s == SIG_KNAPP || s == SIG_NAH; }

// ---------- Einbau-Check ----------
// Aus der Länge, die bei ausgefedertem Rad ausgezogen ist, folgt, ob die Box in der richtigen Höhe sitzt. Voll eingefedert muss
// noch Schnur draußen sein, voll ausgefedert noch welche auf der Rolle. Rückgabe: 1 passt, 0 ändern
static uint8_t bewerteEinbau(const Channel& c, bool gabel, float auszug, String& text) {
  const BoxArt& b = BOXEN[c.box];
  float mind = c.hub + b.freiEingefedert, hoechst = b.schnur - b.freiAusgefedert;
  auto mm = [](float x) -> String { return String((int)lroundf(x)) + " mm"; };
  if (mind > hoechst) { text = String("Die Box ") + b.name + " reicht nur für " + mm(hoechst - b.freiEingefedert) + " Weg, eingetragen sind " + mm(c.hub) + "."; return 0; }
  if (auszug < mind - 0.5f) {
    String d = mm(mind - auszug);
    text = gabel ? "Box " + d + " tiefer setzen, weiter weg von der Aufhängung." : "Box " + d + " weiter weg vom Einhängepunkt setzen oder die Schnur " + d + " kürzer festklemmen.";
    return 0;
  }
  if (auszug > hoechst + 0.5f) {
    String d = mm(auszug - hoechst);
    text = gabel ? "Box " + d + " höher setzen, näher an die Aufhängung." : "Box " + d + " näher an den Einhängepunkt setzen oder die Schnur " + d + " länger lassen.";
    return 0;
  }
  float ein = auszug - c.hub, aus = b.schnur - auszug;
  text = "Passt, Reserve " + mm(ein < aus ? ein : aus) + ". Voll eingefedert bleiben " + mm(ein) + " bis zum Anschlag, ausgefedert " + mm(aus) + " Schnur auf der Rolle.";
  return 1;
}

static bool mpuInit() {
  if (!i2cPresent(Wire, MPU_ADDR)) return false;
  int who = i2cRead8(Wire, MPU_ADDR, 0x75);
  if (who != 0x68 && who != 0x70 && who != 0x71 && who != 0x73 && who != 0x98) {
    Serial.printf("Gerät auf 0x68 antwortet mit WHO_AM_I 0x%02X, wird nicht als Beschleunigungssensor genutzt\n", who);
    return false;
  }
  i2cWrite(Wire, MPU_ADDR, 0x6B, 0x01);   // aufwecken, Takt vom Gyro-Oszillator
  delay(10);
  i2cWrite(Wire, MPU_ADDR, 0x1A, 0x01);   // Tiefpass ca. 184 Hz
  i2cWrite(Wire, MPU_ADDR, 0x1C, 0x18);   // ±16 g, 2048 LSB/g
  return true;
}

static bool mpuRead(int16_t& ax, int16_t& ay, int16_t& az) {
  Wire.beginTransmission(MPU_ADDR);
  Wire.write(0x3B);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((int)MPU_ADDR, 6) != 6) return false;
  ax = (int16_t)((Wire.read() << 8) | Wire.read());
  ay = (int16_t)((Wire.read() << 8) | Wire.read());
  az = (int16_t)((Wire.read() << 8) | Wire.read());
  return true;
}

// ---------- Taster und LED (im Messtakt) ----------
// Beide Taster liegen gegen GND. Abgefragt werden sie im Messtakt und nicht in loop(): Dort kann eine hängende
// WLAN-Übertragung (Handy außer Reichweite) mehrere Sekunden blockieren, und ein Druck ginge verloren.
// Ein Taster zählt erst, wenn er nach dem Start einmal losgelassen war. GPIO 0 hängt auch am USB-Chip und kann von dort
// auf 0 liegen.
struct Taste {
  int pin;
  bool unten = true, scharf = false, lang = false;      // unten: entprellter Zustand
  uint8_t n = 0;
  uint32_t seit = 0;
  Taste(int p) : pin(p) {}
};
#if LOGGER_V3
static Taste tasten[1] = {Taste(PIN_BOOT)};
#else
static Taste tasten[2] = {Taste(PIN_BOOT), Taste(PIN_BTN)};
#endif
static void setzePin() { pinRequests = pinRequests + 1; pinCount = pinCount + 1; pinFlashUntil = millis() + 200; }
static void tastenTakt(uint32_t ms) {
  for (Taste& t : tasten) {
    bool low = digitalRead(t.pin) == LOW;
    if (low == t.unten) t.n = 0;
    else if (++t.n >= 25) {                             // 25 ms am Stück anders: kein Prellen
      t.n = 0;
      t.unten = low;
      if (low) { t.seit = ms; t.lang = false; }
      else if (!t.scharf) t.scharf = true;
      else if (!t.lang) {                               // kurzer Druck, zählt beim Loslassen
        if (recording) setzePin();
        else if (ms - t.seit < 1500) startWunsch = true;
      }
    }
    if (t.unten && t.scharf && !t.lang && recording && ms - t.seit >= 2000) { t.lang = true; stopRequested = true; }
    // Wer eine Aufnahme durch Halten beendet und weiter hält, schaltet nicht auch noch aus: lang ist dann schon gesetzt
    if (LOGGER_V3 && t.unten && t.scharf && !t.lang && !recording && ms - t.seit >= 3000) { t.lang = true; ausWunsch = true; }
  }
}
static bool fehlerstand() {
  return !aufnahmeOk() || wlanFehlt || (hasRear && !statusOk(rearStatus, rearAgc)) || (hasFront && !statusOk(frontStatus, frontAgc)) || (!hasRear && !hasFront);
}
static volatile bool knapp = false;                     // Speicher reicht keine 2 Minuten mehr, setzt loop()
static void ledTakt(uint32_t ms) {
  static int zuletzt = -1;
  bool an;
  if (ausWunsch) an = tasten[0].unten;                  // leuchtet nur, bis losgelassen wird. Dauerlicht heißt sonst immer: Aufnahme läuft
  else if (LOGGER_V3 && recording && ms - geschriebenMs > 3000) an = (ms / 100) % 2;   // es kommt nichts im Speicher an: auf keinen Fall Dauerlicht
  else if (recording) {
    bool warnt = knapp || (hasRear && chRear.fails > 500) || (hasFront && chFront.fails > 500);
    an = (int32_t)(pinFlashUntil - ms) <= 0 && !(warnt && ms % 1000 < 300 && ms % 100 < 50);
  } else if (fehlerstand() || (int32_t)(ledFehlerBis - ms) > 0) an = (ms / 100) % 2;
  else an = ms % 3000 < 60;
  if ((int)an != zuletzt) { zuletzt = an; led(an); }
}

// ---------- Sampling (Core 1, hohe Priorität) ----------
static Block* curBlock = nullptr;

static void pushRec(const Rec& r) {
  if (!curBlock) {
    if (xQueueReceive(freeQ, &curBlock, 0) != pdTRUE) { curBlock = nullptr; droppedSamples = droppedSamples + 1; return; }
    curBlock->n = 0;
  }
  curBlock->r[curBlock->n++] = r;
  if (curBlock->n >= RECS_PER_BLOCK) {
    xQueueSend(fullQ, &curBlock, portMAX_DELAY);
    curBlock = nullptr;
  }
}

static void setzeNull(Channel& c, uint16_t raw) {
  int32_t vorher = c.zeroed ? c.dir * wrapDiff((int32_t)raw - (int32_t)c.zeroRaw) : 0;   // neuer gegen alten Nullpunkt
  bool alt = c.zeroed && c.dirOk;
  // Nach dem Einschalten kann eine andere Box dran sein, dann muss die Richtung neu bestätigt werden. Ohne Unterbrechung seit der
  // letzten Bestätigung bleibt sie gültig, wird aber weiter geprüft
  c.dirOk = alt && !c.fresh;
  c.dirVor = c.dirOk; c.zuWeit = false; c.tief = 0;
  c.zeroRaw = raw; c.counts = 0; c.zeroed = true; c.fresh = false;
  schaerfe(c, 0, false);
  c.nullBasis = true; c.ruhe = 0; c.ruhBei = 0;
  if (c.marke) {                                        // Einbau-Check: von ganz eingezogen bis hier wurde nur ausgezogen
    int32_t w = c.roh - c.rohMarke;
    c.auszug = fabsf(w / 4096.0f * c.mmPerTurn);
    c.dir = w > 0 ? -1 : 1;                             // Einfedern läuft andersherum
    c.dirOk = c.dirVor = true; c.pruefe = false; c.erkannt = c.erkannt + 1;
    c.marke = false;
  } else if (alt && vorher > -270 && vorher < 270) {    // gleiche Montage, nur bis 5 mm nachgestellt
    if (c.auszug > 0) c.auszug -= vorher / 4096.0f * c.mmPerTurn;
  } else c.auszug = 0;                                  // Box sitzt anders: Einbau-Check gilt nicht mehr
}

// ---------- Selbstüberwachung ----------
// Lieber ein Neustart als eine Fahrt, die niemand aufzeichnet. Bleibt der Messtakt 10 s stehen, startet der Watchdog des Chips neu.
// Kommt 8 s lang nichts mehr im Speicher an oder steht loop() (Tasten, Seite) 2 min, passiert das hier. Nach dem Neustart geht die
// Aufnahme von selbst weiter, siehe fortTakt().
#if LOGGER_V3
static void waechter(uint32_t ms) {
  esp_task_wdt_reset();
  if (recording ? !storageFull && ms - geschriebenMs > 8000 : ms - loopMs > 120000 && loopMs) esp_restart();
}
#endif
static void samplerLoop(void*) {
  uint32_t t0 = 0, tick = 0, lastGpsSeq = 0;
  uint16_t lastPin = 0, pinNo = 0;
  TickType_t lastWake = xTaskGetTickCount();
  const TickType_t period = pdMS_TO_TICKS(1000 / SAMPLE_RATE_HZ) > 0 ? pdMS_TO_TICKS(1000 / SAMPLE_RATE_HZ) : 1;
  bool wasRecording = false;
  int16_t ax = 0, ay = 0, az = 0;

#if LOGGER_V3
  esp_task_wdt_config_t wd = {};
  wd.timeout_ms = 10000; wd.idle_core_mask = 1; wd.trigger_panic = true;
  if (esp_task_wdt_reconfigure(&wd) != ESP_OK) esp_task_wdt_init(&wd);
  esp_task_wdt_add(nullptr);
#endif
  for (;;) {
    vTaskDelayUntil(&lastWake, period);
    if (messHalt) { messSteht = true; for (;;) delay(1000); }   // hier hält er garantiert keine Sperre von Wire
    tick++;
    // Nach einem Stillstand (Speicher wird gelöscht) nicht aufholen: lieber eine Lücke mit richtigen Zeitstempeln
    TickType_t nowT = xTaskGetTickCount();
    if (nowT - lastWake > 2 * period) { lastWake = nowT; lateTicks = lateTicks + 1; }
    tastenTakt(millis());
    if (tick % 10 == 0) ledTakt(millis());
#if LOGGER_V3
    if (tick % 100 == 0) waechter(millis());
#endif

    // Alle I2C-Zugriffe passieren nur in diesem Task, so gibt es keine Bus-Konflikte.
    if (!recording && (tick % 250) == 0) {
      rearStatus  = hasRear  ? i2cRead8(Wire,  AS5600_ADDR, REG_STATUS) : -1;
      frontStatus = hasFront ? i2cRead8(Wire1, AS5600_ADDR, REG_STATUS) : -1;
      rearAgc     = hasRear  ? i2cRead8(Wire,  AS5600_ADDR, REG_AGC) : -1;
      frontAgc    = hasFront ? i2cRead8(Wire1, AS5600_ADDR, REG_AGC) : -1;
      chRear.pointerSet = chFront.pointerSet = false;   // andere Register gelesen
    }
    // Sensor erst später angesteckt oder Wackelkontakt: im Leerlauf jede Sekunde neu suchen
    if (!recording && (tick % 1000) == 500) {
      if (!hasRear  || chRear.fails  > 200) { hasRear  = as5600Setup(chRear);  if (hasRear)  chRear.tracking  = false; }
      if (!hasFront || chFront.fails > 200) { hasFront = as5600Setup(chFront); if (hasFront) chFront.tracking = false; }
    }

    uint16_t r = messe(chRear, hasRear);
    uint32_t nowUs = (uint32_t)esp_timer_get_time();    // Messzeitpunkt: zwischen den beiden Sensoren
    uint16_t f = messe(chFront, hasFront);
    if (retrack) { if (retrack & 1) chRear.tracking = false; if (retrack & 2) chFront.tracking = false; retrack = 0; }
    trackPosition(chRear, r, nowUs);
    trackPosition(chFront, f, nowUs);
    if (r != 0xFFFF) zaehleHub(chRear);
    if (f != 0xFFFF) zaehleHub(chFront);
    if (zaehlerRequest) {
      if (zaehlerRequest & 1) { chRear.huebe = 0; chRear.wegM = 0; chRear.wegRest = 0; chRear.zHalb = false; }
      if (zaehlerRequest & 2) { chFront.huebe = 0; chFront.wegM = 0; chFront.wegRest = 0; chFront.zHalb = false; }
      zaehlerRequest = 0;
    }
    if (!recording) { fixUnhooked(chRear); fixUnhooked(chFront); }
    if (flipRequest) {
      if (flipRequest & 1) dreheUm(chRear);
      if (flipRequest & 2) dreheUm(chFront);
      flipRequest = 0;
    }
    if (markeRequest) {
      if ((markeRequest & 1) && r != 0xFFFF) { chRear.rohMarke  = chRear.roh;  chRear.marke  = true; markeRequest = markeRequest & ~1; }
      if ((markeRequest & 2) && f != 0xFFFF) { chFront.rohMarke = chFront.roh; chFront.marke = true; markeRequest = markeRequest & ~2; }
    }
    if (tick % 500 == 0) { chRear.spruenge = chRear.spruenge * 3 / 4; chFront.spruenge = chFront.spruenge * 3 / 4; }
    if (zeroRequest) {
      if ((zeroRequest & 1) && r != 0xFFFF) { setzeNull(chRear, r);  zeroRequest = zeroRequest & ~1; }
      if ((zeroRequest & 2) && f != 0xFFFF) { setzeNull(chFront, f); zeroRequest = zeroRequest & ~2; }
    }
    if (tick % 10 == 0) { pruefeRichtung(chRear, !recording); pruefeRichtung(chFront, !recording); }
    // Beschleunigung mit 500 Hz lesen, damit der Bus im 1-ms-Takt nicht zu voll wird
    if (hasIMU && (tick & 1) == 0) mpuRead(ax, ay, az);
    liveRear = r; liveFront = f; liveAx = ax; liveAy = ay; liveAz = az;

    if (tick % KURVE_TAKT == 0) {
      uint32_t k = kurveSeq;
      kurveV[k % KURVE_N] = kurvenWert(chFront, f); kurveH[k % KURVE_N] = kurvenWert(chRear, r);
      kurveSeq = k + 1;
    }

    if (recording && !wasRecording) {
      fahrtStart(fahrtV, chFront); fahrtStart(fahrtH, chRear);
      t0 = nowUs;
      curBlock = nullptr;
      wasRecording = true;
      lastPin = pinRequests;
      pinNo = 0;
      portENTER_CRITICAL(&gpsMux); lastGpsSeq = gps.seq; portEXIT_CRITICAL(&gpsMux);
    }

    if (recording) {
      Rec s;
      s.t_us = nowUs - t0;
      if (s.t_us >= TAG_PIN) s.t_us = TAG_PIN - 1;   // nie mit einer Kennung verwechseln
      s.rear = fileValue(chRear, r); s.front = fileValue(chFront, f);
      s.ax = ax; s.ay = ay; s.az = az;
      s.wheel = (uint16_t)wheelPulses;
      pushRec(s);
      bool mittel = tick % KURVE_TAKT == 0;
      fahrtTakt(fahrtV, chFront, f, mittel); fahrtTakt(fahrtH, chRear, r, mittel);
      fahrtMs = s.t_us / 1000;

      GpsFix g;
      portENTER_CRITICAL(&gpsMux); g = gps; portEXIT_CRITICAL(&gpsMux);
      if (g.seq != lastGpsSeq) {
        lastGpsSeq = g.seq;
        Rec q;
        memset(&q, 0, sizeof(q));
        q.t_us = TAG_GPS;
        uint8_t* p = (uint8_t*)&q + 4;
        memcpy(p, &g.lat, 4);
        memcpy(p + 4, &g.lon, 4);
        memcpy(p + 8, &g.speedCms, 2);
        p[10] = g.sats;
        p[11] = g.fix ? 1 : 0;
        pushRec(q);
      }
      uint16_t pr = pinRequests;
      if (pr != lastPin) {
        lastPin = pr;
        Rec q;
        memset(&q, 0, sizeof(q));
        q.t_us = TAG_PIN;
        pinNo++;
        memcpy((uint8_t*)&q + 4, &pinNo, 2);
        pushRec(q);
      }
    }

    if (stopRequested && wasRecording) {
      if (curBlock && curBlock->n > 0) xQueueSend(fullQ, &curBlock, portMAX_DELAY);
      else if (curBlock) xQueueSend(freeQ, &curBlock, 0);
      curBlock = nullptr;
      Block* endMarker = nullptr;                    // nullptr = Datei schließen
      xQueueSend(fullQ, &endMarker, portMAX_DELAY);
      recording = false;
      stopRequested = false;
      wasRecording = false;
    }
  }
}

// ---------- Dateinamen ----------
// nur Dateinamen wie /RUN_0001.BIN zulassen
static bool validName(const String& n) {
  if (n.length() != 13 || !n.startsWith("/RUN_") || !n.endsWith(".BIN")) return false;
  for (int i = 5; i < 9; i++) if (!isDigit(n[i])) return false;
  return true;
}
static uint16_t fileNr(const String& n) { return (uint16_t)n.substring(5, 9).toInt(); }
static void dateiName(char* ziel, size_t n, uint16_t nr) { snprintf(ziel, n, "/RUN_%04u.BIN", (unsigned)nr); }

static uint64_t storeFree() {
  if (hasSD) {
    uint64_t alle = SD.totalBytes();
    if (alle) return alle - SD.usedBytes();
    hasSD = false;                                      // Karte wurde gezogen
  }
  return flashReady ? flashLog.frei() : 0;
}

// Nummern aller Aufnahmen auf der Karte. Liest nur das Verzeichnis und öffnet keine Datei
static std::vector<uint16_t> sdNummern() {
  std::vector<uint16_t> v;
  File root = SD.open("/");
  if (!root) return v;
  for (String n = root.getNextFileName(); n.length(); n = root.getNextFileName()) {
    n = String("/") + n.substring(n.lastIndexOf('/') + 1);
    if (validName(n)) v.push_back(fileNr(n));
  }
  root.close();
  return v;
}
// Jede Nummer kommt nur einmal vor, auch nachdem Aufnahmen gelöscht wurden. Sonst hätten zwei Fahrten auf dem Handy denselben
// Namen. Gemerkt wird die höchste vergebene Nummer beim Löschen, solange liegt sie ja im Speicher.
static uint16_t hoechsteNr() {
  uint16_t m = prefs.getUShort("nr", 0);
  for (auto& e : flashLog.dateien()) if (e.nr > m) m = e.nr;
  if (hasSD) for (uint16_t n : sdNummern()) if (n > m) m = n;
  return m;
}
static void merkeNr() { uint16_t m = hoechsteNr(); if (m != prefs.getUShort("nr", 0)) prefs.putUShort("nr", m); }

// ---------- SD-Karte: Aussetzer überstehen ----------
// Wackelt am Rad kurz ein Stecker, ist die offene Datei für FatFs endgültig ungültig, auch wenn die Karte längst wieder da ist
// (Core 4.0.0, sd_diskio.cpp: STA_NOINIT). Deshalb neu öffnen und genau dort weiterschreiben, wo die Datei auf der Karte endet.
// Klappt das nicht, geht die Aufnahme im internen Speicher weiter.
static const uint64_t SD_MINDESTENS = 4000000;          // darunter gilt die Karte als voll (gut 4 Minuten)
static uint32_t dateiSoll = 0;                          // Länge, die die Datei auf der Karte haben müsste
static uint32_t sdHz = 4000000;                         // Takt, mit dem die Karte zuletzt lief
static uint64_t sdFreiStart = 0;
static uint64_t recEpochMs = 0;                         // Uhrzeit am Aufnahmestart, gilt auch für eine zweite Datei
static bool schreibeKopf();

static bool sdPruefe() { logFile.flush(); return logFile.size() >= dateiSoll; }   // flush() selbst meldet keine Fehler
static bool sdSchreibe(const uint8_t* d, uint32_t len) {
  if (logFile && logFile.write(d, len) == len) { dateiSoll += len; return true; }
  for (int versuch = 0; versuch < 3; versuch++) {
    logFile.close();
    if (versuch) {                                      // erst nur neu öffnen, dann die Karte ganz neu starten, langsamer
      delay(150);
      SD.end();
      if (sdHz > 1000000) sdHz /= 2;
      if (!SD.begin(anschluss.sdCs, SPI, sdHz)) continue;
    }
    logFile = SD.open(currentFile, FILE_APPEND);
    if (!logFile) continue;
    uint32_t ist = (uint32_t)logFile.size();
    if (ist < 32) break;                                // nicht einmal der Kopf steht auf der Karte
    uint32_t schonDa = ist > dateiSoll && ist - dateiSoll <= len ? ist - dateiSoll : 0;   // Anfang dieses Blocks kam noch an
    if (logFile.write(d + schonDa, len - schonDa) != len - schonDa) continue;
    dateiSoll = ist + len - schonDa;
    if (!sdPruefe()) continue;
    sdAussetzer = sdAussetzer + 1;
    return true;
  }
  return false;
}
static bool wechsleInFlash() {
  logFile.close();
  hasSD = false;                                        // bis zum nächsten Einschalten oder "SD-Karte suchen"
  if (!flashReady) return false;
  uint16_t nr = hoechsteNr(), alt = fileNr(String(currentFile));
  if (alt > nr) nr = alt;
  nr = nr >= 9999 ? 1 : nr + 1;
  while (flashLog.finde(nr)) nr++;
  if (!flashLog.neu(nr)) return false;
  dateiName(currentFile, sizeof(currentFile), nr);
  storeIsFlash = true;
  hinweis = "SD-Karte ausgefallen oder voll. Die Aufnahme geht im internen Speicher weiter, der Anfang liegt auf der Karte.";
  Serial.printf("SD-Karte ausgefallen, weiter im internen Speicher: %s\n", currentFile);
  return schreibeKopf();
}

// ---------- Schreiben (Core 0) ----------
// Für den internen Speicher: nur Federwege, verlustfrei gepackt. teiler 2 = immer zwei Messwerte mitteln (500 Hz, länger)
static uint8_t  teiler = 1;
static uint8_t  packPuffer[4700];                       // reicht auch für lauter unvorhersehbare Werte
static uint16_t packH[RECS_PER_BLOCK + 8], packV[RECS_PER_BLOCK + 8];
static uint32_t letzteZeitUs = 0;                       // Zeit des letzten Messwerts, auch über Blockgrenzen: ein Pin am Blockanfang braucht sie
// Beim Schreiben in den Flash stockt der Messtakt kurz, die Werte danach kommen etwas zu spät. Jeder hat aber einen genauen
// Zeitstempel. Damit wird er hier auf ein festes Raster von 1 ms umgerechnet (gerade Linie zwischen zwei Messwerten).
static bool     vorDa = false, halbDa = false;
static Rec      vor;                                    // letzter Messwert
static uint32_t rasterUs = 0, rasterMs = 0;             // nächster Punkt im Raster; Millisekunden seit Beginn (läuft nicht über)
static uint16_t halbH = 0, halbV = 0;                   // teiler 2: erster der beiden Werte, die gemittelt werden
static uint32_t rasterAb = 0;                           // rasterMs, als der interne Speicher übernahm
static uint32_t bytesJeS = 0;                           // gemessener Platzbedarf der laufenden Aufnahme
static bool     alsWinkel[2] = {false, false};          // Kanal ohne Nullpunkt: reiner Winkel, läuft bei 4096 über
static uint16_t zwischen(uint16_t a, uint16_t b, int32_t n, int32_t d, bool winkel) {
  if (a == 0xFFFF || b == 0xFFFF) return 2 * n < d ? a : b;
  int32_t w = (int32_t)b - (int32_t)a;
  if (winkel) w = wrapDiff(w);
  int32_t x = (int32_t)a + (w * n + (w >= 0 ? d / 2 : -d / 2)) / d;
  return (uint16_t)(winkel ? x & 0x0FFF : x);
}
static uint16_t mittel(uint16_t a, uint16_t b, bool winkel) { return zwischen(a, b, 1, 2, winkel); }
static void packStart() { vorDa = halbDa = false; rasterUs = rasterMs = rasterAb = 0; letzteZeitUs = 0; bytesJeS = 0; }
static size_t packeBlock(const Block& b) {
  const uint32_t takt = 1000UL * teiler;
  size_t o = 0, n = 0;
  uint32_t t0 = 0;
  struct { uint32_t t; uint16_t nr; } pin[8];
  size_t pins = 0;
  auto stueck = [&]() { if (n) o += kompakt::stueck(packPuffer + o, sizeof(packPuffer) - o, t0, packH, packV, (uint16_t)n); n = 0; };
  auto wert = [&](uint32_t t, uint16_t h, uint16_t v) {
    if (n && t != t0 + (uint32_t)n * takt) stueck();    // nach einer Lücke beginnt ein neues Stück mit eigener Zeit
    if (!n) t0 = t;
    packH[n] = h; packV[n] = v;
    if (++n == RECS_PER_BLOCK) stueck();
  };
  for (size_t i = 0; i < b.n; i++) {
    const Rec& r = b.r[i];
    if (r.t_us == TAG_GPS) continue;
    if (r.t_us == TAG_PIN) { if (pins < 8) { pin[pins].t = letzteZeitUs; pin[pins].nr = r.rear; pins++; } continue; }
    letzteZeitUs = r.t_us;
    if (!vorDa) { vor = r; vorDa = true; rasterUs = r.t_us; rasterMs = r.t_us / 1000; rasterAb = rasterMs; }
    int32_t d = (int32_t)(r.t_us - vor.t_us);
    if (d > 5000) {                                     // Lücke: Rasterpunkte darin auslassen
      uint32_t aus = (r.t_us - rasterUs + 999) / 1000;
      rasterUs += aus * 1000; rasterMs += aus; halbDa = false;
    }
    for (; (int32_t)(r.t_us - rasterUs) >= 0; rasterUs += 1000, rasterMs++) {
      int32_t m = (int32_t)(rasterUs - vor.t_us);
      uint16_t h = d > 0 ? zwischen(vor.rear, r.rear, m, d, alsWinkel[0]) : r.rear, v = d > 0 ? zwischen(vor.front, r.front, m, d, alsWinkel[1]) : r.front;
      if (teiler < 2) wert(rasterUs, h, v);
      else if (halbDa) { wert(rasterUs - 500, mittel(halbH, h, alsWinkel[0]), mittel(halbV, v, alsWinkel[1])); halbDa = false; }
      else if (!(rasterMs & 1)) { halbH = h; halbV = v; halbDa = true; }   // immer gerade mit ungerader Millisekunde
    }
    vor = r;
  }
  stueck();
  for (size_t i = 0; i < pins && o + 8 <= sizeof(packPuffer); i++) {
    uint16_t typ = 1;
    memcpy(packPuffer + o, &pin[i].t, 4); memcpy(packPuffer + o + 4, &pin[i].nr, 2); memcpy(packPuffer + o + 6, &typ, 2);
    o += 8;
  }
  return o;
}
// Verbrauch in Byte je Sekunde: in der laufenden Aufnahme gemessen, sonst ein vorsichtiger Erfahrungswert
static uint32_t verbrauch() {
  if (hasSD && !(recording && storeIsFlash)) return 16000;
  return recording && bytesJeS ? bytesJeS : teiler < 2 ? 850 : 500;
}
static void writerLoop(void*) {
  uint32_t lastFlush = millis();
  for (;;) {
    Block* b;
    if (xQueueReceive(fullQ, &b, portMAX_DELAY) != pdTRUE) continue;
    if (b == nullptr) {
      if (storeIsFlash) { xSemaphoreTake(flashSperre, portMAX_DELAY); flashLog.schliesse(rasterMs); xSemaphoreGive(flashSperre); }
      else if (logFile) { logFile.flush(); logFile.close(); }
      fileOpen = false;
      Serial.printf("Aufnahme beendet: %s  (verlorene Messwerte: %u)\n", currentFile, (unsigned)droppedSamples);
      continue;
    }
    if (!storageFull) {
      if (!storeIsFlash && !sdSchreibe((const uint8_t*)b->r, b->n * sizeof(Rec)) && !wechsleInFlash()) storageFull = true;
      if (storeIsFlash && !storageFull) {
        size_t len = packeBlock(*b);
        if (len && !flashLog.schreibe(packPuffer, len)) storageFull = true; else geschriebenMs = millis();
        if (rasterMs - rasterAb > 20000) bytesJeS = (uint32_t)((uint64_t)flashLog.geschrieben() * 1000 / (rasterMs - rasterAb));
      }
    }
    b->n = 0;
    xQueueSend(freeQ, &b, portMAX_DELAY);
    if (!storeIsFlash && millis() - lastFlush > 1000) {   // einmal je Sekunde festschreiben und nachsehen, ob es ankam
      if (logFile && !sdPruefe()) logFile.close();        // der nächste Block öffnet neu
      lastFlush = millis();
    }
  }
}

// ---------- Datei ----------
static bool schreibeKopf() {
  uint8_t hdr[32] = {'S', 'U', 'S', 'P'};
  uint32_t startS = (uint32_t)(recEpochMs / 1000);
  uint16_t startMs = (uint16_t)(recEpochMs % 1000);
  uint16_t version = storeIsFlash ? 4 : 3, rate = storeIsFlash ? SAMPLE_RATE_HZ / teiler : SAMPLE_RATE_HZ;
  memcpy(&hdr[4], &version, 2);
  memcpy(&hdr[6], &rate, 2);
  hdr[8] = (hasRear ? 0x01 : 0) | (hasFront ? 0x02 : 0) | (hasIMU && !storeIsFlash ? 0x04 : 0) | (hasGPS && !storeIsFlash ? 0x08 : 0) | (storeIsFlash ? 0 : 0x10);
  memcpy(&hdr[9], &startS, 4);                          // Startzeit für den Abgleich mit Handy-GPS (GPX), 0 = unbekannt
  memcpy(&hdr[13], &startMs, 2);
  hdr[15] = (chRear.zeroed ? 0x01 : 0) | (chFront.zeroed ? 0x02 : 0);   // Kanal enthält Position ab Nullpunkt
  uint16_t mr = (uint16_t)lroundf(chRear.mmPerTurn * 100), mf = (uint16_t)lroundf(chFront.mmPerTurn * 100);
  memcpy(&hdr[16], &mr, 2);                             // Weg je Umdrehung in 1/100 mm
  memcpy(&hdr[18], &mf, 2);
  hdr[20] = storeIsFlash ? 2 : 0;                       // 2 = gepackt, siehe kompakt.h (1 = kompakt, ältere Firmware)
  const float laengen[4] = {chFront.hub, chRear.hub, chFront.auszug, chRear.auszug};   // in 1/10 mm, 0 = unbekannt
  for (int i = 0; i < 4; i++) { uint16_t z = (uint16_t)lroundf(laengen[i] * 10); memcpy(&hdr[21 + 2 * i], &z, 2); }
  hdr[29] = (uint8_t)(chFront.box + 1) | (uint8_t)((chRear.box + 1) << 4);
  hdr[30] = 0x80 | (chRear.dirOk ? 1 : 0) | (chFront.dirOk ? 2 : 0);   // steht die Drehrichtung schon fest?
  packStart();
  alsWinkel[0] = !chRear.zeroed; alsWinkel[1] = !chFront.zeroed;
  if (storeIsFlash) {
    if (flashLog.schreibe(hdr, sizeof(hdr))) return true;
    flashLog.schliesse(0);
    return false;
  }
  dateiSoll = sizeof(hdr);
  if (logFile.write(hdr, sizeof(hdr)) == sizeof(hdr) && sdPruefe()) return true;   // Kopf sofort auf die Karte
  logFile.close();
  return false;
}
static bool openNewLogFile() {
  recEpochMs = uhrVersatz ? (uint64_t)(uhrVersatz + (int64_t)millis()) : 0;
  uint16_t nr = hoechsteNr();
  nr = nr >= 9999 ? 1 : nr + 1;
  if (hasSD) {                                          // Karte gezogen oder voll: in den internen Speicher ausweichen
    storeIsFlash = false;
    dateiName(currentFile, sizeof(currentFile), nr);
    while (SD.exists(currentFile) && nr < 9999) dateiName(currentFile, sizeof(currentFile), ++nr);
    sdFreiStart = storeFree();
    if (hasSD && sdFreiStart > SD_MINDESTENS) logFile = SD.open(currentFile, FILE_WRITE);
    if (logFile && schreibeKopf()) { fileOpen = true; return true; }
    hinweis = hasSD ? "SD-Karte voll oder schreibgeschützt. Aufnahme liegt im internen Speicher." : "Keine SD-Karte mehr da. Aufnahme liegt im internen Speicher.";
    hasSD = false;
  }
  if (!flashReady) return false;
  storeIsFlash = true;
  while (flashLog.finde(nr)) nr++;
  dateiName(currentFile, sizeof(currentFile), nr);
  fileOpen = flashLog.neu(nr) && schreibeKopf();
  return fileOpen;
}

// ---------- WLAN / Webseite ----------
static String komma(float x, int stellen) { String s(x, stellen); s.replace(".", ","); return s; }
static Signal signalVon(const Channel& c, int st, int agc) { return c.spruenge > 3 ? SIG_SPRINGT : bewerteMagnet(st, agc); }
static String jetzt(const char* name, const Channel& c, bool has, uint16_t raw, int st, int agc) {
  Signal s = signalVon(c, st, agc);
  String t = String(name) + ": ";
  if (!has) return t + "kein Sensor\n";
  t += raw == 0xFFFF ? String("Sensor da, aber keine Messwerte") : komma(raw * 360.0f / 4096.0f, 1) + " Grad";
  t += String(", Magnet: ") + signalWort(s) + " (" + String(agc) + " von " + String(AGC_MAX) + "), Lesefehler: " + String((unsigned)c.errors) + "\n";
  if (s != SIG_GUT) t += String("  -> ") + signalRat(s) + "\n";
  return t;
}
static const char* storeName() { return hasSD ? "SD" : flashReady ? "Flash" : ""; }

// Das Handy schickt seine Uhrzeit mit. Einmal genügt, danach läuft die Uhr des ESP32 weiter
static void uebernimmUhr() {
  String ms = server.arg("ms");
  if (ms.length() < 13) return;
  int64_t v = (int64_t)strtoull(ms.c_str(), nullptr, 10);
  if (v > 1600000000000LL && !recording) uhrVersatz = v - (int64_t)millis();
}

// Was beim Einrichten noch fehlt. Leer = fertig
static String richtungRat(const Channel& c, bool gabel) {
  if (!c.zeroed || c.marke) return "";
  auto mm = [&c](float schritte) -> String { return String((int)lroundf(schritte / 4096.0f * c.mmPerTurn)) + " mm"; };
  if (c.dirOk) return c.tief > 0 ? "Beim Nullsetzen war das Rad belastet, der Nullpunkt liegt " + String((int)lroundf(c.tief)) + " mm zu tief. Rad anheben, bis es ganz ausgefedert ist, und den Nullpunkt neu setzen." : String("");
  if (c.zuWeit && (!c.scharf || c.grob)) return "Die Schnur lief weiter, als der Federweg lang ist. Ist er richtig eingetragen? Dann Schnur einhängen, Rad anheben und den Nullpunkt neu setzen.";
  String ziel = String((int)lroundf(c.hub * RICHTUNG_FEST)) + " mm";
  String was = gabel ? "einmal kräftig auf den Lenker drücken, mindestens " + ziel + " einfedern" : "aufsitzen und einmal kräftig einfedern, mindestens " + ziel;
  if (c.pruefe && (!c.scharf || c.grob)) return "Fast fertig: Rad kurz stillhalten, dann " + was + ", entlasten und 2 Sekunden stillhalten.";
  int32_t bisher = c.plus > c.minus ? c.plus : c.minus;
  if (bisher > schritte(c, c.hub * RICHTUNG_FEST)) return "Gut. Jetzt entlasten und 2 Sekunden stillhalten.";
  return "Jetzt " + was + (bisher > RICHTUNG_AB ? ". Bisher waren es " + mm(bisher) + "." : ".");
}

// ---------- Logger V3: Akku, Sensorstrom, Ausschalten ----------
static const int AKKU_LEER_MV = 3300;                    // unter Last. Die Schutzschaltung trennt erst viel tiefer, dann aber mitten im Schreiben
static int akkuMv = 0;                                   // 0 = keine Widerstände an D0
static uint16_t ausNach = 20;                            // Minuten ohne Bewegung, Taste und Handy bis zum Ausschalten, 0 = nie
static bool wlanSpar = false, wlanPause = false;         // WLAN während der Aufnahme aus, wenn kein Handy verbunden ist
static int akkuAb = 0;                                   // Prozent und Zeitpunkt, ab denen die Restzeit gerechnet wird
static uint32_t akkuAbMs = 0;
static int akkuProzent(int mv);
#if LOGGER_V3
static bool akkuDa = false;
static float akkuFaktor = 1;                             // Widerstände sind nie genau gleich: einmal mit dem Multimeter abgleichen
static bool akkuLeer = false;
static RTC_DATA_ATTR uint8_t ausGrund = 0;               // übersteht den Tiefschlaf: 1 gewünscht, 2 Zeit, 3 Akku leer
static int akkuRoh() { uint32_t n = 0; for (int i = 0; i < 16; i++) n += analogReadMilliVolts(PIN_AKKU); return (int)(n / 8); }   // geteilt durch 16, mal 2 für die Widerstände
static bool amComputer() {
#if ARDUINO_USB_CDC_ON_BOOT
  return Serial.isPlugged();
#else
  return false;
#endif
}
// Ein offener Pin zeigt irgendetwas an. Mit dem schwachen Widerstand nach GND fällt er auf 0, mit den beiden Widerständen am Akku nicht
static void akkuStart() {
  analogReadMilliVolts(PIN_AKKU);
  gpio_pulldown_en((gpio_num_t)PIN_AKKU); delay(5);
  int unten = akkuRoh();
  gpio_pulldown_dis((gpio_num_t)PIN_AKKU); delay(20);
  int mv = (int)(akkuRoh() * akkuFaktor);
  akkuDa = unten > 300 && mv > 2500 && mv < 5000;
  akkuMv = akkuDa ? mv : 0;
  akkuAb = akkuProzent(akkuMv); akkuAbMs = millis();
}
static void akkuTakt() {
  static uint32_t ab = 0;
  if (!akkuDa || millis() - ab < 5000) return;
  ab = millis();
  int jetzt = (int)(akkuRoh() * akkuFaktor);
  akkuMv += (jetzt - akkuMv) / 4;
  int p = akkuProzent(akkuMv);
  if (p > akkuAb + 3) { akkuAb = p; akkuAbMs = ab; }    // wurde geladen
  // Ob USB steckt, merkt der Chip nur an einem Computer, nicht an Powerbank oder Netzteil. Leer heißt deshalb: unter der Grenze UND die
  // Spannung fällt weiter. Bleibt sie stehen oder steigt, kommt der Strom von außen. An der Powerbank zappelt sie auch mal um 100 mV, darum
  // zählen nur Mittel über eine Minute: dreimal hintereinander 60 mV unter dem höchsten. Im Zweifel läuft der Logger weiter.
  // In der Aufnahme wird nicht geurteilt. So bleiben danach noch einige Minuten, um die Fahrt auf das Handy zu laden.
  // Unter 2,8 V liefe die Platine allein vom Akku nicht mehr. Springt der Wert, hängt gar kein Akku dran: Dann taktet nur der Ladechip.
  static int hoechst = 0, tiefer = 0, n = 0;
  static long summe = 0;
  if (akkuMv >= AKKU_LEER_MV || akkuMv < 2800 || abs(jetzt - akkuMv) > 120 || amComputer() || recording) { akkuLeer = false; hoechst = tiefer = n = 0; summe = 0; return; }
  summe += jetzt;
  if (++n < 12) return;
  int mittel = (int)(summe / n);
  n = 0; summe = 0;
  if (mittel > hoechst) hoechst = mittel;
  tiefer = mittel < hoechst - 60 ? tiefer + 1 : 0;
  akkuLeer = tiefer >= 3;
}
#endif
// Grobe Kurve eines LiPo unter kleiner Last. Beim Laden zeigt sie zu viel
static int akkuProzent(int mv) {
  static const int K[][2] = {{3300, 0}, {3500, 7}, {3600, 15}, {3700, 30}, {3800, 55}, {3950, 80}, {4150, 100}};
  if (mv <= K[0][0]) return 0;
  for (int i = 1; i < 7; i++) if (mv < K[i][0]) return K[i - 1][1] + (mv - K[i - 1][0]) * (K[i][1] - K[i - 1][1]) / (K[i][0] - K[i - 1][0]);
  return 100;
}

// Strom für einen Sensor einschalten. Berühren sich Rot und Schwarz (Lötbrücke, gequetschtes Kabel), bleibt er aus. false = Kurzschluss
static bool sensorStrom(int pin) {
#if LOGGER_V3
  pinMode(pin, INPUT_PULLUP); delay(20);                // erst nur ein Hauch Strom, das lädt den Kondensator am Sensor
  pinMode(pin, OUTPUT);
  gpio_set_drive_capability((gpio_num_t)pin, GPIO_DRIVE_CAP_3);
  digitalWrite(pin, HIGH); delay(3);
  if (digitalRead(pin) == HIGH) return true;
  digitalWrite(pin, LOW);
  pinMode(pin, INPUT);
  return false;
#else
  (void)pin;
  return true;
#endif
}

static void handleLive() {
  uebernimmUhr();
  uint16_t r = liveRear, f = liveFront;
  GpsFix g;
  // Freien Platz nur alle 3 s abfragen, das bremst sonst Karte und Flash. Während einer Aufnahme die Karte gar nicht anfassen
  static uint64_t freeCached = 0;
  static uint32_t freeAt = 0;
  if (recording && !storeIsFlash) freeCached = sdFreiStart > dateiSoll ? sdFreiStart - dateiSoll : 0;
  else if (!freeAt || millis() - freeAt > 3000) { freeCached = storeFree(); freeAt = millis() | 1; }
  portENTER_CRITICAL(&gpsMux); g = gps; portEXIT_CRITICAL(&gpsMux);
  seiteZuletzt = millis() | 1;
  // Kurve: alles nach dem Wert Nummer ab, höchstens was noch im Ring steht. Der älteste könnte gerade überschrieben werden, deshalb 4 Luft
  uint32_t kEnde = kurveSeq, kAb = server.hasArg("ab") ? strtoul(server.arg("ab").c_str(), nullptr, 10) : kEnde;
  if (kAb > kEnde) kAb = 0;                             // Logger war aus, die Seite zählt noch von vorher
  if (kEnde - kAb > KURVE_N - 4) kAb = kEnde < KURVE_N - 4 ? 0 : kEnde - (KURVE_N - 4);
  String j;
  j.reserve(2200 + 12 * (kEnde - kAb));                 // sonst wächst der Text in vielen kleinen Schritten
  j = "{";
  j += "\"rec\":"; j += recording ? "true" : "false";
  j += ",\"dur\":"; j += recording ? String((millis() - recStartMs) / 1000.0f, 1) : "0";
  j += ",\"file\":\""; j += currentFile; j += "\"";
  j += ",\"pins\":"; j += String(pinCount);
  j += ",\"dropped\":"; j += String((unsigned)droppedSamples);
  j += ",\"sdok\":"; j += aufnahmeOk() ? "true" : "false";
  j += ",\"store\":\""; j += storeName(); j += "\"";
  j += ",\"free\":"; j += String((double)freeCached, 0);
  j += ",\"perSec\":"; j += String((unsigned)verbrauch());
  j += ",\"hz\":"; j += String((unsigned)(SAMPLE_RATE_HZ / teiler));
  j += ",\"late\":"; j += String((unsigned)lateTicks);
  j += ",\"uhr\":"; j += uhrVersatz ? "true" : "false";
  j += ",\"auss\":"; j += String((unsigned)sdAussetzer);
  j += ",\"hin\":\""; j += *startFehler ? startFehler : hinweis; j += "\"";
  j += ",\"v3\":"; j += LOGGER_V3 ? "1" : "0";          // Ausschalten per Taste, kein SD-Modul
  if (LOGGER_V3) { j += ",\"nach\":"; j += String((unsigned)ausNach); j += ",\"spar\":"; j += wlanSpar ? "1" : "0"; j += ",\"up\":"; j += String((unsigned)(millis() / 1000)); }
  if (akkuMv) {                                         // Spannung, Prozent und seit wann es von wo gefallen ist
    j += ",\"akku\":"; j += String(akkuMv); j += ",\"akp\":"; j += String(akkuProzent(akkuMv));
    j += ",\"aka\":"; j += String(akkuAb); j += ",\"akt\":"; j += String((unsigned)((millis() - akkuAbMs) / 1000));
  }
  j += ",\"au\":"; j += automatik ? "1" : "0";          // Automatik an, und ob sie diese Aufnahme gestartet hat
  j += ",\"aul\":"; j += recording && autoLaeuft ? "1" : "0";
  if (server.hasArg("ab")) {
    j += ",\"k\":{\"s\":"; j += String((unsigned)kEnde);
    for (int i = 0; i < 2; i++) {
      j += i ? "],\"h\":[" : ",\"v\":[";
      const int16_t* w = i ? kurveH : kurveV;
      for (uint32_t k = kAb; k < kEnde; k++) { if (k > kAb) j += ","; int16_t x = w[k % KURVE_N]; if (x == KURVE_LEER) j += "null"; else j += String((int)x); }
    }
    j += "]}";
  }
  if (fahrtNr) {                                        // Kennwerte der laufenden oder letzten Aufnahme
    j += ",\"fa\":{\"nr\":"; j += String((unsigned)fahrtNr);
    j += ",\"d\":"; j += String(fahrtMs / 1000.0f, 1);
    for (int i = 0; i < 2; i++) {
      const Fahrtwert& w = i ? fahrtH : fahrtV;
      j += i ? ",\"rear\":" : ",\"front\":";
      if (!w.n) { j += "null"; continue; }
      j += "{\"max\":"; j += String(w.max, 1);
      j += ",\"avg\":"; j += String(w.summe / 10.0f / w.n, 1);
      j += ",\"un\":"; j += String((unsigned)w.unten);
      j += ",\"n\":"; j += String((unsigned)w.huebe); j += "}";
    }
    j += "}";
  }
  auto chJson = [&j](const char* name, const Channel& c, bool has, uint16_t raw, int st, int agc, bool gabel) {
    Signal sig = signalVon(c, st, agc);
    j += ",\""; j += name; j += "\":{\"on\":"; j += (has && raw != 0xFFFF) ? "true" : "false";
    j += ",\"da\":"; j += has ? "true" : "false";
    j += ",\"deg\":"; j += (raw == 0xFFFF) ? "null" : String(raw * 360.0f / 4096.0f, 2);
    j += ",\"zero\":"; j += c.zeroed ? "true" : "false";
    j += ",\"mm\":"; j += String(channelMm(c), 2);
    j += ",\"per\":"; j += String(c.mmPerTurn, 2);
    j += ",\"hub\":"; j += String(c.hub, 1);
    j += ",\"box\":"; j += String((unsigned)c.box);
    j += ",\"n\":"; j += String((unsigned)c.huebe);       // Hubzähler
    j += ",\"weg\":"; j += String((unsigned)c.wegM);
    j += ",\"fp\":"; j += federFaellig(c) ? "1" : "0";
    j += ",\"ri\":"; j += c.dirOk ? "2" : c.dirVor ? "1" : "0";   // Drehrichtung: 2 steht fest, 1 vorläufig, 0 unbekannt
    j += ",\"rt\":\""; j += richtungRat(c, gabel); j += "\"";
    j += ",\"rn\":"; j += String((unsigned)c.erkannt);
    j += ",\"err\":"; j += String((unsigned)c.errors);
    j += ",\"agc\":"; j += String(agc);
    j += ",\"sig\":"; j += String((int)sig);
    j += ",\"st\":\""; j += has ? signalWort(sig) : "nicht angeschlossen";
    j += "\",\"rat\":\""; j += has ? signalRat(sig) : ""; j += "\"";
    // Einbau: während der Messung die laufende Länge, sonst das gespeicherte Ergebnis
    float aus = c.marke ? fabsf((c.roh - c.rohMarke) / 4096.0f * c.mmPerTurn) : c.auszug;
    String t;
    uint8_t passt = aus > 0 ? bewerteEinbau(c, gabel, aus, t) : 0;
    j += ",\"mark\":"; j += c.marke ? "true" : "false";
    j += ",\"aus\":"; j += String(aus, 1);
    j += ",\"ein\":"; j += String((unsigned)passt);
    j += ",\"min\":"; j += String(c.hub + BOXEN[c.box].freiEingefedert, 0);
    j += ",\"max\":"; j += String(BOXEN[c.box].schnur - BOXEN[c.box].freiAusgefedert, 0);
    j += ",\"eint\":\""; j += t; j += "\"}";
  };
  chJson("rear", chRear, hasRear, r, rearStatus, rearAgc, false);
  chJson("front", chFront, hasFront, f, frontStatus, frontAgc, true);
  j += ",\"imu\":"; j += hasIMU ? "true" : "false";
  j += ",\"ax\":"; j += String(liveAx / 2048.0f, 3);
  j += ",\"ay\":"; j += String(liveAy / 2048.0f, 3);
  j += ",\"az\":"; j += String(liveAz / 2048.0f, 3);
  j += ",\"gps\":"; j += hasGPS ? "true" : "false";
  j += ",\"fix\":"; j += g.fix ? "true" : "false";
  j += ",\"sats\":"; j += String(g.sats);
  j += ",\"kmh\":"; j += String(g.speedCms * 0.036f, 1);
  j += ",\"fw\":\""; j += FW_VERSION; j += "\"}";
  server.send(200, "application/json", j);
}

// Liste der Aufnahmen, neueste zuerst, mit Startzeit und Dauer. Höchstens 60, sonst wird die Antwort zu groß
static void handleFiles() {
  const size_t HOECHSTENS = 60;
  String j = "{\"sd\":"; j += storeOk() ? "true" : "false";
  j += ",\"store\":\""; j += storeName(); j += "\"";
  j += ",\"free\":"; j += String((double)storeFree(), 0);
  j += ",\"files\":[";
  size_t n = 0, alle = 0;
  auto add = [&](uint16_t nr, uint32_t groesse, uint32_t startS, uint32_t dauerS) {
    char z[96];
    snprintf(z, sizeof(z), "%s{\"n\":\"/RUN_%04u.BIN\",\"s\":%lu,\"t\":%lu,\"d\":%lu}", n ? "," : "", (unsigned)nr, (unsigned long)groesse, (unsigned long)startS, (unsigned long)dauerS);
    j += z;
    n++;
  };
  uint8_t kopf[32];
  uint32_t startS;
  if (hasSD && !recording) {                            // während der Aufnahme gehört die Karte dem Schreib-Task
    std::vector<uint16_t> v = sdNummern();
    std::sort(v.begin(), v.end(), [](uint16_t x, uint16_t y) { return x > y; });
    alle = v.size();
    for (uint16_t nr : v) {
      if (n >= HOECHSTENS) break;
      char name[20]; dateiName(name, sizeof(name), nr);
      File f = SD.open(name, FILE_READ);
      if (!f) continue;
      uint32_t g = (uint32_t)f.size();
      memcpy(&startS, "\0\0\0\0", 4);
      if (f.read(kopf, sizeof(kopf)) == sizeof(kopf)) memcpy(&startS, kopf + 9, 4);
      f.close();
      add(nr, g, startS, g > 32 ? (g - 32) / 16 / SAMPLE_RATE_HZ : 0);
    }
  } else if (!hasSD && flashReady) {
    xSemaphoreTake(flashSperre, portMAX_DELAY);
    std::vector<FlashLog::Eintrag> v = flashLog.dateien();
    xSemaphoreGive(flashSperre);
    std::sort(v.begin(), v.end(), [](const FlashLog::Eintrag& x, const FlashLog::Eintrag& y) { return x.nr > y.nr; });
    alle = v.size();
    for (auto& e : v) {
      if (n >= HOECHSTENS) break;
      startS = 0;
      if (e.laenge >= 32 && flashLog.lies(e, 0, kopf, sizeof(kopf))) memcpy(&startS, kopf + 9, 4);
      add(e.nr, e.laenge, startS, e.dauerMs / 1000);
    }
  }
  j += "],\"alle\":"; j += String((unsigned)alle); j += "}";
  server.send(200, "application/json", j);
}

static void startRecording();
static void stopRecording();

// "bytes=100-199" oder "bytes=100-". false: keine oder andere Angabe, dann die ganze Datei
static bool leseBereich(const String& r, uint32_t groesse, uint32_t& von, uint32_t& bis) {
  int strich = r.indexOf('-');
  if (!r.startsWith("bytes=") || strich < 7) return false;
  von = (uint32_t)strtoul(r.c_str() + 6, nullptr, 10);
  if ((unsigned)strich + 1 < r.length()) bis = (uint32_t)strtoul(r.c_str() + strich + 1, nullptr, 10);
  if (bis >= groesse) bis = groesse - 1;
  return true;
}
// Datei senden, auch ab einer bestimmten Stelle. So lädt das Handy nach einem Funkabriss weiter, statt von vorn anzufangen.
// Als Puffer dient ein Block des Messpuffers, der ohne Aufnahme frei ist. Drückt jemand den Start-Taster, bricht der Download ab.
static void handleDownload() {
  String n = server.arg("f");
  if (recording || fileOpen) { server.send(409, "text/plain", "Während der Aufnahme nicht möglich"); return; }
  if (!validName(n)) { server.send(404, "text/plain", "Datei nicht gefunden"); return; }
  File f;
  const FlashLog::Eintrag* e = nullptr;
  uint32_t groesse = 0;
  if (hasSD) { if (SD.exists(n)) f = SD.open(n, FILE_READ); if (f) groesse = (uint32_t)f.size(); }
  else if (flashReady) { e = flashLog.finde(fileNr(n)); if (e) groesse = e->laenge; }
  if (!groesse) { server.send(404, "text/plain", "Datei nicht gefunden"); return; }
  uint32_t von = 0, bis = groesse - 1;
  bool teil = leseBereich(server.header("Range"), groesse, von, bis);
  if (von > bis) {
    server.sendHeader("Content-Range", String("bytes */") + String((unsigned long)groesse));
    server.send(416, "text/plain", "");
    return;
  }
  Block* b = nullptr;
  if (xQueueReceive(freeQ, &b, pdMS_TO_TICKS(500)) != pdTRUE) { server.send(503, "text/plain", *startFehler ? startFehler : "Gerade beschäftigt"); return; }
  uint8_t* puffer = (uint8_t*)b->r;
  if (teil) server.sendHeader("Content-Range", String("bytes ") + String((unsigned long)von) + "-" + String((unsigned long)bis) + "/" + String((unsigned long)groesse));
  server.sendHeader("Accept-Ranges", "bytes");
  server.sendHeader("ETag", String("\"") + n.substring(1, 9) + "-" + String((unsigned long)groesse) + "\"");
  server.sendHeader("Content-Disposition", String("attachment; filename=\"") + n.substring(1) + "\"");
  server.setContentLength(bis - von + 1);
  server.send(teil ? 206 : 200, "application/octet-stream", "");
  WiFiClient c = server.client();
  if (f && von) f.seek(von);
  for (uint32_t o = von; o <= bis && !startWunsch;) {
    loopMs = millis();                                  // ein langsames Handy ist kein Hänger
    uint32_t k = bis - o + 1 < sizeof(b->r) ? bis - o + 1 : sizeof(b->r);
    if (f ? f.read(puffer, k) != k : !flashLog.lies(*e, o, puffer, k)) break;
    if (c.write(puffer, k) != k) break;                 // Handy ist weg
    o += k;
  }
  if (f) f.close();
  b->n = 0;
  xQueueSend(freeQ, &b, 0);
}

static void handleDelete() {
  String n = server.arg("f");
  if (recording) { server.send(409, "text/plain", "Während der Aufnahme nicht möglich"); return; }
  if (!validName(n)) { server.send(404, "text/plain", "Datei nicht gefunden"); return; }
  merkeNr();
  bool ok = hasSD ? SD.remove(n) : flashReady && flashLog.entferne(fileNr(n));
  if (!hasSD) retrack = 3;                              // beim Löschen stand der Messtakt still
  server.send(ok ? 200 : 404, "text/plain", ok ? "ok" : "Datei nicht gefunden");
}
static void handleDeleteAll() {
  if (recording) { server.send(409, "text/plain", "Während der Aufnahme nicht möglich"); return; }
  if (hasSD || !flashReady) { server.send(409, "text/plain", "Nur im internen Speicher möglich"); return; }
  merkeNr();
  bool ok = flashLog.entferneAlle();
  retrack = 3;
  server.send(ok ? 200 : 500, "text/plain", ok ? "ok" : "Löschen fehlgeschlagen");
}

static void handleStart() {
  if (recording) { server.send(200, "text/plain", "läuft schon"); return; }
  if (!aufnahmeOk()) { server.send(503, "text/plain", *startFehler ? startFehler : "Kein Speicher"); return; }
  uebernimmUhr();
  startRecording();
  server.send(recording ? 200 : 500, "text/plain", recording ? "ok" : "Interner Speicher voll. Aufnahmen herunterladen und löschen.");
}

// ---------- Einrichten ----------
static Channel* argChannel(uint8_t& bit) {
  String c = server.arg("ch");
  if (c == "rear")  { bit = 1; return &chRear; }
  if (c == "front") { bit = 2; return &chFront; }
  return nullptr;
}
static void handleZero() {
  uint8_t bit; Channel* c = argChannel(bit);
  if (!c) { server.send(400, "text/plain", "Kanal fehlt"); return; }
  if (recording) { server.send(409, "text/plain", "Während der Aufnahme nicht möglich"); return; }
  if (c->marke && fabsf((c->roh - c->rohMarke) / 4096.0f * c->mmPerTurn) < 20) { server.send(409, "text/plain", "Die Schnur ist noch eingezogen. Erst einhängen und das Rad entlasten."); return; }
  zeroRequest = zeroRequest | bit;
  uint32_t t = millis();
  while ((zeroRequest & bit) && millis() - t < 500) delay(2);
  if (zeroRequest & bit) { zeroRequest = zeroRequest & ~bit; server.send(503, "text/plain", "Sensor antwortet nicht"); return; }
  saveChannel(*c);
  server.send(200, "text/plain", "ok");
}
// Einbau-Check, erster Schritt: Schnur ist ausgehängt und ganz eingezogen
static void handleMarke() {
  uint8_t bit; Channel* c = argChannel(bit);
  if (!c || recording) { server.send(409, "text/plain", "Nicht möglich"); return; }
  if (server.arg("aus") == "1") { c->marke = false; server.send(200, "text/plain", "ok"); return; }   // abbrechen
  markeRequest = markeRequest | bit;
  uint32_t t = millis();
  while ((markeRequest & bit) && millis() - t < 500) delay(2);
  if (markeRequest & bit) { markeRequest = markeRequest & ~bit; server.send(503, "text/plain", "Sensor antwortet nicht"); return; }
  server.send(200, "text/plain", "ok");
}
static void zaehlerNull(Channel& c, uint8_t bit) {
  zaehlerRequest = zaehlerRequest | bit;
  uint32_t t = millis();
  while ((zaehlerRequest & bit) && millis() - t < 500) delay(2);
  c.geprueft = 0;
  prefs.putUInt((String(c.key) + "gp").c_str(), 0);
  saveZaehler(c);
}
// Hubzähler: neue Feder eingebaut (auf 0), oder mit ok=1 nur nachgesehen (erinnert nach 10.000 Hüben wieder)
static void handleZaehler() {
  uint8_t bit; Channel* c = argChannel(bit);
  if (!c || recording) { server.send(409, "text/plain", "Während der Aufnahme nicht möglich"); return; }
  if (server.arg("ok") == "1") {
    c->geprueft = c->huebe;
    prefs.putUInt((String(c->key) + "gp").c_str(), c->geprueft);
    saveZaehler(*c);
  } else zaehlerNull(*c, bit);
  server.send(200, "text/plain", "ok");
}
// Federweg und Box eintragen
static void handleHub() {
  uint8_t bit; Channel* c = argChannel(bit);
  if (!c || recording) { server.send(409, "text/plain", "Nicht möglich"); return; }
  String a = server.arg("mm"); a.replace(",", ".");
  if (a.length()) {
    float mm = a.toFloat();
    if (!(mm >= 20 && mm <= 300)) { server.send(400, "text/plain", "Weg zwischen 20 und 300 mm eingeben"); return; }
    c->hub = mm;
  }
  String b = server.arg("box");
  if (b.length()) {
    long i = b.toInt();
    if (i < 0 || i >= BOX_ANZAHL) { server.send(400, "text/plain", "Unbekannte Box"); return; }
    if ((uint8_t)i != c->box) { c->box = (uint8_t)i; c->auszug = 0; zaehlerNull(*c, bit); }   // andere Box: Einbau neu messen, neu zählen
  }
  saveChannel(*c);
  server.send(200, "text/plain", "ok");
}
// Eingefedert um mm: Drehrichtung und Weg je Umdrehung übernehmen
static void handleCal() {
  uint8_t bit; Channel* c = argChannel(bit);
  if (!c) { server.send(400, "text/plain", "Kanal fehlt"); return; }
  if (recording) { server.send(409, "text/plain", "Während der Aufnahme nicht möglich"); return; }
  if (!c->zeroed) { server.send(409, "text/plain", "Erst ausgefedert den Nullpunkt setzen"); return; }
  String a = server.arg("mm"); a.replace(",", ".");
  float mm = a.toFloat(), turns = c->counts / 4096.0f;
  if (!(mm >= 10 && mm <= 250)) { server.send(400, "text/plain", "Weg zwischen 10 und 250 mm eingeben"); return; }
  if (fabsf(turns) < 0.1f) { server.send(409, "text/plain", "Die Rolle hat sich kaum gedreht. Läuft die Schnur mit?"); return; }
  float per = mm / fabsf(turns);
  if (per < 60 || per > 95) {
    server.send(409, "text/plain", "Passt nicht zur Rolle: " + komma(per, 1) + " mm je Umdrehung, erwartet sind etwa 76. Nullpunkt neu setzen und nachmessen.");
    return;
  }
  if (turns < 0) {
    flipRequest = flipRequest | bit;                    // der Sampler dreht Richtung und Position um
    uint32_t t = millis();
    while ((flipRequest & bit) && millis() - t < 500) delay(2);
  }
  c->mmPerTurn = per;
  c->dirOk = c->dirVor = true;
  c->pruefe = false;
  saveChannel(*c);
  server.send(200, "text/plain", "ok");
}
static void handleAuto() {
  automatik = server.arg("an") == "1";
  prefs.putBool("auto", automatik);
  server.send(200, "text/plain", automatik ? "Automatik ist an" : "Automatik ist aus");
}
static void handleReset() {
  uint8_t bit; Channel* c = argChannel(bit);
  if (!c || recording) { server.send(409, "text/plain", "Nicht möglich"); return; }
  c->zeroed = false; c->dir = -1; c->dirOk = true; c->pruefe = false; c->mmPerTurn = MM_PER_TURN_DEFAULT; c->auszug = 0; c->tief = 0; c->marke = false; c->dirVor = c->zuWeit = false;
  retrack = retrack | bit;
  saveChannel(*c);
  server.send(200, "text/plain", "ok");
}
// Interner Speicher: 1000 Hz oder 500 Hz und dafür deutlich länger
static void handleRate() {
  long hz = server.arg("hz").toInt();
  if (recording || (hz != SAMPLE_RATE_HZ && hz != SAMPLE_RATE_HZ / 2)) { server.send(409, "text/plain", "Nicht möglich"); return; }
  teiler = hz == SAMPLE_RATE_HZ ? 1 : 2;
  prefs.putUChar("teiler", teiler);
  server.send(200, "text/plain", "ok");
}
static bool sdMount();
static void handleSd() {
  if (recording) { server.send(409, "text/plain", "Während der Aufnahme nicht möglich"); return; }
  if (PIN_SD_CS < 0) { server.send(409, "text/plain", "Dieser Logger hat kein SD-Modul"); return; }
  if (hasSD && SD.totalBytes()) { server.send(200, "text/plain", "SD-Karte ist schon aktiv"); return; }
  bool ok = sdMount();
  if (ok) hinweis = "";
  server.send(ok ? 200 : 503, "text/plain", ok ? "SD-Karte gefunden" : "Keine SD-Karte gefunden. Karte eingerastet? Format FAT32? Modul an 3V3 und GND?");
}

// Seiten liegen komprimiert im Programmspeicher (seiten.h, erzeugt von tools/seiten_bauen.py)
static void sendeSeite(const uint8_t* seite, size_t laenge) {
  server.sendHeader("Content-Encoding", "gzip");
  server.sendHeader("Cache-Control", "no-cache");
  server.send_P(200, "text/html", (PGM_P)seite, laenge);
}

// Schriften und Symbol ändern sich nie, das Handy soll sie nur einmal holen
static void sendeDatei(const char* typ, const uint8_t* d, size_t laenge) {
  server.sendHeader("Cache-Control", "public, max-age=31536000, immutable");
  server.send_P(200, typ, (PGM_P)d, laenge);
}

#if LOGGER_V3
static void handleAus();
static void handleStrom();
#endif
static void wifiStart() {
  WiFi.mode(WIFI_AP);
  if (!WiFi.softAP(AP_SSID, AP_PASS)) {
    wlanFehlt = true;
    Serial.printf("WLAN lässt sich nicht starten, %u Byte Arbeitsspeicher frei. Der Taster geht trotzdem. " NEU_EINSCHALTEN ".\n", (unsigned)ESP.getFreeHeap());
    return;
  }
  WiFi.setSleep(false);
  server.on("/", []() { sendeSeite(SEITE_LOGGER, SEITE_LOGGER_LEN); });
  server.on("/auswertung", []() { sendeSeite(SEITE_AUSWERTUNG, SEITE_AUSWERTUNG_LEN); });
  server.on("/live", handleLive);
  server.on("/files", handleFiles);
  server.on("/test", []() { server.send(200, "text/plain; charset=utf-8", "Anschlusstest vom letzten Einschalten, Firmware " + String(FW_VERSION) + "\n\n" + anschluss.text + "\nJetzt gerade:\n" + jetzt("Gabel", chFront, hasFront, liveFront, frontStatus, frontAgc) + jetzt("Dämpfer", chRear, hasRear, liveRear, rearStatus, rearAgc) + "\nKabel geändert? " NEU_EINSCHALTEN ", dann wird neu gemessen."); });
  server.on("/dl", handleDownload);
  static const char* kopfzeilen[] = {"Range"};
  server.collectHeaders(kopfzeilen, 1);
  server.on("/del", HTTP_POST, handleDelete);
  server.on("/delall", HTTP_POST, handleDeleteAll);
  server.on("/start", HTTP_POST, handleStart);
  server.on("/zero", HTTP_POST, handleZero);
  server.on("/marke", HTTP_POST, handleMarke);
  server.on("/hub", HTTP_POST, handleHub);
  server.on("/cal", HTTP_POST, handleCal);
  server.on("/reset", HTTP_POST, handleReset);
  server.on("/sd", HTTP_POST, handleSd);
  server.on("/rate", HTTP_POST, handleRate);
  server.on("/zaehler", HTTP_POST, handleZaehler);
  server.on("/auto", HTTP_POST, handleAuto);
#if LOGGER_V3
  server.on("/aus", HTTP_POST, handleAus);
  server.on("/strom", HTTP_POST, handleStrom);
#endif
  server.on("/icon.png", []() { sendeDatei("image/png", SEITE_ICON, SEITE_ICON_LEN); });
  server.on("/f/b5.woff2", []() { sendeDatei("font/woff2", SCHRIFT_B5, SCHRIFT_B5_LEN); });
  server.on("/f/b6.woff2", []() { sendeDatei("font/woff2", SCHRIFT_B6, SCHRIFT_B6_LEN); });
  server.on("/f/c7.woff2", []() { sendeDatei("font/woff2", SCHRIFT_C7, SCHRIFT_C7_LEN); });
  server.on("/stop", HTTP_POST, []() { stopRecording(); server.send(200, "text/plain", "ok"); });
  server.on("/pin", HTTP_POST, []() {
    if (recording) setzePin();
    server.send(200, "text/plain", "ok");
  });
  server.begin();
  wifiOn = true;
  Serial.printf("WLAN \"%s\" aktiv, http://%s\n", AP_SSID, WiFi.softAPIP().toString().c_str());
}

// ---------- Logger V3: Ausschalten ----------
#if LOGGER_V3
static const char* AUS_WORT[] = {"", "von Hand", "nach der eingestellten Zeit ohne Bewegung", "Akku leer"};
// Tiefschlaf statt Schalter: Der ESP32 braucht dann nur noch Mikroampere, die Sensoren gar nichts. Laden geht auch so.
// Tiefer geht es per Software nicht: Der 3,3-V-Wandler des Boards hat keinen Ausschalter, an 3V3 bleibt also Spannung.
// Diese Pins gehen nach außen. Im Schlaf sind sie ganz abgetrennt, sonst fließt über halb offene Eingänge etwas Strom,
// vor allem an D0, das zwischen den zwei Widerständen auf halber Akkuspannung liegt.
static const int NACH_AUSSEN[] = {PIN_VCC0, PIN_SDA0, PIN_SCL0, PIN_VCC1, PIN_SDA1, PIN_SCL1, PIN_AKKU, PIN_LED};
static void pinsAbtrennen() { for (int p : NACH_AUSSEN) { rtc_gpio_init((gpio_num_t)p); rtc_gpio_isolate((gpio_num_t)p); } }
static void pinsFreigeben() {                           // die Sperre bleibt über das Aufwachen hinaus bestehen
  for (int p : NACH_AUSSEN) { rtc_gpio_hold_dis((gpio_num_t)p); rtc_gpio_deinit((gpio_num_t)p); }
  rtc_gpio_hold_dis((gpio_num_t)PIN_BOOT);
  rtc_gpio_deinit((gpio_num_t)PIN_BOOT);
}
// Warum der Logger zuletzt aus war, übersteht auch das Stromziehen: Grund, Spannung und Laufzeit in einer Zahl. 0 = Strom weg
static uint32_t endeMerken(uint8_t grund) { uint32_t m = millis() / 60000; return grund | (uint32_t)(akkuMv > 8191 ? 8191 : akkuMv) << 3 | (m > 65535 ? 65535 : m) << 16; }
static String endeText(uint32_t e) {
  if (!(e & 7) || (e & 7) > 3) return "Strom weg oder neu gestartet";
  String t = String("aus, ") + AUS_WORT[e & 7] + ", nach " + String((unsigned)(e >> 16)) + " min";
  if (e >> 3 & 8191) t += ", Akku " + komma((e >> 3 & 8191) / 1000.0f, 2) + " V";
  return t;
}
static void schlafen(bool tasteWeckt) {
  pinsAbtrennen();
  if (tasteWeckt) {                                     // EXT1 statt EXT0: Dafür darf auch der Bereich mit den RTC-Pins aus sein
    rtc_gpio_init((gpio_num_t)PIN_BOOT);
    rtc_gpio_set_direction((gpio_num_t)PIN_BOOT, RTC_GPIO_MODE_INPUT_ONLY);
    rtc_gpio_pulldown_dis((gpio_num_t)PIN_BOOT);
    rtc_gpio_pullup_en((gpio_num_t)PIN_BOOT);
    esp_sleep_enable_ext1_wakeup_io(1ULL << PIN_BOOT, ESP_EXT1_WAKEUP_ANY_LOW);
  }
  esp_deep_sleep_start();
}
// Sicherung: Ist das Ausschalten nach 5 s nicht durch, geht es hier ohne Aufräumen in den Tiefschlaf
static bool weckTaste = true;
static void notAus(void*) { delay(5000); schlafen(weckTaste); for (;;) delay(1000); }
static void ausschalten(uint8_t grund) {
  if (recording || fileOpen) { ausWunsch = false; return; }
  ausWunsch = true;
  ausGrund = grund;
  prefs.putUInt("aus", endeMerken(grund));
  Serial.printf("Ausschalten: %s\n", AUS_WORT[grund]);
  saveZaehler(chRear); saveZaehler(chFront);
  for (Channel* c : {&chRear, &chFront}) if (c->erkannt) saveChannel(*c);
  uint32_t t = millis();
  while (digitalRead(PIN_BOOT) == LOW && millis() - t < 20000) delay(10);   // sonst weckt der Finger ihn gleich wieder
  bool klemmt = digitalRead(PIN_BOOT) == LOW;           // Taste hängt oder Wasser im Spiel: dann weckt nur noch RESET
  delay(300);                                           // Antwort an das Handy noch hinauslassen, Taste ausprellen
  weckTaste = !klemmt;
  xTaskCreatePinnedToCore(notAus, "notaus", 3072, nullptr, configMAX_PRIORITIES - 3, nullptr, 0);   // falls danach irgendetwas hängt
  messHalt = true;
  for (int i = 0; i < 100 && messTakt && !messSteht; i++) delay(10);
  led(false);
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_OFF);
  // Den Messtakt nie von außen anhalten (vTaskSuspend): Er steckt fast die halbe Zeit in einer Sensorabfrage und hält dabei die Sperre
  // von Wire. Wire.end() wartet dann für immer. Genau so hing der Logger auf der ersten Fahrt: WLAN aus, LED an, keine Aufnahme.
  for (int p : {PIN_VCC0, PIN_VCC1}) digitalWrite(p, LOW);   // Kondensator am Sensor leeren, dann alles loslassen
  if (messSteht || !messTakt) {
    Wire.end(); Wire1.end();
    delay(5);
    for (int p : {PIN_SDA0, PIN_SCL0, PIN_SDA1, PIN_SCL1, PIN_VCC0, PIN_VCC1}) pinMode(p, INPUT);
  }
  for (int i = 0; i < 3; i++) { led(true); delay(80); led(false); delay(120); }   // dreimal kurz: ist aus
  schlafen(!klemmt);
}
static void ausTakt() {
  static int32_t h = 0, v = 0;
  static uint32_t bewegt = 0, seite = 0, benutzt = 0;
  uint32_t t = millis();
  if (!(rearStatus & 0x20) || rearStatus < 0) h = chRear.roh;      // ohne Magnet liefert der Sensor nur Rauschen, das ist keine Bewegung
  if (!(frontStatus & 0x20) || frontStatus < 0) v = chFront.roh;
  int32_t dh = chRear.roh - h, dv = chFront.roh - v;
  const int32_t REGT = 5 * WEG_AB;                      // 5 mm
  if (recording || tasten[0].unten || amComputer()) benutzt = t;
  if (recording || dh > REGT || dh < -REGT || dv > REGT || dv < -REGT || seiteZuletzt != seite || !tasten[0].scharf) { h = chRear.roh; v = chFront.roh; seite = seiteZuletzt; bewegt = t; }
  if (amComputer()) bewegt = t;                         // Anschluss nicht wegnehmen, vielleicht wird gerade geflasht
  if (akkuLeer && !recording) ausschalten(3);           // Eine Fahrt geht vor: Reißt der Strom ab, ist sie bis auf die letzten Sekunden gerettet
  if (ausWunsch) ausschalten(1);
  else if (ausNach && t - bewegt > ausNach * 60000UL) ausschalten(2);
  else if (ausNach && t - benutzt > (ausNach > 60 ? ausNach : 60) * 60000UL) ausschalten(2);   // vergessene Handyseite oder Gewackel im Auto: nicht bis der Akku leer ist
}
static void handleAus() {
  if (recording) { server.send(409, "text/plain", "Erst die Aufnahme beenden"); return; }
  server.send(200, "text/plain", "Logger geht aus. Einschalten: BOOT kurz drücken.");
  ausWunsch = true;
}
// Abschaltzeit in Minuten (0 = nie), WLAN sparen, Akkuspannung abgleichen
static void handleStrom() {
  if (recording) { server.send(409, "text/plain", "Während der Aufnahme nicht möglich"); return; }
  if (server.hasArg("nach")) {
    long m = server.arg("nach").toInt();
    if (m < 0 || m > 240) { server.send(400, "text/plain", "Zwischen 0 und 240 Minuten"); return; }
    ausNach = (uint16_t)m;
    prefs.putUShort("ausnach", ausNach);
  }
  if (server.hasArg("spar")) { wlanSpar = server.arg("spar") == "1"; prefs.putBool("spar", wlanSpar); }
  if (server.hasArg("v")) {
    String a = server.arg("v"); a.replace(",", ".");
    float v = a.toFloat(), roh = akkuDa ? akkuRoh() / 1000.0f : 0;
    if (!akkuDa || !(v > 0.85f * roh && v < 1.15f * roh)) { server.send(400, "text/plain", "Passt nicht zur Messung. Spannung direkt am Akku messen, zum Beispiel 3,92"); return; }
    akkuFaktor = v / roh;
    prefs.putFloat("akf", akkuFaktor);
    akkuMv = (int)(v * 1000);
    akkuAb = akkuProzent(akkuMv); akkuAbMs = millis();
  }
  server.send(200, "text/plain", "ok");
}
// Das WLAN braucht mehr Strom als alles andere. Startet die Fahrt und eine Minute lang ist kein Handy verbunden, geht es aus,
// nach der Aufnahme wieder an. Nur wenn eingeschaltet: Wer unterwegs am Handy beenden will, braucht es
static void wlanTakt() {
  static uint32_t allein = 0;
  if (wlanPause) {
    if (recording || fileOpen) return;
    WiFi.mode(WIFI_AP);
    wlanFehlt = !WiFi.softAP(AP_SSID, AP_PASS);
    WiFi.setSleep(false);
    server.begin();
    wlanPause = false;
    return;
  }
  static uint32_t geprueft = 0;                         // ist das WLAN aus, ohne dass es jemand wollte? Dann wieder an
  if (wifiOn && millis() - geprueft > 5000) {
    geprueft = millis();
    if (WiFi.getMode() != WIFI_AP) { WiFi.mode(WIFI_AP); wlanFehlt = !WiFi.softAP(AP_SSID, AP_PASS); WiFi.setSleep(false); server.begin(); }
  }
  if (!wlanSpar || !wifiOn || !recording || WiFi.softAPgetStationNum() > 0) { allein = millis(); return; }
  if (millis() - allein < 60000) return;
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_OFF);
  wlanPause = true;
}
#endif

// ---------- Aufnahme steuern ----------
// Das WLAN bleibt an: Der Messtakt läuft auf Kern 1 mit hoher Priorität, WLAN und SD auf Kern 0.
static void startRecording() {
  startWunsch = false;
  if (recording || fileOpen) return;
  if (!aufnahmeOk()) { ledFehlerBis = millis() + 4000; Serial.println(*startFehler ? startFehler : "Kein Speicher, Aufnahme nicht möglich"); return; }
  storageFull = false;
  hinweis = "";
  if (!openNewLogFile()) { ledFehlerBis = millis() + 4000; Serial.println("Datei konnte nicht angelegt werden"); return; }
  stopRequested = false;                                // ein Stopp, der zu spät kam, darf nicht die nächste Aufnahme beenden
  droppedSamples = 0;
  sdAussetzer = 0;
  lateTicks = 0;
  pinCount = 0;
  recStartMs = millis();
  fahrtNr = fileNr(String(currentFile));
  fahrtMs = 0;
  autoLaeuft = autoEnde = false;
  geschriebenMs = millis();
  recording = true;
  Serial.printf("Aufnahme läuft: %s (Beschleunigung %s, GPS %s)\n", currentFile, hasIMU ? "ja" : "nein", hasGPS ? "ja" : "nein");
}

static void stopRecording() {
  if (recording) stopRequested = true;
  while (recording) delay(5);                         // Sampler hat Endmarke gesendet
  while (fileOpen) delay(5);                          // Writer hat Datei geschlossen
}

// SD-Karte suchen: erst schnell, dann langsamer, lange Steckbrett-Kabel schaffen oft keine 20 MHz
static bool sdMount() {
  if (PIN_SD_CS < 0) return false;
  pinMode(anschluss.sdCs, OUTPUT);
  digitalWrite(anschluss.sdCs, HIGH);
  SPI.begin(anschluss.sdSck, anschluss.sdMiso, anschluss.sdMosi, anschluss.sdCs);
  gpio_pullup_en((gpio_num_t)anschluss.sdMiso);                     // manche Module haben keinen Pull-up an MISO. Nicht pinMode: das trennt den Pin vom SPI, die Karte liest dann immer 0x00
  delay(100);                                           // Karte nach dem Einschalten hochlaufen lassen
  const uint32_t sdSpeeds[] = {20000000, 8000000, 4000000, 1000000, 400000};
  hasSD = false;
  SD.end();                                             // sonst meldet begin() eine früher eingebundene Karte als da
  for (uint32_t hz : sdSpeeds) {
    hasSD = SD.begin(anschluss.sdCs, SPI, hz) && SD.cardType() != CARD_NONE;
    if (hasSD) { sdHz = hz; Serial.printf("SD-Karte: OK mit %.1f MHz\n", hz / 1e6); break; }
    SD.end();
    delay(50);
  }
  if (!hasSD) return false;
  const char* typ = SD.cardType() == CARD_SDHC ? "SDHC" : SD.cardType() == CARD_SD ? "SD" : SD.cardType() == CARD_MMC ? "MMC" : "unbekannt";
  Serial.printf("SD-Karte: %s, %llu MB, frei %llu MB\n", typ, SD.cardSize() / (1024ULL * 1024ULL), (SD.totalBytes() - SD.usedBytes()) / (1024ULL * 1024ULL));
  return true;
}

static void zeileMagnet(const char* name, int st, int agc) {
  Signal s = bewerteMagnet(st, agc);
  anschluss.zeile(String("Magnet ") + name + ": " + signalWort(s) + " (Signalwert " + String(agc) + ", von 0 = nah bis " + String(AGC_MAX) + " = fern, ideal um " + String(AGC_MAX / 2) + ")");
  if (s != SIG_GUT) anschluss.zeile(String("  -> ") + signalRat(s));
}

// ---------- Setup / Loop ----------
#if LOGGER_V3
static void fortStart();
#endif
void setup() {
#if ARDUINO_USB_CDC_ON_BOOT                              // USB direkt am Chip: ohne Computer dran darf keine Ausgabe warten
  Serial.setTxBufferSize(4096);
  Serial.setTxTimeoutMs(5);
#endif
  Serial.begin(115200);
  delay(200);
#if LOGGER_V3
  pinsFreigeben();                                      // nach dem Tiefschlaf sind die Pins noch gesperrt
#endif
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_BOOT, INPUT_PULLUP);
  led(false);
  if (PIN_BTN >= 0) pinMode(PIN_BTN, INPUT_PULLUP);
#if LOGGER_V3
  // Akku am Ende: Ohne die Widerstände an D0 kennt der Logger die Spannung nicht. Bricht sie ein, würde er sonst endlos neu starten
  // und den Akku tiefentladen. Mit Computer am USB geht es weiter, dort hilft die Meldung im Anschlusstest.
  // Steht der Akku gut da oder hängt gar keiner dran, war es nur ein Wackelkontakt oder die Powerbank: einfach neu starten.
  if (esp_reset_reason() == ESP_RST_BROWNOUT && !amComputer()) {
    akkuStart();
    if (!akkuDa || (akkuMv >= 2800 && akkuMv < AKKU_LEER_MV + 100)) { ausGrund = 3; schlafen(true); }
  }
#endif
  if (PIN_WHEEL >= 0) { pinMode(PIN_WHEEL, INPUT_PULLUP); attachInterrupt(digitalPinToInterrupt(PIN_WHEEL), wheelIsr, FALLING); }

  Serial.println("\n===== Anschlusstest =====");
  anschluss.neustart();
  prefs.begin("fahrwerk", false);
#if LOGGER_V3
  akkuFaktor = prefs.getFloat("akf", 1);
  if (!(akkuFaktor > 0.8f && akkuFaktor < 1.2f)) akkuFaktor = 1;
  ausNach = prefs.getUShort("ausnach", 20);
  if (ausNach > 240) ausNach = 20;
  wlanSpar = prefs.getBool("spar", false);
  akkuStart();
  {
    uint32_t e = prefs.getUInt("aus", 0), davor = prefs.getUInt("aus2", 0);
    if (ausGrund == 3 && !e) e = 3;                     // beim Einschalten eingebrochen, da wird nichts mehr geschrieben
    anschluss.zeile("Letztes Mal: " + endeText(e));
    anschluss.zeile("Davor: " + endeText(davor));
    anschluss.zeile(String("Neustart-Grund vom Chip: ") + String((int)esp_reset_reason()) + (esp_reset_reason() == ESP_RST_BROWNOUT ? ", Spannung eingebrochen" : ""));
    if ((e & 7) == 3) hinweis = "Der Akku war leer, deshalb ging der Logger von selbst aus. Bitte laden.";
    if (e != davor) prefs.putUInt("aus2", e);
    if (prefs.getUInt("aus", 0)) prefs.putUInt("aus", 0);
  }
  ausGrund = 0;                                         // nach RESET oder ohne Strom steht hier ohnehin 0
  if (!akkuDa) anschluss.zeile("Akkuanzeige: keine Widerstände an D0. Der Logger läuft trotzdem.");
#endif
  if (akkuMv) anschluss.zeile("Akku: " + komma(akkuMv / 1000.0f, 2) + " V, etwa " + String(akkuProzent(akkuMv)) + " %");
  anschluss.kurz[0] = !sensorStrom(PIN_VCC0);
  anschluss.kurz[1] = !sensorStrom(PIN_VCC1);
  if (LOGGER_V3) delay(20);                             // der AS5600 braucht bis zu 10 ms, bis er antwortet
  anschluss.leitungenSensor(0, PIN_SDA0, PIN_SCL0);
  anschluss.leitungenSensor(1, PIN_SDA1, PIN_SCL1);

  Wire.begin(PIN_SDA0, PIN_SCL0, I2C_HZ);
  Wire1.begin(PIN_SDA1, PIN_SCL1, I2C_HZ);
  Wire.setTimeOut(20);                                  // ein Wackelkontakt soll den Messtakt nicht lange blockieren
  Wire1.setTimeOut(20);

  teiler = prefs.getUChar("teiler", 1) == 2 ? 2 : 1;
  automatik = prefs.getBool("auto", false);
  loadChannel(chRear,  Wire,  "r", 65);
  loadChannel(chFront, Wire1, "f", 180);
  hasRear  = as5600Setup(chRear);
  hasFront = as5600Setup(chFront);
  anschluss.ohneWiderstand = (hasFront && anschluss.sda[1] == Anschlusstest::OFFEN) || (hasRear && anschluss.sda[0] == Anschlusstest::OFFEN);
  if (anschluss.sensor(1, "Gabel",   Wire1, PIN_SDA1, PIN_SCL1, I2C_HZ, AS5600_ADDR, REG_STATUS, hasFront) && !hasFront) hasFront = as5600Setup(chFront);
  if (anschluss.sensor(0, "Dämpfer", Wire,  PIN_SDA0, PIN_SCL0, I2C_HZ, AS5600_ADDR, REG_STATUS, hasRear)  && !hasRear)  hasRear  = as5600Setup(chRear);
  anschluss.beide(hasFront, hasRear);
  rearStatus  = hasRear  ? i2cRead8(Wire,  AS5600_ADDR, REG_STATUS) : -1;
  frontStatus = hasFront ? i2cRead8(Wire1, AS5600_ADDR, REG_STATUS) : -1;
  rearAgc     = hasRear  ? i2cRead8(Wire,  AS5600_ADDR, REG_AGC) : -1;
  frontAgc    = hasFront ? i2cRead8(Wire1, AS5600_ADDR, REG_AGC) : -1;
  if (hasFront) zeileMagnet("Gabel", frontStatus, frontAgc);
  if (hasRear)  zeileMagnet("Dämpfer", rearStatus, rearAgc);
  hasIMU = mpuInit();
  for (Channel* c : {&chRear, &chFront})
    Serial.printf("%s: %s, %.2f mm je Umdrehung\n", c == &chRear ? "Dämpfer" : "Gabel", c->zeroed ? "eingerichtet" : "noch kein Nullpunkt gesetzt", c->mmPerTurn);
  Serial.printf("Beschleunigung: %s\n", hasIMU ? "gefunden" : "fehlt");

  if (PIN_GPS_RX >= 0) {
    GPSSerial.setRxBufferSize(1024);
    GPSSerial.begin(9600, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);
    delay(100);
    gpsConfigure();
    uint32_t until = millis() + 1500;                   // kurz lauschen, ob ein GPS sendet
    while (millis() < until && !hasGPS) { gpsPoll(); delay(5); }
    Serial.printf("GPS: %s\n", hasGPS ? "gefunden" : "fehlt (wird erkannt, sobald es sendet)");
  }

  bool sdModul = PIN_SD_CS >= 0 && anschluss.leitungenSd(PIN_SD_CS, 18, 19, 23);
  if (sdModul) anschluss.sdSuche();
  if (sdMount()) anschluss.zeile("SD-Karte: gefunden");
  else if (sdModul) anschluss.sdFehler();
  if (sdModul) anschluss.nachSd(hasFront, hasRear, Wire1, Wire, AS5600_ADDR, REG_STATUS);
  Serial.println("===== Ende Anschlusstest =====\n");
  const esp_partition_t* part = esp_partition_find_first(ESP_PARTITION_TYPE_DATA, ESP_PARTITION_SUBTYPE_DATA_SPIFFS, "spiffs");
  led(true);
  flashReady = flashLog.begin(part, []() { delay(1); loopMs = millis(); }, [](const char* t) { Serial.println(t); });
  led(false);
  if (flashReady) Serial.printf("Interner Speicher: %u Aufnahmen, frei für ca. %u min\n", (unsigned)flashLog.dateien().size(), (unsigned)(flashLog.frei() / verbrauch() / 60));
  else Serial.println("Interner Speicher: FEHLER. Partitionstabelle prüfen (partitions.csv).");

#if LOGGER_V3
  fortStart();
#endif
  // Reihenfolge mit Absicht: erst was unverzichtbar ist, dann das WLAN, die Aufnahmepuffer nehmen den Rest. Sie kommen vom Heap, weil
  // sie fest angelegt nicht mehr neben alles andere in den statischen Speicher des ESP32 passen. Jeder überbrückt eine halbe Sekunde.
  flashSperre = xSemaphoreCreateMutex();
  freeQ = xQueueCreate(NUM_BLOCKS, sizeof(Block*));
  fullQ = xQueueCreate(NUM_BLOCKS + 1, sizeof(Block*));
  bool ok = flashSperre && freeQ && fullQ;
  size_t bloecke = 0;
  if (ok) {
    messTakt = xTaskCreatePinnedToCore(samplerLoop, "sampler", 4096, nullptr, configMAX_PRIORITIES - 2, &samplerTask, 1) == pdPASS;
    ok = xTaskCreatePinnedToCore(writerLoop, "writer", 8192, nullptr, 5, &writerTask, 0) == pdPASS && messTakt;   // öffnet nach einem SD-Aussetzer auch Dateien
    wifiStart();
    for (; bloecke < NUM_BLOCKS; bloecke++) { Block* b = (Block*)malloc(sizeof(Block)); if (!b) break; b->n = 0; xQueueSend(freeQ, &b, 0); }
  }
  Serial.printf("Puffer: %u von %u Blöcken, danach %u Byte frei\n", (unsigned)bloecke, (unsigned)NUM_BLOCKS, (unsigned)ESP.getFreeHeap());
  if (!ok || bloecke < 2) {
    startFehler = "Zu wenig Arbeitsspeicher beim Einschalten, Aufnahmen sind nicht möglich. " NEU_EINSCHALTEN ". Kommt das wieder, die Firmware neu aufspielen.";
    Serial.println(startFehler);
  }
}

// Erkannte Drehrichtung sichern. Schreiben in den Flash hält beide Kerne kurz an, deshalb warten, bis die Schnur steht
static void sichereRichtung() {
  static uint8_t gesichert[2] = {0, 0};
  static uint32_t seit[2] = {0, 0};
  Channel* k[2] = {&chRear, &chFront};
  for (int i = 0; i < 2; i++) {
    if (recording || k[i]->erkannt == gesichert[i]) { seit[i] = 0; continue; }
    if (!seit[i]) seit[i] = millis() | 1;
    if (millis() - seit[i] < 300 || (fabsf(k[i]->vel) > 2.0f && millis() - seit[i] < 5000)) continue;
    gesichert[i] = k[i]->erkannt;
    saveChannel(*k[i]);
    Serial.printf("%s: Drehrichtung %s (%s)\n", i ? "Gabel" : "Dämpfer", k[i]->dirOk ? "bestätigt" : "vorläufig erkannt", k[i]->dir > 0 ? "Winkel steigt beim Einfedern" : "Winkel fällt beim Einfedern");
  }
}

// Hubzähler sichern, aber selten: höchstens jede Minute, in der Aufnahme höchstens alle 3 Minuten, und nur wenn beide Schnüre
// stehen. Muss der Einstellungsspeicher dabei aufräumen, stockt der Messtakt kurz, das soll nie in der Fahrt passieren.
static void sichereZaehler() {
  static uint32_t ruhigAb = 0, zuletzt = 0;
  static int32_t h = 0, v = 0;
  static bool lief = false;
  uint32_t t = millis();
  int32_t dh = chRear.roh - h, dv = chFront.roh - v;
  if (dh > WEG_AB || dh < -WEG_AB || dv > WEG_AB || dv < -WEG_AB) { h += dh; v += dv; ruhigAb = t; }
  if (recording) lief = true;
  if (t - ruhigAb < (recording ? 3000 : 1000) || (t - zuletzt < (recording ? 180000 : 60000) && (recording || !lief))) return;
  if (!recording) lief = false;                         // direkt nach der Aufnahme nicht warten, gleich wird vielleicht ausgeschaltet
  if (chRear.huebe == chRear.huebeFest && chFront.huebe == chFront.huebeFest && chRear.wegM == chRear.wegFest && chFront.wegM == chFront.wegFest) return;
  zuletzt = t;
  saveZaehler(chRear);
  saveZaehler(chFront);
}

// Automatik: startet nach 3 Hüben über 20 mm in 10 s und endet, wenn sich 2 Minuten nichts bewegt. Aufsitzen oder Schieben allein
// reicht dafür nicht. Solange die Seite offen ist, startet nichts: Da wird eingerichtet oder am Knopf gestartet. Wer von Hand beendet,
// will Ruhe: Dann geht es erst wieder los, wenn das Rad 10 s stand. Was von Hand gestartet wurde, endet auch von Hand.
static const uint32_t AUTO_ENDE = 120000, AUTO_FENSTER = 10000, AUTO_HUEBE = 3;
static void autoTakt() {
  static int32_t h = 0, v = 0;
  static uint32_t bewegt = 0, fenster = 0, basis = 0;
  static bool lief = false, gesperrt = false;
  uint32_t t = millis();
  int32_t dh = chRear.roh - h, dv = chFront.roh - v;
  const int32_t REGT = 5 * WEG_AB;                      // 5 mm
  if (dh > REGT || dh < -REGT || dv > REGT || dv < -REGT) { h = chRear.roh; v = chFront.roh; bewegt = t; }
  if (lief && !recording) gesperrt = true;
  lief = recording;
  if (recording) {
    if (autoLaeuft && t - bewegt > AUTO_ENDE) { Serial.println("Automatik: 2 Minuten Stillstand"); stopRecording(); autoEnde = true; }
    return;
  }
  if (gesperrt && t - bewegt > 10000) gesperrt = false;
  uint32_t summe = chRear.huebe + chFront.huebe;
  if (t - fenster > AUTO_FENSTER || summe < basis) { fenster = t; basis = summe; }
  if (!automatik || gesperrt || summe - basis < AUTO_HUEBE || (seiteZuletzt && t - seiteZuletzt < AUTO_FENSTER)) return;
  fenster = t; basis = summe;
  for (const Channel* c : {&chRear, &chFront}) if (c->marke) return;
  bool bereit = (hasRear && chRear.zeroed) || (hasFront && chFront.zeroed);
  if (!bereit || !aufnahmeOk() || storeFree() / verbrauch() < 120) { gesperrt = true; return; }
  Serial.println("Automatik startet die Aufnahme");
  startRecording();
  if (recording) autoLaeuft = true; else gesperrt = true;
}

// ---------- Nach einem Abbruch weitermachen ----------
// Fand der Logger beim Einschalten eine abgebrochene Aufnahme, war unterwegs der Strom kurz weg oder er hat sich selbst neu gestartet.
// Nach einem eigenen Neustart läuft die Aufnahme sofort weiter. War der Strom weg, erst beim ersten Hub, das Rad könnte ja längst zu
// Hause stehen. Nach 2 Minuten Stillstand endet sie und beginnt beim nächsten Hub neu. Von Hand beenden oder starten hebt das auf.
#if LOGGER_V3
static uint8_t fort = 0;                                // 1 = sofort, 2 = beim nächsten Hub
static bool fortLaeuft = false;
static void fortStart() {
  if (!flashLog.geborgen || flashLog.geborgen < hoechsteNr()) return;
  esp_reset_reason_t g = esp_reset_reason();
  bool selbst = g == ESP_RST_PANIC || g == ESP_RST_INT_WDT || g == ESP_RST_TASK_WDT || g == ESP_RST_WDT || g == ESP_RST_BROWNOUT || g == ESP_RST_SW;
  fort = selbst && flashLog.geborgenMs > 3000 ? 1 : 2;  // stürzt er gleich wieder ab, nicht endlos weitermachen
}
static void fortTakt() {
  static uint32_t basis = 0;
  static bool lief = false;
  uint32_t summe = chRear.huebe + chFront.huebe;
  if (recording) { lief = true; if (!fortLaeuft) fort = 0; basis = summe; return; }
  if (lief) { lief = false; fort = fortLaeuft && autoEnde ? 2 : 0; fortLaeuft = false; basis = summe; }
  if (!fort) { basis = summe; return; }
  if (fort == 2 && (amComputer() || (seiteZuletzt && millis() - seiteZuletzt < 10000))) { basis = summe; return; }
  if (fort == 1 ? millis() < 3000 : summe == basis) return;
  if (!aufnahmeOk()) return;
  startRecording();
  if (!recording) { fort = 0; return; }
  fortLaeuft = autoLaeuft = true;
  hinweis = "Die letzte Aufnahme ist unterwegs abgebrochen. Sie ist gespeichert, und hier geht es in einer neuen Fahrt weiter.";
}
#endif

void loop() {
  loopMs = millis() | 1;
  if (!messTakt) ledTakt(millis());                     // sonst macht das der Messtakt
  gpsPoll();
#if LOGGER_V3
  akkuTakt();
  wlanTakt();
  fortTakt();
  ausTakt();
#endif
#if ARDUINO_USB_CDC_ON_BOOT                              // Monitor erst später geöffnet: den Anschlusstest noch einmal zeigen
  static bool monitor = false;
  if (!recording && (bool)Serial != monitor) { monitor = !monitor; if (monitor) { Serial.println("\n===== Anschlusstest vom Einschalten ====="); Serial.print(anschluss.text.c_str()); } }
#endif
  sichereRichtung();
  sichereZaehler();

  static uint32_t platzAb = 0;
  if (recording && millis() - platzAb > 1000) {         // Vorwarnung an der LED: keine 2 Minuten mehr oder Akku fast leer
    platzAb = millis();
    uint64_t frei = storeIsFlash ? flashLog.frei() : sdFreiStart > dateiSoll ? sdFreiStart - dateiSoll : 0;
    knapp = frei / verbrauch() < 120 || (akkuMv && akkuMv < AKKU_LEER_MV + 100);
  } else if (!recording) knapp = false;
  if (startWunsch) startRecording();
  autoTakt();
  if (storageFull && recording) {
    hinweis = "Speicher voll. Die Aufnahme wurde beendet und ist gespeichert.";
    Serial.println("Speicher voll, Aufnahme beendet");
    ledFehlerBis = millis() + 10000;
    stopRecording();
  }

  if (wifiOn) server.handleClient();
  delay(recording ? 5 : 2);
}
