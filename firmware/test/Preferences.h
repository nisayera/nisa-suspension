#pragma once
#include "Arduino.h"
extern std::map<std::string,double> NVS;
struct Preferences{void begin(const char*,bool){} double g(const char*k,double d){auto i=NVS.find(k);return i==NVS.end()?d:i->second;} bool getBool(const char*k,bool d){return g(k,d);} uint16_t getUShort(const char*k,uint16_t d){return g(k,d);} int8_t getChar(const char*k,int8_t d){return g(k,d);} float getFloat(const char*k,float d){return g(k,d);} void putBool(const char*k,bool v){NVS[k]=v;} void putUShort(const char*k,uint16_t v){NVS[k]=v;} void putChar(const char*k,int8_t v){NVS[k]=v;} void putFloat(const char*k,float v){NVS[k]=v;}};
