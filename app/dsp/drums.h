/* SPDX-License-Identifier: MIT
 * Rainbow Wave: three drums for the games' beat and the loop's click, ported to C from Mutable Instruments Plaits
 * (plaits/dsp/drums: AnalogBassDrum, AnalogSnareDrum, HiHat with the six square oscillators), by Emilie Gillet,
 * MIT licence; the notice is in drums.c. Each runs a sample at a time; each is a few floats of state. */
#pragma once
#include <stdint.h>

typedef struct {
    float g, r, h, s1, s2;
} dr_svf_t;

typedef struct {                         /* the 808 bass drum */
    int32_t pulse_left, fm_left;
    float pulse, pulse_height, pulse_lp, fm_lp, retrig, lp_out, tone_lp;
    dr_svf_t res;
} dr_kick_t;

typedef struct {                         /* the 808 snare: five modes and a noise */
    int32_t pulse_left;
    float pulse, pulse_height, pulse_lp, noise_env;
    dr_svf_t res[5], noise;
    float f[5], gain[5];
} dr_snare_t;

typedef struct {                         /* the 808 hi-hat: six square waves, a band pass, a swing VCA, a high pass */
    uint32_t ph[6], inc[6];
    float env, decay, noise_clock, noise_sample, noise_f, noisiness;
    dr_svf_t color, hpf;
} dr_hat_t;

/* each: its sound's settings at a trigger (f0 in Hz; tone, decay and the third, 0..1), then a sample at a time */
void dr_kick_hit(dr_kick_t *d, float accent);
float dr_kick(dr_kick_t *d, float hz, float tone, float decay, float attack_fm, float self_fm);
void dr_snare_hit(dr_snare_t *d, float accent, float hz, float tone, float decay);
float dr_snare(dr_snare_t *d, float decay, float snappy);
void dr_hat_hit(dr_hat_t *d, float accent, float hz, float tone, float decay, float noisiness);
float dr_hat(dr_hat_t *d);
