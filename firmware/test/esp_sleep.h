#pragma once
#include <driver/gpio.h>
enum esp_sleep_wakeup_cause_t{ESP_SLEEP_WAKEUP_UNDEFINED,ESP_SLEEP_WAKEUP_EXT0=2};
inline esp_sleep_wakeup_cause_t esp_sleep_get_wakeup_cause(){return getenv("GEWECKT")?ESP_SLEEP_WAKEUP_EXT0:ESP_SLEEP_WAKEUP_UNDEFINED;}
extern int WECKPIN; void hostStrom();
inline int esp_sleep_enable_ext0_wakeup(gpio_num_t p,int){WECKPIN=p;return 0;}
inline void esp_deep_sleep_start(){printf("SCHLAF bei %.1f s, weckt GPIO %d, Sensorstrom %d %d, LED %d\n",NOW/1e6,WECKPIN,PIN[4],PIN[9],PIN[HOSTLED]==HOSTLEDAN);hostStrom();}
