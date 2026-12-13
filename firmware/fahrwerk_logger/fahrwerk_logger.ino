/*
  nisa-suspension – Fahrwerks-Logger für ESP32
  --------------------------------------------
  Pflicht:
  - Hinterbau : AS5600 an Wire  (I2C0)  SDA=21, SCL=22
  - microSD   : SPI  CS=5, SCK=18, MISO=19, MOSI=23
  - Taster    : GPIO 4 gegen GND (interner Pull-up)
  - LED       : GPIO 2 (Onboard-LED bei den meisten DevKits)

  Optional, wird beim Start automatisch erkannt:
  - Gabel     : AS5600 an Wire1 (I2C1)  SDA=25, SCL=26
  - Beschleunigung: MPU-6050 (oder MPU-6500/9250) am selben Bus wie hinten (Wire, Adresse 0x68)
  - GPS       : NEO-6M / NEO-M8N an UART2, GPS-TX -> GPIO 16, GPS-RX -> GPIO 17 (9600 Baud)
  - Raddrehzahl: Hall-Sensor (z. B. A3144) an GPIO 27 gegen GND, Magnet an Speiche oder Bremsscheibe

  Taster:
    im Leerlauf kurz drücken     -> Aufnahme starten
    während der Aufnahme kurz    -> Markierung (Pin) setzen, z. B. Start und Ende einer Abfahrt
    während der Aufnahme 2 s halten -> Aufnahme beenden

  LED:
    aus             = bereit, WLAN an (Live-Seite unter http://192.168.4.1)
    an              = Aufnahme läuft (kurz aus = Pin gesetzt)
    schnell blinken = Fehler (kein Magnet am Hinterbau-Sensor, keine SD-Karte)

  Dateiformat /RUN_xxxx.BIN, Version 2 (little endian):
    Kopf 16 Byte: "SUSP" | uint16 version=2 | uint16 rate_hz | uint8 kanalmaske | 7 Byte reserviert
      Kanalmaske: Bit0 hinten, Bit1 vorne, Bit2 Beschleunigung, Bit3 GPS, Bit4 Radsensor-Eingang
    Danach Datensätze zu je 16 Byte:
      Messwert: uint32 t_us | uint16 hinten_raw | uint16 vorne_raw | int16 ax | int16 ay | int16 az | uint16 radimpulse
                raw = 0..4095 (12 Bit über 360°), 0xFFFF = fehlt. a in 1/2048 g (±16 g). radimpulse zählt hoch und läuft über.
      GPS     : uint32 0xFFFFFFFF | int32 lat (1e-7 Grad) | int32 lon (1e-7 Grad) | uint16 speed (cm/s) | uint8 satelliten | uint8 flags (Bit0 Fix)
      Pin     : uint32 0xFFFFFFFE | uint16 nummer | 10 Byte 0
    Sonder-Datensätze gehören zeitlich zum Messwert davor.

  Board: "ESP32 Dev Module" (Arduino-ESP32 Core 2.x oder 3.x), keine zusätzlichen Bibliotheken.
*/

#include <Arduino.h>
#include <Wire.h>
#include <SPI.h>
#include <SD.h>
#include <WiFi.h>
#include <WebServer.h>

// ---------- Einstellungen ----------
static const uint16_t SAMPLE_RATE_HZ = 1000;            // 1 kHz
static const char*    AP_SSID        = "Fahrwerk-Logger";
static const char*    AP_PASS        = "federweg123";   // bitte ändern, min. 8 Zeichen

static const int PIN_SDA0 = 21, PIN_SCL0 = 22;
static const int PIN_SDA1 = 25, PIN_SCL1 = 26;
static const int PIN_SD_CS = 5;
static const int PIN_BTN   = 4;
static const int PIN_LED   = 2;
static const int PIN_GPS_RX = 16, PIN_GPS_TX = 17;      // aus Sicht des ESP32
static const int PIN_WHEEL = 27;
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

static Block         blocks[NUM_BLOCKS];
static QueueHandle_t freeQ;
static QueueHandle_t fullQ;

static volatile bool     recording      = false;
static volatile bool     stopRequested  = false;
static volatile uint32_t droppedSamples = 0;
static volatile bool     fileOpen       = false;
static volatile uint16_t pinRequests    = 0;            // vom Taster hochgezählt
static volatile uint32_t pinFlashUntil  = 0;

