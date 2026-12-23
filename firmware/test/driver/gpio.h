#pragma once
enum gpio_num_t{GPIO_NUM_19=19};
inline int gpio_pullup_en(gpio_num_t p){PIN[p]=1;return 0;}
