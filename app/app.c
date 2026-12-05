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
#include "crew.h"
#include "crew_art.h"
#include "sculpt_art.h"
#include "kidfont.h"

#define WAVE_VERSION "0.1"
#define SET_MAGIC 0x52575631u            /* "RWV1" */
#define KNOB_STEPS 32
#define BAND_MS 2500u                    /* how long the band shows a new friend's name */
#define LOOKS 9u                         /* 0 rainbow lines, the friend's colours between; 1 the lines take the
                                            friend's colours inside its shape; 2 the same, its colours dimmed between;
                                            3, 4, 5 as 1, finer, Ducky sculpted in 3D and shaded three ways: a painted
                                            toy, a print (black shadows), backlit (light on its edges); 6 a 1990s
                                            fantasy card: painted, earthen ground and a dusk sky; 7 as 3, with anime
                                            eyes, for fun; 8 LOOK 2's colourful shadows: the lines its colours in the
                                            light, the line's rainbow in its shade, the rainbow's dark between. Ducky
                                            and Boombox modelled in 3D (tools/blender_friends.py) */
typedef struct {
    uint32_t magic;
    uint8_t friend;
    int8_t octave;                       /* -2 .. +2 */
    uint8_t knob[4];                     /* SHAPE, SWOOSH, WIGGLE, RING: 0 .. KNOB_STEPS, KNOB_STEPS / 2 the friend's own */
    uint8_t one_core;                    /* the second core left off (it failed at a start) */
    uint8_t look;                        /* the screen's look, FX turns through them (a try: see LOOKS) */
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

void app_panic(void) { wt_panic(); }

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
    set.look = 0;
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
    if (set.look >= LOOKS)
        set.look = 0;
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
    uint8_t fine;                        /* EDIT: LOOK 4 to 6 in 96 lines, not 64 (not kept: a try) */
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

static void input(void)
{
    uint32_t keys, btn = plat_buttons(), k;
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
        } else if (k == B_FX) {          /* the next look (not spoken: a try, so no new words file yet) */
            char n[2] = {(char)('1' + (set.look + 1u) % LOOKS), 0};
            set.look = (uint8_t)((set.look + 1u) % LOOKS);
            set_dirty = 1;
            band_note("LOOK", n);
        } else if (k == B_EDIT) {        /* 64 lines or 96, in LOOK 4 to 6 */
            ui.fine ^= 1u;
            band_note("LINES", ui.fine ? "96" : "64");
        }
    }
    if ((ui.btn ^ btn) >> B_HOME & 1u)   /* HOME let go: the band as it was */
        ui.redraw_band = 1;
    for (k = 0; k < NE; k++) {
        if ((e = plat_enc((int)k)) == 0)
            continue;
        if (k == EN_PRESET || k == EN_SELECT) {
            friend_set(e > 0 ? 1 : -1);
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
 * Then: the keys held lit, the notes still ringing half lit, PLAY's green blinking with the wiggle, OCT- or OCT+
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
    if (set.knob[2] > 0) {               /* PLAY's green: the wiggle's pace */
        const wt_sound_t *s = &CREW[set.friend].sound;
        float hz = s->wiggle_hz * (0.5f + (float)set.knob[2] / KNOB_STEPS);
        if (s->wiggle > 0.0f && fm_sin_turns((float)now * 0.001f * hz) > 0.0f)
            b_lit |= LED_PLAY_GREEN;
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
#define BAND_H 56
#define TL 32                            /* the landscape's lines, back (0) to front (nl - 1) */
#define TLMAX 96                         /* LOOK 4 to 6 draw more of them, finer: 64, or 96 (EDIT) */
#define FW CREW_ART_W
#define FR_K 3.3f                        /* screen pixels to one of the friend's picture pixels */
#define FR_DEPTH 13.0f                   /* how thick the friend is at its thickest, in picture pixels */
#define FR_UP 2.2f                       /* screen pixels up for each picture pixel toward you */
#define FR_FRONT 7.0f                    /* flat ground in front of the friend, and behind it, in picture rows */
#define FR_BACK 2.0f
#define FR_STEPS (fw * 2)                /* points across each row of the friend */
#define LX0 6                            /* the lines' ends */
#define LX1 233
static int16_t ty[TLMAX][240] PLAT_POOL;
static uint16_t tpix[TLMAX][240] PLAT_POOL;   /* under each line: the friend's colour there, or CREW_ART_KEY for ground */
static uint16_t tcol[TLMAX], tfill[TLMAX];
static int32_t nl = TL;                  /* the lines drawn now */
static uint8_t fr_h[FW][FW];             /* the friend puffed up like a pillow: 0 flat .. 255 thickest */
static int32_t fr_for = -1;              /* the friend (and look) fr_h was made for */
static int32_t fw = CREW_ART_W;          /* the friend's picture: its width and height, and its pixels */
static const uint16_t *fr_pic;
static const uint32_t RAINBOW[6] = {0xEC3440u, 0xFF8C1Eu, 0xFFD82Eu, 0x50C85Au, 0x3880F4u, 0x9658E2u};

static uint32_t rainbow_at(float u)      /* 0 red .. 1 purple */
{
    float p = fm_clampf(u, 0.0f, 1.0f) * 5.0f;
    uint32_t i = (uint32_t)p;
    if (i >= 5u)
        return RAINBOW[5];
    return rgb_mix(RAINBOW[i], RAINBOW[i + 1u], p - (float)i);
}

static const uint32_t EARTH[5] = {0x7A4A26u, 0x8A6A34u, 0x5E7A3Eu, 0x4E6A86u, 0x6A5A8Eu};
static uint32_t earth_at(float u)        /* LOOK 7's ground, a painted dusk: 0 umber in front .. 1 violet hills */
{
    float p = fm_clampf(u, 0.0f, 1.0f) * 4.0f;
    uint32_t i = (uint32_t)p;
    if (i >= 4u)
        return EARTH[4];
    return rgb_mix(EARTH[i], EARTH[i + 1u], p - (float)i);
}

static uint16_t shade565(uint16_t c, float f)
{
    uint32_t r = (uint32_t)((float)(c >> 11) * f), g = (uint32_t)((float)(c >> 5 & 63u) * f),
             b = (uint32_t)((float)(c & 31u) * f);
    return (uint16_t)(r << 11 | g << 5 | b);
}

/* The pictures are flat, so the friend gets its depth here: thickest far from its outline, the dark lines inside
 * the drawing (eyes, a wing) pressed in a little, then softened. */
static int32_t fr_at(uint8_t m[FW][FW], int32_t x, int32_t y)
{
    return x < 0 || y < 0 || x >= fw || y >= fw ? 0 : m[y][x];
}
static void friend_puff(void)
{
    static uint8_t d[FW][FW], t[FW][FW];
    const uint16_t *pic;
    int32_t x, y, m = 1, pass;
    fw = CREW_ART_W;
    fr_pic = pic = CREW_ART[set.friend];
    for (y = 0; y < fw; y++)
        for (x = 0; x < fw; x++)
            d[y][x] = pic[y * fw + x] != CREW_ART_KEY ? 255u : 0u;
    for (y = 0; y < fw; y++)    /* the distance to the outside, 2 a step and 3 a diagonal: down... */
        for (x = 0; x < fw; x++)
            if (d[y][x]) {
                int32_t v = d[y][x];
                v = (v < fr_at(d, x - 1, y) + 2 ? v : fr_at(d, x - 1, y) + 2);
                v = (v < fr_at(d, x, y - 1) + 2 ? v : fr_at(d, x, y - 1) + 2);
                v = (v < fr_at(d, x - 1, y - 1) + 3 ? v : fr_at(d, x - 1, y - 1) + 3);
                v = (v < fr_at(d, x + 1, y - 1) + 3 ? v : fr_at(d, x + 1, y - 1) + 3);
                d[y][x] = (uint8_t)v;
            }
    for (y = fw - 1; y >= 0; y--)   /* ...and back up */
        for (x = fw - 1; x >= 0; x--)
            if (d[y][x]) {
                int32_t v = d[y][x];
                v = (v < fr_at(d, x + 1, y) + 2 ? v : fr_at(d, x + 1, y) + 2);
                v = (v < fr_at(d, x, y + 1) + 2 ? v : fr_at(d, x, y + 1) + 2);
                v = (v < fr_at(d, x + 1, y + 1) + 3 ? v : fr_at(d, x + 1, y + 1) + 3);
                v = (v < fr_at(d, x - 1, y + 1) + 3 ? v : fr_at(d, x - 1, y + 1) + 3);
                d[y][x] = (uint8_t)v;
                if (v > m)
                    m = v;
            }
    for (y = 0; y < fw; y++)
        for (x = 0; x < fw; x++) {
            uint16_t c = pic[y * fw + x];
            float h = fm_sqrtf((float)d[y][x] / (float)m) * 255.0f;
            uint32_t lum = (c >> 11) * 255u / 31u + (c >> 5 & 63u) * 255u / 63u + (c & 31u) * 255u / 31u;
            if (c != CREW_ART_KEY && lum < 191u && d[y][x] > 3u)
                h -= 46.0f;              /* an inner line of the drawing */
            t[y][x] = (uint8_t)fm_clampf(h, 0.0f, 255.0f);
        }
    for (pass = 0; pass < 2; pass++) {   /* soften: a 3 by 3 average, twice */
        for (y = 0; y < fw; y++)
            for (x = 0; x < fw; x++) {
                int32_t s = 0, dx, dy;
                for (dy = -1; dy <= 1; dy++)
                    for (dx = -1; dx <= 1; dx++)
                        s += t[clamp(y + dy, 0, fw - 1)][clamp(x + dx, 0, fw - 1)];
                d[y][x] = (uint8_t)(s / 9);
            }
        for (y = 0; y < fw; y++)
            for (x = 0; x < fw; x++)
                t[y][x] = d[y][x];
    }
    for (y = 0; y < fw; y++)
        for (x = 0; x < fw; x++)
            fr_h[y][x] = pic[y * fw + x] == CREW_ART_KEY && t[y][x] > 10u ? 10u : t[y][x];
    fr_for = set.friend;
}

static float fr_height(float u, int32_t r0, int32_t r1, float fv)   /* 0..1 at column u between rows r0 and r1 */
{
    int32_t c0 = (int32_t)u, c1 = c0 + 1 < fw ? c0 + 1 : c0;
    float fu = u - (float)c0;
    float a = fr_h[r0][c0] + (fr_h[r0][c1] - fr_h[r0][c0]) * fu, b = fr_h[r1][c0] + (fr_h[r1][c1] - fr_h[r1][c0]) * fu;
    return (a + (b - a) * fv) * (1.0f / 255.0f);
}

/* A friend sculpted in 3D (sculpt_art.h, LOOK 4 to 8): the line's slice of it, each piece's edge turned round the
 * figure's upright axis, the nearest wins, into prof (screen pixels up) and tpix, lit by how each point faces the
 * light (the surface's direction, kept with the sculpt). It turns all the way round. */
#define SC_PX 92.0f                      /* screen pixels to a unit of the sculpt */
#define SC_UP 0.62f                      /* of SC_PX: up for a unit toward you */
#define SC_LIFT 0.25f                    /* units: the figure lifted off the ground, so its sides show */
static float sc_cos[256], sc_sin[256];   /* a turn in 256 steps (the surface's directions; the edge's: SCULPT_ANG) */
static int32_t sc_n = -1;                /* the sculpt drawn now: SCULPT_FOR's index, or -1 */
static int32_t sc_foot[SCULPT_N];        /* each sculpt's lowest slice (found once) */
#define SC_FOOT 6                        /* slices over which the figure's foot eases down into the ground */

static uint16_t rgb565f(float r, float g, float b)
{
    return (uint16_t)((uint32_t)fm_clampf(r, 0.0f, 31.0f) << 11 | (uint32_t)fm_clampf(g, 0.0f, 63.0f) << 5 |
                      (uint32_t)fm_clampf(b, 0.0f, 31.0f));
}

/* LOOK 7, a 1990s fantasy card: painted, a warm light from above and to the left, cool violet in the shade, a dark
 * ink line round the figure, the grain of the paper */
static uint16_t card_paint(uint16_t c, float lam, float edge, int32_t x, int32_t y)
{
    float r = (float)(c >> 11), g = (float)(c >> 5 & 63u), b = (float)(c & 31u);
    float lit = fm_clampf(lam, 0.0f, 1.0f), k = 0.42f + 0.7f * lit;
    float shade = fm_clampf(0.35f - lam, 0.0f, 1.0f);   /* how deep in the shade: toward violet */
    uint32_t h = (uint32_t)(x * 73856093) ^ (uint32_t)(y * 19349663);
    float grain = 1.0f + ((float)((h >> 7) & 15u) - 7.5f) * 0.008f;
    if (edge > 0.82f)                    /* the ink round the figure */
        return rgb565f(5.0f, 7.0f, 4.0f);
    r = (r * k * 1.04f) * (1.0f - 0.45f * shade) + 9.0f * shade;
    g = (g * k * 0.98f) * (1.0f - 0.45f * shade) + 12.0f * shade;
    b = (b * k * 0.82f) * (1.0f - 0.45f * shade) + 16.0f * shade;
    return rgb565f(r * grain, g * grain, b * grain);
}

static void sculpt_row(int32_t d, float g, float ca, float sa, float *prof, uint16_t rb)   /* rb: the line's rainbow */
{
    float v = (float)(SCULPT_ROWS - 1) + 8.0f - g * ((float)(SCULPT_ROWS - 1) + 12.0f);
    const float unit = SCULPT_UNIT[sc_n], ur = unit * 127.0f / 255.0f;
    int32_t row = (int32_t)(v + 0.5f), l, k;
    float sink = 1.0f;
    if (v < -0.5f || row < 0 || row >= (int32_t)SCULPT_ROWS)
        return;
    if (sc_cos[0] == 0.0f) {
        for (k = 0; k < 256; k++) {
            sc_cos[k] = fm_cosf((float)k * FM_TWO_PI / 256.0f);
            sc_sin[k] = fm_sinf((float)k * FM_TWO_PI / 256.0f);
        }
        for (l = 0; l < (int32_t)SCULPT_N; l++)
            for (k = 0; k < (int32_t)(SCULPT_ROWS * SCULPT_LOOPS * SCULPT_ANG); k++)
                if (SCULPT_R[l][k])
                    sc_foot[l] = k / (int32_t)(SCULPT_LOOPS * SCULPT_ANG);
    }
    if (sc_foot[sc_n] - row < SC_FOOT) { /* near its foot the figure eases down into the ground, so its front
                                            carries on into the landscape instead of standing on a wall */
        float u = fm_clampf((float)(sc_foot[sc_n] - row) / (float)SC_FOOT, 0.0f, 1.0f);
        sink = u * u * (3.0f - 2.0f * u);
    }
    for (l = 0; l < (int32_t)SCULPT_LOOPS; l++) {
        uint32_t at = ((uint32_t)row * SCULPT_LOOPS + (uint32_t)l) * SCULPT_ANG;
        const uint8_t *r = &SCULPT_R[sc_n][at], *na = &SCULPT_NA[sc_n][at];
        const int8_t *ny = &SCULPT_NY[sc_n][at];
        const uint16_t *c = set.look == 7u ? &SCULPT_C2[sc_n][at] : &SCULPT_C[sc_n][at];   /* (LOOK 8: anime eyes) */
        float cx = (float)SCULPT_CX[sc_n][row * (int32_t)SCULPT_LOOPS + l] * unit;
        float cz = (float)SCULPT_CZ[sc_n][row * (int32_t)SCULPT_LOOPS + l] * unit;
        float psx = 0.0f, pz = 0.0f;
        if (!r[0] && !r[SCULPT_ANG / 4u] && !r[SCULPT_ANG / 2u])
            continue;                    /* no piece here */
        for (k = 0; k <= (int32_t)SCULPT_ANG; k++) {
            int32_t kk = k % (int32_t)SCULPT_ANG, e = kk * 256 / (int32_t)SCULPT_ANG;
            float x = cx + (float)r[kk] * ur * sc_cos[e], z = cz + (float)r[kk] * ur * sc_sin[e];
            float sx = 120.0f + (x * ca + z * sa) * SC_PX, sz = (z * ca - x * sa + SC_LIFT) * SC_PX * SC_UP * sink;
            if (k) {
                int32_t lo = (int32_t)(psx < sx ? psx : sx), hi = (int32_t)(psx < sx ? sx : psx), cx2;
                for (cx2 = lo; cx2 <= hi; cx2++) {
                    float t = sx != psx ? fm_clampf(((float)cx2 - psx) / (sx - psx), 0.0f, 1.0f) : 0.0f;
                    float zc = pz + (sz - pz) * t;
                    if (cx2 < 0 || cx2 >= 240 || zc < prof[cx2])
                        continue;
                    prof[cx2] = zc;
                    {                    /* the light, from in front, above and to the left whichever way it faces */
                        int32_t kc = t < 0.5f ? (k - 1) % (int32_t)SCULPT_ANG : kk;
                        float up = (float)ny[kc] * (1.0f / 127.0f), flat = fm_sqrtf(fm_clampf(1.0f - up * up, 0.0f, 1.0f));
                        float ox = sc_cos[na[kc]] * flat, oz = sc_sin[na[kc]] * flat;
                        float nx = ox * ca + oz * sa, nz = oz * ca - ox * sa;
                        float lam = -0.45f * nx + 0.89f * nz, key = -0.5f * nx + 0.55f * up + 0.67f * nz;
                        uint16_t col = c[kc];
                        if (set.look == 3u || set.look == 7u)   /* a painted toy: three tones of each colour */
                            col = shade565(col, lam > 0.45f ? 1.0f : lam > -0.05f ? 0.78f : 0.55f);
                        else if (set.look == 4u) /* a print: black shadows, every other line black in between */
                            col = lam > 0.35f ? col : lam > -0.1f && !(d & 1) ? col : 0x0802u;
                        else if (set.look == 5u) /* backlit: the colour on its edges, the eyes' whites still there */
                            col = 1.0f - fm_fabsf(nz) > 0.28f ? col : shade565(col, col == 0xFFFFu ? 0.75f : 0.16f);
                        else if (set.look == 8u) /* colourful shadows: its colour in the light, the rainbow in shade */
                            col = lam > 0.15f ? shade565(col, 0.8f + 0.2f * lam) : shade565(rb, lam > -0.25f ? 0.85f : 0.6f);
                        else if (set.look == 6u) /* a 1990s card */
                            col = card_paint(col, key, 1.0f - fm_fabsf(nz) * flat, cx2, d);
                        tpix[d][cx2] = col;
                    }
                }
            }
            psx = sx;
            pz = sz;
        }
    }
}

/* The screen: the friend standing on rainbow ground, drawn by the lines, turning slowly. Each line is one row of the
 * friend, pushed up where the friend comes toward you, and each carries a wave of the friend's table as a ripple
 * along it: the front line the first wave, the back line the last. The ripple grows while the friend plays. */
static void terrain_geom(float pos)
{
    static float prof[240];
    const uint16_t *pic;
    int32_t d, x;
    int sc, hi;
    float ang, up;
    float base_pos = fm_clampf(CREW[set.friend].sound.shape0 + ((float)set.knob[0] / KNOB_STEPS - 0.5f) * 1.2f, 0.0f, 1.0f);
    int rest;
    float ca, sa;
    nl = set.look >= 3u ? (ui.fine ? 96 : 64) : TL;
    sc_n = -1;                           /* LOOK 4 to 7: the friend sculpted, if it has a sculpt */
    for (x = 0; set.look >= 3u && x < (int32_t)SCULPT_N; x++)
        if (SCULPT_FOR[x] == set.friend)
            sc_n = x;
    sc = sc_n >= 0;
    up = sc ? 1.0f : FR_UP;
    hi = pos >= 0.0f ? (int)((1.0f - pos) * (nl - 1) + 0.5f) : -1;
    rest = (int)((1.0f - base_pos) * (nl - 1) + 0.5f);
    ang = sc ? FM_TWO_PI * (float)(plat_ms() % 9000u) * (1.0f / 9000.0f)   /* all the way round, every nine seconds */
             : 0.7f * fm_sin_turns((float)(plat_ms() % 7000u) * (1.0f / 7000.0f));   /* 40 degrees each way */
    ca = fm_cosf(ang);
    sa = fm_sinf(ang);
    float amp = 4.5f + 10.0f * fm_clampf(wt_level() * 3.0f, 0.0f, 1.0f);   /* the ripple: bigger while it plays */
    float swell = (float)(plat_ms() % 3200u) * (1.0f / 3200.0f);   /* a slow swell rolling toward you */
    if (fr_for != set.friend)
        friend_puff();
    pic = fr_pic;
    for (d = 0; d < nl; d++) {
        float z = (float)d / (nl - 1), g = 1.0f - z;
        float v = (float)(fw - 1) + FR_FRONT - g * ((float)(fw - 1) + FR_FRONT + FR_BACK);
        float base = 236.0f - g * 226.0f + 2.5f * fm_sin_turns(swell - g * 1.5f);   /* to the top of the screen */
        float fp = (1.0f - z) * (WT_FRAMES - 1u), ff;
        uint32_t f0 = (uint32_t)fp, back;
        const int16_t *a, *b;
        uint32_t c;
        for (x = 0; x < 240; x++) {
            prof[x] = 0.0f;
            tpix[d][x] = CREW_ART_KEY;
        }
        if (sc)
            sculpt_row(d, g, ca, sa, prof, c565(rainbow_at(1.0f - z)));
        else if (v >= 0.0f && v <= (float)(fw - 1)) {   /* a row of the friend: both its sides, turned, the nearer wins */
            int32_t r0 = (int32_t)v, r1 = r0 + 1 < fw ? r0 + 1 : r0, row = (int32_t)(v + 0.5f), side, k;
            float fv = v - (float)r0;
            for (side = 1; side >= -1; side -= 2) {
                float psx = 0.0f, pz = 0.0f, pu = 0.0f;
                int pin = 0;
                for (k = 0; k <= FR_STEPS; k++) {
                    float u = (float)k * (float)(fw - 1) / FR_STEPS, h = fr_height(u, r0, r1, fv);
                    float zz = (float)side * h * FR_DEPTH, xx = u - (float)(fw - 1) * 0.5f;
                    float sx = 120.0f + (xx * ca + zz * sa) * (fw <= (int32_t)CREW_ART_W ? FR_K : 190.0f / (float)fw), sz = zz * ca - xx * sa;
                    int in = h > 0.04f;
                    if (in && pin) {
                        int32_t lo = (int32_t)(psx < sx ? psx : sx), hi2 = (int32_t)(psx < sx ? sx : psx), cx;
                        for (cx = lo; cx <= hi2; cx++) {
                            float t = sx != psx ? ((float)cx - psx) / (sx - psx) : 0.0f, zc;
                            uint16_t col;
                            if (cx < 0 || cx >= 240)
                                continue;
                            t = fm_clampf(t, 0.0f, 1.0f);
                            zc = pz + (sz - pz) * t;
                            if (zc < prof[cx])
                                continue;
                            prof[cx] = zc;
                            col = pic[row * fw + (uint32_t)(pu + (u - pu) * t + 0.5f)];
                            tpix[d][cx] = col == CREW_ART_KEY
                                              ? CREW_ART_KEY
                                              : shade565(col, 0.6f + 0.4f * fm_clampf(zc / FR_DEPTH, 0.0f, 1.0f));
                        }
                    }
                    psx = sx;
                    pz = sz;
                    pu = u;
                    pin = in;
                }
            }
        }
        if (f0 >= WT_FRAMES - 1u)
            f0 = WT_FRAMES - 2u;
        ff = fp - (float)f0;
        a = wt_frame(f0);
        b = wt_frame(f0 + 1u);
        for (x = LX0; x <= LX1; x++) {
            float u = (float)(x - LX0) / (float)(LX1 - LX0), taper = fm_sin_turns(u * 0.5f);
            float si = (u + ui.flow + g * 0.35f) * WT_LEN, fr;   /* (each line a little on: the ripples roll) */
            uint32_t j;
            int32_t jj = (int32_t)si;
            fr = si - (float)jj;
            j = (uint32_t)jj % WT_LEN;
            {
                float sa2 = a[j] + (a[j + 1u] - a[j]) * fr, sb = b[j] + (b[j + 1u] - b[j]) * fr;
                float w = (sa2 + (sb - sa2) * ff) * (1.0f / 32768.0f);
                ty[d][x] = (int16_t)(base - prof[x] * up - (w * 0.8f + 0.25f) * amp * fm_sqrtf(taper));
            }
        }
        c = set.look == 6u ? earth_at(1.0f - z) : rainbow_at(1.0f - z);   /* the front red, the back purple */
        back = rgb_mix(c, set.look == 6u ? 0x16120Eu : 0x120A24u, 0.6f + 0.25f * g);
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
    int32_t y0, x, d, y, th = set.look >= 3u ? 1 : set.look ? 2 : 1;   /* the lines' thickness */
    for (y0 = top_y; y0 < 240; y0 += 56) {
        int32_t h = 240 - y0 < 56 ? 240 - y0 : 56, r;
        cv_begin(240, (uint32_t)h, 0);
        for (r = 0; r < h; r++) {        /* the sky: night purple, lighter toward the ground (LOOK 7: dusk) */
            uint16_t c = swap16(c565(set.look == 6u ? rgb_mix(0x161A3Au, 0xC07A48u, fm_clampf((float)(y0 + r) / 64.0f, 0.0f, 1.0f))
                                                    : rgb_mix(0x0E0820u, 0x3A1E5Au, (float)(y0 + r) / 240.0f)));
            for (x = 0; x < 240; x++)
                cv_px[r * 240 + x] = c;
        }
        for (x = LX0; x <= LX1; x++) {   /* each column, front to back: what is higher than all in front shows */
            int32_t top = 240;
            for (d = nl - 1; d >= 0; d--) {
                y = ty[d][x];
                if (y >= top)
                    continue;
                {
                    int32_t a = y < y0 ? y0 : y, b = top > y0 + h ? y0 + h : top, yy;
                    uint16_t p = tpix[d][x], lc, fc;
                    int on = p != CREW_ART_KEY;
                    if (set.look == 0) {         /* rainbow lines, the friend's colours between */
                        lc = tcol[d];
                        fc = on ? p : tfill[d];
                    } else {                     /* the lines masked by the friend: its colours inside its shape */
                        lc = on && tcol[d] != 0xFFFFu ? p : tcol[d];
                        fc = !on ? tfill[d] : set.look == 2u ? shade565(p, 0.45f)
                           : set.look == 6u ? shade565(p, 0.82f)              /* (6: painted, nearly solid) */
                           : set.look == 8u ? tfill[d]                         /* (8: the rainbow's dark, as in 1) */
                           : set.look >= 3u ? shade565(p, 0.3f) : tfill[d];   /* (3 to 5: its colours, faintly) */
                    }
                    lc = swap16(lc);             /* (the canvas holds them swapped) */
                    fc = swap16(fc);
                    for (yy = a; yy < b; yy++)
                        cv_px[(yy - y0) * 240 + x] = yy - y < th ? lc : fc;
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
    const uint16_t *pic = CREW_ART[set.friend];
    char t[40];
    cv_begin(240, BAND_H, c565(c->rgb));
    for (y = 0; y < CREW_ART_W; y++)
        for (x = 0; x < CREW_ART_W; x++)
            if (pic[y * CREW_ART_W + x] != CREW_ART_KEY)
                cv_pset((int32_t)(4u + x), (int32_t)(4u + y), pic[y * CREW_ART_W + x]);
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
    ui.flow += pos >= 0.0f ? 0.009f : 0.003f;    /* the hills drift, faster while something plays */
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
    else if (!strcmp(what, "look"))
        *got = set.look;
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
