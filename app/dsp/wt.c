/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: the wavetable engine (wt.h). Built at -O2 (fm1.toml o2).
 *
 * A table is WT_FRAMES waves of WT_LEN samples. wt_build samples the friend's shape (or spectrum) at each frame,
 * takes its first WT_HARM harmonics, then adds them back up at five widths (64 harmonics down to 4), so each note
 * reads the widest table whose top harmonic stays under the Nyquist line. A voice reads two neighbouring waves and
 * blends them by its place in the table, which its envelope, the wiggle, how hard it was played and how high it is
 * move. Then the voice pedals: WARP bends how a wave is read (SYNC restarts it faster, BEND squeezes it to one side),
 * UNISON plays three or five copies a little out of tune across the stereo field, GLIDE slides each note from the
 * last (LEGATO: one voice, held notes slide without starting again), FILTER a resonant low or high pass that opens
 * with the envelope; and under it all a sub oscillator, a sine an octave down.
 *
 * The render: wt_begin takes the queued notes and sets each voice's block; wt_voices_a and wt_voices_b render four
 * voices each into their own buffer (one on each core, app.c); wt_end mixes them. Nothing the two halves write is
 * shared. */
#include "wt.h"
#include "fx.h"
#include "plat.h"
#include "fastmath.h"
#include "drums.h"

#define SR 44100.0f
#define BLOCK_MAX 256u
#define NQ 32u                           /* the note queue */
#define SHAPE_N 512u                     /* a wave sampled this finely before its harmonics are taken */

/* The table: WT_FRAMES waves at WT_MIPS widths, each width only as long as it needs (64 >> m harmonics in WT_LEN >> m
 * samples: the same sound, a third of the room), + 1 sample each: the first again, for the blend. Width m's waves
 * start at MIP_AT(m), one after the other. */
#define MIP_LEN(m) (WT_LEN >> (m))
#define MIP_W(m) (WT_FRAMES * (MIP_LEN(m) + 1u))   /* a width's room */
#define TAB_N (MIP_W(0) + MIP_W(1) + MIP_W(2) + MIP_W(3) + MIP_W(4))   /* (WT_MIPS is 5) */
static const uint32_t mip_at[WT_MIPS] = {0, MIP_W(0), MIP_W(0) + MIP_W(1), MIP_W(0) + MIP_W(1) + MIP_W(2),
                                         MIP_W(0) + MIP_W(1) + MIP_W(2) + MIP_W(3)};
static int16_t tab[TAB_N], tab_b[TAB_N];   /* the friend's table, and its buddy's (wt_buddy_build) */
static const int16_t *wave_in(const int16_t *t, uint32_t m, uint32_t f) { return &t[mip_at[m] + f * (MIP_LEN(m) + 1u)]; }
static const int16_t *wave_at(uint32_t m, uint32_t f) { return wave_in(tab, m, f); }
static float sin_t[SHAPE_N];
static volatile int ready;
static const wt_sound_t *snd;

static float k_shape = 0.5f, k_swoosh = 0.5f, k_wiggle = 0.5f, k_ring = 0.5f;
static volatile float sub_l;             /* the sub oscillator's level */
static volatile float bend_mul = 1.0f;   /* MIDI pitch bend, as a step's multiplier */
/* the buddy: a second table under the first, one copy of it, its own octave and detune, and how it moves through its
   table (WB_*): with the first, at its own pace, the opposite way, or held still at a place */
static volatile int b_ready;
static volatile int b_hushed;            /* faded out, for another to take its place (wt_buddy_hush) */
static volatile float b_l0, b_l1;        /* its level at this block's start and end: every change eased (wt_begin) */
static volatile float b_level, b_mul = 1.0f, b_pace, b_place;
static volatile int32_t b_oct;
static volatile uint32_t b_moves;
static float b_lfo;
static volatile uint8_t vwant[WV_N];     /* the voice pedals: 0 off, 1, 2 */
static volatile float vprm[WV_N][4] = {{0.5f, 0.5f, 0.5f, 0.5f}, {0.5f, 0.5f, 0.5f, 0.5f},
                                       {0.5f, 0.5f, 0.5f, 0.5f}, {0.5f, 0.5f, 0.5f, 0.5f}};
static uint32_t table_kind;
static float pic[48][48] PLAT_POOL;      /* the picture, each row a wave (WT_PICTURE; only read while building) */

#define COPIES 5u
typedef struct {
    int32_t note;                        /* -1: free */
    uint32_t ph[COPIES], sph;            /* phases, 32 bits a cycle: each copy's (UNISON), the sub's */
    float inc, tinc;                     /* the step now, and where GLIDE takes it */
    uint32_t mip, bph, bmip;             /* the table's width; the buddy's phase and width */
    float vel, env, pos, key;            /* key: how high, -1 .. 1 */
    uint8_t stage;                       /* ENV_* */
    float lfo;                           /* the wiggle's phase, 0..1 */
    uint32_t age;                        /* when it started: the oldest is taken first */
    float lp[2], bp[2];                  /* the filter, left and right */
    /* where the last block left the things worked out once a block (the place in the table, the buddy's, the
     * warp, the filter's cutoff): each block glides from there to its own, so none of them jumps. The envelope
     * moves them, and an attack takes it from nothing to full inside one block: a jump there was a pop */
    float fpl, bfpl, wal, fcl;
    uint8_t fresh;                       /* just started: the first block starts where it is */
    float ramp;                          /* the attack's own straight line, 0..1: the envelope is its S-curve, so the
                                            attack has no corner at either end (a sine showed one as a tick) */
    uint32_t mph[COPIES];                /* the engines': FM's modulators' phases; */
    uint32_t arp;                        /* CHIP's samples since the note began; */
    float as1, as2;                      /* AIR's band pass, and its noise */
    uint32_t arng;
} voice_t;
enum { ENV_OFF, ENV_ATT, ENV_DEC, ENV_SUS, ENV_REL };

static voice_t vo[WT_VOICES];
static uint32_t age_now, blk_n;
static float buf_a[2][BLOCK_MAX], buf_b[2][BLOCK_MAX];   /* each half's left and right */
static int32_t held[8];                  /* LEGATO: the keys held, the newest last */
static uint32_t n_held;
static float att_k, dec_k, sus_l, rel_k;           /* per sample, from the friend and RING */
static float lvl_smooth;
static volatile int eng_on;              /* the friend's engine plays (its own table on): wt_engine */
void wt_engine(int on) { eng_on = on; }
static inline float sin_lut(float turns) /* a sine from the table (SHAPE_N a turn), in a straight line between */
{
    float f = (turns - fm_floorf(turns)) * (float)SHAPE_N, fr;
    uint32_t i = (uint32_t)f;
    fr = f - (float)i;
    i &= SHAPE_N - 1u;
    return sin_t[i] + (sin_t[(i + 1u) & (SHAPE_N - 1u)] - sin_t[i]) * fr;
}
/* the beat's time (beat_block), which the sequences keep to as well */
static volatile int beat_on;
static volatile float beat_bpm = 78.0f;
static volatile uint32_t beat_steps;     /* sixteenths begun since it started */
static volatile uint32_t beat_restart;   /* asked from the render (the loop's top): start the bar again now */
static float beat_left;                  /* samples to the next */
/* CHIP's chords: the steps of each, round and round (e2 picks: 0 major, 1 minor, 2 up the octave, 3 fifths) */
static const float ARP[4][4] = {{1.0f, 1.259921f, 1.498307f, 2.0f}, {1.0f, 1.189207f, 1.498307f, 2.0f},
                                {1.0f, 2.0f, 1.0f, 2.0f}, {1.0f, 1.498307f, 2.0f, 2.996614f}};

/* the queues: one the main loop fills, one the render (MIDI in), each with a single writer; the render takes both at
 * wt_begin */
static volatile uint32_t q_ev[2][NQ];
static volatile uint32_t q_w[2], q_r[2];
static void q_put(uint32_t q, uint32_t ev)
{
    uint32_t w = q_w[q];
    if (w - q_r[q] >= NQ)
        return;                          /* full: dropped (32 notes within one 6 ms block) */
    q_ev[q][w % NQ] = ev;
    q_w[q] = w + 1u;
}

