#pragma once
#include "Arduino.h"
#define WIFI_AP 2
struct IPAddress{String toString(){return String("192.168.4.1");}}; struct WiFiClient{std::vector<uint8_t>*o; size_t maxi=(size_t)-1; size_t write(const uint8_t*b,size_t n){o->insert(o->end(),b,b+n);NOW+=1500;return n;}};
struct WiFiClass{void mode(int){} void softAP(const char*,const char*p){if(strlen(p)<8)abort();} void setSleep(bool){} IPAddress softAPIP(){return{};}}; extern WiFiClass WiFi;
