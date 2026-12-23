#pragma once
#include "Arduino.h"
#define MSBFIRST 1
#define SPI_MODE0 0
struct SPISettings{SPISettings(uint32_t,int,int){}};
extern int SPIMISO; extern int SDANTWORT; /* was die Karte auf CMD0 sagt */ struct SPIClass{int n=0;bool an=false; void begin(int sck,int miso,int mosi,int){if(an)return;an=true;SPIMISO=miso;SPIPIN[sck]=SPIPIN[miso]=SPIPIN[mosi]=true;} static bool verbunden(){return SPIMISO>=0&&SPIPIN[SPIMISO];} void beginTransaction(SPISettings){n=0;} void endTransaction(){} uint8_t transfer(uint8_t){NOW+=40;if(!verbunden())return 0;return ++n>19?SDANTWORT:0xFF;}}; extern SPIClass SPI;
