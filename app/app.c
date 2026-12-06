/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: a wavetable synth for kids on the FM-1, with Rainbow mode's friends. Built on fm1-base (Charles
 * Vestal, MPL-2.0): this file follows its template's app.c. Part of the unity build (device/unity.c,
 * host/plat_host.c), after the platform: gfx.c and announce.c are in scope.
 *
 * The keys play the friend; PRESET (or SELECT) picks another; K1..K4 are SHAPE, SWOOSH, WIGGLE and RING; OCT- and
 * OCT+ move an octave; SAVE keeps it all; HOME held shows the grown-ups' numbers. The screen is the friend's band
 * and its wavetable as a rainbow landscape, the line that plays lit white. The second core plays four of the eight
 * voices (Album's way: fm1-base's plat_cpu2_*). */
#include "fastmath.h"
#include "wt.h"
#include "fx.h"
#include "crew.h"
#include "crew_art.h"
#include "sculpt_art.h"
#ifndef SCULPT_WARP
#define SCULPT_WARP 0.0f                 /* (a sculpt_art.h from before: the angles evenly round) */
#endif
#include "kidfont.h"

#define WAVE_VERSION "0.1"
#define SET_MAGIC 0x52575632u            /* "RWV2": the colours, the fill, the table and the sub */
#define KNOB_STEPS 32
#define BAND_MS 2500u                    /* how long the band shows a new friend's name */
typedef struct {
    uint32_t magic;
    uint8_t friend;
    int8_t octave;                       /* -2 .. +2 */
    uint8_t knob[4];                     /* SHAPE, SWOOSH, WIGGLE, RING: 0 .. KNOB_STEPS, KNOB_STEPS / 2 the friend's own */
    uint8_t one_core;                    /* the second core left off (it failed at a start) */
    uint8_t bg, fill;                    /* the screen's colours (HOME held, KNOB 1 and 2): BG_N and FILL_N of them */
    uint8_t table;                       /* the friend's table: its own, vowels, its picture (HOME held, KNOB 3; WT_*) */
    uint8_t sub;                         /* the sub oscillator (ALGORITHM): 0 .. KNOB_STEPS */
} settings_t;
#define BG_N 8u
#define FILL_N 5u
static const char *const BG_NAME[BG_N] = {"RAINBOW", "SUNSET", "OCEAN", "FOREST", "CANDY", "NIGHT", "FIRE", "MONO"};
static const char *const FILL_NAME[FILL_N] = {"RAINBOW", "DARK", "GLOW", "STRIPES", "SOLID"};
static const char *const TABLE_NAME[WT_TABLES] = {"OWN", "VOWELS", "PICTURE"};
static settings_t set;
static uint8_t set_dirty;

static const char *const KNOB_NAME[4] = {"SHAPE", "SWOOSH", "WIGGLE", "RING"};

/* ------------------------------------------------------------------ cores --- */
static volatile uint8_t c2_lost;         /* the render: the second core was given up */

static void c2_job(uint32_t arg)         /* on the second core: voices 4..7 */
{
    (void)arg;
    wt_voices_b();
}

static void midi_in(void)                /* audio interrupt: notes from USB and TRS */
{
    uint32_t pkt;
    int port;
    while (plat_midi_in(&pkt, &port)) {
        uint32_t st = (pkt >> 8) & 0xFFu, d1 = (pkt >> 16) & 0x7Fu, d2 = pkt >> 24;
        if ((st & 0xF0u) == 0x90u && d2)
            wt_midi_on((int32_t)d1, d2);
        else if ((st & 0xF0u) == 0x80u || (st & 0xF0u) == 0x90u)
            wt_midi_off((int32_t)d1);
    }
}

static float gain_now;
void app_render(int32_t *lr, uint32_t n, uint32_t master_q12)
{
    float gain = (float)master_q12 / 4096.0f;
    midi_in();
    gain_now += (gain - gain_now) * 0.5f;    /* MASTER eases over a few blocks: no step */
    wt_begin(n);
    if (plat_cpu2_on() && plat_cpu2_run(c2_job, 0)) {   /* the second core takes its half while this one works */
        wt_voices_a();
        if (plat_cpu2_wait() != 0) {     /* given up (a misread, a fault, late): its half of this block dropped */
            wt_drop_b();
            c2_lost = 1;
        }
    } else {
        wt_voices_a();
        wt_voices_b();
    }
    wt_end(lr, n, gain_now);
}

void app_panic(void)
{
    wt_panic();
    fx_panic();
}

/* --------------------------------------------------------------- settings --- */
static void settings_defaults(void)
{
    uint32_t i;
    set.magic = SET_MAGIC;
    set.friend = 0;
    set.octave = 0;
    for (i = 0; i < 4u; i++)
        set.knob[i] = KNOB_STEPS / 2;
    set.one_core = 0;
    set.bg = set.fill = set.table = set.sub = 0;
}

static void settings_load(void)
{
    uint32_t i, bad = 0;
    if (plat_store_load(OBJ_SETTINGS, &set, sizeof set) != (int)sizeof set || set.magic != SET_MAGIC)
        bad = 1;
    for (i = 0; i < 4u; i++)
        bad |= set.knob[i] > KNOB_STEPS;
    if (bad || set.friend >= CREW_N || set.octave < -2 || set.octave > 2 || set.one_core > 1u || set.bg >= BG_N ||
        set.fill >= FILL_N || set.table >= WT_TABLES || set.sub > KNOB_STEPS)
        settings_defaults();
}

static void knobs_to_engine(void)
{
    wt_knobs((float)set.knob[0] / KNOB_STEPS, (float)set.knob[1] / KNOB_STEPS, (float)set.knob[2] / KNOB_STEPS,
             (float)set.knob[3] / KNOB_STEPS);
}

/* the friend's table: its own, the vowels, or its picture (each row of the icon a wave, light up and dark down) */
static void sound_build(void)
{
    static uint8_t lum[48 * 48];
    if (set.table == WT_PICTURE) {
        uint32_t i;
        for (i = 0; i < 48u * 48u; i++) {
            uint32_t c = (CREW_PIX[set.friend][i >> 1] >> ((i & 1u) ? 0 : 4)) & 15u, v = CREW_PAL[set.friend][c];
            lum[i] = c ? (uint8_t)(1u + ((v >> 11) * 3u * 8u + (v >> 5 & 63u) * 6u * 4u + (v & 31u) * 8u) / 10u) : 0u;
        }
    }
    wt_table(set.table, lum);
    wt_sub((float)set.sub / KNOB_STEPS);
    wt_build(&CREW[set.friend].sound);
}

static uint8_t c2_runs;
void app_init(void)
{
    settings_load();
    wt_init();
    knobs_to_engine();
    sound_build();
    if (!set.one_core && plat_cpu2_barred()) {   /* the last start crashed with two: one from now on, kept */
        set.one_core = 1;
        plat_store_save(OBJ_SETTINGS, &set, sizeof set);
    }
    c2_runs = !set.one_core && plat_cpu2_set(1) == 0;
}

/* --------------------------------------------------------------------- UI --- */
static struct {
    char msg[2][24];
    uint32_t msg_until;
    uint32_t keys, btn;
    uint32_t boot_at;                    /* app_ui_init: the lights' roll starts */
    uint32_t played_at;                  /* the last key: the idle sparkle waits a while after it */
    uint32_t frames, fps, fps_at;
    float flow;                          /* the landscape's drift */
    uint32_t band_until;                 /* the band shows the name (or a message) until then, then gets out of the way */
    uint8_t band_shown;
    uint8_t redraw_band;
} ui;

static void text_cat(char *d, const char *s)
{
    while (*d)
        d++;
    while (*s)
        *d++ = *s++;
    *d = 0;
}

