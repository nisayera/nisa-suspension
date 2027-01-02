#pragma once
#include "WiFi.h"
#include "SD.h"
enum HTTPMethod { HTTP_ANY, HTTP_GET, HTTP_POST };
struct WebServer {
  std::map<std::string, std::function<void()>> h; std::map<std::string, HTTPMethod> art;
  std::map<std::string, std::string> a, kopf, hd;                // Argumente, Kopfzeilen der Anfrage, Kopfzeilen der Antwort
  std::vector<std::string> gesammelt; int code = 0; std::string body, typ; std::vector<uint8_t> raw; long clen = -1;
  std::deque<std::function<void()>> jobs; WiFiClient cl{&raw};
  WebServer(int) {}
  void on(const char* p, std::function<void()> f) { h[p] = f; art[p] = HTTP_ANY; } void on(const char* p, HTTPMethod m, std::function<void()> f) { h[p] = f; art[p] = m; }
  String arg(const String& n) { return String(a[n.s]); } bool hasArg(const String& n) { return a.count(n.s); }
  void collectHeaders(const char* k[], const size_t n) { for (size_t i = 0; i < n; i++) gesammelt.push_back(k[i]); }
  String header(const String& n) { return std::count(gesammelt.begin(), gesammelt.end(), n.s) ? String(kopf[n.s]) : String(""); }
  void send(int c, const char* t = nullptr, const String& b = String("")) { code = c; typ = t ? t : ""; body = b.s; }
  void send_P(int c, PGM_P t, PGM_P b) { code = c; typ = t; body = b; }
  void send_P(int c, PGM_P t, PGM_P b, size_t n) { code = c; typ = t; body.assign(b, n); }
  void sendHeader(const String& n, const String& v, bool = false) { hd[n.s] = v.s; } void setContentLength(const size_t n) { clen = (long)n; }
  WiFiClient& client() { return cl; }
  template <typename T> size_t streamFile(T& f, const String& t) { setContentLength(f.size()); send(200, t.c_str(), ""); uint8_t b[1360]; size_t n, s = 0; while ((n = f.read(b, sizeof b))) { size_t w = cl.write(b, n); s += w; if (w < n) break; } return s; }
  void begin() {} void handleClient() { hostHaengt(2); while (!jobs.empty()) { auto j = jobs.front(); jobs.pop_front(); j(); } }
};
