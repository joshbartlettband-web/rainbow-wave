/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: the screen's landscape and the friend in it (screen.c), built for speed */
#pragma once
#include <stdint.h>

#define BG_N 8u                          /* the colours (HOME + KNOB 1) */
#define FILL_N 5u                        /* the fills (HOME + KNOB 2) */

typedef struct {                         /* what the screen needs from the app, once a frame */
    uint32_t friend;                     /* the crew's index (PRESET) */
    uint32_t bg, fill;                   /* the colours, the fill (HOME + KNOB 1, 2) */
    float base_pos;                      /* where in the table a note starts (KNOB 1), 0..1 */
    float flow;                          /* the landscape's drift */
    int32_t buddy;                       /* the buddy going round the friend: the crew's index, -1 none */
    float buddy_level;                   /* how much of it is heard, 0..1: the louder the bigger */
    float buddy_rate;                    /* times round a second */
    float spin;                          /* turns on top of the friend's own (coming out of the title) */
} screen_in_t;

void screen_geom(const screen_in_t *in, float pos);   /* this frame's lines (pos: the newest voice's place, -1: none) */
void screen_strip(uint16_t *px, int32_t y0, int32_t h);   /* rows y0 .. y0 + h - 1 of it, into px (turned for the canvas) */
uint32_t screen_mouth(void);             /* the friend's mouth now: 0 shut, 1 a little open, 2 wide */
int screen_buddy(void);                  /* the buddy going round the friend: the crew's index, -1 none */
void screen_forget(void);                /* the friend's sculpt unpacked again (a pack written or gone) */
int screen_head(int32_t *x, int32_t *y);   /* where the friend's head is on the screen (0: no friend) */
int screen_has_mouth(void);              /* 1: a mouth that sings; 0: notes rise from its head instead */
