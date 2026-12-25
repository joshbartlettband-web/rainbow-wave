/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: the wavetable engine. Each friend is a table of WT_FRAMES single-cycle waves that a voice glides
 * through (its SHAPE). Every table is built band-limited at WT_MIPS widths, so a high note never aliases. On top of
 * the table, four voice pedals (the bottom row of buttons, wt_vset): WARP, UNISON, GLIDE and FILTER; and a sub
 * oscillator (ALGORITHM, wt_sub). */
#pragma once
#include <stdint.h>

#define WT_LEN 256u                      /* samples per wave */
#define WT_FRAMES 16u                    /* waves per table */
#define WT_MIPS 5u                       /* the same table with 64, 32, 16, 8 and 4 harmonics */
#define WT_HARM 64u
#define WT_VOICES 8u                     /* four on each core */

/* a friend's sound: a wave shape or a spectrum, moved by t (0 the first wave, 1 the last), and how it plays */
typedef struct {
    float (*shape)(float x, float t, const float *p);    /* one cycle, x in [0, 1): -1 .. 1 (or 0: spec) */
    float (*spec)(uint32_t h, float t, const float *p);  /* harmonic h's level (1 = the fundamental), sine phase */
    float attack, decay, sustain, release;   /* seconds, seconds, 0..1, seconds */
    float shape0;                        /* where a note starts in the table, 0..1 */
    float sweep;                         /* how far the envelope moves it (+ or -) */
    float wiggle_hz, wiggle;             /* a slow wobble through the table */
    int8_t octave;                       /* the friend's register */
    const float *p;                      /* the recipe's numbers, for shape or spec (crew.c), or 0 */
    uint8_t engine;                      /* WE_*: what plays it (the table is still built: the screen draws it) */
    float e1, e2;                        /* the engine's two numbers (WE_FM: ratio, index; WE_CHIP: steps a second,
                                            chord; WE_AIR: how much breath, how tight at the start) */
} wt_sound_t;
/* the engines beside the table: two-operator FM (bells and chimes, their partials out of tune with the note as real
 * bells' are), CHIP (the table played as a fast arpeggio, as old game machines did chords), AIR (breath: noise
 * through a band pass at the note, tighter or wider with the place in the table, over a little of the table) */
enum { WE_TABLE, WE_FM, WE_CHIP, WE_AIR, WE_SAY };   /* WE_SAY: the table is a word (crew.c's g_say): each note
                                            runs through it once, at the word's own pace (SAY_SECONDS) */
float wt_say_seconds(const wt_sound_t *s);   /* (crew.c) how long a speaking friend's word takes */
void wt_engine(int on);                  /* main loop: the friend's engine on (its own table), or the table alone */

/* the table a friend plays: its own, a vowel's (a e i o u along the table), or its picture's (each row a wave) */
enum { WT_OWN, WT_VOWELS, WT_PICTURE, WT_TABLES };

void wt_init(void);
void wt_build(const wt_sound_t *s);      /* main loop: the table for a friend (notes stop meanwhile) */
void wt_table(uint32_t kind, const uint8_t *lum);   /* main loop, before wt_build: which table; lum the picture, 48 rows
                                                       of 48 (0 see-through, 1..255 dark to light) */
const int16_t *wt_frame(uint32_t f);     /* main loop: wave f of the table at its widest (for the screen) */
const char *wt_wave_name(uint32_t f);    /* wave f's name, a word for how it sounds: "HOLLOW", "BRASSY", "EE"... */
int wt_ready(void);

/* the player's hands on it (main loop): SHAPE, SWOOSH, WIGGLE, RING; each 0..1, 0.5 the friend's own */
void wt_knobs(float shape, float swoosh, float wiggle, float ring);
void wt_sub(float level);                /* the sub oscillator, an octave down: 0 off .. 1 */
void wt_bend(float semis);               /* every note bent up or down (MIDI pitch bend; any core) */

/* the buddy: a second table under the friend's (another friend's own), one copy of it. Main loop: wt_buddy_build
   after wt_build; wt_buddy any time: level 0 (off) .. 1, octave -2 .. 2, cents of detune, how it moves through its
   table (WB_*), the pace of WB_OWN (0..1: 1/32 Hz .. 2.8 Hz) and the place it moves round or stays (0..1) */
