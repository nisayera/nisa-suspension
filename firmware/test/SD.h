#pragma once
#include "SPI.h"
#include "Arduino.h"
#define FILE_WRITE "w"
#define FILE_READ "r"
enum{CARD_NONE,CARD_MMC,CARD_SD,CARD_SDHC};
extern std::map<std::string,std::vector<uint8_t>> SDF; extern bool SDDA;
struct File{std::string n;bool ok=false,dir=false;std::vector<std::string>l;size_t i=0; operator bool()const{return ok;} size_t write(const uint8_t*b,size_t k){auto&v=SDF[n];v.insert(v.end(),b,b+k);NOW+=300;return k;} void flush(){} void close(){ok=false;} const char*name(){return n.c_str();} size_t size(){return SDF[n].size();} bool isDirectory(){return dir;} File openNextFile(){File f;if(i<l.size()){f.n=l[i++];f.ok=true;}return f;}};
extern bool STROMSCHWACH; struct SDFS{bool begin(int cs,struct SPIClass&sp,uint32_t){NOW+=200000;if(getenv("SDZIEHT"))STROMSCHWACH=true;return SDDA&&cs==KARTE.cs&&sp.passt();} void end(){} int cardType(){return SDDA?CARD_SDHC:CARD_NONE;} uint64_t cardSize(){return 1ull<<33;} uint64_t totalBytes(){return 1ull<<33;} uint64_t usedBytes(){return 0;} bool exists(const String&n){return SDF.count(n.s);} bool remove(const String&n){return SDF.erase(n.s);} File open(const String&n,const char*m="r"){File f;if(n.s=="/"){f.dir=f.ok=true;for(auto&e:SDF)f.l.push_back(e.first);return f;}f.n=n.s;f.ok=m[0]=='w'||SDF.count(n.s);if(m[0]=='w')SDF[n.s].clear();return f;}};
extern SDFS SD;
