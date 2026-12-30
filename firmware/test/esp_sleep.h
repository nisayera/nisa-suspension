#pragma once
#include <driver/rtc_io.h>
extern int WECKPIN; void hostStrom();
enum esp_sleep_ext1_wakeup_mode_t{ESP_EXT1_WAKEUP_ANY_LOW=0,ESP_EXT1_WAKEUP_ANY_HIGH=1};
inline int esp_sleep_enable_ext1_wakeup_io(uint64_t m,esp_sleep_ext1_wakeup_mode_t l){WECKPIN=(m==0||l!=ESP_EXT1_WAKEUP_ANY_LOW)?-2:__builtin_ctzll(m);return 0;}
inline void esp_deep_sleep_start(){printf("SCHLAF bei %.1f s, weckt GPIO %d, Sensorstrom %d %d, LED %d, abgetrennt",NOW/1e6,WECKPIN,PIN[4],PIN[9],PIN[HOSTLED]==HOSTLEDAN);for(int p:ABGETRENNT)printf(" %d%s",p,FREIGEGEBEN.count(p)?"":"!");printf("\n");hostStrom();}
