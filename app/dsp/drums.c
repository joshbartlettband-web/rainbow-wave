/* SPDX-License-Identifier: MIT
 * Rainbow Wave: the drums (drums.h), ported to C, a sample at a time, from Mutable Instruments Plaits:
 * plaits/dsp/drums/analog_bass_drum.h, analog_snare_drum.h and hi_hat.h, and stmlib's Svf (stmlib/dsp/filter.h).
 * The sustain ("free running") modes are left out, and the times are in samples at 44.1 kHz.
 *
 * Copyright 2016 Emilie Gillet.
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
 * documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
 * rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
 * persons to whom the Software is furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in all copies or substantial portions of
 * the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
 * WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
 * COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
 * OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE. */
#include "drums.h"
#include "fastmath.h"

#define SR 44100.0f
#define PI_F 3.14159265f

static float clampf(float x, float lo, float hi) { return x < lo ? lo : x > hi ? hi : x; }
static float semis(float s) { return fm_exp2f(s * (1.0f / 12.0f)); }
static float soft_clip(float x)
{
    if (x < -3.0f)
        return -1.0f;
    if (x > 3.0f)
        return 1.0f;
    return x * (27.0f + x * x) / (27.0f + 9.0f * x * x);
}
static uint32_t rng = 0x9E3779B9u;
static float rnd(void)                   /* 0 .. 1 */
{
    rng ^= rng << 13;
    rng ^= rng >> 17;
    rng ^= rng << 5;
    return (float)(rng >> 8) * (1.0f / 16777216.0f);
}

/* stmlib's state variable filter: tan by its DIRTY, FAST and ACCURATE approximations */
enum { TAN_DIRTY, TAN_FAST, TAN_ACCURATE };
static void svf_set(dr_svf_t *s, float f, float resonance, int how)
{
    float f2 = f * f, pi3 = PI_F * PI_F * PI_F, pi5 = pi3 * PI_F * PI_F;
    if (how == TAN_DIRTY)
        s->g = f * (PI_F + 3.736e-01f * pi3 * f2);
    else if (how == TAN_FAST)
        s->g = f * (PI_F + f2 * (3.260e-01f * pi3 + 1.823e-01f * pi5 * f2));
    else {
        float pi7 = pi5 * PI_F * PI_F, pi9 = pi7 * PI_F * PI_F, pi11 = pi9 * PI_F * PI_F;
        s->g = f * (PI_F + f2 * (3.333314036e-01f * pi3 + f2 * (1.333923995e-01f * pi5 +
                                f2 * (5.33740603e-02f * pi7 + f2 * (2.900525e-03f * pi9 + f2 * 9.5168091e-03f * pi11)))));
    }
    s->r = 1.0f / resonance;
    s->h = 1.0f / (1.0f + s->r * s->g + s->g * s->g);
}
static float svf(dr_svf_t *s, float in, float *lp_out, float *hp_out)   /* the band pass; the low and high too */
{
    float hp = (in - s->r * s->s1 - s->g * s->s1 - s->s2) * s->h, bp = s->g * hp + s->s1, lp;
    s->s1 = s->g * hp + bp;
    lp = s->g * bp + s->s2;
    s->s2 = s->g * bp + lp;
    if (lp_out)
        *lp_out = lp;
    if (hp_out)
        *hp_out = hp;
    return bp;
}

/* ------------------------------------------------------------------ the bass drum --- */
static float diode(float x)
{
    if (x >= 0.0f)
        return x;
    x *= 2.0f;
    return 0.7f * x / (1.0f + fm_fabsf(x));
}

void dr_kick_hit(dr_kick_t *d, float accent)
{
    d->pulse_left = (int32_t)(1.0e-3f * SR);
    d->fm_left = (int32_t)(6.0e-3f * SR);
    d->pulse_height = 3.0f + 7.0f * accent;
    d->lp_out = 0.0f;
}

float dr_kick(dr_kick_t *d, float hz, float tone, float decay, float attack_fm, float self_fm)
{
    float f0 = hz / SR, pulse, fm_pulse = 0.0f, punch, f, out;
    float q = 1500.0f * semis(decay * 80.0f), tone_f = fm_minf(4.0f * f0 * semis(tone * 108.0f), 1.0f);
    float leak = 0.08f * (tone + 0.25f), scale = 0.001f / f0;
    if (d->pulse_left) {
        --d->pulse_left;
        pulse = d->pulse_left ? d->pulse_height : d->pulse_height - 1.0f;
        d->pulse = pulse;
    } else {
        d->pulse *= 1.0f - 1.0f / (0.2e-3f * SR);
        pulse = d->pulse;
    }
    d->pulse_lp += (pulse - d->pulse_lp) * (1.0f / (0.1e-3f * SR));
    pulse = diode((pulse - d->pulse_lp) + pulse * 0.044f);
    if (d->fm_left) {
        --d->fm_left;
        fm_pulse = 1.0f;
        d->retrig = d->fm_left ? 0.0f : -0.8f;
    } else {
        d->retrig *= 1.0f - 1.0f / (0.05f * SR);
    }
    d->fm_lp += (fm_pulse - d->fm_lp) * (1.0f / (0.1e-3f * SR));
    punch = 0.7f + diode(10.0f * d->lp_out - 1.0f);
    f = clampf(f0 * (1.0f + d->fm_lp * 1.7f * attack_fm + punch * 0.08f * self_fm), 0.0f, 0.4f);
    svf_set(&d->res, f, 1.0f + q * f, TAN_DIRTY);
    out = svf(&d->res, (pulse - d->retrig * 0.2f) * scale, &d->lp_out, 0);
    d->tone_lp += (pulse * leak + out - d->tone_lp) * tone_f;
    return d->tone_lp;
}

