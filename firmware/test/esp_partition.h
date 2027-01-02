#pragma once
#include "Arduino.h"
typedef int esp_err_t;
#define ESP_OK 0
enum{ESP_PARTITION_TYPE_DATA=1,ESP_PARTITION_SUBTYPE_DATA_SPIFFS=0x82};
struct esp_partition_t{uint32_t address,size;};
extern std::vector<uint8_t> FL; extern esp_partition_t PART; extern long SCHLECHT; extern double LOESCHZEIT; extern double STROMWEG; struct Stromausfall{};
void hostStrom();
inline const esp_partition_t*esp_partition_find_first(int,int,const char*){return &PART;}
inline esp_err_t esp_partition_read(const esp_partition_t*p,size_t o,void*d,size_t n){if(o+n>p->size)return 1;memcpy(d,&FL[o],n);NOW+=n*0.12;return 0;}
inline esp_err_t esp_partition_write(const esp_partition_t*p,size_t o,const void*d,size_t n){hostHaengt(1); if(o+n>p->size)return 1;const uint8_t*b=(const uint8_t*)d;for(size_t i=0;i<n;i++){ if((FL[o+i]&b[i])!=b[i])SCHLECHT++; FL[o+i]&=b[i]; if(i%4==3&&NOW>STROMWEG)hostStrom(); } NOW+=(n+255)/256*(700+rand()%1500);return 0;}
inline esp_err_t esp_partition_erase_range(const esp_partition_t*p,size_t o,size_t n){if(o%4096||n%4096||o+n>p->size)return 1; for(size_t k=0;k<n;){ size_t m=((p->address+o+k)%65536==0&&n-k>=65536)?65536:4096; memset(&FL[o+k],0xFF,m); double z=m==4096?45000:180000; NOW+=z; LOESCHZEIT+=z; k+=m; if(NOW>STROMWEG)hostStrom(); } return 0;}