void wt_note_on(int32_t note, uint32_t vel) { q_put(0, 1u << 24 | (uint32_t)(note & 127) << 8 | (vel & 127u)); }
void wt_note_off(int32_t note) { q_put(0, 2u << 24 | (uint32_t)(note & 127) << 8); }
void wt_all_off(void) { q_put(0, 3u << 24); }
void wt_midi_on(int32_t note, uint32_t vel) { q_put(1, 1u << 24 | (uint32_t)(note & 127) << 8 | (vel & 127u)); }
void wt_midi_off(int32_t note) { q_put(1, 2u << 24 | (uint32_t)(note & 127) << 8); }
void wt_seq_on(int32_t note, uint32_t vel) { q_put(0, 4u << 24 | (uint32_t)(note & 127) << 8 | (vel & 127u)); }
void wt_midi_seq_on(int32_t note, uint32_t vel) { q_put(1, 4u << 24 | (uint32_t)(note & 127) << 8 | (vel & 127u)); }

static const char *const VNAME[WV_N][2] = {{"SYNC", "BEND"}, {"WIDE", "HUGE"}, {"GLIDE", "LEGATO"},
                                          {"LOW PASS", "HIGH PASS"}};
static const char *const VPNAME[WV_N][4] = {{"AMOUNT", "ENVELOPE", "WOBBLE", "MIX"}, {"DETUNE", "SPREAD", "BLEND", "LEVEL"},
                                            {"TIME", "", "", ""}, {"CUTOFF", "RESONANCE", "ENVELOPE", "KEY"}};
static float warp_lfo;                   /* WARP's WOBBLE: its amount swaying */
void wt_vset(uint32_t w, uint32_t f)
{
    if (w < WV_N)
        vwant[w] = (uint8_t)(f > 2u ? 0u : f);
}
uint32_t wt_vget(uint32_t w) { return w < WV_N ? vwant[w] : 0u; }
void wt_vparam(uint32_t w, uint32_t k, float v)
{
    if (w < WV_N && k < 4u)
        vprm[w][k] = fm_clampf(v, 0.0f, 1.0f);
}
const char *wt_vname(uint32_t w, uint32_t f) { return w < WV_N && f >= 1u && f <= 2u ? VNAME[w][f - 1u] : "OFF"; }
const char *wt_vparam_name(uint32_t w, uint32_t f, uint32_t k)
{
    (void)f;
    return w < WV_N && k < 4u ? VPNAME[w][k] : "";
}
void wt_sub(float level) { sub_l = fm_clampf(level, 0.0f, 1.0f); }
void wt_bend(float semis) { bend_mul = fm_exp2f(fm_clampf(semis, -24.0f, 24.0f) * (1.0f / 12.0f)); }

void wt_panic(void)
{
    uint32_t v;
    for (v = 0; v < WT_VOICES; v++) {
        vo[v].note = -1;
        vo[v].stage = ENV_OFF;
        vo[v].env = 0.0f;
    }
    n_held = 0;
}

/* ------------------------------------------------------------------ the table --- */
void wt_init(void)
{
    uint32_t i;
    for (i = 0; i < SHAPE_N; i++)
        sin_t[i] = fm_sin_turns((float)i / (float)SHAPE_N);
    wt_panic();
}

int wt_ready(void) { return ready; }

void wt_table(uint32_t kind, const uint8_t *lum)
{
    uint32_t y, x;
    table_kind = kind < WT_TABLES ? kind : WT_OWN;
    if (kind == WT_PICTURE && lum)       /* each row a wave: light up, dark down, the see-through at the row's middle */
        for (y = 0; y < 48u; y++) {
            float sum = 0.0f;
            uint32_t n = 0;
            for (x = 0; x < 48u; x++)
                if (lum[y * 48u + x]) {
                    sum += (float)lum[y * 48u + x];
                    n++;
                }
            for (x = 0; x < 48u; x++)
                pic[y][x] = lum[y * 48u + x] ? ((float)lum[y * 48u + x] - (n ? sum / (float)n : 128.0f)) / 128.0f : 0.0f;
        }
}
static float pic_shape(float x, float t, const float *p)
{
    float fx = x * 48.0f, fy = (1.0f - t) * 47.0f;   /* the table runs up the picture: the bottom row first */
    uint32_t x0 = (uint32_t)fx % 48u, x1 = (x0 + 1u) % 48u, y0 = (uint32_t)fy, y1 = y0 + 1u < 48u ? y0 + 1u : y0;
    float u = fx - fm_floorf(fx), v = fy - (float)y0;
    float a = pic[y0][x0] + (pic[y0][x1] - pic[y0][x0]) * u, b = pic[y1][x0] + (pic[y1][x1] - pic[y1][x0]) * u;
    (void)p;
    return a + (b - a) * v;
}
static float vowel_spec(uint32_t h, float t, const float *p)   /* a, e, i, o, u along the table */
{
    static const float V[5][3] = {{800, 1150, 2900}, {400, 1600, 2700}, {300, 2300, 3000}, {450, 800, 2830}, {325, 700, 2530}};
    float q = t * 4.0f, f = 150.0f * (float)h, a = 0.0f, d;
    uint32_t i = (uint32_t)q, k;
    float w = q - (float)i;
    (void)p;
    if (i >= 4u) {
        i = 3u;
        w = 1.0f;
    }
    for (k = 0; k < 3u; k++) {
        float fk = V[i][k] + (V[i + 1u][k] - V[i][k]) * w, bw = 110.0f * (1.0f + (float)k * 0.4f);
        d = (f - fk) / bw;
        a += (k == 0 ? 1.0f : k == 1 ? 0.6f : 0.25f) / (1.0f + d * d);
    }
    return a / fm_sqrtf((float)h);
}
const int16_t *wt_frame(uint32_t f) { return wave_at(0, f % WT_FRAMES); }

/* Each wave's name, a word for how it sounds, from what it is made of (its harmonics' strengths): almost all the
 * fundamental is PURE; the rest by where its sound's weight sits (its brightness: SOFT, ROUND, WARM, BRASSY,
 * BRIGHT, BUZZY), unless only odd harmonics (WOODY, HOLLOW, like a clarinet), a few strong ones far apart (BELL,
 * GLASSY), the low ones weak under a strong middle (NASAL) or much of it high up (FIZZY). The VOWELS table's
 * waves are their vowels. */
static const char *const WNAME[] = {"PURE", "DARK", "SOFT", "MELLOW", "ROUND", "WARM", "BRASSY", "BRIGHT", "BUZZY",
                                    "SHARP", "WOODY", "HOLLOW", "REEDY", "BELL", "GLASSY", "NASAL", "FIZZY",
                                    "AH", "EH", "EE", "OH", "OO"};
enum { N_PURE, N_DARK, N_SOFT, N_MELLOW, N_ROUND, N_WARM, N_BRASSY, N_BRIGHT, N_BUZZY, N_SHARP, N_WOODY, N_HOLLOW,
       N_REEDY, N_BELL, N_GLASSY, N_NASAL, N_FIZZY, N_AH };
static uint8_t wname[WT_FRAMES];

static uint8_t wave_name(const float *s, const float *c)
{   /* (by the harmonics' strengths, not their energy: closer to how bright a sound is heard) */
    float a[WT_HARM + 1u], tot = 0.0f, cen = 0.0f, odd = 0.0f, even = 0.0f, hi = 0.0f, low = 0.0f, mx = 0.0f;
    uint32_t h, strong = 0, top = 1, last = 1;
    for (h = 1; h <= WT_HARM; h++) {
        a[h] = fm_sqrtf(s[h] * s[h] + c[h] * c[h]);
        tot += a[h];
        cen += (float)h * a[h];
        if (h >= 3u && (h & 1u))
            odd += a[h];
        if (!(h & 1u))
            even += a[h];
        if (h > 20u)
            hi += a[h];
        if (h <= 2u)
            low += a[h];
        if (a[h] > mx) {
            mx = a[h];
            top = h;
        }
    }
    if (tot <= 1e-9f)
        return N_SOFT;
    cen /= tot;
    for (h = 1; h <= WT_HARM; h++)
        if (a[h] > 0.12f * mx) {
            strong++;
            last = h;
        }
    if (a[1] > 0.85f * tot)
        return N_PURE;
    if (hi > 0.45f * tot)
        return N_FIZZY;
    if (strong <= 5u && last >= 8u)      /* a few strong ones, far apart */
        return cen > 9.0f ? N_GLASSY : N_BELL;
    if (low < 0.1f * tot && top >= 4u && top <= 20u)
        return N_NASAL;
    if (even < 0.12f * (odd + even))     /* only odd harmonics, like a clarinet: by how bright */
        return cen < 3.0f ? N_WOODY : cen < 7.0f ? N_HOLLOW : N_REEDY;
    return cen < 1.5f ? N_DARK : cen < 2.2f ? N_SOFT : cen < 3.0f ? N_MELLOW : cen < 4.0f ? N_ROUND
         : cen < 5.5f ? N_WARM : cen < 7.5f ? N_BRASSY : cen < 10.0f ? N_BRIGHT : cen < 14.0f ? N_BUZZY : N_SHARP;
}

