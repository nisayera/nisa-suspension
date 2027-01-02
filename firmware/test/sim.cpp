// Lässt die echte Firmware laufen und spielt eine Liste von Befehlen ab (siehe befehl()).
// Aufruf: sim zustand.bin befehl befehl=wert ...      Zustand = Flash und Einstellungen, bleibt zwischen zwei Aufrufen erhalten
//         sim zustand.bin dienst                       Befehle und Anfragen über stdin, für logger_im_browser.py
#include "host.cpp"
#include "WebServer.h"
#ifndef FIRMWARE
#define FIRMWARE "../fahrwerk_logger/fahrwerk_logger.ino"
#endif
#include FIRMWARE
#include <random>
#include <iostream>
#include <sstream>
bool hostRun(double);

// ---------- Welt: Federwege, Sensoren ----------
static std::vector<float> MV, MH;                                 // Weg vorn und hinten (Dämpferhub) in mm, 5000 Werte je Sekunde ab Tb
static double Tb = 0, ZV = 1234, ZH = 77;                         // Winkel am Nullpunkt
static int DV = -1, DH = -1;                                      // Drehrichtung beim Einfedern: -1 = Box V1, +1 = Box V2
static bool ab[2] = {true, true}; static int tausch = 0, traege = 0; static bool IMU = false; static double RAUSCH = 0; static bool DIRLOSE = false;   // DIR-Anschluss vorn offen: Zählrichtung kippt zufällig
static double weg(const std::vector<float>& m, double us) { double k = (us - Tb) / 200.0; if (k < 0 || m.empty()) return m.empty() ? 0 : m[0]; size_t i = (size_t)k; if (i + 1 >= m.size()) return m.back(); return m[i] + (m[i + 1] - m[i]) * (k - i); }
bool TwoWire::da() { return (!STROMSCHWACH && ab[nr] && (!(traege >> nr & 1) || ms >= 50) && (!(tausch >> nr & 1) || pinA == (nr ? PIN_SCL1 : PIN_SCL0)) && (PIN_VCC0 < 0 || PIN[nr ? PIN_VCC1 : PIN_VCC0])); }
int TwoWire::requestFrom(int a, int n) {
  static std::mt19937 rg(99); static std::normal_distribution<double> nv(0, 1);
  rx.clear(); rp = 0; hostHaengt(0);
  if (haengt()) { hostWait(NOW + ms * 1000.0); tx.clear(); return 0; }
  NOW += 60 + 45 * (1 + n) + (tx.size() ? 45 * (1 + tx.size()) : 0); tx.clear();   // 200 kHz, 9 Takte je Byte, dazu Treiber
  if (IMU && nr == 0 && a == 0x68) { for (int i = 0; i < n; i++) rx.push_back(reg + i == 0x75 ? 0x68 : reg + i == 0x3F ? 0x08 : 0); return n; }   // liegt still: 1 g auf z
  if (!da() || a != 0x36 || still() || art == 7) return 0;
  lesen++;
  long raw = 0;
  if (reg == 0x0C) { double mm = weg(nr ? MV : MH, NOW); raw = lround((nr ? ZV : ZH) + (nr ? DV : DH) * mm / 76.2 * 4096 + (RAUSCH ? nv(rg) * RAUSCH : 0)); raw = ((raw % 4096) + 4096) % 4096;
    static bool kipp = false; if (DIRLOSE && nr) { if (rg() % 100 == 0) kipp = !kipp; if (kipp) raw = (4096 - raw) % 4096; } }
  for (int i = 0; i < n; i++) {
    int r = reg + i; uint8_t v = 0;
    if (reg == 0x0C) v = i ? raw & 255 : raw >> 8 | (art == 8 ? 0x50 : 0); else if (r == 0x0B) v = status; else if (r == 0x1A) v = agc;
    rx.push_back(v);
  }
  if (art == 9) reg += n;
  return n;
}
// Zwei Feder-Masse-Systeme mit zufälligen Schlägen. start < 0: Rad entlastet, sonst steht der Fahrer schon mit Sag
static void bewegung(double sek, int seed, double start, bool hart) {
  std::mt19937 g(seed); std::uniform_real_distribution<double> U(0, 1); size_t n = (size_t)(sek * 5000) + 10;
  for (int c = 0; c < 2; c++) {
    auto& m = c ? MV : MH; double L = c ? 180 : 65, ruhe = c ? 35 : 16, x = start < 0 ? 0 : start * (c ? 1 : 0.36), v = 0, tH = 1.5 + U(g), F = 0, rp = 0, dt = 1e-4, sk = c ? 1 : 0.36; m.assign(n, 0);
    for (size_t i = 0; i < n; i++) {
      for (int q = 0; q < 2; q++) {
        double t = (i * 2 + q) * dt, soll = t < 1.0 ? (start < 0 ? 0 : x) : ruhe;
        if (t > tH && t < sek - 1.5) { F = U(g) < .12 ? 5.5 : U(g) * 3.2 + .6; if (!hart) F *= .3; rp = .012; tH = t + .15 + U(g) * .9; }
        double a = t < 1.0 ? 0 : -(x - soll) * 400 - v * (v > 0 ? 9 : 14);
        if (rp > 0) { a += F * sk * 1000 / .012; rp -= dt; }
        v += a * dt; x += v * dt; if (x < 0) { x = 0; if (v < 0) v = 0; } if (x > L) { x = L; if (v > 0) v = 0; }
      }
      m[i] = (float)x;
    }
  }
  Tb = NOW;
}
static void fahreZu(double vorn, double hinten, double sek = 0.6) {   // weich zu einer neuen Stellung
  size_t n = (size_t)(sek * 5000); double a = weg(MV, NOW), h = weg(MH, NOW); std::vector<float> v(n), w(n);
  for (size_t k = 0; k < n; k++) { double f = .5 - .5 * cos(M_PI * k / (n - 1)); v[k] = a + (vorn - a) * f; w[k] = h + (hinten - h) * f; }
  MV = v; MH = w; Tb = NOW;
}