static void int_text(int32_t v, char *b)
{
    char t[12];
    int n = 0;
    uint32_t u = (uint32_t)(v < 0 ? -v : v);
    do
        t[n++] = (char)('0' + u % 10u);
    while ((u /= 10u) && n < 11);
    if (v < 0)
        *b++ = '-';
    while (n)
        *b++ = t[--n];
    *b = 0;
}

void app_say(const char *a, const char *b)
{
    uint32_t i;
    char t[48];
    for (i = 0; i < 23u && a && a[i]; i++)
        ui.msg[0][i] = a[i];
    ui.msg[0][i] = 0;
    for (i = 0; i < 23u && b && b[i]; i++)
        ui.msg[1][i] = b[i];
    ui.msg[1][i] = 0;
    ui.msg_until = plat_ms() + 1300u;
    ui.band_until = ui.msg_until;
    ui.redraw_band = 1;
    if (ann_on()) {
        t[0] = 0;
        text_cat(t, ui.msg[0]);
        if (ui.msg[1][0]) {
            text_cat(t, " ");
            text_cat(t, ui.msg[1]);
        }
        ann_say(t, 0, ANN_NOW);
    }
}

static void speak(void)
{
    if (ann_on() && ann_where())
        ann_say(CREW[set.friend].name, 0, ANN_NOW);
    ann_tick(plat_ms());
}

static uint16_t c565(uint32_t rgb)
{
    return (uint16_t)(((rgb >> 19) & 31u) << 11 | ((rgb >> 10) & 63u) << 5 | ((rgb >> 3) & 31u));
}
static uint32_t rgb_mix(uint32_t a, uint32_t b, float t)   /* a toward b */
{
    uint32_t r = 0, s;
    for (s = 0; s < 24u; s += 8u) {
        float x = (float)((a >> s) & 255u), y = (float)((b >> s) & 255u);
        r |= (uint32_t)(x + (y - x) * t + 0.5f) << s;
    }
    return r;
}

static void band_note(const char *a, const char *b)   /* a word on the band for a moment, not spoken (a try's) */
{
    uint32_t i;
    for (i = 0; i < 23u && a[i]; i++)
        ui.msg[0][i] = a[i];
    ui.msg[0][i] = 0;
    for (i = 0; i < 23u && b[i]; i++)
        ui.msg[1][i] = b[i];
    ui.msg[1][i] = 0;
    ui.msg_until = plat_ms() + 1300u;
    ui.band_until = ui.msg_until;
    ui.redraw_band = 1;
}

static void friend_set(int32_t d)
{
    int32_t f = ((int32_t)set.friend + d) % (int32_t)CREW_N;
    if (f < 0)
        f += CREW_N;
    set.friend = (uint8_t)f;
    set_dirty = 1;
    sound_build();                       /* (notes stop: the new friend starts quiet) */
    ui.redraw_band = 1;
    ui.msg_until = 0;
    ui.band_until = plat_ms() + BAND_MS;
    if (ann_on())
        ann_say(CREW[f].name, 0, ANN_NOW);
}

static void octave_step(int32_t d)
{
    int32_t o = clamp(set.octave + d, -2, 2);
    char t[4];
    if (o == set.octave)
        return;
    wt_all_off();                        /* a key held across the change would not find its note off */
    set.octave = (int8_t)o;
    set_dirty = 1;
    t[0] = o < 0 ? '-' : '+';
    t[1] = (char)('0' + (o < 0 ? -o : o));
    t[2] = 0;
    app_say("OCTAVE", t);
}

/* the pedals: the top row the pedalboard (fx.h), the bottom row the voice pedals (wt.h: WARP, UNISON, GLIDE, FILTER).
 * A tap (acted on when it is let go) turns a pedal's first flavour on, the next its second, the next off; held, the
 * knobs K1..K4 turn its four settings instead of the friend's. Pedal ids: 1..6 the pedalboard's, 7..10 the voice's */
#define PEDALS (FX_SLOTS + WV_N)
static const uint8_t PEDAL[NB] = {[B_FX] = FX_ECHO + 1, [B_SEL] = FX_MOD + 1, [B_ENV] = FX_DRIVE + 1,
                                  [B_LFO] = FX_WOBBLE + 1, [B_EDIT] = FX_VERB + 1, [B_GLO] = FX_LOFI + 1,
                                  [B_ARP] = FX_SLOTS + WV_WARP + 1, [B_SEQ] = FX_SLOTS + WV_UNISON + 1,
                                  [B_PLAY] = FX_SLOTS + WV_GLIDE + 1, [B_REC] = FX_SLOTS + WV_FILTER + 1};
static uint8_t fxv[PEDALS][4] = {{16, 16, 16, 16}, {16, 16, 16, 16}, {16, 16, 16, 16}, {16, 16, 16, 16}, {16, 16, 16, 16},
                                 {16, 16, 16, 16}, {16, 16, 16, 16}, {16, 16, 16, 16}, {16, 16, 16, 16}, {16, 16, 16, 16}};
static uint32_t pd_get(uint32_t pd) { return pd < FX_SLOTS ? fx_get(pd) : wt_vget(pd - FX_SLOTS); }
static void pd_set(uint32_t pd, uint32_t f)
{
    if (pd < FX_SLOTS)
        fx_set(pd, f);
    else
        wt_vset(pd - FX_SLOTS, f);
}
static const char *pd_name(uint32_t pd, uint32_t f) { return pd < FX_SLOTS ? fx_name(pd, f) : wt_vname(pd - FX_SLOTS, f); }
static const char *pd_pname(uint32_t pd, uint32_t f, uint32_t k)
{
    return pd < FX_SLOTS ? fx_param_name(pd, f, k) : wt_vparam_name(pd - FX_SLOTS, f, k);
}
static void pd_param(uint32_t pd, uint32_t k, float v)
{
    if (pd < FX_SLOTS)
        fx_param(pd, k, v);
    else
        wt_vparam(pd - FX_SLOTS, k, v);
}
static uint32_t pedal_used;              /* a pedal button whose hold turned its settings (no tap when let go) */

