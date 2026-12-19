/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: the crew's sounds. Each friend is a wavetable: a wave that changes shape from its first frame
 * (t = 0) to its last (t = 1), and how a note moves through it. Some are drawn as a wave, some as a spectrum (the
 * voices: a vowel's formants over the harmonics of a note near G3). */
#include "crew.h"
#include "fastmath.h"
#include "crew_list.h"

#define PI2 6.2831853f

static float saw(float x) { return 1.0f - 2.0f * x; }
static float tri(float x) { return x < 0.5f ? 4.0f * x - 1.0f : 3.0f - 4.0f * x; }
static float sq(float x, float w) { return x < w ? 1.0f : -1.0f; }
static float fold(float v)                  /* a wave folded back on itself past +-1 */
{
    while (v > 1.0f || v < -1.0f)
        v = v > 1.0f ? 2.0f - v : -2.0f - v;
    return v;
}
static float frac(float x) { return x - fm_floorf(x); }

/* a vowel's formants at harmonic h of a note at 196 Hz: f1, f2, f3 (Hz) and how wide */
static float formants(uint32_t h, float f1, float f2, float f3, float bw)
{
    float f = 196.0f * (float)h, a = 0.0f, d;
    d = (f - f1) / bw;
    a += 1.0f / (1.0f + d * d);
    d = (f - f2) / (bw * 1.3f);
    a += 0.6f / (1.0f + d * d);
    d = (f - f3) / (bw * 1.8f);
    a += 0.25f / (1.0f + d * d);
    return a / fm_sqrtf((float)h);
}
static float lerp(float a, float b, float t) { return a + (b - a) * t; }

/* DUCKY: a pulse that narrows, nasal: "quack" */
static float ducky(float x, float t, const float *p) {
    (void)p; return sq(x, lerp(0.5f, 0.1f, t)) * 0.8f + tri(x) * 0.2f; }
/* KITTY: "mee-ow": the vowel ee opening to ow */
static float kitty(uint32_t h, float t, const float *p)
{
    (void)p;
    return formants(h, lerp(300.0f, 700.0f, t), lerp(2300.0f, 1000.0f, t), lerp(3000.0f, 2500.0f, t), 160.0f);
}
/* POM-POM: fluffy: a triangle folding into fuzz */
static float pompom(float x, float t, const float *p) {
    (void)p; return fold(tri(x) * (1.0f + 3.0f * t)); }
/* WOBBLE: a sine folding over and over, wobbly-bright */
static float wobble(float x, float t, const float *p) {
    (void)p; return fold(fm_sin_turns(x) * (1.0f + 4.0f * t)); }
/* STRETCH: a saw synced higher and higher: the swoop */
static float stretch(float x, float t, const float *p) {
    (void)p; return saw(frac(x * (1.0f + 4.0f * t))) * (1.0f - 0.3f * x); }
/* QUEEN BUTTERFLY: glassy, the sparkle moving up the harmonics */
static float queen(uint32_t h, float t, const float *p)
{
    (void)p;
    float c = lerp(3.0f, 14.0f, t), d = ((float)h - c) / 2.5f;
    return (h == 1 ? 0.7f : 0.0f) + ((h & 1u) || h > 8 ? 0.8f / (1.0f + d * d) : 0.2f / (1.0f + d * d));
}
/* PEACOCK: a comb sweeping across the harmonics, a shimmer */
static float peacock(uint32_t h, float t, const float *p)
{
    (void)p;
    return (0.55f + 0.45f * fm_cosf(PI2 * (float)h * lerp(0.04f, 0.3f, t))) / (float)h;
}
/* AXOLOTL: soft, bubbling: a sine gaining its second and third */
static float axolotl(float x, float t, const float *p)
{
    (void)p;
    return fm_sin_turns(x) + 0.5f * t * fm_sin_turns(2.0f * x + 0.25f) + 0.3f * t * t * fm_sin_turns(3.0f * x);
}
/* COOL DUCKY: a saw turning into a square, a lead */
static float coolducky(float x, float t, const float *p) {
    (void)p; return lerp(saw(x), sq(x, 0.5f), t); }
/* UNICORN: a choir, ooh to aah */
static float unicorn(uint32_t h, float t, const float *p)
{
    (void)p;
    return formants(h, lerp(320.0f, 750.0f, t), lerp(800.0f, 1200.0f, t), lerp(2500.0f, 2700.0f, t), 120.0f);
}
/* APRIL: a dog's "woof": oo to uh, the low harmonics strong */
static float april(uint32_t h, float t, const float *p)
{
    (void)p;
    return formants(h, lerp(350.0f, 650.0f, t), lerp(700.0f, 1100.0f, t), 2400.0f, 140.0f) * (h < 4 ? 1.3f : 1.0f);
}
/* FLYTRAP: chomp: a saw ringing against a faster sine, crunchier as it closes */
static float flytrap(float x, float t, const float *p)
{
    (void)p;
    return saw(x) * (1.0f - t) + saw(x) * fm_sin_turns(x * (2.0f + 5.0f * t)) * t * 1.4f;
}
/* NIGHT LIGHT: a soft glow: a sine with an octave and a fifth glowing in */
static float nightlight(uint32_t h, float t, const float *p)
{
    (void)p;
    static const float G[9] = {0, 1.0f, 0.45f, 0.3f, 0.18f, 0.0f, 0.1f, 0.0f, 0.06f};
    return h == 1 ? 1.0f : h < 9 ? G[h] * t : 0.0f;
}
/* BOOMBOX: a bass, a round square opening to a buzzy saw */
static float boombox(uint32_t h, float t, const float *p)
{
    (void)p;
    float soft = fm_expf(-(float)h * lerp(0.45f, 0.08f, t));
    return ((h & 1u) ? 1.0f : t) / (float)h * soft * (h == 1 ? 1.4f : 1.0f);
}

/* ---- the rest of the crew: recipes, each a family of waves whose numbers (p) a friend's preset sets ---- */
static float pw(float h, float e) { return fm_exp2f(-e * fm_log2f(h)); }   /* h to the power -e */
/* saws: brighter or duller (p0 to p1), the even harmonics at p2 (1 a saw, 0 a square's), a resonant peak p3 moving
 * from harmonic p4 to p5 (a filter's squelch) */
static float g_saw(uint32_t h, float t, const float *p)
{
    float c = lerp(p[4], p[5], t), d = ((float)h - c) / 1.5f;
    return ((h & 1u) ? 1.0f : p[2]) / (float)h * fm_expf(-(float)h * lerp(p[0], p[1], t)) + p[3] / (1.0f + d * d) / fm_sqrtf((float)h);
}
/* bells: the fundamental, a partial at harmonic p0 (p1 loud) fading as the table goes on, one at p2 (p3) growing, a
 * soft tail (p4: how fast it falls) */
static float g_bell(uint32_t h, float t, const float *p)
{
    float a = h == 1u ? 1.0f : 0.25f * fm_expf(-(float)h * p[4]) / (float)h;
    if (h == (uint32_t)p[0])
        a += p[1] * (1.0f - 0.6f * t);
    if (h == (uint32_t)p[2])
        a += p[3] * (0.3f + 0.7f * t);
    return a;
}
/* organs: drawbars at harmonics 1, 2, 3, 4, 6, 8, 10, 12 and 16 (p0..p8), the upper ones brighter on the way */
static float g_organ(uint32_t h, float t, const float *p)
{
    static const uint8_t H[9] = {1, 2, 3, 4, 6, 8, 10, 12, 16};
    uint32_t i;
    for (i = 0; i < 9u; i++)
        if (h == H[i])
            return p[i] * (1.0f + t * (float)i * 0.15f);
    return 0.0f;
}
/* voices: a vowel's formants from (p0, p1, p2) to (p3, p4, p5), p6 wide, a breath p7 */
static float g_vowel(uint32_t h, float t, const float *p)
{
    return formants(h, lerp(p[0], p[3], t), lerp(p[1], p[4], t), lerp(p[2], p[5], t), p[6]) + p[7] / (float)h;
}
/* shimmer: a comb across the harmonics, its teeth from p0 to p1 apart, p2 deep, falling as 1 / h^p3 */
static float g_comb(uint32_t h, float t, const float *p)
{
    return (1.0f - p[2] + p[2] * (0.5f + 0.5f * fm_cosf(PI2 * (float)h * lerp(p[0], p[1], t)))) * pw((float)h, p[3]);
}
/* metal: drums, bowls, a whoosh: harmonics chosen at random (seed p0), p1 of them, falling from p2 to p3 */
static float g_metal(uint32_t h, float t, const float *p)
{
    uint32_t x = h * 2654435761u + (uint32_t)p[0] * 97531u;
    float r;
    x ^= x >> 13;
    x *= 0x5BD1E995u;
    x ^= x >> 15;
    r = (float)(x & 1023u) / 1023.0f;
    return (h == 1u || r < p[1] ? 0.3f + r : 0.0f) * fm_expf(-(float)h * lerp(p[2], p[3], t));
}
/* sines: a sine gaining its second (p0) and third (p1) on the way, folded p2 */
static float g_sine(float x, float t, const float *p)
{
    float v = fm_sin_turns(x) + t * p[0] * fm_sin_turns(2.0f * x) + t * p[1] * fm_sin_turns(3.0f * x);
    return p[2] > 0.0f ? fold(v * (1.0f + p[2] * t)) : v * 0.7f;
}
/* pulses: the width from p0 to p1, a triangle mixed in (p2) */
static float g_pulse(float x, float t, const float *p) { return sq(x, lerp(p[0], p[1], t)) * (1.0f - p[2]) + tri(x) * p[2]; }
/* folds: a sine (p2 0) or a triangle (1) folded from p0 to p1 times over */
static float g_fold(float x, float t, const float *p) { return fold((p[2] > 0.5f ? tri(x) : fm_sin_turns(x)) * lerp(p[0], p[1], t)); }
/* syncs: a saw restarted from once to p0 times a cycle, fading across it (p1) */
static float g_sync(float x, float t, const float *p) { return saw(frac(x * lerp(1.0f, p[0], t))) * (1.0f - p[1] * x); }
/* steps: a triangle (p2 0) or a sine (1) in p0 to p1 steps: eight-bit */
static float g_steps(float x, float t, const float *p)
{
    float n = lerp(p[0], p[1], t);
    return fm_floorf((p[2] > 0.5f ? fm_sin_turns(x) : tri(x)) * n + 0.5f) / n;
}
/* hoover: two saws a moving distance apart (p0 to p1 of a cycle) */
static float g_hoover(float x, float t, const float *p) { return 0.6f * (saw(x) + saw(frac(x + lerp(p[0], p[1], t)))); }

/* a preset: its wave (a shape or a spectrum) and numbers, attack, decay, sustain, release (s), where a note starts
 * in the table and how far its envelope moves it, the wiggle (Hz, depth), the octave */
#define SND(sh, sp, P, a, d, s, r, s0, sw, wh, wg, oct) {sh, sp, a, d, s, r, s0, sw, wh, wg, oct, P}
/* the same, on another engine (wt.h: WE_*) with its two numbers; the table is still built, for the screen and for a
 * buddy that borrows it */
#define SNDX(sh, sp, P, a, d, s, r, s0, sw, wh, wg, oct, e, e1, e2) {sh, sp, a, d, s, r, s0, sw, wh, wg, oct, P, e, e1, e2}

/* the speaking friends: a word along the table (speech_words.h, from tools/speech_words.py: Plaits' LPC words, MIT),
 * p[0] which; the note runs through it at the word's pace (WE_SAY, e1 its length) */
#include "speech_words.h"
static float g_say(uint32_t h, float t, const float *p)
{
    uint32_t w = (uint32_t)p[0], f = (uint32_t)(t * 15.0f + 0.5f);
    float a;
    if (h < 1u || h > 64u || w >= SAY_N)
        return 0.0f;
    a = (float)SAY_HARM[w][f > 15u ? 15u : f][h - 1u] * (1.0f / 255.0f);
    return a * a;
}
float wt_say_seconds(const wt_sound_t *s) { return s->p ? SAY_SECONDS[(uint32_t)s->p[0] % SAY_N] : 0.5f; }
/* the chord friends, after Plaits' chord engine but on a table: a wave that is a whole chord. The table's note is three
 * octaves under the key (octave -3), so its 8th harmonic is the key's note and the chord's notes are harmonics of it, in
 * tune exactly (just intonation): 8 the root, 9 the second, 10 the third, 12 the fifth, 14 the blue seventh, 15 the
 * major seventh, 16 the octave, 18 the ninth, 20 the tenth. Each note brings its own overtones, softer up the series
 * (p[0]: how soft). Along the table, from one note to the biggest chord (minor ones can't be made this way: their
 * third isn't a harmonic of the root's) */
static const uint8_t CHORD[10][6] = {{8}, {8, 16}, {8, 12, 16}, {8, 9, 12}, {8, 10, 12}, {8, 12, 20},
                                     {8, 10, 12, 14}, {8, 10, 12, 15}, {8, 10, 12, 18}, {8, 10, 12, 16, 20, 24}};
static float chord_amp(uint32_t c, uint32_t h, float soft)
{
    uint32_t i;
    float a = 0.0f;
    for (i = 0; i < 6u && CHORD[c][i]; i++)
        if (h % CHORD[c][i] == 0u) {     /* this note's overtone h / m */
            float k = (float)(h / CHORD[c][i]);
            a += fm_expf(-soft * fm_logf(k));
        }
    return a;
}
static float g_chord(uint32_t h, float t, const float *p)
{
    float c = t * 9.0f, f;
    uint32_t i = (uint32_t)c;
    if (i >= 9u)
        return chord_amp(9u, h, p[0]);
    f = c - (float)i;
    return chord_amp(i, h, p[0]) * (1.0f - f) + chord_amp(i + 1u, h, p[0]) * f;
}
static const float P_CHORD_GOSPEL[] = {1.1f}, P_CHORD_ORGAN[] = {1.5f};
#define S_CHORD_GOSPEL SND(0, g_chord, P_CHORD_GOSPEL, .005f, .2f, 1.0f, .25f, .45f, .15f, 6.5f, .03f, -3)   /* Green Granny: gospel chords */
#define S_CHORD_ORGAN SND(0, g_chord, P_CHORD_ORGAN, .003f, .1f, 1.0f, .12f, .45f, .2f, 6.0f, .03f, -3)     /* Lion Cub: organ chords */
#define SAY(i) static const float P_SAY_##i[] = {i}
SAY(0); SAY(1); SAY(2); SAY(3); SAY(4); SAY(5); SAY(6); SAY(7); SAY(8); SAY(9);
/* each: a quick start, held while the key is, a short release; the word at its own pace (SWOOSH: faster or slower) */
#define SAYS(i, oct) SNDX(0, g_say, P_SAY_##i, .01f, .2f, .9f, .15f, 0.0f, 0.0f, 0.0f, 0.0f, oct, WE_SAY, 0.0f, 0.0f)
#define S_SAY_RED SAYS(0, 0)        /* Ladybug: "red" */
#define S_SAY_ORANGE SAYS(1, 0)     /* Fox: "orange" */
#define S_SAY_YELLOW SAYS(2, 0)     /* Chick: "yellow" */
#define S_SAY_GREEN SAYS(3, -1)     /* Frog: "green", down low */
#define S_SAY_BLUE SAYS(4, -1)      /* Whale: "blue", deep */
#define S_SAY_INDIGO SAYS(5, 0)     /* Rainbow: "indigo" */
#define S_SAY_VIOLET SAYS(6, 0)     /* Princess Ducky: "violet" */
#define S_SAY_B SAYS(7, 0)          /* Bee: "b" */
#define S_SAY_EIGHT SAYS(8, 0)      /* Octopus: "eight", for its arms */
#define S_SAY_FIVE SAYS(9, 0)       /* Starfish: "five", for its arms */
static const float P_FLUTE[] = {0.25f, 0.1f, 0.0f};
#define S_FLUTE SND(g_sine, 0, P_FLUTE, .06f, .3f, .8f, .3f, .2f, .4f, 5.0f, .03f, 0)   /* a soft flute */
static const float P_MARIMBA[] = {4, 0.5f, 10, 0.2f, 0.6f};
#define S_MARIMBA SND(0, g_bell, P_MARIMBA, .002f, .4f, 0.0f, .3f, .8f, -.8f, 0.0f, 0.0f, 0)   /* wood, struck */
static const float P_WOWBASS[] = {1.0f, 3.5f, 0.0f};
#define S_WOWBASS SND(g_fold, 0, P_WOWBASS, .01f, .5f, .6f, .2f, 0.0f, .8f, 3.0f, .2f, -1)   /* a bass that says wow */
static const float P_SQUISH[] = {0.5f, 0.2f, 0.2f};
#define S_SQUISH SND(g_pulse, 0, P_SQUISH, .002f, .25f, .3f, .2f, .7f, -.7f, 6.0f, .05f, 0)   /* a squishy pluck */
static const float P_PULSELEAD[] = {0.35f, 0.12f, 0.0f};
#define S_PULSELEAD SND(g_pulse, 0, P_PULSELEAD, .01f, .3f, .7f, .2f, .3f, .3f, 5.0f, .03f, 0)   /* a pulse lead */
static const float P_VOXLEAD[] = {700, 1100, 2600, 300, 2200, 3000, 140, 0.0f};
#define S_VOXLEAD SND(0, g_vowel, P_VOXLEAD, .02f, .3f, .8f, .25f, .2f, .5f, 5.0f, .05f, 0)   /* a voice: aah to ee */
static const float P_FULLORGAN[] = {1, .8f, .6f, .7f, .3f, .5f, .2f, .2f, .3f};
#define S_FULLORGAN SND(0, g_organ, P_FULLORGAN, .005f, .1f, 1.0f, .1f, .3f, .2f, 6.0f, .02f, 0)   /* an organ, all out */
static const float P_DRUMKIT[] = {11, .35f, .02f, .3f};
#define S_DRUMKIT SND(0, g_metal, P_DRUMKIT, .001f, .15f, 0.0f, .15f, .1f, .5f, 0.0f, 0.0f, 0)   /* a drum hit */
static const float P_CHOIR[] = {320, 800, 2500, 750, 1200, 2700, 120, 0.0f};
#define S_CHOIR SND(0, g_vowel, P_CHOIR, .25f, .5f, .8f, .6f, .1f, .5f, 5.0f, .05f, 0)   /* a choir: ooh to aah */
static const float P_SYNCLEAD[] = {5.0f, 0.3f};
#define S_SYNCLEAD SND(g_sync, 0, P_SYNCLEAD, .01f, .4f, .7f, .25f, 0.0f, .8f, 5.0f, .03f, 0)   /* a sync lead, tearing */
static const float P_BELL[] = {5, .6f, 9, .4f, .8f};
#define S_BELL SNDX(0, g_bell, P_BELL, .001f, .9f, 0.0f, .8f, .8f, -.8f, 0.0f, 0.0f, 1, WE_FM, 3.5f, -5.0f)   /* a bell: FM, its partials out of tune, bright at the strike */
#define S_CHIME SNDX(0, g_bell, P_BELL, .001f, .9f, 0.0f, .8f, .8f, -.8f, 0.0f, 0.0f, 1, WE_FM, 1.4142f, -3.5f)   /* a chime: FM at the square root of two, a gong's shimmer */
static const float P_WAVEBASS[] = {.4f, .1f, .3f, .5f, 3, 10};
#define S_WAVEBASS SND(0, g_saw, P_WAVEBASS, .005f, .3f, .5f, .15f, 0.0f, .7f, 0.0f, 0.0f, -1)   /* a round bass, opening */
static const float P_8BIT[] = {3, 8, 0};
#define S_8BIT SNDX(g_steps, 0, P_8BIT, .001f, .2f, .6f, .1f, 0.0f, .5f, 0.0f, 0.0f, 0, WE_CHIP, 28.0f, 0.0f)   /* eight-bit: CHIP, a major chord up and round */
static const float P_CLOUDPAD[] = {.03f, .25f, .5f, 1.0f};
#define S_CLOUDPAD SND(0, g_comb, P_CLOUDPAD, .4f, .8f, .8f, 1.0f, .2f, .5f, .3f, .2f, 0)   /* a cloud of a pad */
static const float P_CHIPCHOIR[] = {650, 1100, 2500, 400, 1900, 2600, 100, 0.0f};
#define S_CHIPCHOIR SND(0, g_vowel, P_CHIPCHOIR, .02f, .3f, .8f, .3f, .2f, .4f, 6.0f, .04f, 1)   /* a little choir */
static const float P_STEPLEAD[] = {4, 16, 1};
#define S_STEPLEAD SND(g_steps, 0, P_STEPLEAD, .01f, .3f, .7f, .2f, 0.0f, .6f, 5.0f, .03f, 0)   /* a stepped lead */
static const float P_SINEKEY[] = {.4f, .2f, 0.0f};
#define S_SINEKEY SND(g_sine, 0, P_SINEKEY, .003f, .4f, .4f, .3f, 0.0f, .6f, 0.0f, 0.0f, 0)   /* a sine, struck */
static const float P_GLITCH[] = {2, 24, 0};
#define S_GLITCH SND(g_steps, 0, P_GLITCH, .005f, .3f, .6f, .2f, .2f, .3f, 9.0f, .5f, 0)   /* a glitch */
static const float P_PLUCK[] = {.05f, .5f, .6f, 0.0f, 4, 4};
#define S_PLUCK SND(0, g_saw, P_PLUCK, .002f, .35f, 0.0f, .25f, .6f, -.6f, 0.0f, 0.0f, 0)   /* a pluck */
static const float P_PAD[] = {.35f, .15f, .7f, .2f, 2, 6};
#define S_PAD SND(0, g_saw, P_PAD, .35f, .7f, .8f, .9f, .2f, .5f, .25f, .15f, 0)   /* a pad */
static const float P_WAVELEAD[] = {1.2f, 2.5f, 1.0f};
#define S_WAVELEAD SND(g_fold, 0, P_WAVELEAD, .01f, .3f, .7f, .2f, .1f, .5f, 5.0f, .04f, 0)   /* a folded lead */
static const float P_WHISPER[] = {300, 600, 2300, 350, 700, 2400, 220, .25f};
#define S_WHISPER SNDX(0, g_vowel, P_WHISPER, .2f, .5f, .7f, .6f, .2f, .3f, 4.0f, .06f, 0, WE_AIR, 0.6f, 30.0f)   /* a whisper: hoo, AIR */
static const float P_BUZZ[] = {.02f, .05f, 1.0f, .6f, 6, 14};
#define S_BUZZ SND(0, g_saw, P_BUZZ, .01f, .2f, .8f, .1f, .2f, .5f, 12.0f, .08f, 0)   /* a buzz */
static const float P_BELLTREE[] = {7, .7f, 13, .5f, .5f};
#define S_BELLTREE SNDX(0, g_bell, P_BELLTREE, .001f, .6f, 0.0f, .6f, .9f, -.9f, 0.0f, 0.0f, 1, WE_FM, 2.76f, -4.0f)   /* a bell tree: FM */
static const float P_ACID[] = {.25f, .02f, 1.0f, 1.4f, 2, 12};
#define S_ACID SND(0, g_saw, P_ACID, .002f, .25f, .3f, .1f, 0.0f, .9f, 0.0f, 0.0f, -1)   /* acid: a squelch */
static const float P_FROZEN[] = {.08f, .35f, .7f, .5f};
#define S_FROZEN SND(0, g_comb, P_FROZEN, .6f, 1.0f, .8f, 1.2f, .2f, .4f, .2f, .25f, 0)   /* frozen */
static const float P_FMPLUCK[] = {3, .8f, 7, .4f, .3f};
#define S_FMPLUCK SNDX(0, g_bell, P_FMPLUCK, .001f, .35f, 0.0f, .3f, .8f, -.8f, 0.0f, 0.0f, 0, WE_FM, 1.0f, -5.0f)   /* a bright pluck: FM */
static const float P_HANDDRUM[] = {5, .2f, .3f, .1f};
#define S_HANDDRUM SND(0, g_metal, P_HANDDRUM, .001f, .2f, 0.0f, .2f, .2f, .6f, 0.0f, 0.0f, -1)   /* a hand drum */
static const float P_RINGBELL[] = {7, .8f, 11, .6f, .2f};
#define S_RINGBELL SND(0, g_bell, P_RINGBELL, .001f, .7f, .1f, .7f, .7f, -.6f, 0.0f, 0.0f, 1)   /* a ringing bell */
static const float P_JAZZPERC[] = {4, .7f, 9, .3f, .5f};
#define S_JAZZPERC SND(0, g_bell, P_JAZZPERC, .001f, .3f, 0.0f, .3f, .7f, -.7f, 0.0f, 0.0f, 0)   /* a little vibraphone */
static const float P_ARCADE[] = {2, 6, 0};
#define S_ARCADE SNDX(g_steps, 0, P_ARCADE, .001f, .3f, .3f, .2f, .9f, -.9f, 8.0f, .1f, 1, WE_CHIP, 40.0f, 3.0f)   /* an arcade game: CHIP, fifths, fast */
static const float P_GROWL[] = {2.0f, 6.0f, 1.0f};
#define S_GROWL SND(g_fold, 0, P_GROWL, .005f, .4f, .7f, .2f, 0.0f, .6f, 7.0f, .05f, -1)   /* a growl */
static const float P_THEREMIN[] = {.05f, .02f, 0.0f};
#define S_THEREMIN SND(g_sine, 0, P_THEREMIN, .15f, .3f, .9f, .4f, 0.0f, .2f, 6.0f, .05f, 0)   /* a theremin */
static const float P_TWANG[] = {.03f, .35f, .5f, .5f, 8, 3};
#define S_TWANG SND(0, g_saw, P_TWANG, .001f, .4f, .1f, .3f, .7f, -.7f, 0.0f, 0.0f, 0)   /* a twang */
static const float P_HOOVER[] = {.05f, .45f};
#define S_HOOVER SND(g_hoover, 0, P_HOOVER, .02f, .5f, .8f, .3f, 0.0f, .8f, 2.0f, .2f, -1)   /* the rave hoover */
static const float P_SWOOPSAWS[] = {.33f, .5f};
#define S_SWOOPSAWS SND(g_hoover, 0, P_SWOOPSAWS, .03f, .5f, .8f, .3f, .3f, .4f, .4f, .2f, 0)   /* buzzy saws */
static const float P_TOYDRUM[] = {3, .25f, .1f, .4f};
#define S_TOYDRUM SND(0, g_metal, P_TOYDRUM, .001f, .1f, 0.0f, .1f, .1f, .5f, 0.0f, 0.0f, 0)   /* a toy drum */
static const float P_BONGO[] = {9, .15f, .35f, .2f};
#define S_BONGO SND(0, g_metal, P_BONGO, .001f, .18f, 0.0f, .15f, .2f, .6f, 0.0f, 0.0f, -1)   /* a bongo */
static const float P_CYMBAL[] = {21, .8f, .005f, .03f};
#define S_CYMBAL SND(0, g_metal, P_CYMBAL, .001f, .6f, 0.0f, .6f, .5f, -.5f, 0.0f, 0.0f, 1)   /* a cymbal */
static const float P_BRASS[] = {.5f, .07f, 1.0f, 0.0f, 1, 1};
#define S_BRASS SND(0, g_saw, P_BRASS, .05f, .4f, .8f, .2f, 0.0f, .9f, 5.0f, .02f, 0)   /* brass */
static const float P_STRINGS[] = {.2f, .08f, 1.0f, 0.0f, 1, 1};
#define S_STRINGS SND(0, g_saw, P_STRINGS, .3f, .6f, .85f, .6f, .3f, .3f, 5.5f, .05f, 0)   /* strings */
static const float P_SAWBASS[] = {.3f, .05f, 1.0f, .5f, 2, 6};
#define S_SAWBASS SND(0, g_saw, P_SAWBASS, .002f, .3f, .5f, .15f, 0.0f, .8f, 0.0f, 0.0f, -1)   /* a punchy saw bass */
static const float P_CLAV[] = {.25f, .1f, 0.0f};
#define S_CLAV SND(g_pulse, 0, P_CLAV, .001f, .25f, .2f, .1f, .7f, -.7f, 0.0f, 0.0f, 0)   /* a snappy clav */
static const float P_HOWL[] = {300, 700, 2400, 750, 1100, 2600, 150, .05f};
#define S_HOWL SND(0, g_vowel, P_HOWL, .3f, .8f, .9f, .7f, 0.0f, .7f, 4.0f, .1f, 0)   /* a howl: ooo to ow */
static const float P_SAWLEAD[] = {.12f, .04f, 1.0f, .3f, 3, 6};
#define S_SAWLEAD SND(0, g_saw, P_SAWLEAD, .01f, .3f, .8f, .2f, .2f, .5f, 5.0f, .04f, 0)   /* a saw lead */
static const float P_SOFTACID[] = {.3f, .06f, 1.0f, .7f, 2, 8};
#define S_SOFTACID SND(0, g_saw, P_SOFTACID, .005f, .4f, .5f, .3f, .1f, .7f, 0.0f, 0.0f, -1)   /* softer acid */
static const float P_RESO[] = {.1f, .03f, 1.0f, 1.2f, 4, 16};
#define S_RESO SND(0, g_saw, P_RESO, .005f, .5f, .8f, .4f, .1f, .7f, 3.0f, .1f, 0)   /* a zappy, ringing saw */
static const float P_DRAGON[] = {600, 1000, 2500, 750, 1300, 2700, 150, 0.0f};
#define S_DRAGON SND(0, g_vowel, P_DRAGON, .02f, .3f, .8f, .25f, .2f, .5f, 9.0f, .08f, 0)   /* a quacky growl */
static const float P_GOSPEL[] = {1, 1, .8f, .6f, .2f, .6f, .1f, .3f, .2f};
#define S_GOSPEL SND(0, g_organ, P_GOSPEL, .005f, .2f, 1.0f, .15f, .3f, .3f, 6.5f, .05f, 0)   /* a gospel organ */
static const float P_FANFARE[] = {.45f, .05f, 1.0f, .2f, 3, 8};
#define S_FANFARE SND(0, g_saw, P_FANFARE, .03f, .4f, .8f, .2f, 0.0f, .9f, 5.0f, .03f, 0)   /* a fanfare */
static const float P_TWINKLE[] = {9, .8f, 14, .6f, .2f};
#define S_TWINKLE SND(0, g_bell, P_TWINKLE, .001f, .6f, .1f, .6f, .7f, -.7f, 0.0f, 0.0f, 2)   /* a twinkle */
static const float P_WIND[] = {350, 800, 2200, 400, 900, 2400, 260, .3f};
#define S_WIND SNDX(0, g_vowel, P_WIND, .15f, .5f, .7f, .4f, .2f, .3f, 4.0f, .08f, 0, WE_AIR, 0.5f, 18.0f)   /* a breathy flute: AIR */
static const float P_FATBASS[] = {.12f, .03f, .6f, .8f, 2, 4};
#define S_FATBASS SND(0, g_saw, P_FATBASS, .003f, .4f, .7f, .2f, 0.0f, .6f, 2.0f, .05f, -1)   /* a fat, growly bass */
static const float P_ORGAN[] = {1, .6f, .9f, .3f, .5f, .2f, .4f, .1f, .3f};
#define S_ORGAN SND(0, g_organ, P_ORGAN, .003f, .1f, 1.0f, .1f, .2f, .3f, 6.0f, .03f, 0)   /* a reedy organ */
static const float P_WIRE[] = {.02f, .2f, .8f, .6f, 12, 5};
#define S_WIRE SND(0, g_saw, P_WIRE, .001f, .5f, .1f, .4f, .6f, -.6f, 0.0f, 0.0f, 0)   /* a plucky wire */
static const float P_PIANO[] = {.12f, .45f, .45f, 0.0f, 1, 1};
#define S_PIANO SND(0, g_saw, P_PIANO, .002f, .9f, .2f, .4f, .7f, -.7f, 0.0f, 0.0f, 0)   /* a piano */
static const float P_SAX[] = {550, 1300, 2400, 650, 1100, 2500, 160, .08f};
#define S_SAX SND(0, g_vowel, P_SAX, .03f, .3f, .8f, .2f, 0.0f, .6f, 5.0f, .05f, 0)   /* a sax */
static const float P_DRONE[] = {.25f, .12f, .6f, .3f, 3, 5};
#define S_DRONE SND(0, g_saw, P_DRONE, .2f, .5f, .9f, .6f, .2f, .3f, .3f, .1f, -1)   /* a low drone */
static const float P_PWMSTRINGS[] = {.5f, .15f, .3f};
#define S_PWMSTRINGS SND(g_pulse, 0, P_PWMSTRINGS, .4f, .7f, .8f, .7f, .2f, .5f, .5f, .2f, 0)   /* soft, fluffy strings */
static const float P_FMBASS[] = {2, 1.0f, 3, .6f, .5f};
#define S_FMBASS SND(0, g_bell, P_FMBASS, .002f, .3f, .6f, .15f, .6f, -.6f, 0.0f, 0.0f, -1)   /* a deep bass */
static const float P_GLASS[] = {4, .7f, 8, .5f, .4f};
#define S_GLASS SNDX(0, g_bell, P_GLASS, .001f, .8f, .1f, .8f, .7f, -.6f, 0.0f, 0.0f, 1, WE_FM, 5.19f, -2.5f)   /* a glassy bell: FM */
static const float P_BOWL[] = {13, .3f, .3f, .15f};
#define S_BOWL SND(0, g_metal, P_BOWL, .1f, 1.2f, .4f, 1.2f, .2f, .5f, .5f, .1f, 0)   /* a singing bowl */
static const float P_SNAIL[] = {.1f, 0.0f, 0.0f};
#define S_SNAIL SND(g_sine, 0, P_SNAIL, .4f, .8f, .7f, 1.0f, 0.0f, .3f, .5f, .05f, 0)   /* slow and soft */
static const float P_BOOP[] = {.5f, .5f, .6f};
#define S_BOOP SND(g_pulse, 0, P_BOOP, .002f, .2f, 0.0f, .15f, 0.0f, 0.0f, 0.0f, 0.0f, 0)   /* a boop */
static const float P_PING[] = {6, 1.0f, 12, .4f, .3f};
#define S_PING SNDX(0, g_bell, P_PING, .001f, .3f, 0.0f, .3f, .8f, -.8f, 0.0f, 0.0f, 1, WE_FM, 7.07f, -3.0f)   /* a ping: FM, high and metallic */
static const float P_TUBA[] = {.6f, .25f, .3f, 0.0f, 1, 1};
#define S_TUBA SND(0, g_saw, P_TUBA, .04f, .4f, .8f, .2f, 0.0f, .6f, 4.0f, .03f, -1)   /* a tuba's honk */
static const float P_RASPY[] = {.15f, .03f, 1.0f, .6f, 5, 12};
#define S_RASPY SND(0, g_saw, P_RASPY, .03f, .4f, .8f, .2f, 0.0f, .8f, 7.0f, .06f, 0)   /* raspy brass */
static const float P_WIDEPAD[] = {.15f, .45f, .8f, .7f};
#define S_WIDEPAD SND(0, g_comb, P_WIDEPAD, .5f, 1.0f, .8f, 1.2f, .2f, .5f, .2f, .3f, 0)   /* a wide pad */
static const float P_BOING[] = {3.0f, 1.0f, 0.0f};
#define S_BOING SND(g_fold, 0, P_BOING, .002f, .5f, 0.0f, .3f, .9f, -.9f, 0.0f, 0.0f, 0)   /* a boing */
static const float P_CHUG[] = {17, .4f, .2f, .05f};
#define S_CHUG SND(0, g_metal, P_CHUG, .001f, .12f, 0.0f, .1f, .1f, .7f, 0.0f, 0.0f, -1)   /* a chug */
static const float P_SIREN[] = {.5f, .3f, 0.0f};
#define S_SIREN SND(g_pulse, 0, P_SIREN, .05f, .3f, .9f, .3f, .2f, .5f, 1.5f, .5f, 0)   /* a siren */
static const float P_TOMS[] = {7, .1f, .4f, .25f};
#define S_TOMS SND(0, g_metal, P_TOMS, .001f, .25f, 0.0f, .2f, .2f, .6f, 0.0f, 0.0f, -1)   /* a tom */
static const float P_WHOOSH[] = {29, .9f, .02f, .1f};
#define S_WHOOSH SNDX(0, g_metal, P_WHOOSH, .2f, .6f, .7f, .5f, .3f, .5f, 8.0f, .4f, 0, WE_AIR, 0.7f, 4.0f)   /* a rotor's whoosh: AIR, wide */
static const float P_KAZOO[] = {500, 1500, 2500, 600, 1700, 2600, 120, .1f};
#define S_KAZOO SND(0, g_vowel, P_KAZOO, .02f, .2f, .9f, .15f, .1f, .4f, 6.0f, .05f, 0)   /* a kazoo */
static const float P_ROCKORGAN[] = {1, 1, 1, .8f, .5f, .8f, .3f, .4f, .5f};
#define S_ROCKORGAN SND(0, g_organ, P_ROCKORGAN, .003f, .1f, 1.0f, .1f, .4f, .3f, 7.0f, .05f, 0)   /* a rock star's organ */

/* Rainbow Wave's own friends (tools/own_friends.py) */
static const float P_EPIANO[] = {2, .5f, 3, .2f, .35f};
#define S_ELEVATOR SNDX(0, g_bell, P_EPIANO, .002f, 1.2f, .3f, .5f, .6f, -.6f, 4.5f, .02f, 0, WE_FM, 1.0f, -3.0f)   /* Office Dad: the electric piano of the music in the lift (FM) */
static const float P_BAGPIPE[] = {650, 1500, 3200, 760, 1750, 3400, 80, .25f};
#define S_BAGPIPE SND(0, g_vowel, P_BAGPIPE, .03f, .2f, 1.0f, .1f, .3f, .3f, 0.0f, 0.0f, 0)   /* Bagpipe: the chanter, nasal and buzzing, steady (its buddy hums the drone) */
static const float P_GRIND[] = {1.5f, 5.0f, 1};
#define S_GRIND SND(g_fold, 0, P_GRIND, .002f, .5f, .6f, .2f, .7f, -.5f, 0.0f, 0.0f, -1)   /* Skateboard: a gritty punk guitar */
static const float P_HONK[] = {700, 1100, 2500, 450, 900, 2300, 100, .15f};
#define S_HONK SND(0, g_vowel, P_HONK, .005f, .25f, .5f, .1f, 0.0f, .8f, 9.0f, .08f, 0)   /* Silly Goose: a honk, wobbling */
static const float P_SUNNY[] = {.25f, .08f, .9f, .3f, 3, 8};
#define S_SUNNY SND(0, g_saw, P_SUNNY, .12f, .8f, .8f, .8f, .1f, .6f, 4.0f, .02f, 0)   /* Cool Sun: a warm, wide synth, slow to rise */

/* the first fourteen, as they were */
#define S_DUCKY {ducky, 0, 0.005f, 0.25f, 0.6f, 0.25f, 0.1f, 0.6f, 5.0f, 0.04f, 0, 0}
#define S_KITTY {0, kitty, 0.04f, 0.4f, 0.7f, 0.35f, 0.0f, 0.9f, 4.5f, 0.05f, 0, 0}
#define S_POMPOM {pompom, 0, 0.01f, 0.3f, 0.5f, 0.3f, 0.15f, 0.5f, 3.0f, 0.06f, 0, 0}
#define S_WOBBLE {wobble, 0, 0.02f, 0.5f, 0.7f, 0.4f, 0.2f, 0.2f, 2.5f, 0.3f, 0, 0}
#define S_STRETCH {stretch, 0, 0.01f, 0.6f, 0.5f, 0.4f, 0.05f, 0.85f, 1.5f, 0.05f, 0, 0}
#define S_QUEEN {0, queen, 0.003f, 1.2f, 0.2f, 1.2f, 0.2f, 0.6f, 6.0f, 0.08f, 1, 0}
#define S_PEACOCK {0, peacock, 0.05f, 0.6f, 0.8f, 0.6f, 0.2f, 0.3f, 0.7f, 0.35f, 0, 0}
#define S_AXOLOTL {axolotl, 0, 0.02f, 0.3f, 0.6f, 0.3f, 0.0f, 0.7f, 7.0f, 0.1f, 0, 0}
#define S_COOLDUCKY {coolducky, 0, 0.005f, 0.4f, 0.7f, 0.3f, 0.6f, -0.4f, 5.5f, 0.05f, 0, 0}
#define S_UNICORN {0, unicorn, 0.25f, 0.8f, 0.85f, 0.9f, 0.1f, 0.5f, 0.4f, 0.25f, 0, 0}
#define S_APRIL {0, april, 0.004f, 0.18f, 0.3f, 0.15f, 0.0f, 0.9f, 3.0f, 0.0f, -1, 0}
#define S_FLYTRAP {flytrap, 0, 0.003f, 0.2f, 0.5f, 0.2f, 0.0f, 0.95f, 8.0f, 0.05f, -1, 0}
#define S_NIGHTLIGHT {0, nightlight, 0.3f, 1.0f, 0.9f, 1.4f, 0.0f, 0.8f, 0.3f, 0.15f, 0, 0}
#define S_BOOMBOX {0, boombox, 0.003f, 0.25f, 0.5f, 0.15f, 0.1f, 0.7f, 2.0f, 0.04f, -1, 0}


#define F(n, rgb, snd) {n, rgb, snd}
const crew_t CREW[CREW_N] = {CREW_LIST};

/* the recipes' shapes and spectra by number, for a pack's friends (pack.c; tools/make_pack.py's GENS, in this order:
 * a number is a pack's forever, so new ones only ever go at the end) */
float (*const CREW_SHAPES[CREW_NSHAPES])(float x, float t, const float *p) = {g_sine, g_pulse, g_fold, g_sync, g_steps, g_hoover};
float (*const CREW_SPECS[CREW_NSPECS])(uint32_t h, float t, const float *p) = {g_saw, g_bell, g_organ, g_vowel, g_comb, g_metal, g_chord};