const char *wt_wave_name(uint32_t f) { return WNAME[wname[f % WT_FRAMES]]; }

static void build_into(int16_t *tb, const wt_sound_t *s, uint32_t kind, int named)
{
    static float phs_c[WT_HARM + 1u], phs_s[WT_HARM + 1u], w[SHAPE_N], acc[WT_LEN], lift[WT_HARM + 1u];
    uint32_t f, h, i, m;
    for (f = 0; f < WT_FRAMES; f++) {
        float t = (float)f / (float)(WT_FRAMES - 1u), peak = 0.0f, scale = 0.0f;
        float (*shape)(float, float, const float *) = kind == WT_PICTURE ? pic_shape : kind == WT_VOWELS ? 0 : s->shape;
        float (*spec)(uint32_t, float, const float *) = kind == WT_VOWELS ? vowel_spec : s->spec;
        if (shape) {                     /* the shape's harmonics: a plain DFT, WT_HARM of them */
            for (i = 0; i < SHAPE_N; i++)
                w[i] = shape((float)i / (float)SHAPE_N, t, s->p);
            for (h = 1; h <= WT_HARM; h++) {
                float re = 0.0f, im = 0.0f;
                uint32_t k = 0;
                for (i = 0; i < SHAPE_N; i++) {
                    im += w[i] * sin_t[k];
                    re += w[i] * sin_t[(k + SHAPE_N / 4u) % SHAPE_N];
                    k = (k + h) % SHAPE_N;
                }
                phs_s[h] = im * (2.0f / SHAPE_N);
                phs_c[h] = re * (2.0f / SHAPE_N);
            }
        } else {
            for (h = 1; h <= WT_HARM; h++) {
                phs_s[h] = spec(h, t, s->p);
                phs_c[h] = 0.0f;
            }
        }
        if (named)
            wname[f] = kind == WT_VOWELS ? (uint8_t)(N_AH + (uint32_t)(t * 4.0f + 0.5f)) : wave_name(phs_s, phs_c);
        for (m = 0; m < WT_MIPS; m++) {  /* the widths: 64 >> m harmonics (down to 4) in WT_LEN >> m samples */
            uint32_t top = WT_HARM >> m, len = MIP_LEN(m);
            int16_t *dst = (int16_t *)wave_in(tb, m, f);
            for (h = 1; h <= top; h++) { /* a short width's harmonics lifted by what reading it in straight lines
                                            between fewer samples takes off them, so it sounds as the full length did */
                float u0 = FM_PI * (float)h / (float)WT_LEN, u1 = FM_PI * (float)h / (float)len;
                float s0 = fm_sinf(u0) / u0, s1 = fm_sinf(u1) / u1;
                lift[h] = m ? (s0 * s0) / (s1 * s1) : 1.0f;
            }
            for (i = 0; i < len; i++) {
                float v = 0.0f;
                uint32_t k = 0, step = SHAPE_N / len;
                for (h = 1; h <= top; h++) {
                    k = (h * i * step) % SHAPE_N;
                    v += (phs_s[h] * sin_t[k] + phs_c[h] * sin_t[(k + SHAPE_N / 4u) % SHAPE_N]) * lift[h];
                }
                acc[i] = v;
                if (m == 0 && fm_fabsf(v) > peak)
                    peak = fm_fabsf(v);
            }
            if (m == 0)                  /* each wave as loud at its peak as the next (the narrow ones scaled alike) */
                scale = peak > 1e-6f ? 32000.0f / peak : 0.0f;
            for (i = 0; i < len; i++)
                dst[i] = (int16_t)fm_clampf(acc[i] * scale, -32767.0f, 32767.0f);
            dst[len] = dst[0];
        }
    }
}

void wt_build(const wt_sound_t *s)
{
    ready = 0;                           /* the render plays nothing until the new table is whole */
    wt_panic();
    snd = s;
    build_into(tab, s, table_kind, 1);
    wt_knobs(k_shape, k_swoosh, k_wiggle, k_ring);
    ready = 1;
}

void wt_buddy_build(const wt_sound_t *s)
{
    b_ready = 0;                         /* (the render leaves the buddy out meanwhile) */
    build_into(tab_b, s, WT_OWN, 0);
    b_ready = 1;
}

void wt_buddy_hush(int on) { b_hushed = on; }
int wt_buddy_quiet(void) { return b_l1 <= 0.0f; }

void wt_buddy(float level, int32_t octave, float cents, uint32_t moves, float pace, float place)
{
    b_level = fm_clampf(level, 0.0f, 1.0f);
    b_oct = octave < -2 ? -2 : octave > 2 ? 2 : octave;
    b_mul = fm_exp2f((float)b_oct + cents * (1.0f / 1200.0f));
    b_moves = moves < WB_N ? moves : WB_TOGETHER;
    b_pace = fm_exp2f(-5.0f + 6.5f * fm_clampf(pace, 0.0f, 1.0f));   /* 1/32 Hz .. 2.8 Hz */
    b_place = fm_clampf(place, 0.0f, 1.0f);
}

/* ------------------------------------------------------------------- voices --- */
static float sec_k(float s) { return s <= 0.0005f ? 1.0f : 1.0f / (s * SR); }
static float lerpf(float a, float b, float t) { return a + (b - a) * t; }

void wt_knobs(float shape, float swoosh, float wiggle, float ring)
{
    float r;
    k_shape = shape;
    k_swoosh = swoosh;
    k_wiggle = wiggle;
    k_ring = ring;
    if (!snd)
        return;
    r = fm_exp2f((ring - 0.5f) * 4.0f);  /* RING: a quarter to four times the friend's own release */
    att_k = sec_k(snd->attack);
    dec_k = sec_k(snd->decay);
    sus_l = snd->sustain;
    rel_k = sec_k(snd->release * r);
}

static float note_inc(int32_t note)
{
    return 440.0f * fm_exp2f((float)(note + 12 * snd->octave - 69) / 12.0f) / SR * 4294967296.0f;
}

static void voice_start(voice_t *v, int32_t note, uint32_t vel, int glide)
{
    float hz = 440.0f * fm_exp2f((float)(note + 12 * snd->octave - 69) / 12.0f);
    uint32_t m = 0, top = WT_HARM, c;
    while (m + 1u < WT_MIPS && (float)top * hz > 18000.0f) {   /* the widest table under the line */
        m++;
        top >>= 1;
    }
    {                                    /* the buddy's widest under the line, at its octave */
        float bhz = hz * fm_exp2f((float)b_oct);
        uint32_t bt = WT_HARM;
        v->bmip = 0;
        while (v->bmip + 1u < WT_MIPS && (float)bt * bhz > 18000.0f) {
            v->bmip++;
            bt >>= 1;
        }
    }
    v->tinc = fm_clampf(note_inc(note), 1.0f, 1.0e9f);
    if (!glide || v->inc < 1.0f)          /* GLIDE: from where the voice was (or the last note played) */
        v->inc = v->tinc;
    v->note = note;
    v->mip = m;
    v->vel = 0.25f + 0.75f * (float)vel / 127.0f;
    v->key = fm_clampf((float)(note - 60) / 36.0f, -1.0f, 1.0f);
    v->stage = ENV_ATT;
    v->age = ++age_now;
    {                                    /* the attack goes on from the level the voice is at: a taken voice's is
                                            where the S-curve reaches it (Newton's way, a few steps) */
        float e = fm_clampf(v->env, 0.0f, 1.0f), r = e;
        for (c = 0; c < 4u; c++) {
            float d = 6.0f * r * (1.0f - r);
            if (d < 0.05f)
                break;
            r = fm_clampf(r - (r * r * (3.0f - 2.0f * r) - e) / d, 0.0f, 1.0f);
        }
        v->ramp = r;
    }
    v->arp = 0;
    if (v->env < 0.001f) {               /* a fresh voice starts at the top of its wave; a taken one goes on */
        for (c = 0; c < COPIES; c++) {
            v->ph[c] = c * 0x33333333u;  /* (the copies apart, so they don't start as one) */
            v->mph[c] = 0;
        }
        v->as1 = v->as2 = 0.0f;
        v->arng = 0x9E3779B9u ^ (uint32_t)note * 2654435761u;
        v->sph = 0;
        v->lfo = 0.0f;
        v->lp[0] = v->lp[1] = v->bp[0] = v->bp[1] = 0.0f;
        v->fresh = 1;
    }
}

