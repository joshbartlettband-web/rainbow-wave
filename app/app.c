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
#include "kidfont.h"

#define WAVE_VERSION "0.1"
#define SET_MAGIC 0x52575631u            /* "RWV1" */
#define KNOB_STEPS 32
#define BAND_MS 2500u                    /* how long the band shows a new friend's name */
typedef struct {
    uint32_t magic;
    uint8_t friend;
    int8_t octave;                       /* -2 .. +2 */
    uint8_t knob[4];                     /* SHAPE, SWOOSH, WIGGLE, RING: 0 .. KNOB_STEPS, KNOB_STEPS / 2 the friend's own */
    uint8_t one_core;                    /* the second core left off (it failed at a start) */
    uint8_t look;                        /* (unused: kept so saved settings still load) */
} settings_t;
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
}

static void settings_load(void)
{
    uint32_t i, bad = 0;
    if (plat_store_load(OBJ_SETTINGS, &set, sizeof set) != (int)sizeof set || set.magic != SET_MAGIC)
        bad = 1;
    for (i = 0; i < 4u; i++)
        bad |= set.knob[i] > KNOB_STEPS;
    if (bad || set.friend >= CREW_N || set.octave < -2 || set.octave > 2 || set.one_core > 1u)
        settings_defaults();
}

static void knobs_to_engine(void)
{
    wt_knobs((float)set.knob[0] / KNOB_STEPS, (float)set.knob[1] / KNOB_STEPS, (float)set.knob[2] / KNOB_STEPS,
             (float)set.knob[3] / KNOB_STEPS);
}

