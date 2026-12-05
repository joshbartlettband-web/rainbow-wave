/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: the pedalboard. Six pedals on the top row of buttons, each with two flavours: a tap turns on the
 * first, the next tap the second, the next turns it off. All six can be on at once. The whole sound goes through
 * them in a pedalboard's order: drive, lo-fi, wobble, modulation, echo, reverb. Inspired by Album 01's effects. */
#pragma once
#include <stdint.h>

enum { FX_ECHO, FX_MOD, FX_DRIVE, FX_WOBBLE, FX_VERB, FX_LOFI, FX_SLOTS };

void fx_set(uint32_t slot, uint32_t flavour);   /* main loop: 0 off, 1 the first flavour, 2 the second */
uint32_t fx_get(uint32_t slot);
void fx_param(uint32_t slot, uint32_t k, float v);   /* main loop: setting k (0..3, the knobs K1..K4) to v, 0..1 (0.5 as made) */
const char *fx_param_name(uint32_t slot, uint32_t flavour, uint32_t k);   /* "TIME", "REPEATS"... */
const char *fx_name(uint32_t slot, uint32_t flavour);   /* what the band shows: "ECHO", "PING PONG"... */
void fx_block(float *l, float *r, uint32_t n);  /* the render: the block, in place (about -1 .. 1) */
void fx_panic(void);                            /* silence every tail */
