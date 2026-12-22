#pragma once
#include "Arduino.h"
struct TwoWire{int nr;int adr=0;std::vector<uint8_t>tx,rx;size_t rp=0;int reg=0;long lesen=0; double fehlerAb=1e18,fehlerBis=0; TwoWire(int n):nr(n){} void begin(int,int,uint32_t){} void setTimeOut(int){}
 bool da(); bool still(){return NOW>=fehlerAb&&NOW<fehlerBis;} void beginTransmission(int a){adr=a;tx.clear();} size_t write(uint8_t b){tx.push_back(b);return 1;}
 int endTransmission(bool=true){NOW+=30+45*tx.size(); if(!da()||adr!=0x36||still())return 2; if(tx.size())reg=tx[0]; return 0;}
 int requestFrom(int a,int n); int read(){return rp<rx.size()?rx[rp++]:-1;} };
extern TwoWire Wire,Wire1;