static voice_t *voice_for(int32_t note)
{
    uint32_t i, best = 0, best_age = 0xFFFFFFFFu;
    for (i = 0; i < WT_VOICES; i++)      /* the same note again: its own voice */
        if (vo[i].note == note)
            return &vo[i];
    for (i = 0; i < WT_VOICES; i++)
        if (vo[i].stage == ENV_OFF)
            return &vo[i];
    for (i = 0; i < WT_VOICES; i++)      /* the oldest let go of, else the oldest */
        if (vo[i].stage == ENV_REL && vo[i].age < best_age) {
            best = i;
            best_age = vo[i].age;
        }
    if (best_age != 0xFFFFFFFFu)
        return &vo[best];
    for (i = 0; i < WT_VOICES; i++)
        if (vo[i].age < best_age) {
            best = i;
            best_age = vo[i].age;
        }
    return &vo[best];
}

static float last_inc;                   /* the last note's step: where a GLIDE starts from */

static void note_start(int32_t note, uint32_t vel)
{
    uint32_t i;
    int legato = vwant[WV_GLIDE] == 2u, glide = vwant[WV_GLIDE] != 0u;
    if (n_held < 8u)
        held[n_held++] = note;
    if (legato) {                        /* one voice: a note held over another slides there, no new start */
        voice_t *v = &vo[0];
        for (i = 1; i < WT_VOICES; i++)
            if (vo[i].stage != ENV_OFF)
                vo[i].stage = ENV_REL;
        if (v->stage == ENV_ATT || v->stage == ENV_DEC || v->stage == ENV_SUS) {
            v->note = note;
            v->tinc = fm_clampf(note_inc(note), 1.0f, 1.0e9f);
            v->key = fm_clampf((float)(note - 60) / 36.0f, -1.0f, 1.0f);
        } else {
            v->inc = last_inc > 1.0f ? last_inc : 0.0f;
            voice_start(v, note, vel, 1);
        }
    } else {
        voice_t *v = voice_for(note);
        if (glide && v->env < 0.001f)
            v->inc = last_inc;
        voice_start(v, note, vel, glide);
    }
    last_inc = note_inc(note);
}

static void note_stop(int32_t note)
{
    uint32_t i;
    for (i = 0; i < n_held; i++)         /* off the held list */
        if (held[i] == note) {
            for (; i + 1u < n_held; i++)
                held[i] = held[i + 1u];
            n_held--;
            break;
        }
    if (vwant[WV_GLIDE] == 2u && vo[0].note == note && n_held) {   /* LEGATO: back to the last key still held */
        vo[0].note = held[n_held - 1u];
        vo[0].tinc = fm_clampf(note_inc(vo[0].note), 1.0f, 1.0e9f);
        return;
    }
    for (i = 0; i < WT_VOICES; i++)
        if (vo[i].note == note && vo[i].stage != ENV_REL && vo[i].stage != ENV_OFF)
            vo[i].stage = ENV_REL;
}

/* ---------------------------------------------------------------- the sequences --- */
/* A friend's riff while a key is held (wt.h, wt_seq_t). The time is whoever keeps it: LOOP's (wt_seq_sync), else the
 * beat's (beat_block's sixteenths, swing and all), else the riff's own, from the first key. The riff's place is the
 * bar's, so a key pressed in the middle of it joins there, and every key held is in step with the others. But the key
 * itself always sounds the moment it is pressed, as its own note: that hit stands for the step nearest to it, so one
 * pressed a little early isn't played twice. Beats of 150 and up are taken at half time (a step an eighth). Notes
 * start at the block nearest their step (3 ms either way at most). Pitches move along the white keys, as the beats'
 * basses do, so keys held together move together in the scale. All in the render. */
#define SEQ_KEYS 8u
#define SEQ_EARLY 0.35f                  /* a key this near the next step (in steps) is that step's hit */
static const wt_seq_t *volatile seq_want;
static const wt_seq_t *seq_now;
static struct {
    int16_t key, on;                     /* the key held; the note it sounds now, -1 none */
    uint8_t vel, skip, fresh, n;         /* skip: its hit was the next step's; fresh: it still sounds that hit (as long as
                                            the step it stands for: no gate); n: how many hold it (a loop and a hand) */
} sk[SEQ_KEYS];
static uint32_t sk_n, seq_last;          /* the keys held, oldest first; the last step played */
static float seq_own;                    /* the riff's own time: samples since its first key */
static uint32_t seq_at, seq_len, seq_n;  /* LOOP's: this block's start, its step's length (0: not this block), its steps */
static struct { uint32_t cur; float frac; } sq;   /* now: the step, and how far through it, 0 .. 1 */

void wt_seq(const wt_seq_t *s) { seq_want = s; }
void wt_seq_sync(uint32_t at, uint32_t step, uint32_t n) { seq_at = at; seq_len = step; seq_n = n; }

static int32_t seq_note(int32_t key, char c)   /* a step's note from the key: along the white keys, or a black key's scale */
{
    static const uint8_t MAJ[7] = {0, 2, 4, 5, 7, 9, 11};
    int32_t d = c >= 'a' ? -(int32_t)(c - 'a' + 1) : (int32_t)(c - '0'), pc = key % 12, root = key - pc, i, o = 0;
    for (i = 0; i < 7 && MAJ[i] != pc; i++)
        ;
    if (i == 7) {                        /* a black key: its own major scale */
        i = 0;
        root = key;
    }
    i += d;
    while (i < 0) {
        i += 7;
        o--;
    }
    o += i / 7;
    i = root + 12 * o + (int32_t)MAJ[i % 7];
    return i < 0 ? i + 12 : i > 127 ? i - 12 : i;
}

static void seq_hush(uint32_t k)         /* key k's note off, unless another key sounds the same */
{
    uint32_t j;
    int32_t n = sk[k].on;
    sk[k].on = -1;
    if (n < 0)
        return;
    for (j = 0; j < sk_n; j++)
        if (sk[j].on == n)
            return;
    note_stop(n);
}

static void seq_sound(uint32_t k, int32_t note)
{
    uint32_t j;
    for (j = 0; j < sk_n && sk[j].on != note; j++)
        ;
    sk[k].on = (int16_t)note;
    if (j == sk_n)                       /* (two keys on one note: it starts once) */
        note_start(note, sk[k].vel);
}

static void seq_clear(void)
{
    while (sk_n)
        seq_hush(--sk_n);
}

static uint32_t seq_div(float bpm) { return bpm >= 150.0f ? 2u : 1u; }

static void seq_clock(uint32_t n)        /* where the time is, from the middle of this block */
{
    float mid = 0.5f * (float)n, step;
    uint32_t div = 1u, s;
    if (seq_len) {                       /* LOOP's */
        uint32_t p = (seq_at + n / 2u) % (seq_len * seq_n);
        s = p / seq_len;
        sq.frac = (float)(p % seq_len) / (float)seq_len;
        seq_len = 0;
    } else if (beat_on) {                /* the beat's: beat_left samples to go to step beat_steps */
        float left = beat_restart ? 0.0f : beat_left;
        step = 15.0f / beat_bpm * SR;
        s = beat_restart ? (beat_steps + 16u) / 32u * 32u : beat_steps;
        div = seq_div(beat_bpm);
        if (left <= mid) {
            sq.frac = (mid - left) / step;
        } else {
            s--;                         /* (the first block of a beat has its first step: left is 0 there) */
            sq.frac = fm_clampf(1.0f - (left - mid) / step, 0.0f, 0.999f);
        }
    } else {                             /* its own: nothing to keep while no key is held */
        step = 15.0f / (float)seq_now->bpm * SR;
        if (!sk_n)
            seq_own = -mid;
        s = (uint32_t)((seq_own + mid) / step);
        sq.frac = (seq_own + mid) / step - (float)s;
        if (s >= 64u * 16u) {            /* (round again before the count gets coarse) */
            seq_own -= 64.0f * 16.0f * step;
            s -= 64u * 16u;
        }
        seq_own += (float)n;
    }
    sq.frac = (sq.frac + (float)(s % div)) / (float)div;
    sq.cur = s / div;
}

