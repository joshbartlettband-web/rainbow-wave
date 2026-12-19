/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: the crew, in the order PRESET turns through them (their pictures: crew_art.h, made by
 * tools/crew_art.py from Rainbow mode's own art) */
#pragma once
#include "wt.h"

#define CREW_N 107u                      /* (crew_list.h: CREW_LIST_N) */
#define CREW_OLD 102u                    /* how many there were when settings were first saved (app.c settings_t) */
typedef struct {
    const char *name;
    uint32_t rgb;                        /* the friend's colour, 0xRRGGBB */
    wt_sound_t sound;
} crew_t;
extern const crew_t CREW[CREW_N];
#define CREW_NSHAPES 6u                  /* the recipes' shapes and spectra by number (a pack's sounds: pack.c) */
#define CREW_NSPECS 7u
extern float (*const CREW_SHAPES[CREW_NSHAPES])(float x, float t, const float *p);
extern float (*const CREW_SPECS[CREW_NSPECS])(uint32_t h, float t, const float *p);
