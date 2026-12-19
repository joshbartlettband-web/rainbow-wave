/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: the app's half of the contract with fm1-base (its template's app.h, MPL-2.0, by Charles Vestal) */
#pragma once
#include <stdint.h>
#include "plat.h"

#define APP_NAME "RAINBOW WAVE"
#define APP_SPLASH_RGB RGB(150, 88, 226)
#define APP_BLOCK 256u                   /* frames per audio block: 5.8 ms at 44.1 kHz */
#define APP_CANVAS_PX (240u * 56u)       /* the screen in strips of 56 rows */
#define APP_TOUCH                        /* velocity from the keys (lib/touch.h) */
#define APP_SPLASH                       /* the boot screen: the title (app.c) */
void app_splash(void);

/* the store: the settings and the panel calibration (the platform's), and their flash offsets */
enum { OBJ_SETTINGS, OBJ_PANEL, OBJ_BLE, OBJ_NOBJ };
#define APP_STORE_MAP {0xFC000u, 0xDC000u, 0xDE000u}
#define APP_FILE_OBJS {{OBJ_SETTINGS, PLAT_FK_SETTINGS, PLAT_FF_READ | PLAT_FF_WRITE, "settings"}}
int app_file_busy(void);
void app_file_changed(uint32_t obj);
/* the app's own file: "pack", an expansion pack (pack.c) */
#define APP_FILES
int app_file(uint32_t i, plat_file_info_t *f);
int app_file_read(uint32_t i, uint32_t off, uint8_t *dst, uint32_t n);
int app_file_begin(uint32_t i, uint32_t size);
int app_file_write(uint32_t i, uint32_t off, const uint8_t *src, uint32_t n);
int app_file_commit(uint32_t i, uint32_t size, uint32_t crc);
int app_file_delete(uint32_t i);

/* the companion page's settings (docs/COMPANION.md in fm1-base): the friend's buddy, and the sound's and the screen's
   settings that hide behind HOME on the FM-1 */
#define APP_PARAMS
#define APP_PARAM_MAX 16
int app_param(uint32_t i, plat_param_t *p);
const char *app_param_group(uint32_t g);
int32_t app_param_get(uint32_t i);
int32_t app_param_set(uint32_t i, int32_t v);

void app_init(void);
void app_render(int32_t *lr, uint32_t n, uint32_t master_q12);
void app_panic(void);
void app_ui_init(void);
void app_frame(void);
void app_input_only(void);
void app_say(const char *a, const char *b);

#define APP_HOST_EXPECT
int app_expect(const char *what, int *got);
