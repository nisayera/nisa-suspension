#pragma once
void hostStrom();
inline void esp_restart(){printf("NEUSTART selbst bei %.1f s\n",NOW/1e6);hostStrom();for(;;)delay(1000);}
enum esp_reset_reason_t{ESP_RST_POWERON=1,ESP_RST_SW=3,ESP_RST_PANIC=4,ESP_RST_INT_WDT,ESP_RST_TASK_WDT,ESP_RST_WDT,ESP_RST_BROWNOUT=9};
inline esp_reset_reason_t esp_reset_reason(){const char*e=getenv("RESET");return (esp_reset_reason_t)(e?atoi(e):1);}