enum { WB_TOGETHER, WB_OWN, WB_OPPOSITE, WB_STILL, WB_N };
void wt_buddy_build(const wt_sound_t *s);
void wt_buddy_hush(int on);              /* fade it out (about 25 ms), or let it back in: build another once it's quiet */
int wt_buddy_quiet(void);
void wt_buddy(float level, int32_t octave, float cents, uint32_t moves, float pace, float place);

/* the games' beat (CHORDS' LOFI): slow, swung, a bass on each bar's root, four bars round. Main loop */
void wt_beat(int on, float bpm);
void wt_beat_roots(const uint8_t *pc);   /* four pitch classes, a bar each */
float wt_beat_pos(void);                 /* beats since it started; -1 off */
void wt_beat_style(uint32_t s);           /* the groove: 0 LOFI (CHORDS'), then BOOM BAP, TRAP, HOUSE... */
uint32_t wt_grooves(void);
const char *wt_groove_name(uint32_t s);
float wt_groove_bpm(uint32_t s);
void wt_beat_top(void);                  /* the render only (LOOP): the bar again from its start, now */
void wt_click(float accent);             /* main loop: a count-in's click (0..1 how strong) */
void wt_drum(uint32_t which, float accent);   /* the render only: 0 kick, 1 snare, 2 hat, 3 click, 4 clap, 5 open hat */

/* the voice pedals: like the pedalboard's (fx.h), each a first and a second flavour, four settings 0..1 (0.5 as made) */
enum { WV_WARP, WV_UNISON, WV_GLIDE, WV_FILTER, WV_N };
void wt_vset(uint32_t which, uint32_t flavour);   /* 0 off, 1, 2 */
uint32_t wt_vget(uint32_t which);
void wt_vparam(uint32_t which, uint32_t k, float v);
const char *wt_vname(uint32_t which, uint32_t flavour);
const char *wt_vparam_name(uint32_t which, uint32_t flavour, uint32_t k);

/* notes, queued and taken at the start of each block: from the main loop, and from the render (MIDI in) */
void wt_note_on(int32_t note, uint32_t vel);
void wt_note_off(int32_t note);
void wt_all_off(void);
void wt_midi_on(int32_t note, uint32_t vel);
void wt_midi_off(int32_t note);
void wt_panic(void);

/* the sequences: a riff a friend plays while a key is held, in step with the beat (the friends' own: sequences.h). Its
 * steps are sixteenths: '0' the key, '1'..'9' white keys up, 'a'..'g' down, '-' the note held on, '.' a rest */
typedef struct {
    const char *name;
    uint8_t bpm, gate, n;                /* on its own (no beat, no loop); how much of a step sounds, in hundredths; steps */
    const char *step;
} wt_seq_t;
void wt_seq(const wt_seq_t *s);          /* main loop: the friend's, 0 none */
void wt_seq_on(int32_t note, uint32_t vel);   /* main loop: a key that plays it (wt_note_off lets go); none: a plain note */
void wt_midi_seq_on(int32_t note, uint32_t vel);   /* the same from the render (LOOP's notes) */
void wt_seq_sync(uint32_t at, uint32_t step, uint32_t n);   /* the render, before wt_begin: this block starts `at` samples
                                            into a loop of n sixteenths, each `step` long (LOOP): the time to keep instead
                                            of the beat's */

/* the render: begin, the two halves (any core each), then the mix into the output */
void wt_begin(uint32_t n);
void wt_voices_a(void);                  /* voices 0..3 */
void wt_voices_b(void);                  /* voices 4..7 */
void wt_drop_b(void);                    /* the second half lost: silence it for this block */
void wt_end(int32_t *lr, uint32_t n, float gain);

/* for the screen and the lights */
uint32_t wt_sounding(void);              /* bit v: voice v sounds */
float wt_pos(void);                      /* the newest voice's place in the table, 0..1 (-1: none) */
int32_t wt_newest(void);                 /* the note begun last, while it is held (not let go); -1 none */
int32_t wt_voice_note(uint32_t v);       /* -1: free */
float wt_level(void);                    /* the output's level, 0..1, smoothed */