static void seq_tick(uint32_t n)         /* each block, before its notes */
{
    uint32_t k;
    char c, next;
    if (seq_now != seq_want) {           /* another friend's, or none: the keys held let go of */
        seq_clear();
        seq_now = seq_want;
    }
    if (!seq_now) {
        seq_len = 0;
        return;
    }
    seq_clock(n);
    c = seq_now->step[sq.cur % seq_now->n];
    next = seq_now->step[(sq.cur + 1u) % seq_now->n];
    if (sq.cur != seq_last) {            /* a step begins */
        seq_last = sq.cur;
        for (k = 0; k < sk_n; k++)
            if (!sk[k].skip && c != '-')
                seq_hush(k);
        for (k = 0; k < sk_n; k++) {
            if (!sk[k].skip && c != '-' && c != '.')
                seq_sound(k, seq_note(sk[k].key, c));
            sk[k].skip = sk[k].fresh = 0;   /* (a hit that stood for this step ends as this step's notes do) */
        }
    }
    if (next != '-' && sq.frac * 100.0f >= (float)seq_now->gate)   /* a note's end, short of the next step */
        for (k = 0; k < sk_n; k++)
            if (!sk[k].skip && !sk[k].fresh)
                seq_hush(k);
}

static int seq_key_on(int32_t key, uint32_t vel)   /* 0: not a sequence's (none now, or no room): a plain note */
{
    uint32_t k;
    if (!seq_now)
        return 0;
    for (k = 0; k < sk_n && sk[k].key != key; k++)
        ;
    if (k == SEQ_KEYS)
        return 0;
    if (k == sk_n) {
        if (!sk_n && !beat_on)           /* (the riff's own time starts here: seq_clock; LOOP's set it already) */
            seq_last = sq.cur;
        sk[k].key = (int16_t)key;
        sk[k].on = -1;
        sk[k].n = 0;
        sk_n++;
    }
    sk[k].n++;
    sk[k].vel = (uint8_t)vel;
    seq_hush(k);
    seq_sound(k, key);
    sk[k].skip = sq.frac > 1.0f - SEQ_EARLY;
    sk[k].fresh = 1;
    return 1;
}

static int seq_key_off(int32_t key)
{
    uint32_t k;
    for (k = 0; k < sk_n && sk[k].key != key; k++)
        ;
    if (k == sk_n)
        return 0;
    if (sk[k].n > 1u) {                  /* (another hand still holds it) */
        sk[k].n--;
        return 1;
    }
    seq_hush(k);
    for (; k + 1u < sk_n; k++)
        sk[k] = sk[k + 1u];
    sk_n--;
    return 1;
}

void wt_begin(uint32_t n)
{
    uint32_t i, q;
    blk_n = n > BLOCK_MAX ? BLOCK_MAX : n;
    b_lfo += b_pace * (float)blk_n / SR;     /* the buddy's own pace */
    if (b_lfo >= 1.0f)
        b_lfo -= 1.0f;
    warp_lfo += vprm[WV_WARP][2] * 8.0f * (float)blk_n / SR;   /* WOBBLE's pace: faster as it turns up */
    if (warp_lfo >= 1.0f)
        warp_lfo -= 1.0f;
    {                                    /* the buddy's level, eased: from none to all in about 25 ms */
        float want = b_ready && !b_hushed ? b_level : 0.0f, most = (float)blk_n * (1.0f / 1100.0f);
        b_l0 = b_ready ? b_l1 : 0.0f;
        b_l1 = b_ready ? b_l0 + fm_clampf(want - b_l0, -most, most) : 0.0f;
    }
    if (ready && snd)
        seq_tick(blk_n);
    for (q = 0; q < 2u; q++)
        while (q_r[q] != q_w[q]) {
            uint32_t ev = q_ev[q][q_r[q] % NQ];
            int32_t note = (int32_t)((ev >> 8) & 127u);
            q_r[q]++;
            if (!ready || !snd)
                continue;
            switch (ev >> 24) {
            case 4:                      /* a key that plays the friend's sequence, if it has one */
                if (seq_key_on(note, ev & 127u))
                    break;
                /* fall through */
            case 1:
                note_start(note, ev & 127u);
                break;
            case 2:
                if (!seq_key_off(note))
                    note_stop(note);
                break;
            default:
                sk_n = 0;
                n_held = 0;
                for (i = 0; i < WT_VOICES; i++)
                    if (vo[i].stage != ENV_OFF)
                        vo[i].stage = ENV_REL;
                break;
            }
        }
}

