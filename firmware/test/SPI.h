#pragma once
#include "Arduino.h"
#define MSBFIRST 1
#define SPI_MODE0 0
struct SPISettings{SPISettings(uint32_t,int,int){}};
extern int SDANTWORT; /* was die Karte auf CMD0 sagt */ struct SPIClass{int n=0;void begin(int,int,int,int){} void beginTransaction(SPISettings){n=0;} void endTransaction(){} uint8_t transfer(uint8_t){NOW+=40;return ++n>19?SDANTWORT:0xFF;}}; extern SPIClass SPI;
