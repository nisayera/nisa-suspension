#pragma once
enum gpio_num_t{GPIO_NUM_0};
enum gpio_drive_cap_t{GPIO_DRIVE_CAP_3=3};
inline int gpio_pullup_en(gpio_num_t p){PIN[p]=1;return 0;}
inline int gpio_pulldown_en(gpio_num_t){PDADC=true;return 0;}
inline int gpio_pulldown_dis(gpio_num_t){PDADC=false;return 0;}
inline int gpio_set_drive_capability(gpio_num_t,gpio_drive_cap_t){return 0;}