static void input(void)
{
    uint32_t keys, btn = plat_buttons(), k, held = 0;
    int32_t e;
    touch_poll();
    keys = touch_keys();
    for (k = 0; k < NKEYS; k++) {        /* key 0 is F3 (MIDI 53) */
        uint32_t bit = 1u << k;
        int32_t note = 53 + (int32_t)k + 12 * set.octave;
        if ((keys & bit) && !(ui.keys & bit)) {
            uint32_t v = touch_vel(k);
            wt_note_on(note, v);
            ui.played_at = plat_ms();
            plat_midi_send(0x09u | 0x90u << 8 | (uint32_t)note << 16 | v << 24, TO_USB);
        } else if (!(keys & bit) && (ui.keys & bit)) {
            wt_note_off(note);
            plat_midi_send(0x08u | 0x80u << 8 | (uint32_t)note << 16, TO_USB);
        }
    }
    for (k = 0; k < NB; k++) {
        uint32_t bit = 1u << k;
        if (!(btn & bit) || (ui.btn & bit))
            continue;
        if (k == B_OCTDN)
            octave_step(-1);
        else if (k == B_OCTUP)
            octave_step(1);
        else if (k == B_SAVE) {
            if (plat_store_save(OBJ_SETTINGS, &set, sizeof set) == 0) {
                set_dirty = 0;
                app_say("SAVED", "");
            } else {
                app_say("SAVE", "FAILED");
            }
        } else if (k == B_HOME) {
            ui.redraw_band = 1;
        } else if (PEDAL[k]) {
            pedal_used &= ~bit;          /* pressed: a tap, unless the knobs are turned before it is let go */
        }
    }
    for (k = 0; k < NB; k++) {           /* a pedal let go after a tap: its next flavour (not spoken: a try) */
        uint32_t bit = 1u << k;
        if (PEDAL[k] && (btn & bit))
            held = held ? held : (uint32_t)PEDAL[k];
        if (PEDAL[k] && !(btn & bit) && (ui.btn & bit) && !(pedal_used & bit)) {
            uint32_t pd = PEDAL[k] - 1u, was = pd_get(pd), f = (was + 1u) % 3u;
            pd_set(pd, f);
            band_note(pd_name(pd, f ? f : was), f ? "" : "OFF");
        }
    }
    if ((ui.btn ^ btn) >> B_HOME & 1u)   /* HOME let go: the band as it was */
        ui.redraw_band = 1;
    for (k = 0; k < NE; k++) {
        if ((e = plat_enc((int)k)) == 0)
            continue;
        if (k == EN_PRESET || k == EN_SELECT) {
            friend_set(e > 0 ? 1 : -1);
        } else if (k == EN_ALGO) {       /* ALGORITHM: the sub oscillator, an octave down */
            char t[8];
            set.sub = (uint8_t)clamp((int32_t)set.sub + e, 0, KNOB_STEPS);
            set_dirty = 1;
            wt_sub((float)set.sub / KNOB_STEPS);
            int_text((int32_t)set.sub, t);
            band_note("SUB", t);
        } else if (k >= EN_K1 && k <= EN_K3 && (btn >> B_HOME & 1u)) {   /* HOME held: the colours, the table */
            uint32_t i = k - EN_K1;
            set_dirty = 1;
            if (i == 0) {
                set.bg = (uint8_t)(((int32_t)set.bg + (e > 0 ? 1 : -1) + (int32_t)BG_N) % (int32_t)BG_N);
                band_note("COLORS", BG_NAME[set.bg]);
            } else if (i == 1) {
                set.fill = (uint8_t)(((int32_t)set.fill + (e > 0 ? 1 : -1) + (int32_t)FILL_N) % (int32_t)FILL_N);
                band_note("FILL", FILL_NAME[set.fill]);
            } else {
                set.table = (uint8_t)(((int32_t)set.table + (e > 0 ? 1 : -1) + (int32_t)WT_TABLES) % (int32_t)WT_TABLES);
                sound_build();
                band_note("TABLE", TABLE_NAME[set.table]);
            }
        } else if (k >= EN_K1 && held) { /* a pedal held: its settings (and it on, if it was off) */
            uint32_t i = k - EN_K1, pd = held - 1u, b;
            char t[8];
            if (!pd_pname(pd, pd_get(pd), i)[0])
                continue;                /* (a setting it doesn't have) */
            fxv[pd][i] = (uint8_t)clamp((int32_t)fxv[pd][i] + e, 0, KNOB_STEPS);
            pd_param(pd, i, (float)fxv[pd][i] / KNOB_STEPS);
            if (!pd_get(pd))
                pd_set(pd, 1);
            for (b = 0; b < NB; b++)
                if (PEDAL[b] == held)
                    pedal_used |= 1u << b;
            int_text((int32_t)fxv[pd][i], t);
            band_note(pd_pname(pd, pd_get(pd), i), t);
        } else if (k >= EN_K1) {
            uint32_t i = k - EN_K1;
            char t[8];
            set.knob[i] = (uint8_t)clamp((int32_t)set.knob[i] + e, 0, KNOB_STEPS);
            set_dirty = 1;
            knobs_to_engine();
            if (i == 0u) {               /* SHAPE: the name of the wave a note starts on, and which it is */
                float at = fm_clampf(CREW[set.friend].sound.shape0 + ((float)set.knob[0] / KNOB_STEPS - 0.5f) * 1.2f,
                                     0.0f, 1.0f);
                uint32_t f = (uint32_t)(at * (float)(WT_FRAMES - 1u) + 0.5f);
                char w[16] = "WAVE ";
                int_text((int32_t)f + 1, w + 5);
                app_say(wt_wave_name(f), w);
            } else {
                int_text((int32_t)set.knob[i], t);
                app_say(KNOB_NAME[i], t);
            }
        }
    }
    ui.keys = keys;
    ui.btn = btn;
}

void app_input_only(void) { input(); }

/* ----------------------------------------------------------------- lights --- */
/* At the start the light rolls along the keys, left to right and back, a tail behind it, and round the buttons.
 * Then: the keys held lit, the notes still ringing half lit, each pedal on the top row lit for its first flavour
 * and blinking for its second, OCT- or OCT+
 * lit while the octave is moved, SAVE lit while there is something to keep. After half a minute with nothing
 * played, a slow wave of light rolls across the keys now and then. */
#define BOOT_MS 1600u
static const uint8_t RING_ORDER[NB] = {B_FX, B_SEL, B_ENV, B_LFO, B_EDIT, B_GLO, B_HOME, B_SAVE, B_ARP, B_SEQ,
                                       B_PLAY, B_REC, B_OCTDN, B_OCTUP};

static int boot_rolling(void) { return plat_ms() - ui.boot_at < BOOT_MS; }

static void lights(void)
{
    uint32_t now = plat_ms(), t = now - ui.boot_at, k, lit = 0, mid = 0, b_lit = 0, b_mid = 0, v;
    if (t < BOOT_MS) {
        /* there (0..800 ms) and back (800..1600 ms), the head a key wide, three keys of tail */
        float p = t < BOOT_MS / 2u ? (float)t / (BOOT_MS / 2u) * (NKEYS + 3) - 1.5f
                                   : (float)(BOOT_MS - t) / (BOOT_MS / 2u) * (NKEYS + 3) - 1.5f;
        int up = t < BOOT_MS / 2u;
        for (k = 0; k < NKEYS; k++) {
            float d = up ? p - (float)k : (float)k - p;
            if (d >= -0.5f && d < 0.5f)
                lit |= 1u << k;
            else if (d >= 0.5f && d < 3.5f)
                mid |= 1u << k;
        }
        v = t * NB / (BOOT_MS / 2u) % NB;  /* the buttons: round twice */
        b_lit = 1u << RING_ORDER[v];
        b_mid = 1u << RING_ORDER[(v + NB - 1u) % NB] | 1u << RING_ORDER[(v + NB - 2u) % NB];
        plat_lights(b_lit, lit, 0, 0, 0);
        plat_lights_mid(b_mid, mid);
        return;
    }
    lit = ui.keys;
    for (v = 0; v < WT_VOICES; v++) {    /* the notes still ringing */
        int32_t n = wt_voice_note(v), k2 = n - 53 - 12 * set.octave;
        if (n >= 0 && k2 >= 0 && k2 < (int32_t)NKEYS)
            mid |= 1u << k2;
    }
    if (now - ui.played_at > 30000u && !wt_sounding()) {   /* idle: a slow wave every four seconds */
        uint32_t ph = (now - ui.played_at) % 4000u;
        if (ph < 1400u) {
            float p = (float)ph / 1400.0f * (NKEYS + 4) - 2.0f;
            for (k = 0; k < NKEYS; k++)
                if (fm_fabsf(p - (float)k) < 1.5f)
                    mid |= 1u << k;
        }
    }
    {                                    /* the pedals: lit, or blinking for the second flavour */
        uint32_t b;
        for (b = 0; b < NB; b++)
            if (PEDAL[b] && (pd_get(PEDAL[b] - 1u) == 1u || (pd_get(PEDAL[b] - 1u) == 2u && (now / 250u) % 2u == 0u)))
                b_lit |= 1u << b;
    }
    if (set.octave < 0)
        b_lit |= 1u << B_OCTDN;
    if (set.octave > 0)
        b_lit |= 1u << B_OCTUP;
    if (set_dirty)
        b_lit |= 1u << B_SAVE;
    b_lit |= ui.btn;
    plat_lights(b_lit, lit, 0, 0, 1);
    plat_lights_mid(b_mid, mid & ~lit);
}

/* ------------------------------------------------------------------ screen --- */
/* The screen is a landscape of rainbow lines from edge to edge, and the friend stands in it, modelled in 3D
 * (tools/blender_friends.py: sculpt_art.h) and spinning all the way round. Each line is one slice of the friend: its
 * colours where the light falls, the line's own rainbow in its shade, the rainbow's dark between the lines. Each line
 * also carries a wave of the friend's table as a ripple, the front line the first wave and the back line the last,
 * and the lines answer the notes: the ripples swell with the sound, the line playing the wave now (white) leaps the
 * most, and higher notes make them run faster. */