// ---------- Anfragen an die Firmware ----------
static bool STROM = true;
static std::map<std::string, std::string> teile(const std::string& q) {
  std::map<std::string, std::string> a; size_t p = 0;
  while (p < q.size()) { size_t e = q.find('&', p); if (e == std::string::npos) e = q.size(); std::string t = q.substr(p, e - p); auto g = t.find('='); std::string v = g == std::string::npos ? "" : t.substr(g + 1), o;
    for (size_t i = 0; i < v.size(); i++) { if (v[i] == '%' && i + 2 < v.size()) { o += (char)strtol(v.substr(i + 1, 2).c_str(), 0, 16); i += 2; } else o += v[i] == '+' ? ' ' : v[i]; }
    a[t.substr(0, g)] = o; p = e + 1; }
  return a;
}
static std::string ruf(const std::string& p, std::map<std::string, std::string> a = {}, std::map<std::string, std::string> kopf = {}, int art = HTTP_ANY) {
  bool fertig = false; server.a = a; server.kopf = kopf; server.code = 0; server.body.clear(); server.typ.clear(); server.raw.clear(); server.hd.clear(); server.clen = -1; server.cl.verbunden = true; server.cl.n = 0;
  server.jobs.push_back([&] { if (!server.h.count(p) || (art && server.art[p] && server.art[p] != art)) server.code = 404; else server.h[p](); fertig = true; });
  double t0 = NOW;
  while (!fertig) { if (!hostRun(NOW + 5000)) { STROM = false; return "STROM"; } if (NOW - t0 > 120e6) { printf("ZEITUEBERSCHREITUNG %s\n", p.c_str()); exit(3); } }
  return std::to_string(server.code) + " " + server.body;
}
static std::string rufUrl(const std::string& u, int art, std::map<std::string, std::string> kopf = {}) { auto q = u.find('?'); return ruf(u.substr(0, q), q == std::string::npos ? std::map<std::string, std::string>() : teile(u.substr(q + 1)), kopf, art); }
static bool FERTIG = false;
static void setupTask(void*) { setup(); FERTIG = true; for (;;) loop(); }

