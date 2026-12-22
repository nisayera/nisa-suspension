#pragma once
#include "WiFi.h"
#include "SD.h"
enum HTTPMethod{HTTP_ANY,HTTP_GET,HTTP_POST};
struct WebServer{std::map<std::string,std::function<void()>>h;std::map<std::string,std::string>a;int code=0;std::string body;std::map<std::string,std::string>hd;std::vector<uint8_t>raw;long clen=-1;std::deque<std::function<void()>>jobs; WebServer(int){}
 void on(const char*p,std::function<void()>f){h[p]=f;} void on(const char*p,HTTPMethod,std::function<void()>f){h[p]=f;} String arg(const char*n){return String(a[n]);} void send(int c,const char*,const String&b){code=c;body=b.s;} void send_P(int c,const char*,const char*b){code=c;body=b;} void sendHeader(const char*n,const String&v){hd[n]=v.s;} void setContentLength(size_t n){clen=(long)n;} WiFiClient client(){return WiFiClient{&raw};} void streamFile(File&f,const char*){raw=SDF[f.n];code=200;clen=(long)raw.size();} void begin(){}
 void handleClient(){while(!jobs.empty()){auto j=jobs.front();jobs.pop_front();j();}} };