#define BAND_H 56
#define TLMAX 80                         /* the lines */
#define SC_PX 92.0f                      /* screen pixels to a unit of the sculpt */
#define SC_UP 0.62f                      /* of SC_PX: up for a unit toward you */
#define SC_LIFT 0.25f                    /* units: the figure lifted off the ground, so its sides show */
#define SC_FOOT 6                        /* slices over which the figure's foot eases down into the ground */
#define NONE 0xF81Fu                     /* tpix: no friend there */
static int16_t ty[TLMAX][240] PLAT_POOL;
static uint16_t tpix[TLMAX][240] PLAT_POOL;   /* under each line: the friend's colour there, or NONE */
static uint16_t tcol[TLMAX], tfill[TLMAX];
static const int32_t nl = TLMAX;
static float sc_cos[256], sc_sin[256];   /* a turn in 256 steps */
static float sc_kc[SCULPT_ANG], sc_ks[SCULPT_ANG];   /* the angles round a slice, closer together in front (SCULPT_WARP) */
static int32_t sc_n = -1, sc_foot;      /* the friend unpacked (SCULPT_FOR's index); its lowest slice */
static uint8_t sc_buf[SCULPT_UNPACKED] PLAT_POOL;   /* its sculpt, unpacked: per slice its pieces, per piece x, z and
                                                       SCULPT_ANG of [distance, direction, colour << 4 | tilt] */
static uint32_t sc_row[SCULPT_ROWS];     /* where each slice starts in sc_buf */
/* the face: a blink and a singing mouth are patches of colour over the friend (SCULPT_FX: 0 the eyes shut, 1 the
   mouth a little open, 2 wide). Each byte a patch changes is kept here first, to put back when it is taken off */
#define SC_KEEP 2048u
static uint16_t sc_keep_at[SC_KEEP] PLAT_POOL;
static uint8_t sc_keep[SC_KEEP] PLAT_POOL;
static uint32_t sc_kept, sc_face;        /* how many kept; what is on now (bit 0 the blink, bits 1-2 the mouth) */
static struct {
    uint32_t sounding, kick_at;          /* the voices sounding; when the newest note began */
    uint32_t blink_at, seed;             /* the next blink; a little random for when */
    float hi_f;                          /* the white line, where it is (GLIDE slides it) */
} lv;
/* the colours (HOME + K1): each a run of six from the front line to the back, and the dark its fill sinks into */
static const uint32_t PALETTE[BG_N][7] = {
    {0xEC3440u, 0xFF8C1Eu, 0xFFD82Eu, 0x50C85Au, 0x3880F4u, 0x9658E2u, 0x120A24u},   /* RAINBOW */
    {0xFFD25Au, 0xFF8C3Cu, 0xF0506Eu, 0xC8327Eu, 0x8A2E96u, 0x4C2C8Cu, 0x1E0A1Cu},   /* SUNSET */
    {0x8CF5E6u, 0x3CD2DCu, 0x2C9CEAu, 0x2464D6u, 0x343CAAu, 0x2A2478u, 0x061630u},   /* OCEAN */
    {0xD2EB5Au, 0x82CD3Cu, 0x3CA550u, 0x2E8A6Au, 0x50783Cu, 0x3C5A32u, 0x081A0Cu},   /* FOREST */
    {0xFF8CC8u, 0xFFB4E0u, 0xD2A0FFu, 0x9CD2FFu, 0x9CF0CCu, 0xFFEB9Cu, 0x2A1430u},   /* CANDY */
    {0xB4C8FFu, 0x7C8CF5u, 0x5C50D8u, 0x4834A8u, 0x3A2680u, 0x2C1C60u, 0x06061Au},   /* NIGHT */
    {0xFFF0A0u, 0xFFD030u, 0xFF9020u, 0xF05020u, 0xC82818u, 0x8C1010u, 0x1A0604u},   /* FIRE */
    {0xFFFFFFu, 0xDCDCDCu, 0xB4B4B4u, 0x8C8C8Cu, 0x6E6E6Eu, 0x505050u, 0x0E0E0Eu},   /* MONO */
};

static uint32_t palette_at(float u)      /* 0 the front .. 1 the back */
{
    const uint32_t *pl = PALETTE[set.bg];
    float p = fm_clampf(u, 0.0f, 1.0f) * 5.0f;
    uint32_t i = (uint32_t)p;
    if (i >= 5u)
        return pl[5];
    return rgb_mix(pl[i], pl[i + 1u], p - (float)i);
}

static uint32_t sepia(uint32_t c)        /* RADIO: an old photo */
{
    float l = (float)((c >> 16) * 3u + (c >> 8 & 255u) * 6u + (c & 255u)) * 0.1f;
    return (uint32_t)(l * 1.0f) << 16 | (uint32_t)(l * 0.8f) << 8 | (uint32_t)(l * 0.56f);
}

static uint16_t shade565(uint16_t c, float f)
{
    uint32_t r = (uint32_t)((float)(c >> 11) * f), g = (uint32_t)((float)(c >> 5 & 63u) * f),
             b = (uint32_t)((float)(c & 31u) * f);
    return (uint16_t)(r << 11 | g << 5 | b);
}

static float atan2_turns(float y, float x)   /* the angle of (x, y), 0 .. 1 of a turn */
{
    float ax = fm_fabsf(x), ay = fm_fabsf(y), a, q, r;
    if (ax < 1e-9f && ay < 1e-9f)
        return 0.0f;
    a = (ax < ay ? ax : ay) / (ax < ay ? ay : ax);
    q = a * a;
    r = ((-0.0464964749f * q + 0.15931422f) * q - 0.327622764f) * q * a + a;   /* atan, on 0 .. 1 */
    if (ay > ax)
        r = 1.5707963f - r;
    if (x < 0.0f)
        r = 3.1415927f - r;
    if (y < 0.0f)
        r = -r;
    r *= 1.0f / FM_TWO_PI;
    return r < 0.0f ? r + 1.0f : r;
}

/* a friend's sculpt, unpacked into sc_buf (blender_friends.py, write: what the packed bytes are), and each point's
 * surface direction worked out again from the edge: round the upright axis from the points either side of it, up or
 * down from how the edge narrows or widens from the slice below to the one above */