static void render(voice_t *v0, uint32_t nv, float (*out)[BLOCK_MAX])
{
    uint32_t i, k, c, n = blk_n;
    const wt_sound_t *s = snd;
    float base = fm_clampf(s->shape0 + (k_shape - 0.5f) * 1.2f, 0.0f, 1.0f);
    float sweep = s->sweep * k_swoosh * 2.0f;
    float wig = s->wiggle * k_wiggle * 2.0f, wig_inc = s->wiggle_hz * (0.5f + k_wiggle) / SR * (float)n;
    /* the voice pedals, once a block */
    uint32_t warp = vwant[WV_WARP], uni = vwant[WV_UNISON], glide = vwant[WV_GLIDE], filt = vwant[WV_FILTER];
    uint32_t copies = uni == 2u ? 5u : uni == 1u ? 3u : 1u;
    float wa = vprm[WV_WARP][0], we = vprm[WV_WARP][1], wmix = fm_minf(vprm[WV_WARP][3] * 2.0f, 1.0f);
    float det = vprm[WV_UNISON][0] * (uni == 2u ? 0.03f : 0.02f), spread = vprm[WV_UNISON][1] * 2.0f;
    float gk = 1.0f / (fm_exp2f(lerpf(-7.0f, 0.0f, vprm[WV_GLIDE][0])) * SR * 0.3f + 1.0f);
    float fc0 = fm_exp2f(lerpf(7.6f, 13.5f, vprm[WV_FILTER][0])), fq = lerpf(1.5f, 0.06f, vprm[WV_FILTER][1]);
    float fenv = (vprm[WV_FILTER][2] - 0.2f) * 6.0f, fkey = vprm[WV_FILTER][3] * 2.0f, sub = sub_l * 0.5f;
    float mul[COPIES], pan[COPIES], cg[COPIES], wob = 0.0f;
    float bl0 = b_ready ? b_l0 : 0.0f, bl1 = b_ready ? b_l1 : 0.0f, bl = fm_maxf(bl0, bl1), bmul = b_mul;
    float bstep = (bl1 - bl0) / (float)n;
    for (c = 0; c < copies; c++) {       /* each copy's tuning, place and level (BLEND: the outer ones), out from the middle */
        float o = copies == 1u ? 0.0f : ((float)c / (float)(copies - 1u)) * 2.0f - 1.0f;
        mul[c] = fm_exp2f(o * det);
        pan[c] = fm_clampf(0.5f + 0.5f * o * fm_minf(spread, 1.0f), 0.0f, 1.0f);
        cg[c] = copies == 1u ? 1.0f
                             : (o == 0.0f ? 1.0f : vprm[WV_UNISON][2] * 2.0f) * 1.5f / fm_sqrtf((float)copies) *
                                   (0.25f + 1.5f * vprm[WV_UNISON][3]);   /* (LEVEL: never silent) */
    }
    if (warp && vprm[WV_WARP][2] > 0.05f)    /* WOBBLE: the warp's amount swaying (wt_begin moves it) */
        wob = 0.3f * fm_sin_turns(warp_lfo);
    uint32_t eng = eng_on ? s->engine : WE_TABLE, arp_per = 1u;
    float fm_ratio = s->e1, air = eng == WE_AIR ? s->e1 : 0.0f;
    const float *arp_mul = ARP[(uint32_t)s->e2 & 3u];
    if (eng == WE_CHIP)
        arp_per = (uint32_t)(SR / fm_maxf(s->e1, 1.0f));
    float say_len = eng == WE_SAY ? wt_say_seconds(s) * SR * fm_exp2f((k_swoosh - 0.5f) * 2.0f) : 1.0f;
    for (i = 0; i < n; i++)
        out[0][i] = out[1][i] = 0.0f;
    for (k = 0; k < nv; k++) {
        voice_t *v = &v0[k];
        float pos, fp, ff, bff = 0.0f, env = v->env, vel = v->vel, warp_amt = 0.0f, ffc = 0.0f;
        uint32_t mip = v->mip, lmask, bmask = 0, fa = WT_FRAMES, bfa = WT_FRAMES;
        float lenf, blen = 0.0f, bfp = 0.0f, dfp, dbfp = 0.0f, dwa, dfc, inv_n = 1.0f / (float)n;
        const int16_t *a = 0, *b = 0, *ba = 0, *bb = 0;
        if (v->stage == ENV_OFF)
            continue;
        /* the place in the table, once a block: the envelope's sweep, the wiggle, how hard and how high */
        v->lfo += wig_inc;
        if (v->lfo >= 1.0f)
            v->lfo -= 1.0f;
        pos = fm_clampf(base + sweep * env + wig * fm_sin_turns(v->lfo) + (vel - 0.62f) * 0.3f + v->key * 0.12f,
                        0.0f, 1.0f);
        if (eng == WE_SAY) {             /* a word: from SHAPE's place through to its end, once, at its pace (SWOOSH:
                                            slower as it turns up), then held on its last sound */
            pos = fm_clampf(base + wig * fm_sin_turns(v->lfo) + (float)v->arp / say_len, 0.0f, 1.0f);
            v->arp += n;
        }
        v->pos = pos;
        fp = pos * (float)(WT_FRAMES - 1u);
        if (warp) {                      /* the warp's amount, the envelope adding to it */
            warp_amt = fm_clampf(wa + (we - 0.5f) * 1.6f * env + wob, 0.0f, 1.0f);
            if (warp == 1u && mip + 1u < WT_MIPS)
                mip++;                   /* (a synced wave is brighter: one width narrower) */
        }
        if (filt) {                      /* the filter's cutoff: the knob, the envelope, the key */
            float hz = fc0 * fm_exp2f(fenv * env + fkey * v->key * 1.5f);
            ffc = fm_minf(2.0f * fm_sin_turns(fm_minf(hz, 7000.0f) / SR * 0.5f), 1.2f);
        }
        if (bl > 0.0f) {                 /* the buddy: where it is in its table, as it moves */
            float bp = b_moves == WB_OWN ? fm_clampf(b_place + 0.45f * fm_sin_turns(b_lfo + (float)k * 0.13f), 0.0f, 1.0f)
                     : b_moves == WB_OPPOSITE ? 1.0f - pos : b_moves == WB_STILL ? b_place : pos;
            bfp = bp * (float)(WT_FRAMES - 1u);
            blen = (float)MIP_LEN(v->bmip);
            bmask = MIP_LEN(v->bmip) - 1u;
        }
        if (v->fresh) {                  /* a new note: from here, nothing to glide from */
            v->fresh = 0;
            v->fpl = fp;
            v->bfpl = bfp;
            v->wal = warp_amt;
            v->fcl = ffc;
        }
        dfp = (fp - v->fpl) * inv_n;     /* each a step a sample, to where this block's ends (the places: only when
                                            they move enough to matter, a fiftieth of a wave a block; less waits) */
        dbfp = (bfp - v->bfpl) * inv_n;
        if (fm_fabsf(fp - v->fpl) < 0.02f)
            dfp = 0.0f;
        if (fm_fabsf(bfp - v->bfpl) < 0.02f)
            dbfp = 0.0f;
        dwa = (warp_amt - v->wal) * inv_n;
        dfc = (ffc - v->fcl) * inv_n;
        fp = v->fpl;
        bfp = v->bfpl;
        warp_amt = v->wal;
        ffc = v->fcl;
        lenf = (float)MIP_LEN(mip);
        lmask = MIP_LEN(mip) - 1u;
        float ag = 0.0f, ar = 1.0f, again = 0.0f;
        if (eng == WE_AIR) {             /* AIR: a band pass at the note, tight at the start of the table, wide at its end */
            float fr0 = fm_minf(v->inc * bend_mul * (1.0f / 4294967296.0f), 0.2f), q;
            ag = FM_PI * fr0 * (1.0f + 3.29f * fr0 * fr0);
            q = s->e2 * (1.0f - 0.9f * pos) + 1.0f;
            ar = 1.0f / q;
            again = 2.3f * fm_sqrtf(q);  /* (narrow lets less noise through: made up) */
        }
        fa = (uint32_t)fp;               /* the two waves the place is between */
        if (fa >= WT_FRAMES - 1u)
            fa = WT_FRAMES - 2u;
        a = wave_at(mip, fa);
        b = wave_at(mip, fa + 1u);
        ff = fp - (float)fa;
        if (bl > 0.0f) {
            bfa = (uint32_t)bfp;
            if (bfa >= WT_FRAMES - 1u)
                bfa = WT_FRAMES - 2u;
            ba = wave_in(tab_b, v->bmip, bfa);
            bb = wave_in(tab_b, v->bmip, bfa + 1u);
            bff = bfp - (float)bfa;
        }
        float mainl = 1.0f - 0.35f * bl0, bgain = 1.6f * bl0;   /* (the friend a little quieter over its buddy) */
        for (i = 0; i < n; i++) {
            float l = 0.0f, r = 0.0f, inc;
            warp_amt += dwa;
            ffc += dfc;
            if (dfp != 0.0f) {           /* the place gliding: the waves looked up again only when they change */
                uint32_t f0;
                fp += dfp;
                f0 = (uint32_t)fp;
                if (f0 >= WT_FRAMES - 1u)
                    f0 = WT_FRAMES - 2u;
                if (f0 != fa) {
                    fa = f0;
                    a = wave_at(mip, f0);
                    b = wave_at(mip, f0 + 1u);
                }
                ff = fp - (float)f0;
            }
            switch (v->stage) {
            case ENV_ATT:
                v->ramp += att_k;
                if (v->ramp >= 1.0f) {
                    env = 1.0f;
                    v->stage = ENV_DEC;
                } else {
                    env = v->ramp * v->ramp * (3.0f - 2.0f * v->ramp);
                }
                break;
            case ENV_DEC:
                env += (sus_l - env) * dec_k * 4.0f;
                if (env - sus_l < 0.001f)
                    v->stage = ENV_SUS;
                break;
            case ENV_REL:
                env -= env * rel_k * 4.0f + 0.00001f;
                if (env <= 0.0f) {
                    env = 0.0f;
                    v->stage = ENV_OFF;
                    v->note = -1;
                }
                break;
            default:
                break;
            }
            if (glide)
                v->inc += (v->tinc - v->inc) * gk;
            else
                v->inc = v->tinc;
            inc = v->inc * bend_mul;
            if (eng == WE_CHIP)          /* CHIP: the note's chord a step at a time */
                inc *= arp_mul[(v->arp++ / arp_per) & 3u];
            float idx = 0.0f;
            if (eng == WE_FM) {          /* FM: how hard the modulator pushes, by the place in the table (e2 < 0: the
                                            other way, hardest at the start), less for high notes */
                float place = ((float)fa + ff) * (1.0f / (float)(WT_FRAMES - 1u));
                idx = (s->e2 >= 0.0f ? s->e2 * place : -s->e2 * (1.0f - place)) * (1.0f / 6.2831853f) *
                      (1.0f - 0.5f * fm_maxf(v->key, 0.0f));
            }
            for (c = 0; c < copies; c++) {
                uint32_t ph = v->ph[c], j;
                float x = (float)ph * (1.0f / 4294967296.0f), fr, sa, sb, y;
                if (warp == 1u) {        /* SYNC: the wave restarted up to eight times a cycle */
                    float q = x * (1.0f + warp_amt * 7.0f);
                    x = x + (q - fm_floorf(q) - x) * wmix;
                } else if (warp == 2u) { /* BEND: the wave's first half squeezed, its second stretched */
                    float d = 0.5f - 0.47f * warp_amt, bx = x < d ? 0.5f * x / d : 0.5f + 0.5f * (x - d) / (1.0f - d);
                    x = x + (bx - x) * wmix;
                }
                if (eng == WE_FM) {      /* FM: a sine, its phase pushed by another at the ratio */
                    float m = sin_lut((float)v->mph[c] * (1.0f / 4294967296.0f));
                    y = sin_lut(x + idx * m) * 30000.0f * cg[c];
                    v->mph[c] += (uint32_t)(inc * mul[c] * fm_ratio);
                } else {
                    x *= lenf;
                    j = (uint32_t)x & lmask;
                    fr = x - fm_floorf(x);
                    sa = (float)a[j] + ((float)a[j + 1u] - (float)a[j]) * fr;
                    sb = (float)b[j] + ((float)b[j + 1u] - (float)b[j]) * fr;
                    y = (sa + (sb - sa) * ff) * cg[c];
                }
                l += y * (1.0f - pan[c]);
                r += y * pan[c];
                v->ph[c] = ph + (uint32_t)(inc * mul[c]);
            }
            if (copies == 1u)            /* (one copy: in the middle, as loud as before) */
                l = r = l * 2.0f;
            if (eng == WE_AIR) {         /* AIR: breath at the note, over a little of the table */
                float nz, hp, bp;
                v->arng ^= v->arng << 13;
                v->arng ^= v->arng >> 17;
                v->arng ^= v->arng << 5;
                nz = (float)(int32_t)v->arng * (1.0f / 2147483648.0f);
                hp = (nz - ar * v->as1 - ag * v->as1 - v->as2) / (1.0f + ar * ag + ag * ag);
                bp = ag * hp + v->as1;
                v->as1 = ag * hp + bp;
                v->as2 += 2.0f * ag * bp;
                v->as2 = fm_clampf(v->as2, -8.0f, 8.0f);
                bp = bp * ar * again * 30000.0f * air;
                l = l * (1.0f - air) + bp;
                r = r * (1.0f - air) + bp;
            }
            if (bl > 0.0f) {             /* the buddy, one copy, in the middle; the friend a little quieter under it */
                uint32_t bj;
                float bx = (float)v->bph * (1.0f / 4294967296.0f) * blen, bfr, s0, s1, yb;
                if (dbfp != 0.0f) {
                    uint32_t bf0;
                    bfp += dbfp;
                    bf0 = (uint32_t)bfp;
                    if (bf0 >= WT_FRAMES - 1u)
                        bf0 = WT_FRAMES - 2u;
                    if (bf0 != bfa) {
                        bfa = bf0;
                        ba = wave_in(tab_b, v->bmip, bf0);
                        bb = wave_in(tab_b, v->bmip, bf0 + 1u);
                    }
                    bff = bfp - (float)bf0;
                }
                bj = (uint32_t)bx & bmask;
                bfr = bx - fm_floorf(bx);
                s0 = (float)ba[bj] + ((float)ba[bj + 1u] - (float)ba[bj]) * bfr;
                s1 = (float)bb[bj] + ((float)bb[bj + 1u] - (float)bb[bj]) * bfr;
                yb = (s0 + (s1 - s0) * bff) * bgain;
                l = l * mainl + yb;
                r = r * mainl + yb;
                mainl -= 0.35f * bstep;
                bgain += 1.6f * bstep;
                v->bph += (uint32_t)(inc * bmul);
            }
            if (sub > 0.0f) {            /* the sub: a sine an octave down */
                float sv = sin_t[v->sph >> 23] * 32000.0f * sub;
                l += sv;
                r += sv;
                v->sph += (uint32_t)(inc * 0.5f);
            }
            if (filt) {                  /* a resonant filter (Chamberlin's state variable), left and right */
                uint32_t ch;
                float io[2] = {l, r};
                for (ch = 0; ch < 2u; ch++) {
                    float hp = io[ch] * (1.0f / 32768.0f) - v->lp[ch] - fq * v->bp[ch];
                    v->bp[ch] += ffc * hp;
                    v->lp[ch] += ffc * v->bp[ch];
                    v->bp[ch] = fm_clampf(v->bp[ch], -4.0f, 4.0f);
                    v->lp[ch] = fm_clampf(v->lp[ch], -4.0f, 4.0f);
                    io[ch] = (filt == 1u ? v->lp[ch] : hp * 1.8f) * 32768.0f;   /* (the high pass made up) */
                }
                l = io[0];
                r = io[1];
            }
            out[0][i] += l * env * vel;
            out[1][i] += r * env * vel;
        }
        v->env = env;
        v->fpl = fp;                     /* (where this block ended: the next glides on from it) */
        v->bfpl = bfp;
        v->wal = warp_amt;
        v->fcl = ffc;
    }
}

