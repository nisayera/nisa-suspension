/*
  Fahrwerks-Telemetrie – ESP32 + AS5600
  -------------------------------------
  - Hinterbau: AS5600 an Wire  (I2C0)  SDA=21, SCL=22
  - Gabel    : AS5600 an Wire1 (I2C1)  SDA=25, SCL=26  (optional, wird automatisch erkannt)
  - microSD  : SPI  CS=5, SCK=18, MISO=19, MOSI=23
  - Taster   : GPIO 4 gegen GND (interner Pull-up)  -> Aufnahme Start/Stop
  - LED      : GPIO 2 (Onboard-LED bei den meisten DevKits)

  LED:
    aus           = bereit, WLAN an (Live-Seite unter http://192.168.4.1)
    an            = Aufnahme läuft
    schnell blink = Fehler (kein Magnet / keine SD-Karte)

  Dateiformat /RUN_xxxx.BIN (little endian):
    Header 16 Byte: "SUSP" | uint16 version=1 | uint16 rate_hz | uint8 kanalmaske | 7 Byte reserviert
    Danach je Sample 8 Byte: uint32 t_us (seit Start) | uint16 hinten_raw | uint16 vorne_raw
    raw = 0..4095 (12 Bit über 360°), 0xFFFF = Kanal nicht vorhanden / Lesefehler

  Board: "ESP32 Dev Module" (Arduino-ESP32 Core 2.x oder 3.x)
*/

#include <Arduino.h>
#include <Wire.h>
#include <SPI.h>
#include <SD.h>
#include <WiFi.h>
#include <WebServer.h>

// ---------- Einstellungen ----------
static const uint16_t SAMPLE_RATE_HZ = 1000;      // 1 kHz
static const char*    AP_SSID        = "Fahrwerk-Logger";
static const char*    AP_PASS        = "federweg123";   // min. 8 Zeichen

static const int PIN_SDA0 = 21, PIN_SCL0 = 22;
static const int PIN_SDA1 = 25, PIN_SCL1 = 26;
static const int PIN_SD_CS = 5;
static const int PIN_BTN  = 4;
static const int PIN_LED  = 2;

// AS5600
static const uint8_t AS5600_ADDR     = 0x36;
static const uint8_t REG_CONF_H      = 0x07;
static const uint8_t REG_CONF_L      = 0x08;
static const uint8_t REG_STATUS      = 0x0B;
static const uint8_t REG_RAW_ANGLE_H = 0x0C;
static const uint8_t REG_AGC         = 0x1A;

// CONF_H: Bit1:0 = SF (Slow Filter). 00=16x (träge) ... 11=2x (schnell, mehr Rauschen)
// FTH (Bit4:2) = 000 -> nur Slow Filter. Wird NICHT dauerhaft gebrannt, nur im RAM.
static const uint8_t CONF_H_VALUE = 0b00000011;   // SF=2x, FTH=0
static const uint8_t CONF_L_VALUE = 0x00;         // Hysterese aus, Analogausgang, Normalbetrieb

// ---------- Datentypen ----------
struct __attribute__((packed)) Sample {
  uint32_t t_us;
  uint16_t rear;
  uint16_t front;
};

static const size_t SAMPLES_PER_BLOCK = 512;      // 4 KB pro Block
static const size_t NUM_BLOCKS        = 8;        // 32 KB Puffer ≈ 4 s Reserve
struct Block {
  Sample s[SAMPLES_PER_BLOCK];
  size_t n;
};

static Block          blocks[NUM_BLOCKS];
static QueueHandle_t  freeQ;     // leere Blöcke
static QueueHandle_t  fullQ;     // volle Blöcke -> SD

static volatile bool  recording     = false;
static volatile bool  stopRequested = false;
static volatile uint32_t droppedSamples = 0;
static volatile uint16_t liveRear  = 0xFFFF;
static volatile uint16_t liveFront = 0xFFFF;
static volatile int      rearStatus  = -1;      // AS5600-Status, nur im Sampler-Task gelesen
static volatile int      frontStatus = -1;
static volatile bool     fileOpen    = false;

static bool hasRear = false, hasFront = false, hasSD = false;
static File logFile;
static TaskHandle_t samplerTask = nullptr, writerTask = nullptr;
static WebServer server(80);
static bool wifiOn = false;
static char currentFile[20] = "";

// ---------- AS5600 ----------
static bool as5600Present(TwoWire& w) {
  w.beginTransmission(AS5600_ADDR);
  return w.endTransmission() == 0;
}

static bool as5600Write(TwoWire& w, uint8_t reg, uint8_t val) {
  w.beginTransmission(AS5600_ADDR);
  w.write(reg);
  w.write(val);
  return w.endTransmission() == 0;
}