// ---------- Zustand ----------
static void lade(const char* f) { FILE* h = fopen(f, "rb"); if (!h) return; if (fread(FL.data(), 1, FL.size(), h) != FL.size()) abort(); char k[32]; double v; int n; if (fread(&n, 4, 1, h) != 1) n = 0; while (n--) { if (fread(k, 32, 1, h) != 1 || fread(&v, 8, 1, h) != 1) abort(); NVS[k] = v; } fclose(h); }
static void sichere(const char* f) { FILE* h = fopen(f, "wb"); fwrite(FL.data(), 1, FL.size(), h); int n = NVS.size(); fwrite(&n, 4, 1, h); for (auto& e : NVS) { char k[32] = {0}; strncpy(k, e.first.c_str(), 31); fwrite(k, 32, 1, h); fwrite(&e.second, 8, 1, h); } fclose(h); }
static void lege(const std::string& name, const void* d, size_t n) { FILE* h = fopen(("/tmp/fw/" + name).c_str(), "wb"); fwrite(d, 1, n, h); fclose(h); }

static int nrBefehl = 1;
static bool befehl(const std::string& z) {   // false = Strom weg
  std::string b = z, p; nrBefehl++; bool ok = true;
  if (auto q = b.find('='); q != std::string::npos) { p = b.substr(q + 1); b = b.substr(0, q); }
  std::vector<std::string> w; { std::stringstream s(p); std::string t; while (std::getline(s, t, ',')) w.push_back(t); }
  auto zahl = [&](size_t i, double d = 0) { return i < w.size() ? atof(w[i].c_str()) : d; };
  if (b == "nullen") printf("nullen %s / %s\n", ruf("/zero", {{"ch", "front"}}).c_str(), ruf("/zero", {{"ch", "rear"}}).c_str());
  else if (b == "test") printf("%s\n", ruf("/test").c_str()); else if (b == "live") printf("live %s\n", ruf("/live").c_str()); else if (b == "files") printf("files %s\n", ruf("/files").c_str());
  else if (b == "del") printf("del %s -> %s\n", p.c_str(), ruf("/del", {{"f", p}}).c_str()); else if (b == "delall") printf("delall %s\n", ruf("/delall").c_str());
  else if (b == "cal") { auto k = p.find(','); printf("cal %s\n", ruf("/cal", {{"ch", p.substr(0, k)}, {"mm", p.substr(k + 1)}}).c_str()); }
  else if (b == "reset") printf("reset %s\n", ruf("/reset", {{"ch", p}}).c_str());
  else if (b == "post") printf("post %s -> %s\n", p.c_str(), rufUrl(p, HTTP_POST).c_str());
  else if (b == "get") printf("get %s -> %s\n", p.c_str(), rufUrl(p, HTTP_GET).c_str());
  else if (b == "halt") { fahreZu(zahl(0), zahl(0) * .36); ok = hostRun(NOW + .6e6); }                              // beide, hinten im Verhältnis
  else if (b == "vorn") { fahreZu(zahl(0), weg(MH, NOW), zahl(1, .6)); ok = hostRun(NOW + zahl(1, .6) * 1e6); }     // vorn=mm[,Sekunden]
  else if (b == "hinten") { fahreZu(weg(MV, NOW), zahl(0), zahl(1, .6)); ok = hostRun(NOW + zahl(1, .6) * 1e6); }
  else if (b == "schuettel") bewegung(zahl(0), (int)zahl(1, 5), zahl(2, 0), true);   // schuettel=Sekunden[,Zufallszahl[,Vorlast]]: fährt nebenbei los
  else if (b == "warte") ok = hostRun(NOW + zahl(0) * 1e6);
  else if (b == "taste") { DRUCKE.push_back({(int)zahl(0), NOW + 10000, NOW + 10000 + zahl(1) * 1000}); ok = hostRun(NOW + zahl(1) * 1000 + 100000); }   // taste=GPIO,Dauer in ms
  else if (b == "tasteab") DRUCKE.push_back({(int)zahl(0), NOW + zahl(1) * 1e6, NOW + zahl(1) * 1e6 + zahl(2) * 1000});                                  // taste nebenbei: GPIO, ab Sekunde, Dauer ms
  else if (b == "led") {   // led=Sekunden: Anteil an und Zahl der Wechsel
    size_t i = LEDLOG.size(); double t0 = NOW, an = 0; int v = PIN[HOSTLED] == HOSTLEDAN; ok = hostRun(NOW + zahl(0) * 1e6); double t = t0; for (size_t k = i; k < LEDLOG.size(); k++) { if (v) an += LEDLOG[k].first - t; v = LEDLOG[k].second; t = LEDLOG[k].first; } if (v) an += NOW - t;
    printf("led an %.0f%% wechsel %zu\n", 100 * an / (NOW - t0), LEDLOG.size() - i); }
  else if (b == "stoer") { Wire1.fehlerAb = NOW + zahl(0) * 1e6; Wire1.fehlerBis = Wire1.fehlerAb + zahl(1, .06) * 1e6; }   // stoer=ab[,Dauer]: Gabelsensor antwortet nicht
  else if (b == "haengt") { TwoWire& t = w[0] == "h" ? Wire : Wire1; t.haengtAb = NOW + zahl(1) * 1e6; t.haengtBis = t.haengtAb + zahl(2) * 1e6; }      // haengt=v|h,ab,Dauer
  else if (b == "sdweg") { SDWEGAB = NOW + zahl(0) * 1e6; SDWEGBIS = SDWEGAB + zahl(1) * 1e6; } else if (b == "sdraus") SDDA = false; else if (b == "sdrein") SDDA = true;
  else if (b == "akku") AKKUMV = (int)zahl(0); else if (b == "handy") HANDY = (int)zahl(0); else if (b == "wlan") printf("wlan %d\n", WLAN);
  else if (b == "nvs") printf("nvs %zu\n", NVSLOG.size());   // Zahl der Schreibzugriffe auf den Einstellungsspeicher
  else if (b == "klemmt") HAENGT[(int)zahl(0)] = NOW + zahl(1) * 1e6; else if (b == "wlanweg") WLAN = 0;   // klemmt=0|1|2,ab: Messtakt, Schreib-Task, loop()
  else if (b == "netzweg") NETZWEG = (long)zahl(0);
  else if (b == "agc") { Wire1.agc = (int)zahl(0); Wire.agc = (int)zahl(1); Wire1.status = 0x20 | (int)zahl(2); Wire.status = 0x20 | (int)zahl(3); }     // agc=vorn,hinten[,Status vorn,hinten]
  else if (b == "dl" || b == "bereich") {   // bereich=/RUN_0001.BIN,bytes=100-199
    std::map<std::string, std::string> kopf; std::string n = p; if (b == "bereich") { auto k = p.find(','); n = p.substr(0, k); kopf["Range"] = p.substr(k + 1); }
    std::string r = ruf("/dl", {{"f", n}}, kopf); printf("%s %s %s laenge %ld bytes %zu %s\n", b.c_str(), n.c_str(), r.c_str(), server.clen, server.raw.size(), server.hd["Content-Range"].c_str());
    lege(b == "dl" ? n.substr(1) : "bereich.bin", server.raw.data(), server.raw.size()); }
  else if (b == "fahrt" || b == "sanft" || b == "tfahrt") {   // tfahrt: Start und Ende am BOOT-Taster
    double s = zahl(0); int seed = (int)(s * 7) + nrBefehl + (getenv("SAAT") ? atoi(getenv("SAAT")) : 0); bewegung(s, seed, MV.back(), b != "sanft"); double tb = Tb; std::string vorher = currentFile;
    if (b == "tfahrt") { DRUCKE.push_back({0, NOW + 1000, NOW + 200000}); ok = hostRun(NOW + 400000); printf("start taste %s\n", currentFile); }
    else printf("start %s %s\n", ruf("/start", {{"ms", "1797966874621"}}).c_str(), currentFile);
    double t0 = recStartMs * 1000.0; std::string n = currentFile + 1; lege("mv" + n + ".f32", MV.data(), MV.size() * 4); lege("mh" + n + ".f32", MH.data(), MH.size() * 4);
    FILE* tr = fopen("/tmp/fw/wahr.txt", "a"); fprintf(tr, "%s %.3f\n", n.c_str(), (t0 - tb) / 1e6); fclose(tr);
    if (ok) ok = hostRun(tb + s * .4e6);
    if (ok && recording) { printf("pin %s\n", ruf("/pin").c_str()); ok = STROM && hostRun(tb + s * 1e6); }
    if (ok && b == "tfahrt") { bool lief = recording; DRUCKE.push_back({0, NOW + 1000, NOW + 2300000}); ok = hostRun(NOW + 2600000); printf("stop taste lief noch %d laeuft %d verloren %u\n", lief, (int)recording, (unsigned)droppedSamples); }
    else if (ok) { bool lief = recording; std::string r = ruf("/stop"); printf("stop %s lief noch %d verloren %u verspaetet %u schlecht %ld Dauer %.1f\n", r.c_str(), lief, (unsigned)droppedSamples, (unsigned)lateTicks, SCHLECHT, (NOW - t0) / 1e6); }
    if (n != currentFile + 1) {   // Datei wurde unterwegs gewechselt (SD ausgefallen): gleiche Wahrheit für die zweite Datei
      std::string m = currentFile + 1; lege("mv" + m + ".f32", MV.data(), MV.size() * 4); lege("mh" + m + ".f32", MH.data(), MH.size() * 4); FILE* q = fopen("/tmp/fw/wahr.txt", "a"); fprintf(q, "%s %.3f\n", m.c_str(), (t0 - tb) / 1e6); fclose(q); printf("weiter in %s\n", currentFile); } }
  else printf("unbekannt %s\n", b.c_str());
  return ok && STROM;
}
// Verdrahtung. SENSOR = 2 Ziffern hinten, vorne: 1 dran, 0 ab, 2 auf GND, 3 SDA/SCL vertauscht, 4 stumm, 5 nur mit langer Wartezeit,
// 6 dran ohne Widerstände, 7 SDA auf GND und der Chip scheint da zu sein, 8 obere Bits gesetzt, 9 Zeiger wandert
// SDM = 4 Ziffern CS, CLK, MISO, MOSI. SDV = GPIO an CS, CLK, MISO, MOSI. DREH = 2 Ziffern hinten, vorne: 1 = Box V1, 2 = Box V2
static void verdrahte() {
  const char* se = getenv("SENSOR"); std::string q = se ? se : "11"; int pp[2][2] = {{PIN_SDA0, PIN_SCL0}, {PIN_SDA1, PIN_SCL1}};
  for (int i = 0; i < 2; i++) { char z = q[i]; for (int k = 0; k < 2; k++) AUSSEN[pp[i][k]] = z == '0' || z == '6' ? 0 : z == '2' || (z == '7' && !k) ? 2 : 1; if (z == '0' || z == '2' || z == '4') ab[i] = false; if (z == '3') tausch |= 1 << i; if (z == '5') traege |= 1 << i; if (z >= '7') (i ? Wire1 : Wire).art = z - '0'; }
  if (const char* d = getenv("DREH")) { DH = d[0] == '2' ? 1 : -1; DV = d[1] == '2' ? 1 : -1; }
  AUSSEN[0] = 1; if (getenv("BOOTLOW")) AUSSEN[0] = 2;   // BOOT hat auf dem DevKit einen Widerstand nach 3V3
  if (const char* k = getenv("KURZ")) { if (k[0] == '1') AUSSEN[PIN_VCC0] = 2; if (k[1] == '1') AUSSEN[PIN_VCC1] = 2; }   // nur V3: VCC liegt auf GND, hinten und vorn
  if (getenv("AKKU")) AKKUMV = atoi(getenv("AKKU"));
  IMU = getenv("IMU"); DIRLOSE = getenv("DIRLOSE"); PRELL = getenv("PRELL"); SDTEIL = getenv("SDTEIL"); if (getenv("RAUSCH")) RAUSCH = atof(getenv("RAUSCH")); if (getenv("SDGROESSE")) SDGROESSE = strtoull(getenv("SDGROESSE"), 0, 10); if (getenv("AGC")) { int a, b; sscanf(getenv("AGC"), "%d,%d", &a, &b); Wire1.agc = a; Wire.agc = b; }
  if (getenv("STATUS")) { int a, b; sscanf(getenv("STATUS"), "%d,%d", &a, &b); Wire1.status = a < 0 ? 0 : 0x20 | a; Wire.status = b < 0 ? 0 : 0x20 | b; }   // -1 = kein Magnet
  if (getenv("TASTE")) { int p; double a, d; sscanf(getenv("TASTE"), "%d,%lf,%lf", &p, &a, &d); DRUCKE.push_back({p, a * 1e6, a * 1e6 + d * 1000}); }   // schon beim Einschalten: GPIO, ab s, Dauer ms
  const char* sm = getenv("SDM"); int sp[4] = {5, 18, 19, 23}; if (PIN_SD_CS >= 0) for (int k = 0; k < 4; k++) AUSSEN[sp[k]] = sm ? sm[k] - '0' : SDDA ? 1 : 0;
  KARTE.da = SDDA || getenv("SDA_"); KARTE.antwort = getenv("SDA_") ? strtol(getenv("SDA_"), 0, 16) : 1; if (getenv("SDV")) sscanf(getenv("SDV"), "%d,%d,%d,%d", &KARTE.cs, &KARTE.sck, &KARTE.miso, &KARTE.mosi);
}
// Dienst: je Zeile "T sekunden" (Zeit laufen lassen), "B befehl" oder "R GET|POST url [Range]". Antwort auf R: Kopfzeile, dann genau so viele Bytes
static void dienst() {
  std::string z;
  while (std::getline(std::cin, z)) {
    if (z[0] == 'T') { hostRun(NOW + atof(z.c_str() + 2) * 1e6); printf("ok\n"); }
    else if (z[0] == 'B') { befehl(z.substr(2)); printf("ENDE\n"); }
    else if (z[0] == 'R') {
      std::stringstream s(z.substr(2)); std::string art, url, ber; s >> art >> url >> ber; std::map<std::string, std::string> kopf; if (ber.size()) kopf["Range"] = ber;
      rufUrl(url, art == "POST" ? HTTP_POST : HTTP_GET, kopf); std::string k; for (auto& e : server.hd) k += e.first + ": " + e.second + "\x1f";
      size_t n = server.body.size() + server.raw.size(); printf("%d\t%s\t%zu\t%s\n", server.code, server.typ.c_str(), n, k.c_str()); fwrite(server.body.data(), 1, server.body.size(), stdout); fwrite(server.raw.data(), 1, server.raw.size(), stdout); }
    fflush(stdout);
  }
}
int main(int c, char** v) {
  const char* st = v[1]; lade(st); srand(1); LAUT = getenv("LAUT"); SDDA = getenv("MITSD") != nullptr;
  double start = getenv("LAST") ? atof(getenv("LAST")) : 0; MV.assign(2, start); MH.assign(2, getenv("LASTH") ? atof(getenv("LASTH")) : start * .36);
  if (getenv("HEAP")) HEAPFREI = atol(getenv("HEAP"));
  verdrahte(); hostTask(setupTask, "loop", 1);
  if (getenv("WEG")) STROMWEG = atof(getenv("WEG")) * 1e6;
  double bis = NOW; bool ok = true;
  while (!FERTIG && ok) { ok = hostRun(bis += 1e6); if (bis > 300e6) { printf("startet nicht\n"); return 4; } }
  if (ok) { printf("bereit nach %.1f s, geloescht %.1f s\n", NOW / 1e6, LOESCHZEIT / 1e6); hostRun(NOW + 1.5e6); }
  if (c > 2 && std::string(v[2]) == "dienst") { fflush(stdout); dienst(); }
  else for (int i = 2; i < c && ok; i++) ok = befehl(v[i]);
  if (!ok || NOW > STROMWEG) printf("STROM WEG bei %.3f s\n", NOW / 1e6);
  if (SDDA || SDGEN) for (auto& e : SDF) lege(e.first.substr(1), e.second.v.data(), e.second.fest);
  printf("Fehlschreiber %ld\n", SCHLECHT); sichere(st); return SCHLECHT ? 5 : 0;
}
