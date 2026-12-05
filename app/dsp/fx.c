/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: the pedalboard (fx.h). Each pedal fades in and out over about 20 ms, and when its flavour changes it
 * fades out, switches and fades back in, so a tap never clicks. Its delay lines live in the pool.
 *
 *   ECHO     ECHO: a dark tape echo, a little wobbly, each repeat softer and duller. PING PONG: brighter repeats
 *            bouncing left, right, left.
 *   MOD      CHORUS: two slowly moving copies, wide. JET: a slow jet-plane flanger.
 *   DRIVE    DRIVE: a valve amp turned up. FUZZ: a fuzz pedal, hard and buzzy, with a ghost an octave up.
 *   WOBBLE   TREMOLO: the volume pulses. VIBRATO: the pitch wobbles.
 *   VERB     REVERSE: a reverb played backwards, swelling into each sound (Album 01's favourite). HALL: a big hall.
 *   LOFI     CRUSH: fewer, coarser samples, a toy computer. RADIO: only the middle, as from a little old radio. */
#include "fx.h"
#include "plat.h"
#include "fastmath.h"

#define SR 44100.0f
#define ECHO_N 26460u                    /* 0.6 s */
#define REV_W 13230u                     /* the reverse reverb's window: 0.3 s */
#define MOD_N 2048u                      /* chorus, jet: up to 46 ms */
#define VIB_N 1024u
static const uint16_t COMB_N[4] = {1116, 1188, 1277, 1356};   /* the reverb's combs and all-passes (Freeverb's) */
static const uint16_t AP_N[4] = {556, 441, 579, 464};

static int16_t echo_buf[ECHO_N] PLAT_POOL;
static int16_t rev_buf[2u * REV_W] PLAT_POOL;
static float mod_l[MOD_N] PLAT_POOL, mod_r[MOD_N] PLAT_POOL, vib_l[VIB_N] PLAT_POOL, vib_r[VIB_N] PLAT_POOL;
static float comb[4][1356] PLAT_POOL, ap[4][579] PLAT_POOL;

static volatile uint8_t want[FX_SLOTS];  /* the main loop's choice */
static uint8_t cur[FX_SLOTS];            /* the render's: what each pedal plays now */
static float mix[FX_SLOTS];              /* how far in each is, 0..1 */
static uint32_t echo_w, mod_w, vib_w, rev_w, comb_i[4], ap_i[4], crush_n;
static float echo_lp, echo_ph, mod_ph, vib_ph, trem_ph, comb_lp[4], tone_l, tone_r, crush_l, crush_r;
static float hp_l, hpx_l, bp_l, bp_r, dc_l, dc_r, rev_c[2] = {0.0f, (float)(REV_W / 2u)};
static uint32_t rev_a[2];

static const char *const NAME[FX_SLOTS][2] = {
    {"ECHO", "PING PONG"}, {"CHORUS", "JET"}, {"DRIVE", "FUZZ"}, {"TREMOLO", "VIBRATO"}, {"REVERSE", "HALL"},
    {"CRUSH", "RADIO"}};

void fx_set(uint32_t slot, uint32_t flavour)
{
    if (slot < FX_SLOTS)
        want[slot] = (uint8_t)(flavour > 2u ? 0u : flavour);
}
uint32_t fx_get(uint32_t slot) { return slot < FX_SLOTS ? want[slot] : 0u; }
const char *fx_name(uint32_t slot, uint32_t flavour)
{
    return slot < FX_SLOTS && flavour >= 1u && flavour <= 2u ? NAME[slot][flavour - 1u] : "OFF";
}

void fx_panic(void)
{
    uint32_t i, k;
    for (i = 0; i < ECHO_N; i++)
        echo_buf[i] = 0;
    for (i = 0; i < 2u * REV_W; i++)
        rev_buf[i] = 0;
    for (i = 0; i < MOD_N; i++)
        mod_l[i] = mod_r[i] = 0.0f;
    for (i = 0; i < VIB_N; i++)
        vib_l[i] = vib_r[i] = 0.0f;
    for (k = 0; k < 4u; k++) {
        for (i = 0; i < 1356u; i++)
            comb[k][i] = 0.0f;
        for (i = 0; i < 579u; i++)
            ap[k][i] = 0.0f;
        comb_lp[k] = 0.0f;
    }
    echo_lp = 0.0f;
}

static float rd(const float *b, uint32_t len, uint32_t w, float back)   /* a delay line read `back` samples ago */
{
    float p = (float)(w + len) - back;
    uint32_t i = (uint32_t)p;
    float f = p - (float)i, a = b[i % len], c = b[(i + 1u) % len];
    return a + (c - a) * f;
}

static float reverb(float in, float fb, float damp)   /* Freeverb's four combs, in parallel */
{
    float out = 0.0f;
    uint32_t k;
    for (k = 0; k < 4u; k++) {
        float y = comb[k][comb_i[k]];
        comb_lp[k] = y + (comb_lp[k] - y) * damp;
        comb[k][comb_i[k]] = in + comb_lp[k] * fb;
        if (++comb_i[k] >= COMB_N[k])
            comb_i[k] = 0;
        out += y;
    }
    return out * 0.25f;
}
static float allpass(uint32_t k, float in)
{
    float y = ap[k][ap_i[k]], o = y - in;
    ap[k][ap_i[k]] = in + y * 0.5f;
    if (++ap_i[k] >= AP_N[k])
        ap_i[k] = 0;
    return o;
}

void fx_block(float *l, float *r, uint32_t n)
{
    uint32_t s, i;
    for (s = 0; s < FX_SLOTS; s++)       /* a change: fade out, switch, fade back in (an echo or reverb fresh) */
        if (want[s] != cur[s] && mix[s] < 0.002f) {
            if (!cur[s] && (s == FX_ECHO || s == FX_VERB))
                fx_panic();
            cur[s] = want[s];
        }
    for (i = 0; i < n; i++) {
        float x = l[i], y = r[i];
        for (s = 0; s < FX_SLOTS; s++) { /* each pedal eases toward on or off: about 20 ms */
            float t = (cur[s] && want[s] == cur[s]) ? 1.0f : 0.0f;
            mix[s] += (t - mix[s]) * 0.0012f;
        }
        if (cur[FX_DRIVE] && mix[FX_DRIVE] > 0.0005f) {   /* ---- DRIVE, FUZZ */
            float a, b;
            if (cur[FX_DRIVE] == 1u) {   /* a valve amp: a soft, lopsided clip, the top rolled off */
                a = (fm_tanhf(x * 4.0f + 0.15f) - 0.149f) * 0.55f;
                b = (fm_tanhf(y * 4.0f + 0.15f) - 0.149f) * 0.55f;
                tone_l += (a - tone_l) * 0.45f;
                tone_r += (b - tone_r) * 0.45f;
            } else {                     /* a fuzz: clipped hard, and a ghost an octave up (the wave folded) */
                a = fm_clampf(x * 30.0f + 0.1f, -0.6f, 0.5f) - 0.1f + 0.35f * fm_fabsf(fm_clampf(x * 6.0f, -1.0f, 1.0f));
                b = fm_clampf(y * 30.0f + 0.1f, -0.6f, 0.5f) - 0.1f + 0.35f * fm_fabsf(fm_clampf(y * 6.0f, -1.0f, 1.0f));
                a -= dc_l += (a - dc_l) * 0.0005f;   /* (the octave ghost lifts it: kept centred) */
                b -= dc_r += (b - dc_r) * 0.0005f;
                tone_l += (a * 0.45f - tone_l) * 0.3f;
                tone_r += (b * 0.45f - tone_r) * 0.3f;
            }
            x += (tone_l - x) * mix[FX_DRIVE];
            y += (tone_r - y) * mix[FX_DRIVE];
        }
        if (cur[FX_LOFI] && mix[FX_LOFI] > 0.0005f) {     /* ---- CRUSH, RADIO */
            float a, b;
            if (cur[FX_LOFI] == 1u) {    /* every fifth sample held, coarse steps of loudness */
                if (++crush_n >= 5u) {
                    crush_n = 0;
                    crush_l = fm_floorf(x * 160.0f + 0.5f) * (1.0f / 160.0f);
                    crush_r = fm_floorf(y * 160.0f + 0.5f) * (1.0f / 160.0f);
                }
                a = crush_l;
                b = crush_r;
            } else {                     /* the middle only (about 400 Hz to 3 kHz), one speaker, a little crackle */
                float m = (x + y) * 0.5f;
                hp_l = 0.945f * (hp_l + m - hpx_l);   /* low cut */
                hpx_l = m;
                bp_l += (hp_l - bp_l) * 0.35f;       /* high cut */
                bp_r += (bp_l - bp_r) * 0.35f;
                a = b = fm_tanhf(bp_r * 3.0f) * 1.1f;
            }
            x += (a - x) * mix[FX_LOFI];
            y += (b - y) * mix[FX_LOFI];
        }
        if (cur[FX_WOBBLE] && mix[FX_WOBBLE] > 0.0005f) { /* ---- TREMOLO, VIBRATO */
            if (cur[FX_WOBBLE] == 1u) {  /* the volume pulses six times a second */
                float g;
                trem_ph += 6.0f / SR;
                if (trem_ph >= 1.0f)
                    trem_ph -= 1.0f;
                g = 1.0f - mix[FX_WOBBLE] * 0.7f * (0.5f + 0.5f * fm_sin_turns(trem_ph));
                x *= g;
                y *= g;
            } else {                     /* the pitch wobbles: a short delay, swaying */
                float d;
                vib_ph += 5.5f / SR;
                if (vib_ph >= 1.0f)
                    vib_ph -= 1.0f;
                vib_l[vib_w] = x;
                vib_r[vib_w] = y;
                d = 200.0f + 130.0f * fm_sin_turns(vib_ph);
                x += (rd(vib_l, VIB_N, vib_w, d) - x) * mix[FX_WOBBLE];
                y += (rd(vib_r, VIB_N, vib_w, d) - y) * mix[FX_WOBBLE];
                vib_w = (vib_w + 1u) % VIB_N;
            }
        }
        if (cur[FX_MOD] && mix[FX_MOD] > 0.0005f) {       /* ---- CHORUS, JET */
            float a, b;
            if (cur[FX_MOD] == 1u) {     /* two copies, 15 ms back, swaying slowly, left and right apart */
                mod_ph += 0.8f / SR;
                if (mod_ph >= 1.0f)
                    mod_ph -= 1.0f;
                mod_l[mod_w] = x;
                mod_r[mod_w] = y;
                a = rd(mod_l, MOD_N, mod_w, 660.0f + 180.0f * fm_sin_turns(mod_ph));
                b = rd(mod_r, MOD_N, mod_w, 660.0f + 180.0f * fm_sin_turns(mod_ph + 0.25f));
                a = (x + a) * 0.72f;
                b = (y + b) * 0.72f;
            } else {                     /* a jet: 1 to 7 ms, swept slowly, fed back hard */
                float d;
                mod_ph += 0.12f / SR;
                if (mod_ph >= 1.0f)
                    mod_ph -= 1.0f;
                d = 44.0f + 130.0f * (0.5f + 0.5f * fm_sin_turns(mod_ph));
                a = rd(mod_l, MOD_N, mod_w, d);
                b = rd(mod_r, MOD_N, mod_w, d + 9.0f);
                mod_l[mod_w] = x + a * 0.72f;
                mod_r[mod_w] = y + b * 0.72f;
                a = (x + a) * 0.6f;
                b = (y + b) * 0.6f;
            }
            mod_w = (mod_w + 1u) % MOD_N;
            x += (a - x) * mix[FX_MOD];
            y += (b - y) * mix[FX_MOD];
        }
        if (cur[FX_ECHO] && mix[FX_ECHO] > 0.0005f) {     /* ---- ECHO, PING PONG */
            float m = (x + y) * 0.5f, k = mix[FX_ECHO], a, b;   /* (the repeats fade with the pedal) */
            if (cur[FX_ECHO] == 1u) {    /* tape: 380 ms, a wobble, each repeat duller and a little worn */
                float d;
                echo_ph += 0.5f / SR;
                if (echo_ph >= 1.0f)
                    echo_ph -= 1.0f;
                d = 16758.0f + 50.0f * fm_sin_turns(echo_ph);
                a = (float)echo_buf[(echo_w + ECHO_N - (uint32_t)d) % ECHO_N] * (1.0f / 16384.0f);
                echo_lp += (a - echo_lp) * 0.3f;
                b = fm_tanhf(m + echo_lp * 0.58f);
                echo_buf[echo_w] = (int16_t)(b * 16384.0f);
                x += echo_lp * 0.8f * k;
                y += echo_lp * 0.8f * k;
            } else {                     /* ping pong: 290 ms to the left, 580 ms to the right, and round again */
                a = (float)echo_buf[(echo_w + ECHO_N - 12789u) % ECHO_N] * (1.0f / 16384.0f);
                b = (float)echo_buf[(echo_w + ECHO_N - 25578u) % ECHO_N] * (1.0f / 16384.0f);
                echo_lp += (b - echo_lp) * 0.6f;
                echo_buf[echo_w] = (int16_t)(fm_tanhf(m + echo_lp * 0.5f) * 16384.0f);
                x += a * 0.55f * k;
                y += b * 0.55f * k;
            }
            echo_w = (echo_w + 1u) % ECHO_N;
        }
        if (cur[FX_VERB] && mix[FX_VERB] > 0.0005f) {     /* ---- REVERSE, HALL */
            float m = (x + y) * 0.5f, k = mix[FX_VERB], w;
            if (cur[FX_VERB] == 1u) {    /* a reverb, recorded and played backwards in overlapping 0.3 s windows */
                uint32_t h;
                float o = 0.0f;
                w = allpass(1, allpass(0, reverb(m * 0.6f, 0.80f, 0.25f)));
                rev_buf[rev_w] = (int16_t)(fm_clampf(w, -1.9f, 1.9f) * 16384.0f);
                for (h = 0; h < 2u; h++) {
                    uint32_t c = (uint32_t)rev_c[h];
                    float g = fm_sin_turns((float)c * (0.5f / (float)REV_W));
                    o += (float)rev_buf[(rev_a[h] + 2u * REV_W - c - 1u) % (2u * REV_W)] * (1.0f / 16384.0f) * g * g;
                    if (++c >= REV_W) {
                        c = 0;
                        rev_a[h] = rev_w;
                    }
                    rev_c[h] = (float)c;
                }
                rev_w = (rev_w + 1u) % (2u * REV_W);
                x += o * 1.1f * k;
                y += o * 1.1f * k;
            } else {                     /* a big hall: long, a little dark, wide */
                w = reverb(m * 0.5f, 0.86f, 0.3f);
                x += allpass(1, allpass(0, w)) * 0.9f * k;
                y += allpass(3, allpass(2, w)) * 0.9f * k;
            }
        }
        l[i] = x;
        r[i] = y;
    }
}