void wt_voices_a(void)
{
    if (ready && snd)
        render(&vo[0], WT_VOICES / 2u, buf_a);
    else
        for (uint32_t i = 0; i < blk_n; i++)
            buf_a[0][i] = buf_a[1][i] = 0.0f;
}
void wt_voices_b(void)
{
    if (ready && snd)
        render(&vo[WT_VOICES / 2u], WT_VOICES / 2u, buf_b);
    else
        for (uint32_t i = 0; i < blk_n; i++)
            buf_b[0][i] = buf_b[1][i] = 0.0f;
}
void wt_drop_b(void)
{
    for (uint32_t i = 0; i < blk_n; i++)
        buf_b[0][i] = buf_b[1][i] = 0.0f;
}

/* The beat: four bars of sixteen steps a groove (GROOVE, from tools/grooves.py: the drums' lanes, bars 1 to 3 and a
 * fill for bar 4, and a bass that walks four bars of chords on the white keys), round and round. LOFI is
 * CHORDS' (slow and swung, its bass on each bar's root: wt_beat_roots); the rest are for playing over (wt_beat_style,
 * HOME + PRESET in app.c), more today's than Rainbow mode's: boom bap, trap, house, breaks, slide, dembow, drum and
 * bass, afrobeats, jersey club, garage, amapiano, baile funk, dancehall, new jack swing. The drums are Plaits' 808 kick, snare and hi-hat (drums.c); a clap is the snare all noise, an open
 * hat the hat let ring, a rim the count-in's woodblock. The bass is a soft triangle, or an 808: a sine that drops
 * into its note and rings, driven. Hats: x closed, o open, r a roll of two, t of three. Bass: a MIDI note, 0 a rest,
 * 1 holds, 2 the bar's root (LOFI). Made here in the render, so it keeps time whatever the screen is doing. Mono,
 * after the pedalboard: the pedals leave it dry. And the click a count-in makes (wt_click). */
typedef struct {
    const char *name;
    uint8_t bpm, swing, by8, is808;      /* tempo; swing in hundredths of a step, on 16ths (or eighths: by8); the bass */
    const char *kick, *snare, *clap, *hat, *rim;   /* bars 1 to 3, then bar 4: 32 characters */
    uint8_t bass[64];                    /* all four bars */
} groove_t;
#include "grooves.h"                     /* (tools/grooves.py) */
#define NGROOVES (sizeof GROOVE / sizeof GROOVE[0])
static volatile uint32_t beat_style;
static volatile uint8_t beat_root[4];
static float bass_ph, bass_f, bass_f0, bass_e, bass_lp, bass_dec;
static dr_kick_t dk;
static dr_snare_t ds, dclick, dclap;
static dr_hat_t dh;
static uint32_t kick_live, snare_live, hat_live, click_live, clap_live;   /* samples each still sounds for */
static uint32_t hat_more, hat_gap, hat_wait;   /* a roll's hits still to come, how far apart, and the wait for the next */
static volatile uint32_t click_req;      /* clicks asked for (wt_click): the render takes them */
static uint32_t click_done;
static volatile float click_acc;

void wt_beat(int on, float bpm)
{
    if (on && !beat_on) {
        beat_steps = 0;
        beat_left = 0.0f;
    }
    beat_bpm = fm_clampf(bpm, 40.0f, 200.0f);
    beat_on = on;
}

void wt_beat_style(uint32_t s) { beat_style = s < NGROOVES ? s : 0u; }
uint32_t wt_grooves(void) { return NGROOVES; }
const char *wt_groove_name(uint32_t s) { return GROOVE[s < NGROOVES ? s : 0u].name; }
float wt_groove_bpm(uint32_t s) { return (float)GROOVE[s < NGROOVES ? s : 0u].bpm; }
void wt_beat_top(void) { beat_restart = 1; }   /* the render (LOOP): the bar from its start, now */

void wt_beat_roots(const uint8_t *pc)   /* four bars' roots, pitch classes */
{
    uint32_t i;
    for (i = 0; i < 4u; i++)
        beat_root[i] = (uint8_t)(pc[i] % 12u);
}

float wt_beat_pos(void)                  /* beats since it started (-1: off) */
{
    float step = 15.0f / beat_bpm * SR;
    return beat_on ? ((float)beat_steps - 1.0f + (1.0f - beat_left / step)) * 0.25f : -1.0f;
}

void wt_click(float accent)              /* main loop: a count-in's click, at the next block */
{
    click_acc = accent;
    click_req++;
}

