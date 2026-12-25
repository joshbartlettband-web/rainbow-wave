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
#include "screen.h"
#include "wave_names.h"
#include "buddies.h"
#include "kidfont.h"
#include "pack.h"
#include "pack.c"                       /* (expansion packs: their friends after the built-in ones) */

#define WAVE_VERSION "0.1"
#define SET_MAGIC 0x52575634u            /* "RWV4": with how the keys play */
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
    uint8_t sub;                         /* the sub oscillator (HOME + ALGORITHM): 0 .. KNOB_STEPS */
    uint8_t mode;                        /* how the keys play (ALGORITHM): KM_* */
    uint8_t buddy[CREW_OLD][7];          /* each friend's buddy, as BUDDY_PICK (buddies.h): whose table, octave + 2,
                                            level, moves, detune, pace, place; hand-picked to start (buddy_of) */
    uint8_t volume;                      /* the grown-ups' VOLUME, 1 .. 8: how loud MASTER can go (0 from a save made
                                            before it: in the struct's old padding, so those load as they were) */
    uint8_t buddy_new[CREW_N - CREW_OLD][7];   /* the buddies of the friends added since (after the old end: a save
                                                  made before them loads, and these start as picked) */
    uint8_t buddies_fixed;               /* 1 once the old speaking buddies are swapped, 2 the chord friends' brought up
                                            to where they're heard (settings_load); in what was
                                            the padding, so the size is the same */
    uint8_t seq_off : 1;                 /* the friends' sequences off (HOME + SELECT). The last of the padding: seven
                                            bits left (the first four may hold a view, from December 24's firmware) */
} settings_t;
_Static_assert(sizeof(settings_t) == 768u, "buddies_fixed sits in the padding: saves from the new friends' build load");
#define SET_OLD_SIZE 732u                /* a save from before the new friends */
_Static_assert(__builtin_offsetof(settings_t, buddy_new) == SET_OLD_SIZE - 1u, "the old saved settings are the start of these");
static uint8_t *buddy_of(uint32_t f);
/* the grown-ups' VOLUME, as in Rainbow mode: MASTER at most this at 1 .. 8 (Q12, 4096 full), about 3 dB a step; 6, half,
 * to start. HOME held a second, then OCT- or OCT+ */
#define VOL_DEF 6u
#define VOL_HOLD_MS 1000u
static const uint16_t VOL_CAP[8] = {362, 512, 724, 1024, 1448, 2048, 2896, 4096};
static uint32_t vol_level(void);
static const char *const BG_NAME[BG_N] = {"RAINBOW", "SUNSET", "OCEAN", "FOREST", "CANDY", "NIGHT", "FIRE", "MONO"};
static const char *const FILL_NAME[FILL_N] = {"RAINBOW", "DARK", "GLOW", "STRIPES", "SOLID"};
static const char *const TABLE_NAME[WT_TABLES] = {"OWN", "VOWELS", "PICTURE"};
/* how the keys play (ALGORITHM): below, key_notes; LOOP (loop.c); the games after them (games.c) */
enum { KM_ONE, KM_CHOIR, KM_STRUM, KM_ACCORD, KM_LOOP, KM_GUESS, KM_FOLLOW, KM_CHORDS, KM_COPY, KM_ECHO, KM_HILO, KM_N };
static const char *const MODE_NAME[KM_N] = {"1 FRIEND", "3 FRIENDS", "STRUM",     "ACCORDION", "LOOP",       "GUESS",
                                            "FOLLOW",   "CHORDS",    "COPY ME",   "ECHO BEAT", "HIGH OR LOW"};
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

/* MIDI in, from USB and the TRS jack, on any channel: notes; pitch bend (two semitones each way); the sustain pedal
 * (CC 64); the knobs, KNOB 1 to 4 on CC 70 to 73, with the mod wheel (CC 1) on KNOB 3 (WIGGLE) and CC 74 on KNOB 1
 * (SHAPE); program change picks the friend (0 Ducky, 1 Kitty...); all notes off (CC 123). The knobs and the friend
 * change in the main loop (midi_apply), the rest here. */
static volatile int16_t midi_knob[4] = {-1, -1, -1, -1}, midi_friend = -1;
static volatile uint8_t midi_alloff;
static uint32_t sus_on, sus_held[4];     /* the sustain pedal down; the notes let go under it, to let go when it lifts */

static void midi_in(void)                /* audio interrupt */
{
    uint32_t pkt;
    int port;
    while (plat_midi_in(&pkt, &port)) {
        uint32_t st = (pkt >> 8) & 0xFFu, d1 = (pkt >> 16) & 0x7Fu, d2 = (pkt >> 24) & 0x7Fu, k;
        switch (st & 0xF0u) {
        case 0x90u:
            if (d2) {
                sus_held[d1 >> 5] &= ~(1u << (d1 & 31u));
                wt_midi_on((int32_t)d1, d2);
                break;
            }
            /* fall through: a note on at velocity 0 is a note off */
        case 0x80u:
            if (sus_on)
                sus_held[d1 >> 5] |= 1u << (d1 & 31u);
            else
                wt_midi_off((int32_t)d1);
            break;
        case 0xE0u:                      /* pitch bend: 14 bits, 8192 the middle */
            wt_bend((float)((int32_t)(d1 | d2 << 7) - 8192) * (2.0f / 8192.0f));
            break;
        case 0xC0u:
            midi_friend = (int16_t)d1;
            break;
        case 0xB0u:
            if (d1 == 64u) {             /* sustain */
                sus_on = d2 >= 64u;
                for (k = 0; !sus_on && k < 128u; k++)
                    if (sus_held[k >> 5] >> (k & 31u) & 1u) {
                        sus_held[k >> 5] &= ~(1u << (k & 31u));
                        wt_midi_off((int32_t)k);
                    }
            } else if (d1 >= 70u && d1 <= 73u) {
                midi_knob[d1 - 70u] = (int16_t)(d2 * KNOB_STEPS / 127u);
            } else if (d1 == 1u) {
                midi_knob[2] = (int16_t)(d2 * KNOB_STEPS / 127u);
            } else if (d1 == 74u) {
                midi_knob[0] = (int16_t)(d2 * KNOB_STEPS / 127u);
            } else if (d1 == 123u || d1 == 120u) {
                midi_alloff = 1;
            }
            break;
        default:
            break;
        }
    }
}

static float gain_now;
static void loop_render(uint32_t n);     /* loop.c */
static void loop_init(void);
static uint32_t loop_buttons(uint32_t now);
void app_render(int32_t *lr, uint32_t n, uint32_t master_q12)
{
    uint32_t cap = VOL_CAP[vol_level() - 1u];
    float gain = (float)(master_q12 < cap ? master_q12 : cap) / 4096.0f;   /* (MASTER, no louder than VOLUME lets it) */
    midi_in();
    loop_render(n);                      /* (LOOP: its notes due in this block, before the voices start it) */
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
    set.bg = set.fill = set.table = set.sub = set.mode = 0;
    set.volume = VOL_DEF;
    set.buddies_fixed = 2;
    set.seq_off = 0;
    for (i = 0; i < CREW_N * 7u; i++)
        buddy_of(i / 7u)[i % 7u] = BUDDY_PICK[i / 7u][i % 7u];
}

static uint8_t pack_buddy[PACK_MAX][7];   /* a pack friend's buddy, as the pack picked it (not saved) */
static uint8_t *buddy_of(uint32_t f)
{
    return f < CREW_OLD ? set.buddy[f] : f < CREW_N ? set.buddy_new[f - CREW_OLD] : pack_buddy[(f - CREW_N) % PACK_MAX];
}

static int buddy_ok(const uint8_t *b)
{
    return b[0] < CREW_N && b[1] <= 4u && b[2] <= KNOB_STEPS && b[3] < WB_N && b[4] <= 50u && b[5] <= KNOB_STEPS &&
           b[6] <= KNOB_STEPS;
}