static int as5600Read8(TwoWire& w, uint8_t reg) {
  w.beginTransmission(AS5600_ADDR);
  w.write(reg);
  if (w.endTransmission(false) != 0) return -1;
  if (w.requestFrom((int)AS5600_ADDR, 1) != 1) return -1;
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

static bool statusOk(int st) {
  return st >= 0 && (st & 0x20) && !(st & 0x18);
}

// ---------- Sampling (Core 1, hohe Priorität) ----------
static void samplerLoop(void*) {
  Block* cur = nullptr;
  uint32_t t0 = 0;
  TickType_t lastWake = xTaskGetTickCount();
  const TickType_t period = pdMS_TO_TICKS(1000 / SAMPLE_RATE_HZ) > 0 ? pdMS_TO_TICKS(1000 / SAMPLE_RATE_HZ) : 1;
  bool wasRecording = false;
  uint32_t tick = 0;

  for (;;) {
    vTaskDelayUntil(&lastWake, period);

    // Alle I2C-Zugriffe passieren NUR in diesem Task -> keine Bus-Konflikte.
    // Magnetstatus nur im Leerlauf abfragen (4x pro Sekunde), nicht während der Aufnahme.
    if (!recording && (++tick % 250) == 0) {
      rearStatus  = hasRear  ? as5600Read8(Wire,  REG_STATUS) : -1;
      frontStatus = hasFront ? as5600Read8(Wire1, REG_STATUS) : -1;
    }

    uint16_t r = hasRear  ? as5600RawAngle(Wire)  : 0xFFFF;
    uint16_t f = hasFront ? as5600RawAngle(Wire1) : 0xFFFF;
    liveRear = r;
    liveFront = f;

    if (recording && !wasRecording) {             // Aufnahme beginnt
      t0 = (uint32_t)esp_timer_get_time();
      cur = nullptr;
      wasRecording = true;
    }

    if (recording) {
      if (!cur) {
        if (xQueueReceive(freeQ, &cur, 0) != pdTRUE) { cur = nullptr; droppedSamples++; }
        else cur->n = 0;
      }
      if (cur) {
        Sample& s = cur->s[cur->n++];
        s.t_us  = (uint32_t)esp_timer_get_time() - t0;
        s.rear  = r;
        s.front = f;
        if (cur->n >= SAMPLES_PER_BLOCK) {
          xQueueSend(fullQ, &cur, portMAX_DELAY);
          cur = nullptr;
        }
      }
    }

    if (stopRequested && wasRecording) {           // Aufnahme endet: Rest wegschreiben
      if (cur && cur->n > 0) xQueueSend(fullQ, &cur, portMAX_DELAY);
      else if (cur) xQueueSend(freeQ, &cur, 0);
      cur = nullptr;
      Block* endMarker = nullptr;                  // nullptr = Datei schließen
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
      Serial.printf("Aufnahme beendet: %s  (verlorene Samples: %u)\n", currentFile, (unsigned)droppedSamples);
      continue;
    }
    if (logFile) logFile.write((const uint8_t*)b->s, b->n * sizeof(Sample));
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
  uint16_t version = 1, rate = SAMPLE_RATE_HZ;
  memcpy(&hdr[4], &version, 2);
  memcpy(&hdr[6], &rate, 2);
  hdr[8] = (hasRear ? 0x01 : 0) | (hasFront ? 0x02 : 0);
  logFile.write(hdr, sizeof(hdr));
  return true;
}

// ---------- WLAN / Live-Seite ----------
static const char LIVE_HTML[] PROGMEM = R"HTML(<!DOCTYPE html><html lang="de"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fahrwerk Live</title>
<style>body{font-family:system-ui,sans-serif;margin:16px;background:#111;color:#eee}
.k{background:#222;border-radius:12px;padding:16px;margin-bottom:12px}
.v{font-size:44px;font-variant-numeric:tabular-nums}.s{color:#999;font-size:14px}
button{font-size:18px;padding:12px 18px;border-radius:10px;border:0;margin-right:8px}</style></head><body>
<div class="k"><div class="s">Hinten – Winkel</div><div class="v" id="r">–</div><div class="s" id="rs"></div></div>
<div class="k"><div class="s">Vorne – Winkel</div><div class="v" id="f">–</div><div class="s" id="fs"></div></div>
<div class="k"><div class="s">Relativ zur Nullung (Sag / Kalibrierung)</div>
<div class="v" id="d">–</div><button onclick="z()">Nullen</button></div>
<div class="s" id="info"></div>
<script>
let zr=null,zf=null,lr=null,lf=null;
function z(){zr=lr;zf=lf}
function fmt(x){return x==null?'–':x.toFixed(2)+'°'}
async function t(){try{const j=await (await fetch('/live')).json();
lr=j.rear;lf=j.front;
document.getElementById('r').textContent=fmt(lr);
document.getElementById('f').textContent=fmt(lf);
document.getElementById('rs').textContent=j.rearStatus;
document.getElementById('fs').textContent=j.frontStatus;
let d=[];if(zr!=null&&lr!=null)d.push('H '+(lr-zr).toFixed(2)+'°');
if(zf!=null&&lf!=null)d.push('V '+(lf-zf).toFixed(2)+'°');
document.getElementById('d').textContent=d.length?d.join('  '):'–';
document.getElementById('info').textContent='SD: '+j.sd+' · Aufnahme mit dem Taster starten';
}catch(e){}setTimeout(t,100)}t();
</script></body></html>)HTML";

static void handleLive() {
  uint16_t r = liveRear, f = liveFront;
  String j = "{";
  j += "\"rear\":";  j += (r == 0xFFFF) ? "null" : String(r * 360.0f / 4096.0f, 3);
  j += ",\"front\":"; j += (f == 0xFFFF) ? "null" : String(f * 360.0f / 4096.0f, 3);
  j += ",\"rearStatus\":\"";  j += hasRear  ? magnetStatusText(rearStatus)  : "nicht angeschlossen"; j += "\"";
  j += ",\"frontStatus\":\""; j += hasFront ? magnetStatusText(frontStatus) : "nicht angeschlossen"; j += "\"";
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
  Serial.printf("WLAN \"%s\" aktiv – http://%s\n", AP_SSID, WiFi.softAPIP().toString().c_str());
}

static void wifiStop() {
  server.stop();
  WiFi.softAPdisconnect(true);
  WiFi.mode(WIFI_OFF);
  wifiOn = false;
}

// ---------- Aufnahme steuern ----------
static void startRecording() {
  if (!hasSD) { Serial.println("Keine SD-Karte – Aufnahme nicht möglich"); return; }
  if (!openNewLogFile()) { Serial.println("Datei konnte nicht angelegt werden"); return; }
  wifiStop();                                       // WLAN aus = weniger Jitter, weniger Strom
  droppedSamples = 0;
  recording = true;
  Serial.printf("Aufnahme läuft: %s\n", currentFile);
}

static void stopRecording() {
  if (!recording) return;
  stopRequested = true;
  while (recording) delay(5);                       // Sampler hat Endmarker gesendet
  while (fileOpen) delay(5);                        // Writer hat Datei geschlossen
  wifiStart();
}

// ---------- Setup / Loop ----------
void setup() {
  Serial.begin(115200);
  delay(200);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_BTN, INPUT_PULLUP);

  Wire.begin(PIN_SDA0, PIN_SCL0, 400000);
  Wire1.begin(PIN_SDA1, PIN_SCL1, 400000);

  hasRear  = as5600Present(Wire);
  hasFront = as5600Present(Wire1);
  if (hasRear)  { as5600Write(Wire,  REG_CONF_H, CONF_H_VALUE); as5600Write(Wire,  REG_CONF_L, CONF_L_VALUE); }
  if (hasFront) { as5600Write(Wire1, REG_CONF_H, CONF_H_VALUE); as5600Write(Wire1, REG_CONF_L, CONF_L_VALUE); }
  rearStatus  = hasRear  ? as5600Read8(Wire,  REG_STATUS) : -1;
  frontStatus = hasFront ? as5600Read8(Wire1, REG_STATUS) : -1;

  Serial.printf("Hinten: %s (%s, AGC %d)\n", hasRear ? "gefunden" : "fehlt",
                hasRear ? magnetStatusText(as5600Read8(Wire, REG_STATUS)) : "-",
                hasRear ? as5600Read8(Wire, REG_AGC) : -1);
  Serial.printf("Vorne : %s (%s, AGC %d)\n", hasFront ? "gefunden" : "fehlt",
                hasFront ? magnetStatusText(as5600Read8(Wire1, REG_STATUS)) : "-",
                hasFront ? as5600Read8(Wire1, REG_AGC) : -1);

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
  // Taster mit Entprellung
  static bool lastBtn = HIGH;
  static uint32_t lastChange = 0;
  bool b = digitalRead(PIN_BTN);
  if (b != lastBtn && millis() - lastChange > 50) {
    lastChange = millis();
    lastBtn = b;
    if (b == LOW) {
      if (!recording) startRecording();
      else stopRecording();
    }
  }

  // LED
  bool error = !hasSD || (hasRear && !statusOk(rearStatus)) || (!hasRear && !hasFront);
  if (recording)  digitalWrite(PIN_LED, HIGH);
  else if (error) digitalWrite(PIN_LED, (millis() / 100) % 2);
  else            digitalWrite(PIN_LED, LOW);

  if (wifiOn) server.handleClient();
  delay(recording ? 20 : 2);
}