void wt_drum(uint32_t which, float accent)   /* the render: a drum now; 0 kick, 1 snare, 2 hat, 3 click, 4 clap, 5 open */
{
    switch (which) {
    case 0:
        dr_kick_hit(&dk, accent);
        kick_live = (uint32_t)(1.2f * SR);
        break;
    case 1:
        dr_snare_hit(&ds, accent, 190.0f, 0.55f, 0.35f);
        snare_live = (uint32_t)(0.6f * SR);
        break;
    case 2:
    case 5:
        dr_hat_hit(&dh, accent, 400.0f, 0.55f, which == 5u ? 0.55f : 0.18f, 0.25f);
        hat_live = (uint32_t)((which == 5u ? 0.8f : 0.35f) * SR);
        break;
    case 4:
        dr_snare_hit(&dclap, accent, 900.0f, 0.3f, 0.3f);
        clap_live = (uint32_t)(0.4f * SR);
        break;
    default:
        dr_snare_hit(&dclick, accent, 1250.0f, 0.2f, 0.12f);
        click_live = (uint32_t)(0.25f * SR);
        break;
    }
}

static int lane_hit(const char *lane, uint32_t i) { return lane && lane[i] && lane[i] != '.'; }

static void beat_step(const groove_t *g, uint32_t s4, float step)   /* a sixteenth of the four bars begins */
{
    uint32_t i = (s4 >= 48u ? 16u : 0u) + s4 % 16u;   /* (the lanes: bars 1 to 3, then bar 4's fill) */
    uint32_t b = g->bass[s4], root = b == 2u;
    int strong = (s4 & 3u) == 0u;
    if (lane_hit(g->kick, i))
        wt_drum(0u, strong ? 0.75f : 0.5f);
    if (lane_hit(g->snare, i))
        wt_drum(1u, 0.55f);
    if (lane_hit(g->clap, i))
        wt_drum(4u, 0.8f);
    if (lane_hit(g->rim, i))
        wt_drum(3u, 0.35f);
    if (lane_hit(g->hat, i)) {
        char h = g->hat[i];
        wt_drum(h == 'o' ? 5u : 2u, strong ? 0.55f : (s4 & 1u) ? 0.25f : 0.4f);
        hat_more = h == 'r' ? 1u : h == 't' ? 2u : 0u;   /* a roll: the rest of it inside the step */
        hat_gap = (uint32_t)(step / (float)(hat_more + 1u));
        hat_wait = hat_gap;
    }
    if (root)                            /* the bar's root (LOFI, CHORDS' lesson), low */
        b = 36u + beat_root[(beat_steps / 16u) % 4u];
    if (b > 2u) {
        float hz = 440.0f * fm_exp2f(((float)b - 69.0f) / 12.0f);
        bass_f0 = hz;
        bass_f = g->is808 ? hz * 2.0f : hz;   /* (an 808 drops into its note) */
        bass_e = 1.0f;
        bass_dec = g->is808 ? 0.99996f : root ? 0.99997f : 0.99985f;
    } else if (b == 0u) {
        bass_dec = 0.9985f;              /* a rest: the note before lets go */
    }
}

static void beat_block(float *l, float *r, uint32_t n)
{
    uint32_t i;
    const groove_t *g = &GROOVE[beat_style < NGROOVES ? beat_style : 0u];
    float step = 15.0f / beat_bpm * SR, sw = step * (float)g->swing * 0.01f;
    if (click_done != click_req) {
        click_done = click_req;
        wt_drum(3u, click_acc);
    }
    if (beat_restart) {                  /* the loop's top (two bars): bar 1 or bar 3, whichever is nearer */
        beat_restart = 0;
        beat_steps = (beat_steps + 16u) / 32u * 32u;
        beat_left = 0.0f;
    }
    if (!beat_on && !kick_live && !snare_live && !hat_live && !click_live && !clap_live && bass_e < 1e-4f)
        return;
    for (i = 0; i < n; i++) {
        float v = 0.0f;
        if (beat_on && (beat_left -= 1.0f) <= 0.0f) {   /* a sixteenth begins */
            uint32_t k = beat_steps++ % 64u;
            int late = g->by8 ? (k & 2u) != 0u : (k & 1u) != 0u;   /* (swung: the first of each pair long) */
            beat_left += step + (late ? -1.0f : 1.0f) * (g->by8 ? sw * 0.5f : sw);
            beat_step(g, k, step);
        }
        if (hat_more && --hat_wait == 0u) {   /* a roll's next hit */
            wt_drum(2u, 0.3f);
            hat_more--;
            hat_wait = hat_gap;
        }
        if (kick_live) {
            kick_live--;
            v += dr_kick(&dk, 52.0f, 0.35f, 0.42f, 0.8f, 0.25f) * 1.4f;
        }
        if (snare_live) {
            snare_live--;
            v += dr_snare(&ds, 0.35f, 0.55f) * 0.32f;
        }
        if (clap_live) {
            clap_live--;
            v += dr_snare(&dclap, 0.3f, 1.0f) * 0.45f;
        }
        if (hat_live) {
            hat_live--;
            v += dr_hat(&dh) * 0.2f;
        }
        if (click_live) {
            click_live--;
            v += dr_snare(&dclick, 0.12f, 0.0f) * 0.3f;
        }
        if (bass_e > 1e-4f) {
            if (g->is808) {              /* an 808: a sine dropping into its note, ringing, a little driven */
                float s;
                bass_f += (bass_f0 - bass_f) * 0.0012f;
                bass_ph += bass_f / SR;
                bass_ph -= fm_floorf(bass_ph);
                s = fm_sin_turns(bass_ph) * bass_e * 1.6f;
                v += s / (1.0f + fm_fabsf(s)) * 0.6f;
            } else {                     /* a round bass: a triangle, softened */
                float tri;
                bass_ph += bass_f / SR;
                bass_ph -= fm_floorf(bass_ph);
                tri = 4.0f * fm_fabsf(bass_ph - 0.5f) - 1.0f;
                bass_lp += (tri - bass_lp) * 0.08f;
                v += bass_lp * bass_e * 0.45f;
            }
            bass_e *= bass_dec;
        }
        v *= g == GROOVE ? 1.0f : 0.75f;   /* (a groove to play over sits under the friend: CHORDS' as it was) */
        l[i] += v;
        r[i] += v;
    }
}

void wt_end(int32_t *lr, uint32_t n, float gain)
{
    static float bl[BLOCK_MAX], br[BLOCK_MAX];
    uint32_t i;
    float g = gain * 8388607.0f / 1.2f, pk = 0.0f;
    if (n > blk_n)
        n = blk_n;
    if (n > BLOCK_MAX)
        n = BLOCK_MAX;
    for (i = 0; i < n; i++) {            /* the halves a little apart */
        bl[i] = (buf_a[0][i] * 0.58f + buf_b[0][i] * 0.42f) * (0.22f / 32768.0f);
        br[i] = (buf_a[1][i] * 0.42f + buf_b[1][i] * 0.58f) * (0.22f / 32768.0f);
    }
    fx_block(bl, br, n);                 /* the pedalboard (fx.c) */
    beat_block(bl, br, n);               /* the games' beat, dry */
    for (i = 0; i < n; i++) {            /* then a soft ceiling: tanh */
        if (fm_fabsf(bl[i]) > pk)
            pk = fm_fabsf(bl[i]);
        lr[2 * i] = (int32_t)(fm_tanhf(bl[i] * 1.2f) * g);
        lr[2 * i + 1] = (int32_t)(fm_tanhf(br[i] * 1.2f) * g);
    }
    lvl_smooth += (fm_minf(pk, 1.0f) - lvl_smooth) * 0.2f;
}

/* ------------------------------------------------------------ for the screen --- */
uint32_t wt_sounding(void)
{
    uint32_t v, m = 0;
    for (v = 0; v < WT_VOICES; v++)
        if (vo[v].stage != ENV_OFF)
            m |= 1u << v;
    return m;
}
float wt_pos(void)
{
    uint32_t v, best_age = 0;
    float p = -1.0f;
    for (v = 0; v < WT_VOICES; v++)
        if (vo[v].stage != ENV_OFF && vo[v].age >= best_age) {
            best_age = vo[v].age;
            p = vo[v].pos;
        }
    return p;
}
int32_t wt_newest(void)
{
    uint32_t v, best_age = 0;
    int32_t n = -1;
    for (v = 0; v < WT_VOICES; v++)
        if (vo[v].stage != ENV_OFF && vo[v].stage != ENV_REL && vo[v].age >= best_age) {
            best_age = vo[v].age;
            n = vo[v].note;
        }
    return n;
}
int32_t wt_voice_note(uint32_t v) { return v < WT_VOICES && vo[v].stage != ENV_OFF ? vo[v].note : -1; }
float wt_level(void) { return lvl_smooth; }