static void sculpt_unpack(int32_t n)
{
    static uint8_t fill[SCULPT_ANG];
    const uint8_t *s = &SCULPT_DATA[SCULPT_AT[n]];
    const float unit = SCULPT_UNIT[n], ur = unit * 127.0f / 255.0f, dy = 1.44f / (float)(SCULPT_ROWS - 1u);
    uint32_t o = 0, row, i, k;
    int32_t pc;
    sc_foot = 0;
    for (row = 0; row < SCULPT_ROWS; row++) {
        sc_row[row] = o;
        pc = *s++;
        sc_buf[o++] = (uint8_t)pc;
        if (pc)
            sc_foot = (int32_t)row;
        for (; pc > 0; pc--) {
            uint8_t *pt = &sc_buf[o + 2u];
            uint32_t how = s[2], cnt = how ? SCULPT_HALF : SCULPT_ANG, ni = 0;
            int32_t v;
            sc_buf[o] = s[0];
            sc_buf[o + 1u] = s[1];
            s += 3;
            o += 2u + 3u * SCULPT_ANG;
#define NIB() ((s[ni >> 1] >> ((ni & 1u) ? 0 : 4)) & 15u)
            for (k = 0; k < SCULPT_ANG; k++)
                fill[k] = 0;
            v = (int32_t)NIB() << 4;
            ni++;
            v |= (int32_t)NIB();
            ni++;
            for (i = 0; i < cnt; i++) {  /* the edge, by the angles kept */
                uint32_t at = how == 1u ? (SCULPT_ANG * 3u / 4u + i) % SCULPT_ANG : i;
                if (i) {
                    uint32_t x = NIB();
                    ni++;
                    if (x == 15u) {
                        v = (int32_t)NIB() << 4;
                        ni++;
                        v |= (int32_t)NIB();
                        ni++;
                    } else {
                        v += (x & 1u) ? -(int32_t)((x + 1u) >> 1) : (int32_t)(x >> 1);
                    }
                }
                pt[at * 3u] = (uint8_t)v;
                fill[at] = 1;
            }
#undef NIB
            s += (ni + 1u) >> 1;
            for (k = 0; k < SCULPT_ANG && how; k++)   /* and the rest, mirrored */
                if (!fill[k])
                    pt[k * 3u] = pt[((how == 1u ? SCULPT_ANG / 2u + SCULPT_ANG - k : SCULPT_ANG - k) % SCULPT_ANG) * 3u];
            for (k = 0; k < SCULPT_ANG;) {   /* the colours: runs */
                uint32_t b = *s++, run = (b & 15u) + 1u, j;
                for (j = 0; j < run && k < SCULPT_ANG; j++, k++)
                    pt[k * 3u + 2u] = (uint8_t)(b & 0xF0u);
            }
        }
    }
    for (row = 0; row < SCULPT_ROWS; row++) {   /* the surface's directions */
        uint32_t at = sc_row[row] + 1u;
        for (pc = sc_buf[sc_row[row]]; pc > 0; pc--, at += 2u + 3u * SCULPT_ANG) {
            float cx = (float)(int8_t)sc_buf[at] * unit, cz = (float)(int8_t)sc_buf[at + 1u] * unit;
            uint8_t *pt = &sc_buf[at + 2u];
            const uint8_t *nb[2] = {0, 0};   /* the piece nearest it in the slice above, and below */
            float nbx[2] = {0}, nbz[2] = {0};
            uint32_t side;
            for (side = 0; side < 2u; side++) {
                int32_t r2 = (int32_t)row + (side ? 1 : -1), q;
                float best = 1e9f;
                uint32_t a2;
                if (r2 < 0 || r2 >= (int32_t)SCULPT_ROWS)
                    continue;
                a2 = sc_row[r2] + 1u;
                for (q = sc_buf[sc_row[r2]]; q > 0; q--, a2 += 2u + 3u * SCULPT_ANG) {
                    float x2 = (float)(int8_t)sc_buf[a2] * unit, z2 = (float)(int8_t)sc_buf[a2 + 1u] * unit;
                    float dd = (x2 - cx) * (x2 - cx) + (z2 - cz) * (z2 - cz);
                    if (dd < best) {
                        best = dd;
                        nb[side] = &sc_buf[a2 + 2u];
                        nbx[side] = x2 - cx;
                        nbz[side] = z2 - cz;
                    }
                }
            }
            for (k = 0; k < SCULPT_ANG; k++) {
                uint32_t kp = (k + 1u) % SCULPT_ANG, km = (k + SCULPT_ANG - 1u) % SCULPT_ANG;
                float tx = (float)pt[kp * 3u] * sc_kc[kp] - (float)pt[km * 3u] * sc_kc[km];
                float tz = (float)pt[kp * 3u] * sc_ks[kp] - (float)pt[km * 3u] * sc_ks[km];
                float r0 = (float)pt[k * 3u] * ur, ra, rb, sl, up;
                ra = nb[0] ? (float)nb[0][k * 3u] * ur + nbx[0] * sc_kc[k] + nbz[0] * sc_ks[k] : 0.0f;   /* above */
                rb = nb[1] ? (float)nb[1][k * 3u] * ur + nbx[1] * sc_kc[k] + nbz[1] * sc_ks[k] : 0.0f;   /* below */
                sl = (nb[0] && nb[1]) ? (rb - ra) / (2.0f * dy) : nb[1] ? (rb - r0) / dy * 0.5f + (r0 - 0.0f) / dy * 0.5f
                                                                        : (r0 - ra) / dy * 0.5f - r0 / dy * 0.5f;
                if (!nb[0] && !nb[1])
                    sl = 0.0f;
                up = sl / fm_sqrtf(1.0f + sl * sl);
                pt[k * 3u + 1u] = (uint8_t)((int32_t)(atan2_turns(-tx, tz) * 256.0f + 0.5f) & 255);
                pt[k * 3u + 2u] = (uint8_t)((pt[k * 3u + 2u] & 0xF0u) |
                                            (uint32_t)fm_clampf((up + 1.0f) * 7.5f + 0.5f, 0.0f, 15.0f));
            }
        }
    }
    sc_n = n;
    sc_kept = sc_face = 0;
}

static void sculpt_patch(uint32_t j)     /* one of the face's patches on (see SCULPT_FX) */
{
    const uint8_t *s = &SCULPT_FX[SCULPT_FX_AT[(uint32_t)sc_n * 3u + j]], *e = &SCULPT_FX[SCULPT_FX_AT[(uint32_t)sc_n * 3u + j + 1u]];
    while (s + 4 <= e) {                 /* runs: slice, piece, first angle, count, then the colours two to a byte */
        uint32_t row = s[0], pc = s[1], a = s[2], cnt = s[3], i;
        s += 4;
        if (row < SCULPT_ROWS && pc < sc_buf[sc_row[row]]) {
            uint32_t base = sc_row[row] + 1u + pc * (2u + 3u * SCULPT_ANG) + 2u;
            for (i = 0; i < cnt && sc_kept < SC_KEEP; i++) {
                uint32_t at = base + ((a + i) % SCULPT_ANG) * 3u + 2u, c = (s[i >> 1] >> ((i & 1u) ? 0 : 4)) & 15u;
                sc_keep_at[sc_kept] = (uint16_t)at;
                sc_keep[sc_kept++] = sc_buf[at];
                sc_buf[at] = (uint8_t)(c << 4 | (sc_buf[at] & 15u));
            }
        }
        s += (cnt + 1u) >> 1;
    }
}

static void sculpt_face(uint32_t want)   /* bit 0: eyes shut; bits 1-2: the mouth, 0 shut, 1 a little open, 2 wide */
{
    if (sc_n < 0 || want == sc_face)
        return;
    while (sc_kept) {                    /* what is on, off again (the last kept, put back first) */
        sc_kept--;
        sc_buf[sc_keep_at[sc_kept]] = sc_keep[sc_kept];
    }
    if (want & 1u)
        sculpt_patch(0);
    if (want >> 1 & 3u)
        sculpt_patch(want >> 1 & 3u);
    sc_face = want;
}

static void sculpt_init(void)
{
    int32_t k;
    for (k = 0; k < 256; k++) {
        sc_cos[k] = fm_cosf((float)k * FM_TWO_PI / 256.0f);
        sc_sin[k] = fm_sinf((float)k * FM_TWO_PI / 256.0f);
    }
    for (k = 0; k < (int32_t)SCULPT_ANG; k++) {
        float t = (float)k * FM_TWO_PI / (float)SCULPT_ANG, ph = t + SCULPT_WARP * fm_cosf(t);
        sc_kc[k] = fm_cosf(ph);
        sc_ks[k] = fm_sinf(ph);
    }
}

/* the line's slice of the friend: each piece's edge turned round the figure's upright axis, the nearest wins, into
 * prof (screen pixels up) and tpix, lit by how each point faces the light; rb is the line's rainbow */
