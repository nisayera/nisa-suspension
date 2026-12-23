#pragma once
#include "Arduino.h"
#define MSBFIRST 1
#define SPI_MODE0 0
struct SPISettings{SPISettings(uint32_t,int,int){}};
extern int SPIMISO; struct SPIClass{int n=0,s=-1,o=-1;bool an=false; void begin(int sck,int miso,int mosi,int){if(an)return;an=true;s=sck;o=mosi;SPIMISO=miso;SPIPIN[sck]=SPIPIN[miso]=SPIPIN[mosi]=true;}
  bool verbunden(){return SPIMISO>=0&&SPIPIN[SPIMISO];} bool passt(){return verbunden()&&KARTE.da&&SPIMISO==KARTE.miso&&s==KARTE.sck&&o==KARTE.mosi;}
  void beginTransaction(SPISettings){n=0;} void endTransaction(){} uint8_t transfer(uint8_t){NOW+=40;if(!verbunden())return 0;return ++n>19&&passt()?KARTE.antwort:0xFF;}}; extern SPIClass SPI;