// Live-Werte für die Webseite (nur vom Sampler geschrieben)
static volatile uint16_t liveRear = 0xFFFF, liveFront = 0xFFFF;
static volatile int16_t  liveAx = 0, liveAy = 0, liveAz = 0;
static volatile int      rearStatus = -1, frontStatus = -1;

static bool hasRear = false, hasFront = false, hasSD = false, hasIMU = false;
static volatile bool hasGPS = false;
static File logFile;
static TaskHandle_t samplerTask = nullptr, writerTask = nullptr;
static WebServer server(80);
static bool wifiOn = false;
static char currentFile[20] = "";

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

static uint16_t as5600RawAngle(TwoWire& w) {
  w.beginTransmission(AS5600_ADDR);
  w.write(REG_RAW_ANGLE_H);
  if (w.endTransmission(false) != 0) return 0xFFFF;
  if (w.requestFrom((int)AS5600_ADDR, 2) != 2) return 0xFFFF;
  uint16_t hi = w.read();
  uint16_t lo = w.read();
  return ((hi << 8) | lo) & 0x0FFF;
}

// Status: Bit5 MD = Magnet erkannt, Bit4 ML = zu schwach, Bit3 MH = zu stark
static const char* magnetStatusText(int st) {
  if (st < 0) return "keine Antwort";
  if (!(st & 0x20)) return "kein Magnet";
  if (st & 0x10) return "Magnet zu schwach (zu weit weg)";
  if (st & 0x08) return "Magnet zu stark (zu nah)";
  return "OK";
}
static bool statusOk(int st) { return st >= 0 && (st & 0x20) && !(st & 0x18); }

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