static uint8_t c2_runs;
void app_init(void)
{
    settings_load();
    wt_init();
    knobs_to_engine();
    wt_build(&CREW[set.friend].sound);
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
    wt_build(&CREW[f].sound);            /* (notes stop: the new friend starts quiet) */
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

/* the top row: the pedalboard (fx.h). A tap (acted on when it is let go) turns a pedal's first flavour on, the next its
 * second, the next off; held, the knobs K1..K4 turn its four settings instead of the friend's */
static const uint8_t PEDAL[NB] = {[B_FX] = FX_ECHO + 1, [B_SEL] = FX_MOD + 1, [B_ENV] = FX_DRIVE + 1,
                                  [B_LFO] = FX_WOBBLE + 1, [B_EDIT] = FX_VERB + 1, [B_GLO] = FX_LOFI + 1};
static uint8_t fxv[FX_SLOTS][4] = {{16, 16, 16, 16}, {16, 16, 16, 16}, {16, 16, 16, 16},
                                   {16, 16, 16, 16}, {16, 16, 16, 16}, {16, 16, 16, 16}};   /* 0..KNOB_STEPS */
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
            uint32_t pd = PEDAL[k] - 1u, was = fx_get(pd), f = (was + 1u) % 3u;
            fx_set(pd, f);
            band_note(fx_name(pd, f ? f : was), f ? "" : "OFF");
        }
    }
    if ((ui.btn ^ btn) >> B_HOME & 1u)   /* HOME let go: the band as it was */
        ui.redraw_band = 1;
    for (k = 0; k < NE; k++) {
        if ((e = plat_enc((int)k)) == 0)
            continue;
        if (k == EN_PRESET || k == EN_SELECT) {
            friend_set(e > 0 ? 1 : -1);
        } else if (k >= EN_K1 && held) { /* a pedal held: its settings (and it on, if it was off) */
            uint32_t i = k - EN_K1, pd = held - 1u, b;
            char t[8];
            fxv[pd][i] = (uint8_t)clamp((int32_t)fxv[pd][i] + e, 0, KNOB_STEPS);
            fx_param(pd, i, (float)fxv[pd][i] / KNOB_STEPS);
            if (!fx_get(pd))
                fx_set(pd, 1);
            for (b = 0; b < NB; b++)
                if (PEDAL[b] == held)
                    pedal_used |= 1u << b;
            int_text((int32_t)fxv[pd][i], t);
            band_note(fx_param_name(pd, fx_get(pd), i), t);
        } else if (k >= EN_K1) {
            uint32_t i = k - EN_K1;
            char t[8];
            set.knob[i] = (uint8_t)clamp((int32_t)set.knob[i] + e, 0, KNOB_STEPS);
            set_dirty = 1;
            knobs_to_engine();
            int_text((int32_t)set.knob[i], t);
            app_say(KNOB_NAME[i], t);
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
        static const uint8_t PB[FX_SLOTS] = {B_FX, B_SEL, B_ENV, B_LFO, B_EDIT, B_GLO};
        uint32_t pd;
        for (pd = 0; pd < FX_SLOTS; pd++)
            if (fx_get(pd) == 1u || (fx_get(pd) == 2u && (now / 250u) % 2u == 0u))
                b_lit |= 1u << PB[pd];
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
 * most, every new note sends a jump rolling back through them, and higher notes make them run faster. */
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
static int32_t sc_n = -1, sc_foot;      /* the friend unpacked (SCULPT_FOR's index); its lowest slice */
static uint8_t sc_buf[SCULPT_UNPACKED] PLAT_POOL;   /* its sculpt, unpacked: per slice its pieces, per piece x, z and
                                                       SCULPT_ANG of [distance, direction, colour << 4 | tilt] */
static uint32_t sc_row[SCULPT_ROWS];     /* where each slice starts in sc_buf */
static struct {
    uint32_t sounding, kick_at;          /* the voices sounding; when the newest note began */
} lv;
static const uint32_t RAINBOW[6] = {0xEC3440u, 0xFF8C1Eu, 0xFFD82Eu, 0x50C85Au, 0x3880F4u, 0x9658E2u};

static uint32_t rainbow_at(float u)      /* 0 red .. 1 purple */
{
    float p = fm_clampf(u, 0.0f, 1.0f) * 5.0f;
    uint32_t i = (uint32_t)p;
    if (i >= 5u)
        return RAINBOW[5];
    return rgb_mix(RAINBOW[i], RAINBOW[i + 1u], p - (float)i);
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
                uint32_t e = k * 256u / SCULPT_ANG, ep = kp * 256u / SCULPT_ANG, em = km * 256u / SCULPT_ANG;
                float tx = (float)pt[kp * 3u] * sc_cos[ep] - (float)pt[km * 3u] * sc_cos[em];
                float tz = (float)pt[kp * 3u] * sc_sin[ep] - (float)pt[km * 3u] * sc_sin[em];
                float r0 = (float)pt[k * 3u] * ur, ra, rb, sl, up;
                ra = nb[0] ? (float)nb[0][k * 3u] * ur + nbx[0] * sc_cos[e] + nbz[0] * sc_sin[e] : 0.0f;   /* above */
                rb = nb[1] ? (float)nb[1][k * 3u] * ur + nbx[1] * sc_cos[e] + nbz[1] * sc_sin[e] : 0.0f;   /* below */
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
}

static void sculpt_init(void)
{
    int32_t k;
    for (k = 0; k < 256; k++) {
        sc_cos[k] = fm_cosf((float)k * FM_TWO_PI / 256.0f);
        sc_sin[k] = fm_sinf((float)k * FM_TWO_PI / 256.0f);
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
            int32_t kk = k % (int32_t)SCULPT_ANG, e = kk * 256 / (int32_t)SCULPT_ANG;
            float r = (float)pt[kk * 3] * ur, x = cx + r * sc_cos[e], z = cz + r * sc_sin[e];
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

static void terrain_geom(float pos)
{
    static float prof[240];
    uint32_t now = plat_ms(), sounding = wt_sounding();
    int32_t d, x;
    float base_pos = fm_clampf(CREW[set.friend].sound.shape0 + ((float)set.knob[0] / KNOB_STEPS - 0.5f) * 1.2f, 0.0f, 1.0f);
    float level = fm_clampf(wt_level() * 3.0f, 0.0f, 1.0f);
    float amp = 3.5f + 22.0f * level;    /* the ripple: it swells with the sound */
    float ang = FM_TWO_PI * (float)(now % 9000u) * (1.0f / 9000.0f);   /* all the way round, every nine seconds */
    float ca = fm_cosf(ang), sa = fm_sinf(ang);
    float swell = (float)(now % 3200u) * (1.0f / 3200.0f), kick;
    int hi, rest;
    if (sc_cos[0] == 0.0f)
        sculpt_init();
    if (sounding & ~lv.sounding)         /* a new note: a jump rolls back through the lines */
        lv.kick_at = now;
    lv.sounding = sounding;
    kick = (float)(now - lv.kick_at) * (1.0f / 650.0f);
    hi = pos >= 0.0f ? (int)((1.0f - pos) * (nl - 1) + 0.5f) : -1;
    rest = (int)((1.0f - base_pos) * (nl - 1) + 0.5f);
    for (x = 0; x < (int32_t)SCULPT_N; x++)   /* a new friend: its sculpt unpacked */
        if (SCULPT_FOR[x] == set.friend && x != sc_n)
            sculpt_unpack(x);
    if (sc_n < 0)
        return;
    for (d = 0; d < nl; d++) {
        float z = (float)d / (nl - 1), g = 1.0f - z, near = 0.0f, jump = 0.0f, a;
        float base = 240.0f - g * 260.0f + (2.5f + 4.0f * level) * fm_sin_turns(swell - g * 1.5f);   /* past the top */
        float fp = (1.0f - z) * (WT_FRAMES - 1u), ff;
        uint32_t f0 = (uint32_t)fp, back, c = rainbow_at(1.0f - z);   /* the front red, the back purple */
        const int16_t *wa, *wb;
        if (hi >= 0) {                   /* the line playing the wave now leaps the most */
            float t = (float)(d - hi) * (1.0f / 4.0f);
            near = 1.0f / (1.0f + t * t);
        }
        if (kick < 1.0f) {               /* the new note's jump, rolling from the front to the back */
            float t = fm_fabsf(g - kick) * 10.0f;
            jump = t < 1.0f ? 18.0f * (1.0f - t) * (1.0f - kick) : 0.0f;
        }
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
            float u = (float)x * (1.0f / 239.0f), taper = fm_sqrtf(fm_sin_turns(u * 0.5f));
            float si = (u + ui.flow + g * 0.35f) * WT_LEN, fr;   /* (each line a little on: the ripples roll) */
            int32_t jj = (int32_t)si;
            uint32_t j = (uint32_t)jj % WT_LEN;
            float s0, s1, w;
            fr = si - (float)jj;
            s0 = wa[j] + (wa[j + 1u] - wa[j]) * fr;
            s1 = wb[j] + (wb[j + 1u] - wb[j]) * fr;
            w = (s0 + (s1 - s0) * ff) * (1.0f / 32768.0f);
            ty[d][x] = (int16_t)(base - prof[x] - ((w * 0.8f + 0.25f) * a + jump) * taper);
        }
        back = rgb_mix(c, 0x120A24u, 0.6f + 0.25f * g);
        tfill[d] = c565(back);
        if (d == hi)                     /* the wave playing now: white */
            tcol[d] = 0xFFFFu;
        else if (hi < 0 && d == rest)    /* nothing playing: where a note would start, softly */
            tcol[d] = c565(rgb_mix(c, 0xFFFFFFu, 0.5f));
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
                    uint16_t fc = swap16(tfill[d]);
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
    wt_build(&CREW[set.friend].sound);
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
        *got = fxv[(what[3] - '0') % FX_SLOTS][(what[4] - '0') & 3];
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