static void sculpt_row(int32_t d, float g, float ca, float sa, float *prof, uint16_t rb)
{
    float v = (float)(SCULPT_ROWS - 1) + 8.0f - g * ((float)(SCULPT_ROWS - 1) + 42.0f);   /* (its own height) */
    const float unit = SCULPT_UNIT[sc_n], ur = unit * 127.0f / 255.0f;
    int32_t row = (int32_t)(v + 0.5f), n, k;
    const uint8_t *p;
    float sink = 1.0f;
    if (v < -0.5f || row < 0 || row >= (int32_t)SCULPT_ROWS)
        return;
    if (sc_foot - row < SC_FOOT) {       /* near its foot the figure eases down into the ground, so its front
                                            carries on into the landscape instead of standing on a wall */
        float u = fm_clampf((float)(sc_foot - row) / (float)SC_FOOT, 0.0f, 1.0f);
        sink = u * u * (3.0f - 2.0f * u);
    }
    p = &sc_buf[sc_row[row]];
    for (n = *p++; n > 0; n--, p += 2u + 3u * SCULPT_ANG) {
        const uint8_t *pt = p + 2;
        float cx = (float)(int8_t)p[0] * unit, cz = (float)(int8_t)p[1] * unit, psx = 0.0f, pz = 0.0f;
        for (k = 0; k <= (int32_t)SCULPT_ANG; k++) {
            int32_t kk = k % (int32_t)SCULPT_ANG;
            float r = (float)pt[kk * 3] * ur, x = cx + r * sc_kc[kk], z = cz + r * sc_ks[kk];
            float sx = 120.0f + (x * ca + z * sa) * SC_PX, sz = (z * ca - x * sa + SC_LIFT) * SC_PX * SC_UP * sink;
            if (k) {
                int32_t lo = (int32_t)(psx < sx ? psx : sx), hi = (int32_t)(psx < sx ? sx : psx), cx2;
                for (cx2 = lo; cx2 <= hi; cx2++) {
                    float t = sx != psx ? fm_clampf(((float)cx2 - psx) / (sx - psx), 0.0f, 1.0f) : 0.0f;
                    float zc = pz + (sz - pz) * t;
                    if (cx2 < 0 || cx2 >= 240 || zc < prof[cx2])
                        continue;
                    prof[cx2] = zc;
                    {                    /* the light, from in front and to the left whichever way it faces: its colour
                                            where the light falls, the line's rainbow in its shade */
                        const uint8_t *q = &pt[(t < 0.5f ? (k - 1) % (int32_t)SCULPT_ANG : kk) * 3];
                        float up = ((float)(q[2] & 15u) - 7.5f) * (1.0f / 7.5f);
                        float flat = fm_sqrtf(fm_clampf(1.0f - up * up, 0.0f, 1.0f));
                        float ox = sc_cos[q[1]] * flat, oz = sc_sin[q[1]] * flat;
                        float nx = ox * ca + oz * sa, nz = oz * ca - ox * sa, lam = -0.45f * nx + 0.89f * nz;
                        uint16_t col = SCULPT_PAL[sc_n][q[2] >> 4];
                        tpix[d][cx2] = lam > 0.15f ? shade565(col, 0.8f + 0.2f * lam)
                                                   : shade565(rb, lam > -0.25f ? 0.85f : 0.6f);
                    }
                }
            }
            psx = sx;
            pz = sz;
        }
    }
}

/* The landscape for this frame. The pedals change it too, each its own way: ECHO a fainter copy of the ripples
 * just behind them (PING PONG on alternate sides), CHORUS the colours shimmer, JET a bright band sweeps back, DRIVE the ripples swell and clip (FUZZ
 * fizzes), TREMOLO the light pulses, VIBRATO the ripples sway, REVERSE the friend turns backwards, HALL all swells
 * slowly and glows, CRUSH it goes blocky, RADIO it goes old-photo brown. And the voice pedals: WARP more ripples
 * (SYNC) or bunched ones (BEND), UNISON the lines out of step, GLIDE the white line sliding to its place, FILTER the
 * ripples smoother
 * (LOW PASS) or spikier (HIGH PASS). */
