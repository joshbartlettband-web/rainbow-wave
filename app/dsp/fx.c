/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: the pedalboard (fx.h). Each pedal fades in and out over about 20 ms, and when its flavour changes it
 * fades out, switches and fades back in, so a tap never clicks. Each has four settings on the knobs (its button held),
 * each 0..1, 0.5 the sound it was made with; delay times glide to a new setting, the way a tape echo's do. Its delay
 * lines live in the pool.
 *
 *   ECHO     ECHO: a dark tape echo, a little wobbly, each repeat softer and duller. PING PONG: brighter repeats
 *            bouncing left, right, left. TIME, REPEATS, TONE, MIX.
 *   MOD      CHORUS: two slowly moving copies, wide. JET: a slow jet-plane flanger. RATE, DEPTH, SPREAD or FEEDBACK,
 *            MIX.
 *   DRIVE    DRIVE: a valve amp turned up. FUZZ: a fuzz pedal, hard and buzzy, with a ghost an octave up. GAIN, TONE,
 *            BIAS or OCTAVE, LEVEL.
 *   WOBBLE   TREMOLO: the volume pulses. VIBRATO: the pitch wobbles. RATE, DEPTH, SHAPE or SPREAD, PAN or MIX.
 *   VERB     REVERSE: a reverb played backwards, swelling into each sound (Album 01's favourite). HALL: a big hall.
 *            SIZE, TONE, WINDOW or WIDTH, MIX.
 *   LOFI     CRUSH: fewer, coarser samples, a toy computer. RADIO: only the middle, as from a little old radio.
 *            RATE or TUNE, BITS or WIDTH, NOISE, MIX. */
#include "fx.h"
#include "plat.h"
#include "fastmath.h"

#define SR 44100.0f
#define ECHO_N 26460u                    /* 0.6 s */
#define REV_W 13230u                     /* the reverse reverb's longest window: 0.3 s */
#define MOD_N 2048u                      /* chorus, jet: up to 46 ms */
#define VIB_N 1024u
static const uint16_t COMB_N[4] = {1116, 1188, 1277, 1356};   /* the reverb's combs and all-passes (Freeverb's) */
static const uint16_t AP_N[4] = {556, 441, 579, 464};

static int16_t echo_buf[ECHO_N] PLAT_POOL;
static int16_t rev_buf[2u * REV_W] PLAT_POOL;
static float mod_l[MOD_N] PLAT_POOL, mod_r[MOD_N] PLAT_POOL, vib_l[VIB_N] PLAT_POOL, vib_r[VIB_N] PLAT_POOL;
static float comb[4][1356] PLAT_POOL, ap[4][579] PLAT_POOL;

static volatile uint8_t want[FX_SLOTS];  /* the main loop's choice */
static volatile float prm[FX_SLOTS][4] = {{0.5f, 0.5f, 0.5f, 0.5f}, {0.5f, 0.5f, 0.5f, 0.5f}, {0.5f, 0.5f, 0.5f, 0.5f},
                                          {0.5f, 0.5f, 0.5f, 0.5f}, {0.5f, 0.5f, 0.5f, 0.5f}, {0.5f, 0.5f, 0.5f, 0.5f}};
static uint8_t cur[FX_SLOTS];            /* the render's: what each pedal plays now */
static float mix[FX_SLOTS];              /* how far in each is, 0..1 */
static uint32_t echo_w, mod_w, vib_w, rev_w, comb_i[4], ap_i[4], crush_n, noise = 22222u, rev_win = REV_W;
static float echo_d = 16758.0f, echo_lp, echo_ph, mod_ph, vib_ph, trem_ph, comb_lp[4], tone_l, tone_r, crush_l, crush_r;
static float hp_l, hpx_l, bp_l, bp_r, dc_l, dc_r, rev_c[2] = {0.0f, (float)(REV_W / 2u)};
static uint32_t rev_a[2];

static const char *const NAME[FX_SLOTS][2] = {
    {"ECHO", "PING PONG"}, {"CHORUS", "JET"}, {"DRIVE", "FUZZ"}, {"TREMOLO", "VIBRATO"}, {"REVERSE", "HALL"},
    {"CRUSH", "RADIO"}};
static const char *const PNAME[FX_SLOTS][2][4] = {
    {{"TIME", "REPEATS", "TONE", "MIX"}, {"TIME", "REPEATS", "TONE", "MIX"}},
    {{"RATE", "DEPTH", "SPREAD", "MIX"}, {"RATE", "DEPTH", "FEEDBACK", "MIX"}},
    {{"GAIN", "TONE", "BIAS", "LEVEL"}, {"GAIN", "TONE", "OCTAVE", "LEVEL"}},
    {{"RATE", "DEPTH", "SHAPE", "PAN"}, {"RATE", "DEPTH", "SPREAD", "MIX"}},
    {{"SIZE", "TONE", "WINDOW", "MIX"}, {"SIZE", "TONE", "WIDTH", "MIX"}},
    {{"RATE", "BITS", "NOISE", "MIX"}, {"TUNE", "WIDTH", "NOISE", "MIX"}}};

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
void fx_param(uint32_t slot, uint32_t k, float v)
{
    if (slot < FX_SLOTS && k < 4u)
        prm[slot][k] = fm_clampf(v, 0.0f, 1.0f);
}
const char *fx_param_name(uint32_t slot, uint32_t flavour, uint32_t k)
{
    return slot < FX_SLOTS && k < 4u ? PNAME[slot][flavour == 2u ? 1 : 0][k] : "";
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
static float rd16(const int16_t *b, uint32_t len, uint32_t w, float back)
{
    float p = (float)(w + len) - back;
    uint32_t i = (uint32_t)p;
    float f = p - (float)i, a = (float)b[i % len], c = (float)b[(i + 1u) % len];
    return (a + (c - a) * f) * (1.0f / 16384.0f);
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
static float hiss(void)                  /* white noise, -1 .. 1 */
{
    noise = noise * 1664525u + 1013904223u;
    return (float)(int32_t)noise * (1.0f / 2147483648.0f);
}
static float lerp(float a, float b, float t) { return a + (b - a) * t; }
static float oct(float p, float range) { return fm_exp2f((p - 0.5f) * range); }   /* 0.5: 1; each end range/2 octaves */

void fx_block(float *l, float *r, uint32_t n)
{
    uint32_t s, i;
    float p[FX_SLOTS][4];
    for (s = 0; s < FX_SLOTS; s++) {     /* a change: fade out, switch, fade back in (an echo or reverb fresh) */
        uint32_t k;
        if (want[s] != cur[s] && mix[s] < 0.002f) {
            if (!cur[s] && (s == FX_ECHO || s == FX_VERB))
                fx_panic();
            cur[s] = want[s];
        }
        for (k = 0; k < 4u; k++)
            p[s][k] = prm[s][k];
    }
    {
        /* the settings, once a block */
        const float *e = p[FX_ECHO], *m = p[FX_MOD], *d = p[FX_DRIVE], *w = p[FX_WOBBLE], *v = p[FX_VERB], *o = p[FX_LOFI];
        float echo_t = cur[FX_ECHO] == 2u ? lerp(2650.0f, 12789.0f, e[0]) * 2.0f : lerp(3500.0f, 26000.0f, e[0]);
        float echo_fb = lerp(0.1f, 0.92f, e[1]), echo_tone = lerp(0.05f, 0.85f, e[2] * e[2] * 1.15f);
        float echo_mix = e[3] * 1.6f;
        float mod_rate = cur[FX_MOD] == 2u ? 0.03f + 1.5f * m[0] * m[0] * m[0] : 0.1f + 3.9f * m[0] * m[0];
        float mod_depth = cur[FX_MOD] == 2u ? lerp(10.0f, 260.0f, m[1]) : m[1] * 360.0f;
        float mod_k3 = cur[FX_MOD] == 2u ? fm_minf(m[2] * 1.44f, 0.94f) : m[2] * 0.5f, mod_mix = m[3] * 2.0f;
        float drv_gain = (cur[FX_DRIVE] == 2u ? 30.0f : 4.0f) * oct(d[0], 4.0f), drv_tone = lerp(0.05f, 0.95f, d[1]);
        float drv_k3 = cur[FX_DRIVE] == 2u ? d[2] * 0.7f : d[2] * 0.3f, drv_level = 0.25f + 1.5f * d[3];   /* (never silent) */
        float wob_rate = (cur[FX_WOBBLE] == 2u ? 5.5f : 6.0f) * oct(w[0], 3.4f);
        float trem_depth = fm_minf(w[1] * 1.4f, 1.0f), trem_sq = 1.0f + fm_maxf(0.0f, w[2] - 0.5f) * 20.0f;
        float trem_pan = w[3] > 0.5f ? (w[3] - 0.5f) * 2.0f : 0.0f, vib_depth = w[1] * 260.0f;
        float vib_spread = w[2] * 0.5f, vib_mix = fm_minf(w[3] * 2.0f, 1.0f);
        float verb_fb = cur[FX_VERB] == 2u ? lerp(0.70f, 0.97f, v[0]) : lerp(0.62f, 0.96f, v[0]);
        float verb_damp = lerp(0.7f, 0.02f, v[1]), verb_mix = v[3] * 2.0f, verb_width = v[2] * 2.0f;
        uint32_t want_win = (uint32_t)lerp(4410.0f, (float)REV_W, fm_minf(v[2] * 1.2f, 1.0f));
        uint32_t crush_hold = 1u + (uint32_t)(15.0f * (1.0f - o[0]) * (1.0f - o[0]) + 0.5f);
        float crush_steps = fm_exp2f(lerp(2.5f, 11.0f, o[1])), lofi_noise = o[2] > 0.5f ? (o[2] - 0.5f) * 0.06f : 0.0f;
        float radio_lo = lerp(0.99f, 0.9f, o[0]), radio_hi = lerp(0.1f, 0.6f, fm_minf(1.0f, (o[0] * 0.5f + o[1] * 0.7f) / 1.2f));
        float lofi_mix = fm_minf(o[3] * 2.0f, 1.0f);
        for (i = 0; i < n; i++) {
            float x = l[i], y = r[i];
            for (s = 0; s < FX_SLOTS; s++) {   /* each pedal eases toward on or off: about 20 ms */
                float t = (cur[s] && want[s] == cur[s]) ? 1.0f : 0.0f;
                mix[s] += (t - mix[s]) * 0.0012f;
            }
            if (cur[FX_DRIVE] && mix[FX_DRIVE] > 0.0005f) {   /* ---- DRIVE, FUZZ */
                float a, b;
                if (cur[FX_DRIVE] == 1u) {   /* a valve amp: a soft clip, lopsided by BIAS, the top rolled off */
                    float bias = fm_tanhf(drv_k3);
                    a = (fm_tanhf(x * drv_gain + drv_k3) - bias) * 0.55f;
                    b = (fm_tanhf(y * drv_gain + drv_k3) - bias) * 0.55f;
                    dc_l += (a - dc_l) * 0.0005f;   /* (BIAS lifts it: kept centred) */
                    dc_r += (b - dc_r) * 0.0005f;
                    a -= dc_l;
                    b -= dc_r;
                } else {                 /* a fuzz: clipped hard, and a ghost an octave up (the wave folded) */
                    a = fm_clampf(x * drv_gain + 0.1f, -0.6f, 0.5f) - 0.1f + drv_k3 * fm_fabsf(fm_clampf(x * 6.0f, -1.0f, 1.0f));
                    b = fm_clampf(y * drv_gain + 0.1f, -0.6f, 0.5f) - 0.1f + drv_k3 * fm_fabsf(fm_clampf(y * 6.0f, -1.0f, 1.0f));
                    dc_l += (a - dc_l) * 0.0005f;   /* (the octave ghost lifts it: kept centred) */
                    dc_r += (b - dc_r) * 0.0005f;
                    a = (a - dc_l) * 0.45f;
                    b = (b - dc_r) * 0.45f;
                }
                tone_l += (a - tone_l) * drv_tone;
                tone_r += (b - tone_r) * drv_tone;
                x += (tone_l * drv_level - x) * mix[FX_DRIVE];
                y += (tone_r * drv_level - y) * mix[FX_DRIVE];
            }
            if (cur[FX_LOFI] && mix[FX_LOFI] > 0.0005f) {     /* ---- CRUSH, RADIO */
                float a, b, k = mix[FX_LOFI] * lofi_mix;
                if (cur[FX_LOFI] == 1u) {    /* samples held (RATE), coarse steps of loudness (BITS) */
                    if (++crush_n >= crush_hold) {
                        crush_n = 0;
                        crush_l = fm_floorf(x * crush_steps + 0.5f) / crush_steps;
                        crush_r = fm_floorf(y * crush_steps + 0.5f) / crush_steps;
                    }
                    a = crush_l + hiss() * lofi_noise;
                    b = crush_r + hiss() * lofi_noise;
                } else {                 /* the middle only (TUNE, WIDTH), one speaker, crackle (NOISE) */
                    float mm = (x + y) * 0.5f;
                    hp_l = radio_lo * (hp_l + mm - hpx_l);   /* low cut */
                    hpx_l = mm;
                    bp_l += (hp_l - bp_l) * radio_hi;       /* high cut */
                    bp_r += (bp_l - bp_r) * radio_hi;
                    a = b = fm_tanhf(bp_r * 3.0f) * 1.1f + (hiss() > 0.995f ? hiss() * lofi_noise * 8.0f : 0.0f);
                }
                x += (a - x) * k;
                y += (b - y) * k;
            }
            if (cur[FX_WOBBLE] && mix[FX_WOBBLE] > 0.0005f) { /* ---- TREMOLO, VIBRATO */
                if (cur[FX_WOBBLE] == 1u) {  /* the volume pulses (RATE, DEPTH), smooth or choppy (SHAPE), across (PAN) */
                    float sl, sr2;
                    trem_ph += wob_rate / SR;
                    if (trem_ph >= 1.0f)
                        trem_ph -= 1.0f;
                    sl = fm_tanhf(fm_sin_turns(trem_ph) * trem_sq) / fm_tanhf(trem_sq);
                    sr2 = sl + (fm_tanhf(fm_sin_turns(trem_ph + 0.5f) * trem_sq) / fm_tanhf(trem_sq) - sl) * trem_pan;
                    x *= 1.0f - mix[FX_WOBBLE] * trem_depth * (0.5f + 0.5f * sl);
                    y *= 1.0f - mix[FX_WOBBLE] * trem_depth * (0.5f + 0.5f * sr2);
                } else {                 /* the pitch wobbles: a short delay, swaying (RATE, DEPTH), apart (SPREAD) */
                    float k = mix[FX_WOBBLE] * vib_mix;
                    vib_ph += wob_rate / SR;
                    if (vib_ph >= 1.0f)
                        vib_ph -= 1.0f;
                    vib_l[vib_w] = x;
                    vib_r[vib_w] = y;
                    x += (rd(vib_l, VIB_N, vib_w, 300.0f + vib_depth * fm_sin_turns(vib_ph)) - x) * k;
                    y += (rd(vib_r, VIB_N, vib_w, 300.0f + vib_depth * fm_sin_turns(vib_ph + vib_spread)) - y) * k;
                    vib_w = (vib_w + 1u) % VIB_N;
                }
            }
            if (cur[FX_MOD] && mix[FX_MOD] > 0.0005f) {       /* ---- CHORUS, JET */
                float a, b, k = fm_minf(mix[FX_MOD] * mod_mix, 1.0f);
                mod_ph += mod_rate / SR;
                if (mod_ph >= 1.0f)
                    mod_ph -= 1.0f;
                if (cur[FX_MOD] == 1u) { /* two copies about 15 ms back, swaying, left and right apart (SPREAD) */
                    mod_l[mod_w] = x;
                    mod_r[mod_w] = y;
                    a = rd(mod_l, MOD_N, mod_w, 700.0f + mod_depth * fm_sin_turns(mod_ph));
                    b = rd(mod_r, MOD_N, mod_w, 700.0f + mod_depth * fm_sin_turns(mod_ph + mod_k3));
                    a = (x + a) * 0.72f;
                    b = (y + b) * 0.72f;
                } else {                 /* a jet: a few ms, swept (RATE, DEPTH), fed back (FEEDBACK) */
                    float dd = 44.0f + mod_depth * (0.5f + 0.5f * fm_sin_turns(mod_ph));
                    a = rd(mod_l, MOD_N, mod_w, dd);
                    b = rd(mod_r, MOD_N, mod_w, dd + 9.0f);
                    mod_l[mod_w] = x + a * mod_k3;
                    mod_r[mod_w] = y + b * mod_k3;
                    a = (x + a) * 0.6f;
                    b = (y + b) * 0.6f;
                }
                mod_w = (mod_w + 1u) % MOD_N;
                x += (a - x) * k;
                y += (b - y) * k;
            }
            if (cur[FX_ECHO] && mix[FX_ECHO] > 0.0005f) {     /* ---- ECHO, PING PONG */
                float mm = (x + y) * 0.5f, k = mix[FX_ECHO] * echo_mix, a, b;   /* (the repeats fade with the pedal) */
                echo_d += (echo_t - echo_d) * 0.00008f;   /* a new TIME glides, the way tape does */
                if (cur[FX_ECHO] == 1u) {    /* tape: a wobble, each repeat duller (TONE) and a little worn */
                    echo_ph += 0.5f / SR;
                    if (echo_ph >= 1.0f)
                        echo_ph -= 1.0f;
                    a = rd16(echo_buf, ECHO_N, echo_w, fm_minf(echo_d + 50.0f * fm_sin_turns(echo_ph), (float)ECHO_N - 2.0f));
                    echo_lp += (a - echo_lp) * echo_tone;
                    echo_buf[echo_w] = (int16_t)(fm_tanhf(mm + echo_lp * echo_fb) * 16384.0f);
                    x += echo_lp * k;
                    y += echo_lp * k;
                } else {                 /* ping pong: half the time to the left, the whole to the right, and round */
                    a = rd16(echo_buf, ECHO_N, echo_w, echo_d * 0.5f);
                    b = rd16(echo_buf, ECHO_N, echo_w, fm_minf(echo_d, (float)ECHO_N - 2.0f));
                    echo_lp += (b - echo_lp) * fm_minf(echo_tone * 1.6f, 1.0f);
                    echo_buf[echo_w] = (int16_t)(fm_tanhf(mm + echo_lp * echo_fb * 0.9f) * 16384.0f);
                    x += a * 0.7f * k;
                    y += echo_lp * 0.7f * k;
                }
                echo_w = (echo_w + 1u) % ECHO_N;
            }
            if (cur[FX_VERB] && mix[FX_VERB] > 0.0005f) {     /* ---- REVERSE, HALL */
                float mm = (x + y) * 0.5f, k = mix[FX_VERB] * verb_mix, wv;
                if (cur[FX_VERB] == 1u) {    /* a reverb, recorded and played backwards in overlapping windows */
                    uint32_t h;
                    float oo = 0.0f;
                    wv = allpass(1, allpass(0, reverb(mm * 0.6f, verb_fb, verb_damp)));
                    rev_buf[rev_w] = (int16_t)(fm_clampf(wv, -1.9f, 1.9f) * 16384.0f);
                    for (h = 0; h < 2u; h++) {
                        uint32_t c = (uint32_t)rev_c[h];
                        float g = fm_sin_turns((float)c * (0.5f / (float)rev_win));
                        oo += (float)rev_buf[(rev_a[h] + 2u * REV_W - c - 1u) % (2u * REV_W)] * (1.0f / 16384.0f) * g * g;
                        if (++c >= rev_win) {
                            c = 0;
                            rev_a[h] = rev_w;
                            if (h == 0u && want_win != rev_win) {   /* a new WINDOW, from the next window on */
                                rev_win = want_win;
                                rev_c[1] = (float)(rev_win / 2u);
                            }
                        }
                        rev_c[h] = (float)c;
                    }
                    rev_w = (rev_w + 1u) % (2u * REV_W);
                    x += oo * 1.1f * k;
                    y += oo * 1.1f * k;
                } else {                 /* a big hall (SIZE, TONE), wide (WIDTH) */
                    float a, b;
                    wv = reverb(mm * 0.5f, verb_fb, verb_damp);
                    a = allpass(1, allpass(0, wv));
                    b = allpass(3, allpass(2, wv));
                    x += (a + (a - b) * (verb_width - 1.0f) * 0.5f) * 0.9f * k;
                    y += (b + (b - a) * (verb_width - 1.0f) * 0.5f) * 0.9f * k;
                }
            }
            l[i] = x;
            r[i] = y;
        }
    }
}