static void settings_load(void)
{
    uint32_t i, bad = 0;
    int got = plat_store_load(OBJ_SETTINGS, &set, sizeof set);
    if (got == (int)SET_OLD_SIZE) {      /* (a save from before the new friends: theirs as picked, nothing fixed yet) */
        for (i = CREW_OLD * 7u; i < CREW_N * 7u; i++)
            buddy_of(i / 7u)[i % 7u] = BUDDY_PICK[i / 7u][i % 7u];
        set.buddies_fixed = set.seq_off = 0;
    } else if (got != (int)sizeof set)
        bad = 1;
    if (set.magic != SET_MAGIC)
        bad = 1;
    for (i = 0; i < 4u; i++)
        bad |= set.knob[i] > KNOB_STEPS;
    for (i = 0; !bad && i < CREW_N; i++)
        bad |= !buddy_ok(buddy_of(i));
    if (bad || set.friend >= crew_count() || set.octave < -2 || set.octave > 2 || set.one_core > 1u || set.bg >= BG_N ||
        set.fill >= FILL_N || set.table >= WT_TABLES || set.sub > KNOB_STEPS || set.mode >= KM_N)
        settings_defaults();
    if (set.volume < 1u || set.volume > 8u)   /* (a save from before VOLUME: the default) */
        set.volume = VOL_DEF;
    if (!set.buddies_fixed) {            /* once: the buddies that were speaking friends, still as first picked, get
                                            the new pick (a word held still under another sound sounds like a voice);
                                            friend, its old buddy (dsp/crew_list.h's order) */
        static const uint8_t OLD[10][2] = {{7, 39}, {23, 36}, {34, 39}, {62, 39}, {63, 25},
                                           {66, 36}, {68, 27}, {88, 39}, {89, 30}, {94, 27}};
        for (i = 0; i < 10u * 7u; i++)
            if (buddy_of(OLD[i / 7u][0])[0] == OLD[i / 7u][1] && i % 7u)
                buddy_of(OLD[i / 7u][0])[i % 7u] = BUDDY_PICK[OLD[i / 7u][0]][i % 7u];
        for (i = 0; i < 10u; i++)
            if (buddy_of(OLD[i][0])[0] == OLD[i][1])
                buddy_of(OLD[i][0])[0] = BUDDY_PICK[OLD[i][0]][0];
        set.buddies_fixed = 1;
        set_dirty = 1;
    }
    if (set.buddies_fixed < 2u) {        /* once: Green Granny's and Lion Cub's, too low to hear, if still as first
                                            picked, get the new pick; one changed by hand stays */
        static const uint8_t LOW[2][8] = {{70, 79, 2, 9, WB_TOGETHER, 4, 10, 16}, {76, 20, 1, 9, WB_TOGETHER, 0, 10, 16}};
        uint32_t f, same;                /* (friend, then its old buddy) */
        for (f = 0; f < 2u; f++) {
            uint8_t *b = buddy_of(LOW[f][0]);
            for (i = 0, same = 1; i < 7u; i++)
                same &= b[i] == LOW[f][i + 1u];
            for (i = 0; same && i < 7u; i++)
                b[i] = BUDDY_PICK[LOW[f][0]][i];
        }
        set.buddies_fixed = 2;
        set_dirty = 1;
    }
}
static uint32_t vol_level(void) { return set.volume >= 1u && set.volume <= 8u ? set.volume : VOL_DEF; }

static void knobs_to_engine(void)
{
    wt_knobs((float)set.knob[0] / KNOB_STEPS, (float)set.knob[1] / KNOB_STEPS, (float)set.knob[2] / KNOB_STEPS,
             (float)set.knob[3] / KNOB_STEPS);
}

static void buddy_apply(void)            /* the friend's buddy's settings to the engine (its table: sound_build) */
{
    const uint8_t *b = buddy_of(set.friend);
    wt_buddy((float)b[2] / KNOB_STEPS, (int32_t)b[1] - 2, (float)b[4], b[3], (float)b[5] / KNOB_STEPS,
             (float)b[6] / KNOB_STEPS);
}

/* the friend's table: its own, the vowels, or its picture (each row of the icon a wave, light up and dark down) */
static uint8_t buddy_due;                /* another buddy picked: its table to build once the last has faded out */
static void buddy_swap(void)
{
    buddy_due = 1;
    wt_buddy_hush(1);
}
static void buddy_tick(void)             /* each frame */
{
    if (!buddy_due || !wt_buddy_quiet())
        return;
    buddy_due = 0;
    wt_buddy_build(&CREW[buddy_of(set.friend)[0]].sound);
    buddy_apply();
    wt_buddy_hush(0);
}

static void seq_apply(void)              /* the friend's sequence, unless they are off (HOME + SELECT) */
{
    wt_seq(set.seq_off ? 0 : crew_seq(set.friend));
}

static void sound_build(void)
{
    static uint8_t lum[48 * 48];
    if (set.table == WT_PICTURE) {
        uint32_t i;
        for (i = 0; i < 48u * 48u; i++) {
            uint32_t c = (crew_pix(set.friend)[i >> 1] >> ((i & 1u) ? 0 : 4)) & 15u, v = crew_pal(set.friend)[c];
            lum[i] = c ? (uint8_t)(1u + ((v >> 11) * 3u * 8u + (v >> 5 & 63u) * 6u * 4u + (v & 31u) * 8u) / 10u) : 0u;
        }
    }
    wt_table(set.table, lum);
    wt_engine(set.table == WT_OWN);      /* (FM, CHIP and AIR play their friends' own sounds; on VOWELS or the
                                            picture, the table plays) */
    wt_sub((float)set.sub / KNOB_STEPS);
    wt_build(&crew_at(set.friend)->sound);
    wt_buddy_build(&CREW[buddy_of(set.friend)[0]].sound);
    buddy_apply();
    buddy_due = 0;
    wt_buddy_hush(0);
    seq_apply();
}

static uint8_t c2_runs;
static void pack_buddies(void)          /* the pack friends' buddies, as their pack picked them */
{
    uint32_t i;
    for (i = 0; i < pack_friends() * 7u; i++)
        pack_buddy[i / 7u][i % 7u] = crew_buddy_pick(CREW_N + i / 7u)[i % 7u];
}

void app_init(void)
{
    pack_scan();                         /* (before the settings: the friend saved may be a pack's) */
    pack_buddies();
    settings_load();
    wt_init();
    knobs_to_engine();
    sound_build();
    if (!set.one_core && plat_cpu2_barred()) {   /* the last start crashed with two: one from now on, kept */
        set.one_core = 1;
        plat_store_save(OBJ_SETTINGS, &set, sizeof set);
    }
    c2_runs = !set.one_core && plat_cpu2_set(1) == 0;
    loop_init();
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
    uint32_t mode_pic_until;             /* ALGORITHM turned: the mode's picture in the band while its name is up */
    char game_word[24];                  /* a game's word in the band (games.c: game_word), and its picture */
    int32_t game_pic;
    uint32_t lit_keys;                   /* the keys lit last, bright or dim (the host's checks) */
    uint8_t bpic;                        /* the buddy just picked (SELECT): its picture there, 1 */
    uint8_t kpic;                        /* a knob just turned (1..4): its picture in the band's corner with its word */
    uint8_t groove;                      /* the beat under the keys (HOME + PRESET): 0 none, else wt.c's GROOVE */
    uint8_t home_knob;                   /* a knob turned since HOME went down: this hold is the knob's (its word stays up
                                            until HOME is let go, and the VOLUME and the numbers stay away) */
    uint8_t band_is;                     /* what the band shows: BAND_* (the host's checks) */
    uint32_t home_at;                    /* when HOME went down (held VOL_HOLD_MS: the VOLUME, OCT- and OCT+) */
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
    ui.kpic = 0;
    ui.bpic = 0;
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
        ann_say(crew_at(set.friend)->name, 0, ANN_NOW);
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
    ui.kpic = 0;
    ui.bpic = 0;
}

static void keys_off(void);

static void friend_set(int32_t d)
{
    int32_t f = ((int32_t)set.friend + d) % (int32_t)crew_count();
    if (f < 0)
        f += (int32_t)crew_count();
    keys_off();
    set.friend = (uint8_t)f;
    set_dirty = 1;
    sound_build();                       /* (notes stop: the new friend starts quiet) */
    ui.redraw_band = 1;
    ui.msg_until = 0;
    ui.band_until = plat_ms() + BAND_MS;
    if (ann_on())
        ann_say(crew_at((uint32_t)f)->name, 0, ANN_NOW);
}

static void keys_off(void);

static void pack_changed(void)           /* a pack written or taken away (pack.c, by the companion): its friends */
{
    pack_buddies();
    screen_forget();
    if (set.friend >= crew_count()) {    /* (the friend went with the pack: Ducky) */
        keys_off();
        set.friend = 0;
    }
    sound_build();
    ui.redraw_band = 1;
}