static void terrain_geom(float pos)
{
    static float prof[240];
    uint32_t now = plat_ms(), sounding = wt_sounding();
    uint32_t e_echo = fx_get(FX_ECHO), e_mod = fx_get(FX_MOD), e_drive = fx_get(FX_DRIVE), e_wob = fx_get(FX_WOBBLE),
             e_verb = fx_get(FX_VERB), e_lofi = fx_get(FX_LOFI), v_warp = wt_vget(WV_WARP),
             v_uni = wt_vget(WV_UNISON), v_filt = wt_vget(WV_FILTER);
    int32_t d, x;
    float base_pos = fm_clampf(CREW[set.friend].sound.shape0 + ((float)set.knob[0] / KNOB_STEPS - 0.5f) * 1.2f, 0.0f, 1.0f);
    float level = fm_clampf(wt_level() * 3.0f, 0.0f, 1.0f);
    float amp = (3.5f + 22.0f * level) * (e_drive ? 1.35f : 1.0f);   /* the ripple: it swells with the sound */
    float ang = FM_TWO_PI * (float)(now % 9000u) * (1.0f / 9000.0f);   /* all the way round, every nine seconds */
    float ca, sa;
    float swell = (float)(now % (e_verb == 2u ? 6400u : 3200u)) / (e_verb == 2u ? 6400.0f : 3200.0f), kick;
    float glow = e_verb == 2u ? 0.22f : 0.0f;
    float shimmer = (float)(now % 1400u) * (1.0f / 1400.0f), sweep = (float)(now % 2000u) * (1.0f / 2000.0f);
    float pulse = e_wob == 1u ? 0.5f * (0.5f + 0.5f * fm_sin_turns((float)(now % 560u) * (1.0f / 560.0f))) : 0.0f;
    float sway = (float)(now % 800u) * (1.0f / 800.0f), cycles = v_warp == 1u ? 2.0f : 1.0f;
    uint32_t dark = PALETTE[set.bg][6];
    int hi, rest;
    if (e_verb == 1u)                    /* REVERSE: the other way round */
        ang = -ang;
    ca = fm_cosf(ang);
    sa = fm_sinf(ang);
    if (sc_cos[0] == 0.0f)
        sculpt_init();
    if (sounding & ~lv.sounding)         /* a new note (the mouth opens wide) */
        lv.kick_at = now;
    lv.sounding = sounding;
    kick = (float)(now - lv.kick_at) * (1.0f / 650.0f);
    hi = pos >= 0.0f ? (int)((1.0f - pos) * (nl - 1) + 0.5f) : -1;
    rest = (int)((1.0f - base_pos) * (nl - 1) + 0.5f);
    if (hi >= 0 && wt_vget(WV_GLIDE) && lv.hi_f >= 0.0f) {   /* GLIDE: the white line slides to its place */
        lv.hi_f += ((float)hi - lv.hi_f) * 0.12f;
        hi = (int)(lv.hi_f + 0.5f);
    } else {
        lv.hi_f = (float)hi;
    }
    for (x = 0; x < (int32_t)SCULPT_N; x++)   /* a new friend: its sculpt unpacked */
        if (SCULPT_FOR[x] == set.friend && x != sc_n)
            sculpt_unpack(x);
    if (sc_n < 0)
        return;
    {                                    /* the face: a blink every few seconds; singing, the mouth open with the sound,
                                            wide for a moment at each new note */
        uint32_t want = 0;
        if (lv.blink_at == 0u || now > lv.blink_at + 150u) {   /* (the last one over: when the next is) */
            lv.seed = lv.seed * 1664525u + 1013904223u;
            lv.blink_at = now + 2200u + (lv.seed >> 16) % 3800u;
        }
        if (now >= lv.blink_at && now < lv.blink_at + 150u)
            want |= 1u;
        if (sounding)
            want |= (kick < 0.25f || level > 0.5f ? 2u : 1u) << 1;
        sculpt_face(want);
    }
    for (d = 0; d < nl; d++) {
        float z = (float)d / (nl - 1), g = 1.0f - z, near = 0.0f, a, pu = 1.0f - z;
        float base = 240.0f - g * 260.0f + (2.5f + 4.0f * level) * fm_sin_turns(swell - g * 1.5f);   /* past the top */
        float fp = (1.0f - z) * (WT_FRAMES - 1u), ff, off = 0.0f;
        uint32_t f0 = (uint32_t)fp, back, c;
        const int16_t *wa, *wb;
        if (e_mod == 1u)                 /* CHORUS: the colours shimmer */
            pu += 0.12f * fm_sin_turns(shimmer + g * 2.0f);
        c = palette_at(pu);              /* the front the palette's first, the back its last */
        if (e_mod == 2u) {               /* JET: a bright band sweeping from the front to the back */
            float t = fm_fabsf(g - sweep) * (1.0f / 0.08f);
            if (t < 1.0f)
                c = rgb_mix(c, 0xFFFFFFu, 0.6f * (1.0f - t));
        }
        if (pulse > 0.0f)                /* TREMOLO: the light pulses */
            c = rgb_mix(c, dark, pulse);
        if (e_lofi == 2u)                /* RADIO: old-photo brown */
            c = sepia(c);
        if (hi >= 0) {                   /* the line playing the wave now leaps the most */
            float t = (float)(d - hi) * (1.0f / 4.0f);
            near = 1.0f / (1.0f + t * t);
        }
        if (e_wob == 2u)                 /* VIBRATO: the ripples sway */
            off += 0.05f * fm_sin_turns(sway + g * 1.5f);
        if (v_uni)                       /* UNISON: each line a little out of step with the next */
            off += (d & 1 ? 0.03f : -0.03f) * (float)v_uni;
        a = amp * (1.0f + 1.6f * near * level);
        for (x = 0; x < 240; x++) {
            prof[x] = 0.0f;
            tpix[d][x] = NONE;
        }
        sculpt_row(d, g, ca, sa, prof, c565(c));
        if (f0 >= WT_FRAMES - 1u)
            f0 = WT_FRAMES - 2u;
        ff = fp - (float)f0;
        wa = wt_frame(f0);
        wb = wt_frame(f0 + 1u);
        for (x = 0; x < 240; x++) {
            float u = (float)x * (1.0f / 239.0f), taper = fm_sqrtf(fm_sin_turns(u * 0.5f)), uw = u, si, fr, w, y;
            int32_t jj;
            uint32_t j;
            if (e_lofi == 1u)            /* CRUSH: the ripples in steps */
                uw = (float)(x / 8 * 8) * (1.0f / 239.0f);
            if (v_warp == 2u)            /* BEND: the ripples bunched to the left */
                uw = uw * uw;
            si = (uw * cycles + ui.flow + g * 0.35f + off + 2.0f) * WT_LEN;   /* (each line a little on: the ripples roll) */
            jj = (int32_t)si;
            j = (uint32_t)jj % WT_LEN;
            fr = si - (float)jj;
            {
                float s0 = wa[j] + (wa[j + 1u] - wa[j]) * fr, s1 = wb[j] + (wb[j + 1u] - wb[j]) * fr;
                w = (s0 + (s1 - s0) * ff) * (1.0f / 32768.0f);
            }
            if (e_echo) {                /* ECHO: a fainter copy just behind (PING PONG: on alternate sides) */
                float se = si - (e_echo == 2u && (d & 1) ? -0.09f : 0.09f) * WT_LEN, fe, e0, e1;
                int32_t je = (int32_t)se;
                uint32_t k2 = (uint32_t)je % WT_LEN;
                fe = se - (float)je;
                e0 = wa[k2] + (wa[k2 + 1u] - wa[k2]) * fe;
                e1 = wb[k2] + (wb[k2 + 1u] - wb[k2]) * fe;
                w += 0.5f * (e0 + (e1 - e0) * ff) * (1.0f / 32768.0f);
            }
            if (v_filt) {                /* FILTER: the ripples smoothed (LOW PASS), or only their edges (HIGH PASS) */
                uint32_t j1 = (j + WT_LEN - 8u) % WT_LEN, j2 = (j + 8u) % WT_LEN;
                float m = (w + (wa[j1] + wa[j2]) * (1.0f / 32768.0f)) * (1.0f / 3.0f);
                w = v_filt == 1u ? m : (w - m) * 2.2f;
            }
            if (e_drive) {               /* DRIVE: the ripples clipped flat */
                w = fm_clampf(w * 2.4f, -0.7f, 0.7f);
                if (e_drive == 2u)       /* FUZZ: and fizzing */
                    w += (float)((int32_t)(((uint32_t)x * 2654435761u ^ (uint32_t)d * 40503u ^ (now / 50u) * 97u) >> 28) - 8) * 0.03f;
            }
            y = base - prof[x] - (w * 0.8f + 0.25f) * a * taper;
            if (e_lofi == 1u)
                y = (float)(((int32_t)y + 512) / 4 * 4 - 512);
            ty[d][x] = (int16_t)y;
        }
        switch (set.fill) {              /* the fill under each line (HOME + K2) */
        case 1u: back = rgb_mix(c, dark, 0.93f - glow); break;                       /* DARK */
        case 2u: back = rgb_mix(c, dark, 0.22f + 0.2f * g - glow * 0.5f); break;     /* GLOW */
        case 3u: back = rgb_mix(c, dark, (d & 1 ? 0.3f : 0.9f) - glow); break;       /* STRIPES */
        case 4u: back = c; break;                                                    /* SOLID */
        default: back = rgb_mix(c, dark, 0.6f + 0.25f * g - glow); break;            /* RAINBOW */
        }
        tfill[d] = c565(back);
        if (d == hi)                     /* the wave playing now: white */
            tcol[d] = 0xFFFFu;
        else if (hi < 0 && d == rest)    /* nothing playing: where a note would start, softly */
            tcol[d] = c565(rgb_mix(c, 0xFFFFFFu, 0.5f));
        else if (set.fill == 4u)         /* (SOLID: the line lighter than its fill) */
            tcol[d] = c565(rgb_mix(c, 0xFFFFFFu, 0.4f));
        else
            tcol[d] = c565(c);
    }
}

static void terrain_draw(int32_t top_y)   /* from row top_y down (the band above it, when it shows) */
{
    int32_t y0, x, d, y;
    uint16_t under = swap16(tfill[0]);   /* (no sky: the back line's dark, in case a ripple dips below the top) */
    for (y0 = top_y; y0 < 240; y0 += 56) {
        int32_t h = 240 - y0 < 56 ? 240 - y0 : 56, r;
        cv_begin(240, (uint32_t)h, 0);
        for (r = 0; r < h * 240; r++)
            cv_px[r] = under;
        for (x = 0; x < 240; x++) {      /* each column, front to back: what is higher than all in front shows */
            int32_t top = 240;
            for (d = nl - 1; d >= 0; d--) {
                y = ty[d][x];
                if (y >= top)
                    continue;
                {
                    int32_t a = y < y0 ? y0 : y, b = top > y0 + h ? y0 + h : top, yy;
                    uint16_t p = tpix[d][x];
                    uint16_t lc = swap16(p != NONE && tcol[d] != 0xFFFFu ? p : tcol[d]);   /* (swapped: the canvas) */
                    uint16_t fc = swap16(set.fill == 4u && p != NONE ? p : tfill[d]);   /* (SOLID: the friend solid too) */
                    for (yy = a; yy < b; yy++)
                        cv_px[(yy - y0) * 240 + x] = yy == y ? lc : fc;
                }
                top = y;
            }
        }
        cv_blit(0, (uint32_t)y0);
    }
}

