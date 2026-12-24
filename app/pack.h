/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: expansion packs, more friends added from the installer page (pack.c; tools/make_pack.py writes them),
 * and every friend's parts, the built-in ones' and a pack's alike */
#pragma once
#include <stdint.h>
#include "crew.h"

#define PACK_MAX 8u                      /* the most friends a pack has */
#define PACK_LO 0xEC000u                 /* where a pack sits: sixteen sectors of XDATA1 (plat.h), read in place */
#define PACK_SECTORS 16u
#define PACK_ROOM (PACK_SECTORS * 0x1000u)

uint32_t crew_count(void);               /* the built-in friends and the pack's */
const crew_t *crew_at(uint32_t f);
const uint8_t *crew_pix(uint32_t f);     /* its picture: 48 x 48, two pixels a byte (crew_art.h's way) */
const uint16_t *crew_pal(uint32_t f);    /* and its 16 colours */
const char *crew_wave_name(uint32_t f, uint32_t w);   /* its waves' names, 16 */
const uint8_t *crew_buddy_pick(uint32_t f);   /* its buddy as first picked (buddies.h's 7 numbers) */
const wt_seq_t *crew_seq(uint32_t f);    /* the riff it plays while a key is held (sequences.h), 0 none */
uint32_t pack_friends(void);             /* how many the pack adds (0: none) */
const char *pack_name(void);             /* its name ("" none) */

/* a friend's sculpt (screen.c): its packed slices, palette, unit and its four face patches (fx[j] .. fx[j + 1]) */
typedef struct {
    const uint8_t *data;
    const uint16_t *pal;
    float unit;
    const uint8_t *fx[5];
} sculpt_src_t;
int pack_sculpt(uint32_t f, sculpt_src_t *s);   /* a pack friend's (pack.c): 0 = it has one */
