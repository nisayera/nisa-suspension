#pragma once
#include <driver/gpio.h>
#include <set>
inline std::set<int> ABGETRENNT, GEHALTEN, FREIGEGEBEN;   // rtc_gpio_isolate() trennt den Pin und hält ihn so fest, auch über das Aufwachen hinaus
enum rtc_gpio_mode_t{RTC_GPIO_MODE_INPUT_ONLY}; inline int rtc_gpio_set_direction(gpio_num_t,rtc_gpio_mode_t){return 0;}
inline int rtc_gpio_init(gpio_num_t){return 0;} inline int rtc_gpio_deinit(gpio_num_t){return 0;} inline int rtc_gpio_pullup_en(gpio_num_t){return 0;} inline int rtc_gpio_pulldown_dis(gpio_num_t){return 0;}
inline int rtc_gpio_isolate(gpio_num_t p){ABGETRENNT.insert(p);GEHALTEN.insert(p);return 0;}
inline int rtc_gpio_hold_dis(gpio_num_t p){FREIGEGEBEN.insert(p);GEHALTEN.erase(p);return 0;}
