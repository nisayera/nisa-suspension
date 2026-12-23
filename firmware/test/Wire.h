#pragma once
#include "Arduino.h"
struct TwoWire{int nr;int adr=0;std::vector<uint8_t>tx,rx;size_t rp=0;int reg=0;long lesen=0; int art=0; /* 7 meldet sich, liefert aber nichts; 8 obere vier Bit gesetzt; 9 Zeiger springt nach dem Lesen nicht zurueck */ double fehlerAb=1e18,fehlerBis=0; TwoWire(int n):nr(n){} int pinA=0;void begin(int a,int,uint32_t){pinA=a;} void end(){} int ms=50;void setTimeOut(int m){ms=m;}
 bool da(); bool still(){return NOW>=fehlerAb&&NOW<fehlerBis;} void beginTransmission(int a){adr=a;tx.clear();} size_t write(uint8_t b){tx.push_back(b);return 1;}
 int endTransmission(bool stop=true){NOW+=30+45*tx.size(); if(!da()||adr!=0x36||still())return 2; if(tx.size())reg=tx[0]; return art==7&&stop&&tx.size()?2:0;}
 int requestFrom(int a,int n); int read(){return rp<rx.size()?rx[rp++]:-1;} };
extern TwoWire Wire,Wire1;
