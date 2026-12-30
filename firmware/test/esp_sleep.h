#pragma once
#include <driver/gpio.h>
extern int WECKPIN; void hostStrom();
inline int esp_sleep_enable_ext0_wakeup(gpio_num_t p,int){WECKPIN=p;return 0;}
inline void esp_deep_sleep_start(){printf("SCHLAF bei %.1f s, weckt GPIO %d, Sensorstrom %d %d, LED %d\n",NOW/1e6,WECKPIN,PIN[4],PIN[9],PIN[HOSTLED]==HOSTLEDAN);hostStrom();}