static void samplerLoop(void*) {
  uint32_t t0 = 0, tick = 0, lastGpsSeq = 0;
  uint16_t lastPin = 0, pinNo = 0;
  TickType_t lastWake = xTaskGetTickCount();
  const TickType_t period = pdMS_TO_TICKS(1000 / SAMPLE_RATE_HZ) > 0 ? pdMS_TO_TICKS(1000 / SAMPLE_RATE_HZ) : 1;
  bool wasRecording = false;
  int16_t ax = 0, ay = 0, az = 0;

  for (;;) {
    vTaskDelayUntil(&lastWake, period);
    tick++;

    // Alle I2C-Zugriffe passieren nur in diesem Task, so gibt es keine Bus-Konflikte.
    if (!recording && (tick % 250) == 0) {
      rearStatus  = hasRear  ? i2cRead8(Wire,  AS5600_ADDR, REG_STATUS) : -1;
      frontStatus = hasFront ? i2cRead8(Wire1, AS5600_ADDR, REG_STATUS) : -1;
    }

    uint16_t r = hasRear  ? as5600RawAngle(Wire)  : 0xFFFF;
    uint16_t f = hasFront ? as5600RawAngle(Wire1) : 0xFFFF;
    // Beschleunigung mit 500 Hz lesen, damit der Bus im 1-ms-Takt nicht zu voll wird
    if (hasIMU && (tick & 1) == 0) mpuRead(ax, ay, az);
    liveRear = r; liveFront = f; liveAx = ax; liveAy = ay; liveAz = az;

    if (recording && !wasRecording) {
      t0 = (uint32_t)esp_timer_get_time();
      curBlock = nullptr;
      wasRecording = true;
      lastPin = pinRequests;
      pinNo = 0;
      portENTER_CRITICAL(&gpsMux); lastGpsSeq = gps.seq; portEXIT_CRITICAL(&gpsMux);
    }

    if (recording) {
      Rec s;
      s.t_us = (uint32_t)esp_timer_get_time() - t0;
      if (s.t_us >= TAG_PIN) s.t_us = TAG_PIN - 1;   // nie mit einer Kennung verwechseln
      s.rear = r; s.front = f;
      s.ax = ax; s.ay = ay; s.az = az;
      s.wheel = (uint16_t)wheelPulses;
      pushRec(s);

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

// ---------- SD schreiben (Core 0) ----------
static void writerLoop(void*) {
  uint32_t lastFlush = millis();
  for (;;) {
    Block* b;
    if (xQueueReceive(fullQ, &b, portMAX_DELAY) != pdTRUE) continue;
    if (b == nullptr) {
      if (logFile) { logFile.flush(); logFile.close(); }
      fileOpen = false;
      Serial.printf("Aufnahme beendet: %s  (verlorene Messwerte: %u)\n", currentFile, (unsigned)droppedSamples);
      continue;
    }
    if (logFile) logFile.write((const uint8_t*)b->r, b->n * sizeof(Rec));
    b->n = 0;
    xQueueSend(freeQ, &b, portMAX_DELAY);
    if (millis() - lastFlush > 2000 && logFile) { logFile.flush(); lastFlush = millis(); }
  }
}

// ---------- Datei ----------
static bool openNewLogFile() {
  for (int i = 1; i < 10000; i++) {
    snprintf(currentFile, sizeof(currentFile), "/RUN_%04d.BIN", i);
    if (!SD.exists(currentFile)) break;
  }
  logFile = SD.open(currentFile, FILE_WRITE);
  if (!logFile) return false;
  fileOpen = true;

  uint8_t hdr[16] = {'S', 'U', 'S', 'P'};
  uint16_t version = 2, rate = SAMPLE_RATE_HZ;
  memcpy(&hdr[4], &version, 2);
  memcpy(&hdr[6], &rate, 2);
  hdr[8] = (hasRear ? 0x01 : 0) | (hasFront ? 0x02 : 0) | (hasIMU ? 0x04 : 0) | (hasGPS ? 0x08 : 0) | 0x10;
  logFile.write(hdr, sizeof(hdr));
  return true;
}

// ---------- WLAN / Live-Seite ----------
static const char LIVE_HTML[] PROGMEM = R"HTML(<!DOCTYPE html><html lang="de"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fahrwerk Live</title>
<style>body{font-family:system-ui,sans-serif;margin:16px;background:#0a0e12;color:#e8edf2}
.g{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}
.k{background:#111820;border:1px solid #1f2833;border-radius:14px;padding:16px}
.v{font-size:40px;font-weight:700;font-variant-numeric:tabular-nums}.s{color:#8794a3;font-size:14px}
.o{color:#ff6a2c}.b{color:#35c7e2}
button{font-size:18px;padding:12px 18px;border-radius:12px;border:0;background:#ff6a2c;color:#1a0b03;font-weight:600;margin-top:10px}</style></head><body>
<div class="g">
<div class="k"><div class="s">Hinten, Winkel</div><div class="v o" id="r">–</div><div class="s" id="rs"></div></div>
<div class="k"><div class="s">Vorne, Winkel</div><div class="v b" id="f">–</div><div class="s" id="fs"></div></div>
<div class="k"><div class="s">Relativ zur Nullung (Sag, Kalibrierung)</div><div class="v" id="d">–</div><button onclick="z()">Nullen</button></div>
<div class="k"><div class="s">Beschleunigung</div><div class="v" id="a">–</div><div class="s" id="as"></div></div>
<div class="k"><div class="s">GPS</div><div class="v" id="g">–</div><div class="s" id="gs"></div></div>
<div class="k"><div class="s">Radsensor</div><div class="v" id="w">–</div><div class="s">Impulse seit dem Einschalten. Rad drehen zum Testen.</div></div>
</div>
<p class="s" id="info"></p>
<script>
let zr=null,zf=null,lr=null,lf=null;
function z(){zr=lr;zf=lf}
const $=i=>document.getElementById(i);
function fmt(x){return x==null?'–':x.toFixed(2)+'°'}
async function t(){try{const j=await (await fetch('/live')).json();
lr=j.rear;lf=j.front;
$('r').textContent=fmt(lr);$('f').textContent=fmt(lf);
$('rs').textContent=j.rearStatus;$('fs').textContent=j.frontStatus;
let d=[];if(zr!=null&&lr!=null)d.push('H '+(lr-zr).toFixed(2)+'°');
if(zf!=null&&lf!=null)d.push('V '+(lf-zf).toFixed(2)+'°');
$('d').textContent=d.length?d.join('  '):'–';
if(j.imu){const m=Math.hypot(j.ax,j.ay,j.az);$('a').textContent=m.toFixed(2)+' g';$('as').textContent='x '+j.ax.toFixed(2)+'  y '+j.ay.toFixed(2)+'  z '+j.az.toFixed(2)+'. Im Stand etwa 1 g.'}else{$('a').textContent='–';$('as').textContent='nicht angeschlossen'}
if(j.gps){$('g').textContent=j.fix?(j.kmh.toFixed(1)+' km/h'):'kein Fix';$('gs').textContent=j.sats+' Satelliten'+(j.fix?'':'. Unter freiem Himmel warten.')}else{$('g').textContent='–';$('gs').textContent='nicht angeschlossen'}
$('w').textContent=j.wheel;
$('info').textContent='SD-Karte: '+j.sd+'. Aufnahme mit dem Taster starten. Während der Aufnahme: kurz drücken = Pin, 2 s halten = Ende.';
}catch(e){}setTimeout(t,150)}t();
</script></body></html>)HTML";

static void handleLive() {
  uint16_t r = liveRear, f = liveFront;
  GpsFix g;
  portENTER_CRITICAL(&gpsMux); g = gps; portEXIT_CRITICAL(&gpsMux);
  String j = "{";
  j += "\"rear\":";  j += (r == 0xFFFF) ? "null" : String(r * 360.0f / 4096.0f, 3);
  j += ",\"front\":"; j += (f == 0xFFFF) ? "null" : String(f * 360.0f / 4096.0f, 3);
  j += ",\"rearStatus\":\"";  j += hasRear  ? magnetStatusText(rearStatus)  : "nicht angeschlossen"; j += "\"";
  j += ",\"frontStatus\":\""; j += hasFront ? magnetStatusText(frontStatus) : "nicht angeschlossen"; j += "\"";
  j += ",\"imu\":"; j += hasIMU ? "true" : "false";
  j += ",\"ax\":"; j += String(liveAx / 2048.0f, 3);
  j += ",\"ay\":"; j += String(liveAy / 2048.0f, 3);
  j += ",\"az\":"; j += String(liveAz / 2048.0f, 3);
  j += ",\"gps\":"; j += hasGPS ? "true" : "false";
  j += ",\"fix\":"; j += g.fix ? "true" : "false";
  j += ",\"sats\":"; j += String(g.sats);
  j += ",\"kmh\":"; j += String(g.speedCms * 0.036f, 1);
  j += ",\"wheel\":"; j += String((unsigned long)wheelPulses);
  j += ",\"sd\":\""; j += hasSD ? "OK" : "FEHLT"; j += "\"}";
  server.send(200, "application/json", j);
}

static void wifiStart() {
  WiFi.mode(WIFI_AP);
  WiFi.softAP(AP_SSID, AP_PASS);
  static bool routesSet = false;
  if (!routesSet) {
    server.on("/", []() { server.send_P(200, "text/html", LIVE_HTML); });
    server.on("/live", handleLive);
    routesSet = true;
  }
  server.begin();
  wifiOn = true;
  Serial.printf("WLAN \"%s\" aktiv, http://%s\n", AP_SSID, WiFi.softAPIP().toString().c_str());
}

static void wifiStop() {
  server.stop();
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_OFF);
  wifiOn = false;
}

// ---------- Aufnahme steuern ----------
static void startRecording() {
  if (!hasSD) { Serial.println("Keine SD-Karte, Aufnahme nicht möglich"); return; }
  if (!openNewLogFile()) { Serial.println("Datei konnte nicht angelegt werden"); return; }
  wifiStop();                                         // WLAN aus: weniger Jitter, weniger Strom
  droppedSamples = 0;
  recording = true;
  Serial.printf("Aufnahme läuft: %s (Beschleunigung %s, GPS %s)\n", currentFile, hasIMU ? "ja" : "nein", hasGPS ? "ja" : "nein");
}

static void stopRecording() {
  if (!recording) return;
  stopRequested = true;
  while (recording) delay(5);                         // Sampler hat Endmarke gesendet
  while (fileOpen) delay(5);                          // Writer hat Datei geschlossen
  wifiStart();
}

// ---------- Setup / Loop ----------
void setup() {
  Serial.begin(115200);
  delay(200);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_BTN, INPUT_PULLUP);
  pinMode(PIN_WHEEL, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PIN_WHEEL), wheelIsr, FALLING);

  Wire.begin(PIN_SDA0, PIN_SCL0, 400000);
  Wire1.begin(PIN_SDA1, PIN_SCL1, 400000);

  hasRear  = i2cPresent(Wire,  AS5600_ADDR);
  hasFront = i2cPresent(Wire1, AS5600_ADDR);
  if (hasRear)  { i2cWrite(Wire,  AS5600_ADDR, REG_CONF_H, CONF_H_VALUE); i2cWrite(Wire,  AS5600_ADDR, REG_CONF_L, CONF_L_VALUE); }
  if (hasFront) { i2cWrite(Wire1, AS5600_ADDR, REG_CONF_H, CONF_H_VALUE); i2cWrite(Wire1, AS5600_ADDR, REG_CONF_L, CONF_L_VALUE); }
  rearStatus  = hasRear  ? i2cRead8(Wire,  AS5600_ADDR, REG_STATUS) : -1;
  frontStatus = hasFront ? i2cRead8(Wire1, AS5600_ADDR, REG_STATUS) : -1;
  hasIMU = mpuInit();

  Serial.printf("Hinten: %s (%s, AGC %d)\n", hasRear ? "gefunden" : "fehlt",
                hasRear ? magnetStatusText(rearStatus) : "-", hasRear ? i2cRead8(Wire, AS5600_ADDR, REG_AGC) : -1);
  Serial.printf("Vorne : %s (%s, AGC %d)\n", hasFront ? "gefunden" : "fehlt",
                hasFront ? magnetStatusText(frontStatus) : "-", hasFront ? i2cRead8(Wire1, AS5600_ADDR, REG_AGC) : -1);
  Serial.printf("Beschleunigung: %s\n", hasIMU ? "gefunden" : "fehlt");

  GPSSerial.setRxBufferSize(1024);
  GPSSerial.begin(9600, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);
  delay(100);
  gpsConfigure();
  uint32_t until = millis() + 1500;                   // kurz lauschen, ob ein GPS sendet
  while (millis() < until && !hasGPS) { gpsPoll(); delay(5); }
  Serial.printf("GPS: %s\n", hasGPS ? "gefunden" : "fehlt (wird erkannt, sobald es sendet)");

  SPI.begin(18, 19, 23, PIN_SD_CS);
  hasSD = SD.begin(PIN_SD_CS, SPI, 20000000);
  Serial.printf("SD-Karte: %s\n", hasSD ? "OK" : "FEHLT");

  freeQ = xQueueCreate(NUM_BLOCKS, sizeof(Block*));
  fullQ = xQueueCreate(NUM_BLOCKS + 1, sizeof(Block*));
  for (size_t i = 0; i < NUM_BLOCKS; i++) { Block* b = &blocks[i]; b->n = 0; xQueueSend(freeQ, &b, 0); }

  xTaskCreatePinnedToCore(samplerLoop, "sampler", 4096, nullptr, configMAX_PRIORITIES - 2, &samplerTask, 1);
  xTaskCreatePinnedToCore(writerLoop,  "writer",  6144, nullptr, 5, &writerTask, 0);

  wifiStart();
}

void loop() {
  gpsPoll();

  // Taster: kurz = Start bzw. Pin, 2 s halten = Ende
  static bool stable = HIGH, lastRaw = HIGH;
  static uint32_t rawChange = 0, pressedAt = 0;
  static bool holdHandled = false;
  bool raw = digitalRead(PIN_BTN);
  uint32_t now = millis();
  if (raw != lastRaw) { lastRaw = raw; rawChange = now; }
  if (now - rawChange > 30 && raw != stable) {
    stable = raw;
    if (stable == LOW) { pressedAt = now; holdHandled = false; }
    else if (!holdHandled) {                          // losgelassen, kurzer Druck
      if (!recording) startRecording();
      else { pinRequests = pinRequests + 1; pinFlashUntil = now + 200; Serial.println("Pin gesetzt"); }
    }
  }
  if (stable == LOW && !holdHandled && recording && now - pressedAt >= 2000) {
    holdHandled = true;
    stopRecording();
  }

  // LED
  bool error = !hasSD || (hasRear && !statusOk(rearStatus)) || (!hasRear && !hasFront);
  if (recording)  digitalWrite(PIN_LED, now < pinFlashUntil ? LOW : HIGH);
  else if (error) digitalWrite(PIN_LED, (now / 100) % 2);
  else            digitalWrite(PIN_LED, LOW);

  if (wifiOn) server.handleClient();
  delay(recording ? 5 : 2);
}