static void octave_step(int32_t d)
{
    int32_t o = clamp(set.octave + d, -2, 2);
    char t[4];
    if (o == set.octave)
        return;
    keys_off();                          /* (a key held across the change would not find its notes off) */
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

/* ------------------------------------------------------------- how the keys play (ALGORITHM) --- */
/* As in Rainbow mode (felucca-rainbow kid.c, seq.c), one step a turn: 1 FRIEND, every key its note; 3 FRIENDS, every
 * key the major chord built on it, black keys too; STRUM, an Omnichord: a black key picks the chord of the white key
 * just below it (F#: F, G#: G, A#: A minor, C#: C, D#: D minor) and plays its root low, the white keys, left to right,
 * play that chord's notes upward from C3, so a hand drawn across them strums it; ACCORDION: a black key plays a whole
 * chord while it is held (the same chords; the lowest row triads, the next jazz ninths, the top key fourths) and the
 * white keys their own notes, for a tune over the chords. MIDI in plays notes as they come, in every mode. */
static uint8_t kb_note[NKEYS][4], kb_n[NKEYS];   /* the notes each key started */
static uint8_t note_held[128];           /* how many keys hold each note: it starts once, ends with the last */
static uint8_t strum_root, strum_minor;  /* STRUM: the chord picked (a pitch class; C major to begin with) */
static int is_black(uint32_t k) { return (0x54Au >> ((53u + k) % 12u)) & 1u; }

static void play_on(int32_t n, uint32_t v)
{
    if (n < 0 || n > 127)
        return;
    if (note_held[n]++ == 0u) {
        if (set.mode == KM_ONE || set.mode == KM_LOOP)
            wt_seq_on(n, v);             /* (a friend with a sequence plays it while the key is held: wt.c; not in the
                                            chord modes, whose notes are chosen, nor the games, whose notes count) */
        else
            wt_note_on(n, v);
        plat_midi_send(0x09u | 0x90u << 8 | (uint32_t)n << 16 | v << 24, TO_USB);
    }
}

static void play_off(int32_t n)
{
    if (n < 0 || n > 127 || !note_held[n])
        return;
    if (--note_held[n] == 0u) {
        wt_note_off(n);
        plat_midi_send(0x08u | 0x80u << 8 | (uint32_t)n << 16, TO_USB);
    }
}

static const char *const PC_NAME[12] = {"C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"};

static void chord_note(uint32_t root, const char *kind)   /* the band: the chord's name, as it plays */
{
    char t[16];
    t[0] = 0;
    text_cat(t, PC_NAME[root % 12u]);
    band_note(t, kind);
}

static uint32_t key_notes(uint32_t k, uint8_t *out)   /* the notes key k plays in this mode, into out: how many */
{
    int32_t oct = set.mode >= KM_GUESS ? 0 : 12 * set.octave, note = 53 + (int32_t)k + oct;   /* (the games: OCT 0,
                                                                                    where their notes are) */
    uint32_t pc = (53u + k) % 12u, i, n = 0;
    switch (set.mode) {
    case KM_CHOIR:                       /* the major chord on the key */
        for (i = 0; i < 3u; i++)
            out[n++] = (uint8_t)clamp(note + (int32_t)(i == 0 ? 0 : i == 1 ? 4 : 7), 0, 127);
        chord_note(pc, "MAJOR");
        return n;
    case KM_STRUM:
        if (is_black(k)) {               /* a chord picked, its root low */
            strum_root = (uint8_t)(pc - 1u);
            strum_minor = (uint8_t)(pc == 10u || pc == 3u);
            out[0] = (uint8_t)clamp(41 + (int32_t)((pc - 1u + 7u) % 12u) + oct, 0, 127);
            chord_note(strum_root, strum_minor ? "MINOR" : "MAJOR");
            return 1;
        } else {                         /* the chord's notes from C3 up: the w-th, w the white keys left of this one */
            uint32_t w = 0, tone, cnt = 0, third = strum_minor ? 3u : 4u;
            for (i = 0; i < k; i++)
                w += !is_black(i);
            for (tone = 48u; tone < 120u; tone++) {
                uint32_t d = (tone + 12u - strum_root) % 12u;
                if ((d == 0u || d == third || d == 7u) && cnt++ == w)
                    break;
            }
            while (tone > 100u)
                tone -= 12u;
            out[0] = (uint8_t)clamp((int32_t)tone + oct, 0, 127);
            return 1;
        }
    case KM_ACCORD:
        if (is_black(k)) {               /* the black key's chord: triads, ninths a row up, fourths on the top key */
            static const int8_t TRIAD[2][4] = {{0, 4, 7}, {0, 3, 7}};
            static const int8_t NINTH[3][4] = {{0, 4, 11, 14}, {0, 4, 10, 14}, {0, 3, 10, 14}};
            static const int8_t FOURTHS[4] = {0, 6, 11, 16};
            static const char *const NINTH_NAME[3] = {"MAJ9", "NINE", "MIN9"};
            uint32_t r = pc - 1u, minor = r == 9u || r == 2u, ni = minor ? 2u : r == 7u ? 1u : 0u;
            int32_t root = 53 + (int32_t)((r + 7u) % 12u) + oct;
            const int8_t *iv = k >= 24u ? FOURTHS : k >= 12u ? NINTH[ni] : TRIAD[minor];
            n = k < 12u ? 3u : 4u;
            for (i = 0; i < n; i++)
                out[i] = (uint8_t)clamp(root + iv[i], 0, 127);
            chord_note(r, k >= 24u ? "SO WHAT" : k >= 12u ? NINTH_NAME[ni] : minor ? "MINOR" : "MAJOR");
            return n;
        }
        /* fall through: a white key plays its note */
    default:
        out[0] = (uint8_t)clamp(note, 0, 127);
        return 1;
    }
}

static void keys_off(void)               /* every key's notes off (a mode or an octave changed under held keys) */
{
    uint32_t k, i;
    for (k = 0; k < NKEYS; k++) {
        for (i = 0; i < kb_n[k]; i++)
            play_off(kb_note[k][i]);
        kb_n[k] = 0;
    }
}

/* SELECT: the friend's buddy, the second table under its own: any of the built-in crew, in PRESET's order, heard at
 * once, under a held note too. A buddy turned down low (a speaking friend's is at 0) comes up enough to hear; HOME +
 * KNOB 4 sets how much. Each friend keeps its own (SAVE) */
#define BUDDY_HEARD 20u
static void buddy_step(int32_t d)
{
    uint8_t *b = buddy_of(set.friend);
    char t[24];
    b[0] = (uint8_t)(((int32_t)b[0] + d + (int32_t)CREW_N) % (int32_t)CREW_N);
    if (b[2] < BUDDY_HEARD)
        b[2] = BUDDY_HEARD;
    set_dirty = 1;
    buddy_swap();
    app_say(CREW[b[0]].name, "");        /* (said as its name; shown as + its name, by its picture) */
    t[0] = 0;
    text_cat(t, "+ ");
    text_cat(t, CREW[b[0]].name);
    ui.msg[0][0] = 0;
    text_cat(ui.msg[0], t);
    ui.bpic = 1;
}

static void midi_apply(void)            /* main loop: what MIDI asked of the knobs and the friend */
{
    uint32_t i;
    int32_t f = midi_friend;
    for (i = 0; i < 4u; i++) {
        int32_t v = midi_knob[i];
        if (v >= 0) {
            midi_knob[i] = -1;
            set.knob[i] = (uint8_t)v;
            set_dirty = 1;
            knobs_to_engine();
        }
    }
    if (f >= 0) {
        midi_friend = -1;
        if ((uint32_t)f < crew_count() && (uint32_t)f != set.friend)
            friend_set(f - (int32_t)set.friend);
    }
    if (midi_alloff) {
        midi_alloff = 0;
        wt_all_off();
    }
}

/* the beat (HOME + PRESET): NO BEAT, then wt.c's grooves after LOFI (CHORDS' own): BOOM BAP, TRAP, HOUSE, BREAKS,
 * SLIDE, DEMBOW, DRUM AND BASS, AFROBEATS, JERSEY CLUB, GARAGE, AMAPIANO, BAILE FUNK, DANCEHALL, NEW JACK, each at its own tempo; under LOOP at the loop's, from its top. A game turns
 * it off (CHORDS has its own) */
#define LOOP_BPM 100u
static int game_on(void);
static void groove_apply(void)
{
    if (!ui.groove || game_on()) {
        if (!game_on())
            wt_beat(0, 100.0f);
        return;
    }
    wt_beat_style(ui.groove);
    wt_beat(1, set.mode == KM_LOOP ? (float)LOOP_BPM : wt_groove_bpm(ui.groove));
}
static void groove_step(int32_t d)
{
    int32_t n = (int32_t)wt_grooves();
    ui.groove = (uint8_t)(((int32_t)ui.groove + d + n) % n);   /* (0 the first: NO BEAT, as LOFI is CHORDS') */
    groove_apply();
    app_say(ui.groove ? wt_groove_name(ui.groove) : "NO BEAT", "");
}

static void game_tick(int32_t lo, uint32_t keys, uint32_t now);   /* games.c */
static void loop_key_on(int32_t note, uint32_t vel);   /* loop.c */
static void loop_key_off(int32_t note);
static void loop_button(uint32_t b);
static void loop_mode_left(void);
static void game_button(uint32_t b, uint32_t now);
static void game_mode_set(uint32_t now);
static int game_on(void);

static int vol_open(uint32_t btn, uint32_t now)   /* HOME held a second: OCT- and OCT+ are the VOLUME */
{
    return (btn >> B_HOME & 1u) && ui.home_at && !ui.home_knob && now - ui.home_at >= VOL_HOLD_MS;
}

static void input(void)
{
    uint32_t keys, btn = plat_buttons(), k, held = 0, now = plat_ms();
    int32_t e, lo = -1;
    midi_apply();
    buddy_tick();
    touch_poll();
    keys = touch_keys();
    for (k = 0; k < NKEYS; k++) {        /* key 0 is F3 (MIDI 53): its notes, in this mode (key_notes) */
        uint32_t bit = 1u << k, i;
        if ((keys & bit) && !(ui.keys & bit)) {
            uint32_t v = touch_vel(k);
            if (lo < 0)
                lo = (int32_t)k;
            kb_n[k] = (uint8_t)key_notes(k, kb_note[k]);
            for (i = 0; i < kb_n[k]; i++) {
                play_on(kb_note[k][i], v);
                if (set.mode == KM_LOOP)
                    loop_key_on(kb_note[k][i], v);
            }
            ui.played_at = plat_ms();
        } else if (!(keys & bit) && (ui.keys & bit)) {
            for (i = 0; i < kb_n[k]; i++) {
                play_off(kb_note[k][i]);
                if (set.mode == KM_LOOP)
                    loop_key_off(kb_note[k][i]);
            }
            kb_n[k] = 0;
        }
    }
    for (k = 0; k < NB; k++) {
        uint32_t bit = 1u << k;
        if (!(btn & bit) || (ui.btn & bit))
            continue;
        if ((k == B_OCTDN || k == B_OCTUP) && vol_open(btn, now)) {   /* the grown-ups' VOLUME, kept at once */
            set.volume = (uint8_t)clamp((int32_t)vol_level() + (k == B_OCTUP ? 1 : -1), 1, 8);
            plat_store_save(OBJ_SETTINGS, &set, sizeof set);
            ui.redraw_band = 1;
            if (ann_on()) {
                char t[16];
                t[0] = 0;
                text_cat(t, "VOLUME ");
                int_text((int32_t)set.volume, t + 7);
                ann_say(t, 0, ANN_NOW);
            }
        } else if (game_on() && (k == B_SEQ || k == B_PLAY || (set.mode == KM_HILO && (k == B_OCTDN || k == B_OCTUP)))) {
                                         /* a game's: SEQ picks, PLAY plays (not their pedals); HIGH OR LOW's answers */
            game_button(k, now);
            pedal_used |= bit;
        } else if (set.mode == KM_LOOP && (k == B_REC || k == B_PLAY || k == B_SEQ)) {   /* LOOP's, not pedals */
            loop_button(k);
            pedal_used |= bit;
        } else if (k == B_OCTDN)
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
            ui.home_at = now | 1u;
            ui.home_knob = 0;
        } else if (PEDAL[k]) {
            pedal_used &= ~bit;          /* pressed: a tap, unless the knobs are turned before it is let go */
        }
    }
    for (k = 0; k < NB; k++) {           /* a pedal let go after a tap: its next flavour (not spoken: a try) */
        uint32_t bit = 1u << k;
        if ((game_on() || set.mode == KM_LOOP) && (k == B_SEQ || k == B_PLAY || (k == B_REC && set.mode == KM_LOOP)))
            continue;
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
        if (btn >> B_HOME & 1u)
            ui.home_knob = 1;
        if (k == EN_PRESET && (btn >> B_HOME & 1u) && !game_on()) {   /* HOME + PRESET: a beat to play over */
            groove_step(e > 0 ? 1 : -1);
        } else if (k == EN_SELECT && (btn >> B_HOME & 1u) && !game_on()) {   /* HOME + SELECT: the sequences on or off */
            set.seq_off = e < 0;
            set_dirty = 1;
            seq_apply();
            if (!set.seq_off && crew_seq(set.friend))
                app_say(crew_seq(set.friend)->name, "");
            else
                app_say("SEQUENCE", set.seq_off ? "OFF" : "ON");
        } else if (k == EN_SELECT) {     /* SELECT: the friend's buddy, the sound under its own */
            buddy_step(e > 0 ? 1 : -1);
        } else if (k == EN_PRESET) {
            friend_set(e > 0 ? 1 : -1);
        } else if (k == EN_ALGO && (btn >> B_HOME & 1u)) {   /* HOME + ALGORITHM: the sub, an octave down */
            char t[8];
            set.sub = (uint8_t)clamp((int32_t)set.sub + e, 0, KNOB_STEPS);
            set_dirty = 1;
            wt_sub((float)set.sub / KNOB_STEPS);
            int_text((int32_t)set.sub, t);
            band_note("SUB", t);
        } else if (k == EN_ALGO) {       /* ALGORITHM: how the keys play, a step a turn */
            keys_off();
            if (set.mode == KM_LOOP)
                loop_mode_left();
            set.mode = (uint8_t)clamp((int32_t)set.mode + (e > 0 ? 1 : -1), 0, KM_N - 1);
            set_dirty = 1;
            game_mode_set(now);          /* (its card, and its game from the start) */
            if (game_on())
                ui.groove = 0;           /* (the beat off in a game) */
            groove_apply();
            app_say(MODE_NAME[set.mode], "");
            ui.mode_pic_until = ui.msg_until;
        } else if (k == EN_K4 && (btn >> B_HOME & 1u)) {   /* HOME held, KNOB 4: how much of the buddy */
            uint8_t *b = buddy_of(set.friend);
            char t[8];
            b[2] = (uint8_t)clamp((int32_t)b[2] + e, 0, KNOB_STEPS);
            set_dirty = 1;
            buddy_apply();
            int_text((int32_t)b[2], t);
            band_note("BUDDY", t);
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
            if (i == 0u) {               /* SHAPE: the name of the wave a note starts on: the friend's own (wave_names.txt),
                                            or, on the VOWELS and PICTURE tables, a word for how it sounds */
                float at = fm_clampf(crew_at(set.friend)->sound.shape0 + ((float)set.knob[0] / KNOB_STEPS - 0.5f) * 1.2f,
                                     0.0f, 1.0f);
                uint32_t f = (uint32_t)(at * (float)(WT_FRAMES - 1u) + 0.5f);
                app_say(set.table == WT_OWN ? crew_wave_name(set.friend, f) : wt_wave_name(f), "");
            } else {
                int_text((int32_t)set.knob[i], t);
                app_say(KNOB_NAME[i], t);
            }
            ui.kpic = (uint8_t)(i + 1u);     /* (and what it does, drawn in the band's corner) */
        }
    }
    game_tick(lo, keys, now);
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

static uint32_t game_lit(uint32_t now);
static uint32_t game_buttons(uint32_t now);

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
    lit = ui.keys | game_lit(now);       /* (and the keys a game lights) */
    for (v = 0; v < WT_VOICES && set.mode != KM_GUESS && set.mode != KM_HILO; v++) {   /* the notes still ringing (not
                                            in GUESS or HIGH OR LOW: the friend's notes would light the answer) */
        int32_t n = wt_voice_note(v), k2 = n - 53 - (game_on() ? 0 : 12 * set.octave);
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
    if (vol_open(ui.btn, now))          /* the VOLUME open: OCT- and OCT+ lit, to press */
        b_lit |= 1u << B_OCTDN | 1u << B_OCTUP;
    if (set.octave < 0)
        b_lit |= 1u << B_OCTDN;
    if (set.octave > 0)
        b_lit |= 1u << B_OCTUP;
    if (set_dirty)
        b_lit |= 1u << B_SAVE;
    if (set.mode == KM_LOOP)             /* LOOP's REC, PLAY and SEQ, not their pedals */
        b_lit = (b_lit & ~(1u << B_SEQ | 1u << B_PLAY | 1u << B_REC)) | loop_buttons(now);
    if (game_on())                       /* a game's SEQ and PLAY, not their pedals (HIGH OR LOW: OCT- and OCT+) */
        b_lit = (b_lit & ~(1u << B_SEQ | 1u << B_PLAY | (set.mode == KM_HILO ? 1u << B_OCTDN | 1u << B_OCTUP : 0u))) |
                game_buttons(now);
    b_lit |= ui.btn;
    plat_lights(b_lit, lit, 0, 0, 1);
    plat_lights_mid(b_mid, mid & ~lit);
    ui.lit_keys = lit | mid;
}

/* ------------------------------------------------------------------ screen --- */
/* The screen is a landscape of rainbow lines from edge to edge, and the friend stands in it, modelled in 3D
 * (tools/blender_friends.py: sculpt_art.h) and spinning all the way round. Each line is one slice of the friend: its
 * colours where the light falls, the line's own rainbow in its shade, the rainbow's dark between the lines. Each line
 * also carries a wave of the friend's table as a ripple, the front line the first wave and the back line the last,
 * and the lines answer the notes: the ripples swell with the sound, the line playing the wave now (white) leaps the
 * most, and higher notes make them run faster. */
#define BAND_H 56
static void game_overlay(int32_t y0, int32_t h, uint32_t now);
static void loop_overlay(int32_t y0, int32_t h, uint32_t now);

/* A friend with no mouth (a train, a rocket, Butterfly...) sings with notes instead, as in Rainbow mode: an eighth
 * note rises from its head as each note starts and another every 0.4 s while one is held, sides taking turns, each
 * 56 pixels up over 1.2 s, swaying, in a rainbow colour; four at most */
#define SN_N 4u
#define SN_MS 1200u
static struct {
    uint32_t at[SN_N];                   /* when each rose (0: none) */
    int16_t x[SN_N], y[SN_N];
    uint8_t col[SN_N], next, side;
    uint32_t sounding, last;
} sn;
static const char *const SN_NOTE[9] = {"....XX..", "....X.X.", "....X..X", "....X...", "....X...", "....X...",
                                       ".XXXX...", "XXXXX...", ".XXX...."};
static const uint32_t SN_RGB[6] = {0xEC3440u, 0xFF8C1Eu, 0xFFD82Eu, 0x50C85Au, 0x3880F4u, 0x9658E2u};

static void sing_notes_tick(uint32_t now)   /* each frame: a note rises when a note starts, and while one is held */
{
    uint32_t snd = wt_sounding(), i = sn.next % SN_N;
    int32_t hx, hy;
    int fresh = (snd & ~sn.sounding) != 0;
    sn.sounding = snd;
    if (screen_has_mouth() || !screen_head(&hx, &hy) || !snd)
        return;
    if (!fresh && now - sn.last < 400u)
        return;
    sn.last = now;
    sn.side ^= 1u;
    sn.at[i] = now | 1u;
    sn.x[i] = (int16_t)(hx + (sn.side ? 20 : -36));   /* beside the head, not over it, and low enough to be seen
                                            rising all the way (below the band) */
    sn.y[i] = (int16_t)(hy + 34 < 132 ? 132 : hy + 34);
    sn.col[i] = (uint8_t)(sn.next % 6u);
    sn.next++;
}

static void sing_notes_draw(int32_t y0, int32_t h, uint32_t now)
{
    uint32_t i, pass;
    for (i = 0; i < SN_N; i++) {
        uint32_t age = now - sn.at[i];
        int32_t x, y, gx, gy;
        if (!sn.at[i] || age >= SN_MS)
            continue;
        x = sn.x[i] + (int32_t)(5.0f * fm_sin_turns((float)age * (1.0f / 600.0f)));
        y = sn.y[i] - 18 - (int32_t)(56u * age / SN_MS);   /* (its top: the note 18 tall) */
        if (y + 22 < y0 || y - 4 >= y0 + h)
            continue;
        for (pass = 0; pass < 2u; pass++)   /* the ink outline, then the note */
            for (gy = 0; gy < 9; gy++)
                for (gx = 0; gx < 8; gx++)
                    if (SN_NOTE[gy][gx] == 'X') {
                        if (pass == 0)
                            cv_rect(x + gx * 2 - 1, y + gy * 2 - 1 - y0, 4, 4, c565(0x341A3Au));   /* (the band letters' ink) */
                        else
                            cv_rect(x + gx * 2, y + gy * 2 - y0, 2, 2, c565(SN_RGB[sn.col[i]]));
                    }
    }
}
static void terrain_draw(int32_t top_y)   /* from row top_y down (the band above it, when it shows), a strip at a
                                            time (screen.c fills each) */
{
    int32_t y0;
    for (y0 = top_y; y0 < 240; y0 += 56) {
        int32_t h = 240 - y0 < 56 ? 240 - y0 : 56;
        cv_begin(240, (uint32_t)h, 0);
        screen_strip(cv_px, y0, h);
        loop_overlay(y0, h, plat_ms());  /* (LOOP's ring) */
        sing_notes_draw(y0, h, plat_ms());   /* (a friend with no mouth: its notes) */
        game_overlay(y0, h, plat_ms());  /* (a card, confetti) */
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
/* ------------------------------------------------------------------- title --- */
/* The title, as the video opens: RAINBOW over WAVE in the band's letters, a color a letter on a dark edge, each
 * riding up and down a little after the one before. Still for the boot screen (app_splash); then, while the lights
 * roll, the friend's picture pops in under it and spins, faster and faster, its rows turning to rainbow lines, until
 * it is spinning so fast it comes out in 3D: the land, the friend still whirling and slowing to its own turn */
#define TITLE_BG 0x1C1230u
#define TITLE_EDGE 0x2A1638u
#define TITLE_SC 5                       /* screen pixels to a letter's pixel */
#define TITLE_Y 18                       /* RAINBOW's top; WAVE's TITLE_GAP below */
#define TITLE_GAP 46
#define INTRO_MS 1650u                   /* the title and the picture spinning; then the land */
#define INTRO_POP 0.25f                  /* (s) the picture popping in */
#define INTRO_GROW 1.3f                  /* (s) the picture grows, the title goes up and away */
#define INTRO_TOP 8.0f                   /* (turns a second) how fast it spins at the end, and the 3D friend at first */
#define INTRO_SLOW 0.9f                  /* (s) the 3D friend slowing to its own turn */
static const uint32_t TITLE_INK[7] = {0xEC3440u, 0xFF8C1Eu, 0xFFD82Eu, 0x50C85Au, 0x3880F4u, 0x9658E2u, 0xFF6FB5u};
static const uint32_t TITLE_LINE[8] = {0xEC3440u, 0xFF8C1Eu, 0xFFD82Eu, 0x50C85Au, 0x24C4BEu, 0x3880F4u, 0x9658E2u,
                                       0xFF6FB5u};
static uint32_t rgb_of(uint16_t c)       /* RGB565 to 0xRRGGBB */
{
    uint32_t r = c >> 11 & 31u, g = c >> 5 & 63u, b = c & 31u;
    return (r << 3 | r >> 2) << 16 | (g << 2 | g >> 4) << 8 | (b << 3 | b >> 2);
}
static float intro_turns(float t)        /* how far round the picture has turned at t: from 0.6 turns a second up to
                                            INTRO_TOP */
{
    float d = INTRO_MS * 0.001f - INTRO_POP, u = t - INTRO_POP;
    if (u <= 0.0f)
        return 0.0f;
    return 0.6f * u + (INTRO_TOP - 0.6f) * u * u * u / (3.0f * d * d);
}
static float intro_spin(uint32_t ms)           /* the 3D friend's turns on top of its own, ms after the land comes in:
                                            INTRO_TOP turns a second, slowing to none */
{
    float u = (float)ms * 0.001f / INTRO_SLOW;
    if (u >= 1.0f)
        return INTRO_TOP * INTRO_SLOW / 3.0f;
    return INTRO_TOP * INTRO_SLOW / 3.0f * (1.0f - (1.0f - u) * (1.0f - u) * (1.0f - u));
}
static void intro_pic(int32_t y0, int32_t h, float t)   /* the friend's picture, spinning, into the strip at y0 */
{
    const uint8_t *pic = crew_pix(set.friend);
    const uint16_t *pal = crew_pal(set.friend);
    float p = t < INTRO_POP ? t / INTRO_POP : 1.0f, q = p - 1.0f;
    float g = fm_clampf((t - INTRO_GROW) / (INTRO_MS * 0.001f - INTRO_GROW), 0.0f, 1.0f);
    float sc = 2.0f * (1.0f + 2.7f * q * q * q + 1.7f * q * q) + 1.4f * g * g;   /* (popping in, a little past its
                                            size and back; at the end growing toward the 3D friend's size) */
    float c = fm_cosf(FM_TWO_PI * intro_turns(t)), w = (float)CREW_ART_W * sc * (c < 0.0f ? -c : c);
    float lines = fm_clampf((t - 0.75f) / 0.75f, 0.0f, 1.0f);   /* how far its rows have turned to rainbow lines */
    float bottom = 222.0f - y0, top = bottom - (float)CREW_ART_W * sc, left = 120.0f - w * 0.5f;
    int32_t sy, x, dy;
    for (dy = -3; dy <= 3; dy++) {       /* its shadow */
        float f = 1.0f - (float)(dy * dy) * (1.0f / 12.25f), half = (float)CREW_ART_W * sc * 0.36f * fm_sqrtf(f);
        cv_rect((int32_t)(120.0f - half), (int32_t)bottom + dy - 2, (int32_t)(half * 2.0f), 1, c565(0x120A20u));
    }
    if (w < 1.0f || sc <= 0.05f)
        return;
    for (sy = 0; sy < CREW_ART_W; sy++) {
        int32_t ya = (int32_t)(top + (float)sy * sc), yb = (int32_t)(top + (float)(sy + 1) * sc);
        uint32_t ln = TITLE_LINE[(uint32_t)(sy / 3) % 8u];
        if (yb <= 0 || ya >= h || yb <= ya)
            continue;
        for (x = (int32_t)left; x < (int32_t)(left + w); x++) {
            int32_t sx = (int32_t)(((float)x + 0.5f - left) / w * (float)CREW_ART_W);
            uint32_t k, rgb;
            if (sx < 0 || sx >= CREW_ART_W)
                continue;
            if (c < 0.0f)                /* (from behind: the other way round) */
                sx = CREW_ART_W - 1 - sx;
            k = (pic[(sy * CREW_ART_W + sx) >> 1] >> ((sx & 1) ? 0 : 4)) & 15u;
            if (!k)
                continue;
            rgb = rgb_of(pal[k]);
            rgb = sy % 3 == 0 ? rgb_mix(rgb, ln, lines) : rgb_mix(rgb, TITLE_BG, lines * 0.75f);
            cv_rect(x, ya, 1, yb - ya, c565(rgb));
        }
    }
}
static void title_strip(int32_t y0, int32_t h, float t, int pic)   /* rows y0 .. y0 + h - 1 of the title at t s */
{
    static const char *const word[2] = {"RAINBOW", "WAVE"};
    int32_t k, pass, gx, gy;
    uint32_t i;
    cv_begin(240, (uint32_t)h, c565(TITLE_BG));
    if (pic)
        intro_pic(y0, h, t);
    for (k = 0; k < 2; k++) {
        uint32_t n = str_n(word[k]);
        float g = pic ? fm_clampf((t - INTRO_GROW) / (INTRO_MS * 0.001f - INTRO_GROW), 0.0f, 1.0f) : 0.0f;
        int32_t x0 = (240 - kf_w(n, TITLE_SC)) / 2, top = TITLE_Y + k * TITLE_GAP - y0 - (int32_t)(120.0f * g * g);
        if (top + 7 * TITLE_SC + 8 < 0 || top - 8 >= h)
            continue;
        for (pass = 0; pass < 2; pass++)   /* the dark edge under, then the letters */
            for (i = 0; i < n; i++) {
                int32_t g = kf_glyph(word[k][i]);
                int32_t y = top + (int32_t)(3.5f + 3.0f * fm_sinf(t * 4.0f + (float)(i + 7u * (uint32_t)k) * 0.7f)) - 3;
                uint16_t c = c565(pass ? TITLE_INK[i % 7u] : TITLE_EDGE);
                for (gy = 0; gy < 7; gy++)
                    for (gx = 0; gx < 5; gx++)
                        if (KF_FONT[g][gy] >> (4 - gx) & 1u) {
                            int32_t px = x0 + ((int32_t)i * 6 + gx) * TITLE_SC, py = y + gy * TITLE_SC;
                            if (pass == 0)
                                cv_rect(px - 2, py - 2, TITLE_SC + 4, TITLE_SC + 4, c);
                            else
                                cv_rect(px, py, TITLE_SC, TITLE_SC, c);
                        }
            }
    }
    cv_blit(0, (uint32_t)y0);
}
static void title_draw(float t, int pic)
{
    int32_t y0;
    for (y0 = 0; y0 < 240; y0 += 56)
        title_strip(y0, 240 - y0 < 56 ? 240 - y0 : 56, t, pic);
}
void app_splash(void) { title_draw(0.0f, 0); }   /* the boot screen, before app_init (main_fm1.c): the title alone */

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

#include "games.c"
#include "loop.c"

/* A knob's picture, in the band's corner where the friend's picture goes (48 by 48 from 4, 4): SHAPE the wave a note
 * starts on, as the table has it; SWOOSH that wave faint and the one a note swooshes to bright; WIGGLE a wobble as
 * deep and as fast as the knob sets it; RING a note's loudness, up, along and away, the tail as long as RING makes it */
#define KP_X 4
#define KP_Y 4
#define KP_W 48
static float knob_start(void)            /* where in the table a note starts, 0..1 (as the screen works it out) */
{
    return fm_clampf(crew_at(set.friend)->sound.shape0 + ((float)set.knob[0] / KNOB_STEPS - 0.5f) * 1.2f, 0.0f, 1.0f);
}
static void kp_line(int32_t x0, int32_t y0, int32_t x1, int32_t y1, uint16_t c)   /* a line two pixels wide */
{
    int32_t x, lo, hi;
    for (x = x0; x <= x1; x++) {
        int32_t ya = y0 + (y1 - y0) * (x - x0) / (x1 > x0 ? x1 - x0 : 1);
        int32_t yb = y0 + (y1 - y0) * (x + 1 - x0) / (x1 > x0 ? x1 - x0 : 1);
        lo = ya < yb ? ya : yb;
        hi = ya < yb ? yb : ya;
        if (x < x1 || x0 == x1)
            cv_rect(x, lo, 2, hi - lo + 2, c);
    }
}
static void kp_wave(float at, uint16_t c)   /* the table's wave at a place, across the box */
{
    const int16_t *w = wt_frame((uint32_t)(at * (float)(WT_FRAMES - 1u) + 0.5f));
    int32_t x, px = 0, py = 0, cy = KP_Y + KP_W / 2;
    for (x = 0; x < KP_W - 8; x++) {
        int32_t y = cy - (int32_t)w[(uint32_t)x * WT_LEN / (KP_W - 8)] * 17 / 32768;
        if (x)
            kp_line(KP_X + 3 + px, py, KP_X + 3 + x, y, c);
        px = x;
        py = y;
    }
}
static void knob_pic(uint32_t k)
{
    const wt_sound_t *s = &crew_at(set.friend)->sound;
    float v = (float)set.knob[k] / KNOB_STEPS;
    uint16_t ink = 0xFFFFu, dim = c565(0x6A5A8Cu);
    int32_t x, px = 0, py = 0, cy = KP_Y + KP_W / 2;
    cv_rect(KP_X, KP_Y, KP_W, KP_W, c565(0x1C1230u));
    cv_rect(KP_X + 2, cy, KP_W - 4, 1, c565(0x3A2E56u));   /* (the middle line) */
    if (k == 0u) {
        kp_wave(knob_start(), ink);
    } else if (k == 1u) {
        float a = knob_start(), b = fm_clampf(a + s->sweep * v * 2.0f, 0.0f, 1.0f);
        kp_wave(a, dim);
        kp_wave(b, ink);
    } else if (k == 2u) {               /* WIGGLE: a wobble, deeper and quicker as it turns up */
        float depth = fm_clampf(s->wiggle * v * 2.0f * 3.0f + 0.06f, 0.0f, 1.0f), cyc = 1.0f + 3.0f * v;
        for (x = 0; x < KP_W - 8; x++) {
            int32_t y = cy - (int32_t)(16.0f * depth * fm_sin_turns(cyc * (float)x / (float)(KP_W - 8)));
            if (x)
                kp_line(KP_X + 3 + px, py, KP_X + 3 + x, y, ink);
            px = x;
            py = y;
        }
    } else {                             /* RING: up, held, then the tail: a quarter to four times the friend's */
        float rel = s->release * fm_exp2f((v - 0.5f) * 4.0f), tail = fm_clampf(rel / 2.0f, 0.05f, 1.0f);
        int32_t top = KP_Y + 8, bot = KP_Y + KP_W - 8, sus = bot - (int32_t)((float)(bot - top) * s->sustain);
        int32_t x0 = KP_X + 4, xa = x0 + 3, xd = xa + 5, xr = xd + 10, xe = KP_X + KP_W - 6;
        kp_line(x0, bot, xa, top, ink);
        kp_line(xa, top, xd, sus, ink);
        kp_line(xd, sus, xr, sus, ink);
        px = xr;
        py = sus;
        for (x = xr + 1; x <= xe; x++) {   /* the tail, falling away as RING lets it */
            float u = (float)(x - xr) / ((float)(xe - xr) * tail);
            int32_t y = bot - (int32_t)((float)(bot - sus) * fm_exp2f(-u * 4.0f));
            kp_line(px, py, x, y, ink);
            px = x;
            py = y;
        }
    }
}

static int words_up(uint32_t now)        /* a word on the band: for a moment, or as long as HOME is held after its knob */
{
    return ui.msg_until && (now < ui.msg_until || ((ui.btn >> B_HOME & 1u) && ui.home_knob));
}

enum { BAND_NAME, BAND_WORDS, BAND_VOLUME, BAND_NUMBERS };
static void band_draw(void)
{
    const crew_t *c = crew_at(set.friend);
    uint32_t x, y, now = plat_ms(), named = now < ui.mode_pic_until && now < ui.msg_until;
    int home = ui.btn >> B_HOME & 1u, words = words_up(now);
    const uint8_t *pic = crew_pix(set.friend);
    const uint16_t *pal = crew_pal(set.friend);
    char t[40];
    if (game_on() && ui.game_pic >= 0 && !named) {   /* FOLLOW: the song's friend */
        pic = CREW_PIX[ui.game_pic];
        pal = CREW_PAL[ui.game_pic];
    } else if (game_on() || named) {     /* a game, or a mode's name: the mode's picture */
        pic = MODE_PIX[set.mode];
        pal = MODE_PAL[set.mode];
    }
    if (ui.bpic && words) { /* a buddy picked: the buddy's */
        pic = CREW_PIX[buddy_of(set.friend)[0]];
        pal = CREW_PAL[buddy_of(set.friend)[0]];
    }
    cv_begin(240, BAND_H, c565(c->rgb));
    for (y = 0; y < CREW_ART_W; y++)
        for (x = 0; x < CREW_ART_W && !(ui.kpic && words); x++)
        {                                /* (two pixels a byte, each a colour of the picture's own sixteen; 0 none) */
            uint32_t c = (pic[(y * CREW_ART_W + x) >> 1] >> ((x & 1u) ? 0 : 4)) & 15u;
            if (c)
                cv_pset((int32_t)(4u + x), (int32_t)(4u + y), pal[c]);
        }
    if (ui.kpic && words)                /* a knob turned: its picture there instead */
        knob_pic(ui.kpic - 1u);
    ui.band_is = words && (!home || ui.home_knob) ? BAND_WORDS : home ? vol_open(ui.btn, now) ? BAND_VOLUME : BAND_NUMBERS : BAND_NAME;
    if (ui.band_is == BAND_VOLUME) {     /* HOME held a second: the VOLUME, a bar of eight */
        uint32_t v = vol_level(), b;
        kf_text(BAND_X, 6, "VOLUME", 6, 2);
        for (b = 0; b < 8u; b++)         /* (OCT- and OCT+ move it) */
            cv_rect(BAND_X + (int32_t)b * 20, 30 + (7 - (int32_t)b) * 2, 16, 20 - (7 - (int32_t)b) * 2,
                    b < v ? 0xFFFFu : c565(rgb_mix(c->rgb, 0x000000u, 0.35f)));
    } else if (ui.band_is == BAND_NUMBERS) {   /* HOME held: the grown-ups' numbers */
        char n[12];
        t[0] = 0;
        text_cat(t, "V" WAVE_VERSION "  ");
        int_text((int32_t)ui.fps, n);
        text_cat(t, n);
        text_cat(t, " FPS");
        kf_text(BAND_X, 6, t, str_n(t), 2);
        t[0] = 0;                        /* the cores, and how much of the sound's time the sound takes */
        text_cat(t, plat_cpu2_on() ? "2 CORES " : c2_lost ? "1 CORE LOST " : "1 CORE ");
        int_text((int32_t)plat_cpu_pct(), n);
        text_cat(t, n);
        text_cat(t, " PCT");
        kf_text(BAND_X, 30, t, str_n(t), 2);
    } else if (ui.band_is == BAND_WORDS) {   /* a knob or a button: its word and value, for a moment */
        t[0] = 0;
        text_cat(t, ui.msg[0]);
        if (ui.msg[1][0]) {
            text_cat(t, " ");
            text_cat(t, ui.msg[1]);
        }
        band_words(t);
    } else if (game_on()) {              /* a game's word: YES!, the next note, the chord */
        band_words(ui.game_word);
    } else {
        band_words(c->name);
        if (crew_seq(set.friend) && !set.seq_off && (set.mode == KM_ONE || set.mode == KM_LOOP)) {
            const char *st = crew_seq(set.friend)->step;   /* its sequence's bar along the bottom: a dash a step, white
                                            where a note plays */
            for (x = 0; x < 16u; x++)
                cv_rect(BAND_X + (int32_t)x * 11, 52, 8, 2, st[x] != '.' ? 0xFFFFu : c565(rgb_mix(c->rgb, 0x000000u, 0.35f)));
        }
    }
    cv_blit(0, 0);
}

void app_ui_init(void)
{
    touch_on(1);                         /* (the screen: the title from app_splash, moving in app_frame) */
    ui.boot_at = plat_ms();
    ui.played_at = plat_ms();
    ui.fps_at = plat_ms();
    ui.redraw_band = 1;
    ui.band_until = plat_ms() + INTRO_MS + BAND_MS;   /* (after the title) */
    if (!c2_runs && !set.one_core)       /* it did not answer at the start: say so once */
        app_say("ONE CORE", "");
}

void app_frame(void)
{
    static uint32_t msg_shown;
    uint32_t now = plat_ms();
    float pos;
    input();
    loop_tick();
    speak();
    lights();
    if (now - ui.boot_at < INTRO_MS) {   /* the title, the friend spinning; then the band and the land */
        title_draw((float)(now - ui.boot_at) * 0.001f, 1);
        return;
    }
    if (ui.msg_until && !words_up(now)) {
        ui.msg_until = 0;
        ui.redraw_band = 1;
    }
    if (ui.msg_until != msg_shown) {
        msg_shown = ui.msg_until;
        ui.redraw_band = 1;
    }
    if (game_on()) {                     /* a game: its word, the band drawn again when it changes */
        char w[24];
        uint32_t i;
        int32_t p = game_word(w, now);
        for (i = 0; w[i] == ui.game_word[i] && w[i]; i++)
            ;
        if (w[i] != ui.game_word[i] || p != ui.game_pic) {
            for (i = 0; (ui.game_word[i] = w[i]) != 0; i++)
                ;
            ui.game_pic = p;
            ui.redraw_band = 1;
        }
    }
    if (ui.mode_pic_until && now >= ui.mode_pic_until) {
        ui.mode_pic_until = 0;
        ui.redraw_band = 1;
    }
    {                                    /* the band: the name for a moment, a message, HOME held, or a game; else
                                            the lines */
        static int vol_was;
        uint8_t on = (ui.btn >> B_HOME & 1u) || now < ui.band_until || game_on();
        if (vol_open(ui.btn, now) != vol_was) {   /* (the VOLUME opening or closing: the band again) */
            vol_was = vol_open(ui.btn, now);
            ui.redraw_band = 1;
        }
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
    {
        screen_in_t si;
        si.friend = set.friend;
        si.bg = set.bg;
        si.fill = set.fill;
        si.base_pos = fm_clampf(crew_at(set.friend)->sound.shape0 + ((float)set.knob[0] / KNOB_STEPS - 0.5f) * 1.2f, 0.0f, 1.0f);
        si.flow = ui.flow;
        {                                /* the buddy goes round the friend: a turn in two bars of the beat, or nine
                                            seconds; not in LOOP or the games, whose pictures need the room */
            const uint8_t *b = buddy_of(set.friend);
            si.buddy = b[2] && set.mode < KM_LOOP ? (int32_t)b[0] : -1;
            si.buddy_level = (float)b[2] / KNOB_STEPS;
            si.buddy_rate = ui.groove ? wt_groove_bpm(ui.groove) * (1.0f / (60.0f * 8.0f)) : 1.0f / 9.0f;
        }
        si.spin = intro_spin(now - ui.boot_at - INTRO_MS);   /* (out of the title, whirling) */
        screen_geom(&si, pos);
    }
    sing_notes_tick(now);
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

/* ------------------------------------------------------------- the companion page's settings --- */
/* What the FM-1 keeps behind HOME, and the buddy's settings beyond its level, for grown-ups on the companion page
 * (the site's companion/, over USB): the friend shown, its buddy (whose table, level, octave, detune, how it moves,
 * its pace and place, and back to the hand-picked one), the table and the sub, the colours and the fill. The ids
 * stay the same from one version to the next. */
enum { P_FRIEND, P_WITH, P_LEVEL, P_OCTAVE, P_DETUNE, P_MOVES, P_PACE, P_PLACE, P_PICKED, P_TABLE, P_SUB, P_COLORS,
       P_FILL, P_SEQ, P_N };
static const char *const MOVES_NAME[WB_N] = {"TOGETHER", "OWN PACE", "OPPOSITE", "STILL"};
static const char *const ONOFF_NAME[2] = {"OFF", "ON"};
static const char *const PICKED_NAME[2] = {"CHANGED", "HAND-PICKED"};
static const char *crew_names[CREW_N + PACK_MAX];

int app_param(uint32_t i, plat_param_t *p)
{
    static const struct {
        uint8_t type, group;
        int8_t min;
        uint8_t max;
        const char *name, *unit;
    } P[P_N] = {
        {PLAT_PT_ENUM, 0, 0, CREW_N - 1u, "FRIEND", 0},   {PLAT_PT_ENUM, 0, 0, CREW_N - 1u, "BUDDY", 0},
        {PLAT_PT_NUMBER, 0, 0, KNOB_STEPS, "LEVEL", 0},   {PLAT_PT_NUMBER, 0, -2, 2, "OCTAVE", 0},
        {PLAT_PT_NUMBER, 0, 0, 50, "DETUNE", "cents"},    {PLAT_PT_ENUM, 0, 0, WB_N - 1u, "MOVES", 0},
        {PLAT_PT_NUMBER, 0, 0, KNOB_STEPS, "PACE", 0},    {PLAT_PT_NUMBER, 0, 0, KNOB_STEPS, "PLACE", 0},
        {PLAT_PT_ENUM, 0, 0, 1, "HAND-PICKED", 0},        {PLAT_PT_ENUM, 1, 0, WT_TABLES - 1u, "TABLE", 0},
        {PLAT_PT_NUMBER, 1, 0, KNOB_STEPS, "SUB", 0},     {PLAT_PT_ENUM, 2, 0, BG_N - 1u, "COLORS", 0},
        {PLAT_PT_ENUM, 2, 0, FILL_N - 1u, "FILL", 0},     {PLAT_PT_ENUM, 1, 0, 1, "SEQUENCES", 0}};
    static const char *const *const LABELS[P_N] = {crew_names, crew_names, 0, 0, 0, MOVES_NAME, 0, 0, PICKED_NAME,
                                                   TABLE_NAME, 0, BG_NAME, FILL_NAME, ONOFF_NAME};
    uint32_t k;
    if (i >= P_N)
        return -1;
    for (k = 0; k < crew_count(); k++)     /* (a pack's friends come and go) */
        crew_names[k] = crew_at(k)->name;
    p->id = (uint16_t)(i + 1u);
    p->type = P[i].type;
    p->group = P[i].group;
    p->flags = 0;
    p->min = P[i].min;
    p->max = i == P_FRIEND ? (int32_t)crew_count() - 1 : P[i].max;
    p->def = i == P_LEVEL ? 10 : i == P_PACE ? 10 : i == P_PLACE ? 16 : i == P_PICKED || i == P_SEQ ? 1 : 0;
    p->name = P[i].name;
    p->unit = P[i].unit;
    p->labels = LABELS[i];
    return 0;
}

const char *app_param_group(uint32_t g)
{
    static const char *const G[3] = {"BUDDY", "SOUND", "SCREEN"};
    return g < 3u ? G[g] : 0;
}

int32_t app_param_get(uint32_t i)
{
    const uint8_t *b = buddy_of(set.friend);
    uint32_t k, same = 1;
    switch (i) {
    case P_FRIEND: return set.friend;
    case P_WITH: return b[0];
    case P_LEVEL: return b[2];
    case P_OCTAVE: return (int32_t)b[1] - 2;
    case P_DETUNE: return b[4];
    case P_MOVES: return b[3];
    case P_PACE: return b[5];
    case P_PLACE: return b[6];
    case P_PICKED:
        for (k = 0; k < 7u; k++)
            same &= b[k] == crew_buddy_pick(set.friend)[k];
        return (int32_t)same;
    case P_TABLE: return set.table;
    case P_SUB: return set.sub;
    case P_COLORS: return set.bg;
    case P_FILL: return set.fill;
    case P_SEQ: return !set.seq_off;
    default: return 0;
    }
}

int32_t app_param_set(uint32_t i, int32_t v)
{
    uint8_t *b = buddy_of(set.friend);
    uint32_t k;
    switch (i) {
    case P_FRIEND:
        if (v != (int32_t)set.friend)
            friend_set(v - (int32_t)set.friend);
        break;
    case P_WITH:
        b[0] = (uint8_t)v;
        buddy_swap();
        break;
    case P_LEVEL: b[2] = (uint8_t)v; break;
    case P_OCTAVE: b[1] = (uint8_t)(v + 2); break;
    case P_DETUNE: b[4] = (uint8_t)v; break;
    case P_MOVES: b[3] = (uint8_t)v; break;
    case P_PACE: b[5] = (uint8_t)v; break;
    case P_PLACE: b[6] = (uint8_t)v; break;
    case P_PICKED:                       /* HAND-PICKED: the buddy as it came */
        if (v) {
            for (k = 0; k < 7u; k++)
                b[k] = crew_buddy_pick(set.friend)[k];
            buddy_swap();
        }
        break;
    case P_TABLE:
        set.table = (uint8_t)v;
        sound_build();
        break;
    case P_SUB:
        set.sub = (uint8_t)v;
        wt_sub((float)set.sub / KNOB_STEPS);
        break;
    case P_COLORS: set.bg = (uint8_t)v; break;
    case P_FILL: set.fill = (uint8_t)v; break;
    case P_SEQ:
        set.seq_off = !v;
        seq_apply();
        break;
    default: return 0;
    }
    set_dirty = 1;
    buddy_apply();
    return app_param_get(i);
}

#ifdef PLAT_HOST
int app_expect(const char *what, int *got)
{
    uint32_t i_;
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
    else if (!strcmp(what, "mode"))     /* how the keys play: KM_* */
        *got = set.mode;
    else if (!strcmp(what, "card"))     /* a mode's card is up */
        *got = gm.card_at != 0;
    else if (!strcmp(what, "party"))    /* confetti */
        *got = gm.party_at != 0;
    else if (!strcmp(what, "gkey"))     /* the key the game wants now: GUESS's note, FOLLOW's next, COPY ME's next */
        *got = set.mode == KM_GUESS ? gm.g_target : set.mode == KM_FOLLOW ? (int)song_key(gm.f_song, gm.f_pos)
             : set.mode == KM_COPY  ? gm.m_seq[gm.m_pos % COPY_MAX]
             : set.mode == KM_HILO  ? gm.h_up : -1;   /* (HIGH OR LOW: 1 up, 0 down) */
    else if (!strcmp(what, "volume"))   /* the grown-ups' VOLUME, 1 .. 8 */
        *got = (int32_t)vol_level();
    else if (!strcmp(what, "groove"))   /* the beat to play over (HOME + PRESET): 0 none */
        *got = ui.groove;
    else if (!strcmp(what, "band"))     /* what the band shows: 0 the name, 1 a word, 2 the VOLUME, 3 HOME's numbers */
        *got = ui.band_is;
    else if (!strcmp(what, "orbit"))    /* the buddy going round the friend: the crew's index, -1 none */
        *got = screen_buddy();
    else if (!strcmp(what, "with"))     /* the friend's buddy: the crew's index */
        *got = buddy_of(set.friend)[0];
    else if (!strcmp(what, "seq"))      /* the friend's sequence: its place in sequences.h and one, 0 none or off */
        *got = set.seq_off || !crew_seq(set.friend) ? 0 : (int)(crew_seq(set.friend) - SEQS) + 1;
    else if (!strncmp(what, "note", 4)) /* noteN: MIDI note N sounds (1), held or ringing */
        for (*got = 0, i_ = 0; i_ < WT_VOICES; i_++)
            *got |= wt_voice_note(i_) == atoi(what + 4);
    else if (!strcmp(what, "loop"))     /* LOOP: LP_* (0 empty, 1 the count-in, 2 recording, 3 looping, 4 a layer, 5 stopped) */
        *got = lp.state;
    else if (!strcmp(what, "loopn"))    /* LOOP: the notes kept, on and off */
        *got = (int32_t)lp.n;
    else if (!strcmp(what, "layers"))
        *got = lp.layers;
    else if (!strcmp(what, "gstate"))   /* GUESS: GS_*; COPY ME and ECHO BEAT: MS_* (2 the count-in, 3 the turn) */
        *got = set.mode == KM_COPY ? gm.m_state : set.mode == KM_ECHO ? gm.e_state : set.mode == KM_HILO ? gm.h_state
             : gm.g_state;
    else if (!strcmp(what, "glen"))     /* COPY ME's pattern; FOLLOW's place; CHORDS' chord */
        *got = set.mode == KM_COPY ? gm.m_len : set.mode == KM_FOLLOW ? gm.f_pos : set.mode == KM_ECHO ? gm.e_taps
             : set.mode == KM_HILO ? gm.h_level : gm.c_pos;
    else if (!strcmp(what, "gsong"))    /* FOLLOW's song, CHORDS' lesson */
        *got = set.mode == KM_FOLLOW ? gm.f_song : gm.c_lesson;
    else if (!strcmp(what, "chord"))    /* CHORDS: the keys of the chord to play */
        *got = (int)lesson_chord(gm.c_lesson, gm.c_pos, 0, 0, 0);
    else if (!strcmp(what, "keyslit"))  /* the keys lit, bright or dim: a bit a key */
        *got = (int)ui.lit_keys;
    else if (!strcmp(what, "beat"))     /* CHORDS' beat on */
        *got = gm.c_beat;
    else if (!strcmp(what, "buddy"))    /* the friend's buddy's level */
        *got = buddy_of(set.friend)[2];
    else if (!strcmp(what, "mouth"))    /* the face's mouth: 0 shut, 1 a little open, 2 wide */
        *got = (int)screen_mouth();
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
