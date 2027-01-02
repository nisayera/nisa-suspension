#pragma once
struct esp_task_wdt_config_t{uint32_t timeout_ms,idle_core_mask;bool trigger_panic;};
extern double WDTAB,WDTZEIT;   // letzte Meldung des Messtakts, Grenze
inline int esp_task_wdt_reconfigure(const esp_task_wdt_config_t*c){WDTZEIT=c->timeout_ms*1000.0;return 0;}
inline int esp_task_wdt_init(const esp_task_wdt_config_t*){return 0;}
inline int esp_task_wdt_add(void*){WDTAB=NOW;return 0;}
inline int esp_task_wdt_reset(){WDTAB=NOW;return 0;}