/* Rainbow mode's band letters (kidfont.h), white with a dark outline, sc screen pixels to a font pixel; n letters of s */
#define KID_INK 0x341A3Au
static int32_t kf_w(uint32_t n, int32_t sc) { return n ? (int32_t)n * 6 * sc - sc : 0; }
static void kf_text(int32_t x, int32_t y, const char *s, uint32_t n, int32_t sc)
{
    uint32_t pass, i;
    int32_t gx, gy;
    for (pass = 0; pass < 2u; pass++)   /* the outline under, then the letters */
        for (i = 0; i < n && s[i]; i++) {
            int32_t g = kf_glyph(s[i]);
            if (g < 0)
                continue;
            for (gy = 0; gy < 7; gy++)
                for (gx = 0; gx < 5; gx++)
                    if (KF_FONT[g][gy] >> (4 - gx) & 1u) {
                        int32_t px = x + ((int32_t)i * 6 + gx) * sc, py = y + gy * sc;
                        if (pass == 0)
                            cv_rect(px - 2, py - 2, sc + 4, sc + 4, c565(KID_INK));
                        else
                            cv_rect(px, py, sc, sc, 0xFFFFu);
                    }
        }
}
static uint32_t str_n(const char *s)
{
    uint32_t n = 0;
    while (s[n])
        n++;
    return n;
}
/* a name or a message in the band beside the picture: one line at 3, else two at 3 (split at the last space), else 2 */
#define BAND_X 62
#define BAND_W (240 - BAND_X - 6)
static void band_words(const char *s)
{
    uint32_t n = str_n(s), cut = n, i;
    for (i = 0; i < n; i++)
        if (s[i] == ' ')
            cut = i;
    if (kf_w(n, 3) <= BAND_W) {
        kf_text(BAND_X, (BAND_H - 21) / 2, s, n, 3);
    } else if (cut < n && kf_w(cut, 3) <= BAND_W && kf_w(n - cut - 1u, 3) <= BAND_W) {
        kf_text(BAND_X, 4, s, cut, 3);
        kf_text(BAND_X, 4 + 21 + 6, s + cut + 1, n - cut - 1u, 3);
    } else {
        kf_text(BAND_X, (BAND_H - 14) / 2, s, n, 2);
    }
}

static void band_draw(void)
{
    const crew_t *c = &CREW[set.friend];
    uint32_t x, y;
    const uint8_t *pic = CREW_PIX[set.friend];
    const uint16_t *pal = CREW_PAL[set.friend];
    char t[40];
    cv_begin(240, BAND_H, c565(c->rgb));
    for (y = 0; y < CREW_ART_W; y++)
        for (x = 0; x < CREW_ART_W; x++)
        {                                /* (two pixels a byte, each a colour of the picture's own sixteen; 0 none) */
            uint32_t c = (pic[(y * CREW_ART_W + x) >> 1] >> ((x & 1u) ? 0 : 4)) & 15u;
            if (c)
                cv_pset((int32_t)(4u + x), (int32_t)(4u + y), pal[c]);
        }
    if (ui.btn >> B_HOME & 1u) {         /* HOME held: the grown-ups' numbers */
        char n[12];
        t[0] = 0;
        text_cat(t, "V" WAVE_VERSION "  ");
        int_text((int32_t)ui.fps, n);
        text_cat(t, n);
        text_cat(t, " FPS");
        kf_text(BAND_X, 6, t, str_n(t), 2);
        kf_text(BAND_X, 30, plat_cpu2_on() ? "TWO CORES" : c2_lost ? "ONE CORE LOST" : "ONE CORE",
                plat_cpu2_on() ? 9u : c2_lost ? 13u : 8u, 2);
    } else if (plat_ms() < ui.msg_until) {   /* a knob or a button: its word and value, for a moment */
        t[0] = 0;
        text_cat(t, ui.msg[0]);
        if (ui.msg[1][0]) {
            text_cat(t, " ");
            text_cat(t, ui.msg[1]);
        }
        band_words(t);
    } else {
        band_words(c->name);
    }
    cv_blit(0, 0);
}

void app_ui_init(void)
{
    touch_on(1);
    lcd_fill(0, 0, 240, 240, 0);
    ui.boot_at = plat_ms();
    ui.played_at = plat_ms();
    ui.fps_at = plat_ms();
    ui.redraw_band = 1;
    ui.band_until = plat_ms() + 1600u + BAND_MS;   /* (after the lights' roll) */
    if (!c2_runs && !set.one_core)       /* it did not answer at the start: say so once */
        app_say("ONE CORE", "");
}

void app_frame(void)
{
    static uint32_t msg_shown;
    uint32_t now = plat_ms();
    float pos;
    input();
    speak();
    lights();
    if (ui.msg_until && now >= ui.msg_until) {
        ui.msg_until = 0;
        ui.redraw_band = 1;
    }
    if (ui.msg_until != msg_shown) {
        msg_shown = ui.msg_until;
        ui.redraw_band = 1;
    }
    {                                    /* the band: the name for a moment, a message, or HOME held; else the lines */
        uint8_t on = (ui.btn >> B_HOME & 1u) || now < ui.band_until;
        if (on && (ui.redraw_band || !ui.band_shown || (ui.btn >> B_HOME & 1u && now - ui.fps_at < 20u))) {
            ui.redraw_band = 0;
            band_draw();
        }
        ui.band_shown = on;
    }
    if (!wt_ready())
        return;
    pos = wt_pos();
    {                                    /* the hills drift, faster while something plays, and faster for higher notes */
        float sp = 0.003f;
        uint32_t v;
        for (v = 0; v < WT_VOICES && pos >= 0.0f; v++)
            if (wt_voice_note(v) >= 0) {
                int32_t nn = wt_voice_note(v) - 60;
                sp = 0.008f * fm_clampf(1.0f + (float)nn * (1.0f / 24.0f), 0.4f, 3.0f);
            }
        ui.flow += sp;
    }
    if (ui.flow >= 1.0f)
        ui.flow -= 1.0f;
    terrain_geom(pos);
    terrain_draw(ui.band_shown ? BAND_H : 0);
    ui.frames++;
    if (now - ui.fps_at >= 1000u) {
        ui.fps = ui.frames * 1000u / (now - ui.fps_at);
        ui.frames = 0;
        ui.fps_at = now;
    }
}

/* ------------------------------------------------------------ companion --- */
int app_file_busy(void) { return 0; }
void app_file_changed(uint32_t obj)
{
    if (obj != OBJ_SETTINGS)
        return;
    settings_load();
    set_dirty = 0;
    knobs_to_engine();
    sound_build();
    ui.redraw_band = 1;
}

#ifdef PLAT_HOST
int app_expect(const char *what, int *got)
{
    if (!strcmp(what, "friend"))
        *got = set.friend;
    else if (!strcmp(what, "octave"))
        *got = set.octave;
    else if (!strcmp(what, "dirty"))
        *got = set_dirty;
    else if (!strncmp(what, "fxv", 3))  /* fxvNK: pedal N's setting K */
        *got = fxv[(what[3] - '0') % PEDALS][(what[4] - '0') & 3];
    else if (!strncmp(what, "wv", 2))   /* wvN: voice pedal N's flavour */
        *got = (int)wt_vget((uint32_t)atoi(what + 2));
    else if (!strcmp(what, "sub"))
        *got = set.sub;
    else if (!strcmp(what, "bg"))
        *got = set.bg;
    else if (!strcmp(what, "fill"))
        *got = set.fill;
    else if (!strcmp(what, "table"))
        *got = set.table;
    else if (!strcmp(what, "mouth"))    /* the face's mouth: 0 shut, 1 a little open, 2 wide */
        *got = (int)(sc_face >> 1 & 3u);
    else if (!strncmp(what, "fx", 2))   /* fxN: pedal N's flavour */
        *got = (int)fx_get((uint32_t)atoi(what + 2));
    else if (!strcmp(what, "cores"))
        *got = plat_cpu2_on() ? 2 : 1;
    else if (!strcmp(what, "voices"))
        *got = __builtin_popcount(wt_sounding());
    else if (!strcmp(what, "booting"))
        *got = boot_rolling();
    else if (!strncmp(what, "knob", 4))  /* knobN: K(N+1)'s value */
        *got = set.knob[atoi(what + 4) & 3];
    else
        return 0;
    return 1;
}
#endif
