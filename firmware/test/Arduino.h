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
struct String { std::string s; String(){} String(const char*c):s(c?c:""){} String(const std::string&x):s(x){} explicit String(char c):s(1,c){}
  explicit String(int v):s(std::to_string(v)){} explicit String(unsigned v):s(std::to_string(v)){} explicit String(long v):s(std::to_string(v)){} explicit String(unsigned long v):s(std::to_string(v)){}
  explicit String(float v,int d=2){char b[40];snprintf(b,40,"%.*f",d,v);s=b;} explicit String(double v,int d=2){char b[40];snprintf(b,40,"%.*f",d,v);s=b;}
  const char*c_str()const{return s.c_str();} size_t length()const{return s.size();} char operator[](size_t i)const{return i<s.size()?s[i]:0;}
  String&operator+=(const String&o){s+=o.s;return*this;} String&operator+=(const char*c){s+=c;return*this;} bool operator==(const String&o)const{return s==o.s;} bool operator==(const char*o)const{return s==o;}
  String substring(int a)const{return String(s.substr(std::min<size_t>(a,s.size())));} String substring(int a,int b)const{return String(s.substr(a,b-a));}
  int lastIndexOf(char c)const{auto p=s.rfind(c);return p==std::string::npos?-1:(int)p;} bool startsWith(const char*c)const{return s.rfind(c,0)==0;} bool endsWith(const char*c)const{std::string t(c);return s.size()>=t.size()&&s.compare(s.size()-t.size(),t.size(),t)==0;}
  void replace(const char*a,const char*b){size_t p=0;std::string A(a),B(b);while((p=s.find(A,p))!=std::string::npos){s.replace(p,A.size(),B);p+=B.size();}} float toFloat()const{return (float)atof(s.c_str());} long toInt()const{return atol(s.c_str());} };
inline String operator+(const String&a,const String&b){return String(a.s+b.s);} inline String operator+(const String&a,const char*b){return String(a.s+b);} inline String operator+(const char*a,const String&b){return String(a+b.s);}
inline bool isDigit(char c){return c>='0'&&c<='9';}
// ---- Zeit und Tasks ----
extern double NOW; // µs
inline int64_t esp_timer_get_time(){return (int64_t)NOW;} inline uint32_t millis(){return (uint32_t)(NOW/1000);} inline uint32_t micros(){return (uint32_t)NOW;}
typedef uint32_t TickType_t; typedef int BaseType_t; typedef void* TaskHandle_t; typedef struct HQ* QueueHandle_t;
#define portMAX_DELAY 0xFFFFFFFFu
#define pdTRUE 1
#define pdMS_TO_TICKS(x) (x)
#define configMAX_PRIORITIES 25
struct HQ{size_t cap,sz;std::deque<std::vector<uint8_t>>d;};
void hostWait(double until,HQ*rx=nullptr,HQ*tx=nullptr);
inline void delay(uint32_t ms){hostWait(NOW+ms*1000.0);}
inline TickType_t xTaskGetTickCount(){return millis();}
inline void vTaskDelayUntil(TickType_t*l,TickType_t p){*l+=p;double t=*l*1000.0;hostWait(t>NOW?t:NOW);}
inline QueueHandle_t xQueueCreate(size_t n,size_t s){return new HQ{n,s,{}};}
inline BaseType_t xQueueSend(QueueHandle_t q,const void*p,uint32_t w){while(q->d.size()>=q->cap){if(!w)return 0;hostWait(1e18,nullptr,q);} const uint8_t*b=(const uint8_t*)p;q->d.emplace_back(b,b+q->sz);return 1;}
inline BaseType_t xQueueReceive(QueueHandle_t q,void*p,uint32_t w){while(q->d.empty()){if(!w)return 0;hostWait(1e18,q);} memcpy(p,q->d.front().data(),q->sz);q->d.pop_front();return 1;}
void hostTask(void(*f)(void*),const char*n,int prio);
inline BaseType_t xTaskCreatePinnedToCore(void(*f)(void*),const char*n,int,void*,int prio,TaskHandle_t*,int){hostTask(f,n,prio);return 1;}
struct portMUX_TYPE{}; 
#define portMUX_INITIALIZER_UNLOCKED {}
#define portENTER_CRITICAL(x)
#define portEXIT_CRITICAL(x)
// ---- Pins ----
extern int PIN[64]; extern int AUSSEN[64]; /* 0 offen, 1 Widerstand nach 3V3, 2 auf GND */ extern bool SPIPIN[64]; /* gehört gerade dem SPI: pinMode trennt die Leitung, wie im echten Core (perimanClearPinBus) */ inline void pinMode(int p,int m){SPIPIN[p]=false;if(m==INPUT_PULLUP)PIN[p]=1;if(m==INPUT_PULLDOWN)PIN[p]=0;} 
struct Karte{bool da=false;int cs=5,sck=18,miso=19,mosi=23,antwort=0xFF,bit=1;uint64_t sh=0;std::deque<int>aus; // SD-Karte an den Leitungen: liest MOSI bei steigendem Takt, antwortet auf CMD0
  void takt(bool hoch){if(!da)return;if(PIN[cs]){sh=0;aus.clear();bit=1;return;} if(hoch){sh=sh<<1|(PIN[mosi]&1);if((sh&0xFFFFFFFFFFFFull)==0x400000000095ull)for(int i=15;i>=0;i--)aus.push_back((0xFF00|antwort)>>i&1);}else{bit=1;if(aus.size()){bit=aus.front();aus.pop_front();}}}};
extern Karte KARTE; inline void delayMicroseconds(int us){NOW+=us;}
inline void digitalWrite(int p,int v){int a=PIN[p];PIN[p]=v;if(p==KARTE.sck&&a!=v)KARTE.takt(v);} inline int digitalRead(int p){if(KARTE.da&&p==KARTE.miso&&!PIN[KARTE.cs])return KARTE.bit;return AUSSEN[p]==1?1:AUSSEN[p]==2?0:PIN[p];} inline int digitalPinToInterrupt(int p){return p;} inline void attachInterrupt(int,void(*)(),int){}
extern bool LAUT; struct HardwareSerial{HardwareSerial(int=0){} void begin(int,int=0,int=0,int=0){} void setRxBufferSize(int){} int available(){return 0;} int read(){return -1;} size_t write(const uint8_t*,size_t n){return n;} size_t write(uint8_t){return 1;}
  void println(const char*c){if(LAUT)printf("      [ESP32] %s\n",c);} __attribute__((format(printf,2,3))) void printf(const char*f,...){if(!LAUT)return;va_list a;va_start(a,f);::printf("      [ESP32] ");vprintf(f,a);va_end(a);} };
extern HardwareSerial Serial;