/* ------------------------------------------------------------------ the snare --- */
void dr_snare_hit(dr_snare_t *d, float accent, float hz, float tone, float decay)
{
    static const float MODE[5] = {1.00f, 2.00f, 3.18f, 4.16f, 5.62f};
    float f0 = hz / SR, xt = decay * (1.0f + decay * (decay - 1.0f)), q = 2000.0f * semis(xt * 84.0f), fn;
    uint32_t i;
    d->pulse_left = (int32_t)(1.0e-3f * SR);
    d->pulse_height = 3.0f + 7.0f * accent;
    d->noise_env = 2.0f;
    for (i = 0; i < 5u; i++) {
        d->f[i] = fm_minf(f0 * MODE[i], 0.499f);
        svf_set(&d->res[i], d->f[i], 1.0f + d->f[i] * (i == 0 ? q : q * 0.25f), TAN_FAST);
    }
    if (tone < 0.666667f) {              /* the 808's two modes */
        tone *= 1.5f;
        d->gain[0] = 1.5f + (1.0f - tone) * (1.0f - tone) * 4.5f;
        d->gain[1] = 2.0f * tone + 0.15f;
        d->gain[2] = d->gain[3] = d->gain[4] = 0.0f;
    } else {                             /* what it could have been with more */
        tone = (tone - 0.666667f) * 3.0f;
        d->gain[0] = 1.5f - tone * 0.5f;
        d->gain[1] = 2.15f - tone * 0.7f;
        for (i = 2; i < 5u; i++) {
            d->gain[i] = tone;
            tone *= tone;
        }
    }
    fn = clampf(f0 * 16.0f, 0.0f, 0.499f);
    svf_set(&d->noise, fn, 1.0f + fn * 1.5f, TAN_FAST);
}

float dr_snare(dr_snare_t *d, float decay, float snappy)
{
    float pulse, shell = 0.0f, noise, leak = snappy * (2.0f - snappy) * 0.1f;
    float nd = 1.0f - 0.0017f * semis(-decay * (50.0f + snappy * 10.0f));
    uint32_t i;
    snappy = clampf(snappy * 1.1f - 0.05f, 0.0f, 1.0f);
    if (d->pulse_left) {
        --d->pulse_left;
        pulse = d->pulse_left ? d->pulse_height : d->pulse_height - 1.0f;
        d->pulse = pulse;
    } else {
        d->pulse *= 1.0f - 1.0f / (0.1e-3f * SR);
        pulse = d->pulse;
    }
    d->pulse_lp += (pulse - d->pulse_lp) * 0.75f;
    for (i = 0; i < 5u; i++) {
        float ex = i == 0 ? (pulse - d->pulse_lp) + 0.006f * pulse : 0.026f * pulse;
        if (d->gain[i] != 0.0f)
            shell += d->gain[i] * (svf(&d->res[i], ex, 0, 0) + ex * leak);
    }
    shell = soft_clip(shell);
    noise = 2.0f * rnd() - 1.0f;
    if (noise < 0.0f)
        noise = 0.0f;
    d->noise_env *= nd;
    noise *= d->noise_env * snappy * 2.0f;
    noise = svf(&d->noise, noise, 0, 0);
    return noise + shell * (1.0f - snappy);
}

/* ------------------------------------------------------------------ the hi-hat --- */
void dr_hat_hit(dr_hat_t *d, float accent, float hz, float tone, float decay, float noisiness)
{
    static const float RATIO[6] = {1.0f, 1.304f, 1.466f, 1.787f, 1.932f, 2.536f};
    float f0 = hz / SR, cutoff = clampf(150.0f / SR * semis(tone * 72.0f), 0.0f, 16000.0f / SR);
    uint32_t i;
    for (i = 0; i < 6u; i++)
        d->inc[i] = (uint32_t)(fm_minf(2.0f * f0 * RATIO[i], 0.499f) * 4294967296.0f);
    d->env = (1.5f + 0.5f * (1.0f - decay)) * (0.3f + 0.7f * accent);
    d->decay = 1.0f - 0.003f * semis(-decay * 84.0f);
    svf_set(&d->color, cutoff, 3.0f + 3.0f * tone, TAN_ACCURATE);
    svf_set(&d->hpf, cutoff, 0.5f, TAN_ACCURATE);
    d->noisiness = noisiness * noisiness;
    d->noise_f = clampf(f0 * (16.0f + 16.0f * (1.0f - d->noisiness)), 0.0f, 0.5f);
}

float dr_hat(dr_hat_t *d)
{
    uint32_t i, n = 0;
    float s, hp;
    for (i = 0; i < 6u; i++) {           /* the metallic noise: six square waves summed */
        d->ph[i] += d->inc[i];
        n += d->ph[i] >> 31;
    }
    s = svf(&d->color, 0.33f * (float)n - 1.0f, 0, 0);
    d->noise_clock += d->noise_f;        /* and a little clocked noise (not the 808's: Plaits') */
    if (d->noise_clock >= 1.0f) {
        d->noise_clock -= 1.0f;
        d->noise_sample = rnd() - 0.5f;
    }
    s += d->noisiness * (d->noise_sample - s);
    d->env *= d->decay;
    s *= s > 0.0f ? 4.0f : 0.1f;         /* the swing VCA */
    s = s / (1.0f + fm_fabsf(s));
    s = (s + 0.1f) * d->env;
    svf(&d->hpf, s, 0, &hp);
    return hp;
}
