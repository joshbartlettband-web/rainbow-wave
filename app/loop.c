/* SPDX-License-Identifier: GPL-3.0-only */
/* Rainbow Wave: LOOP, a way to play (ALGORITHM, after ACCORDION), #included from app.c after games.c.
 *
 * The keys play as 1 FRIEND does. REC: four clicks count in (a bar), then two bars at 100 beats a minute are recorded, a soft
 * click on each beat, and the loop plays them round and round. REC again while it plays: a layer more, recorded over
 * one time round (REC once more ends it sooner). PLAY: stop, and go again from the top. SEQ: the newest layer away
 * (all of them, one at a time). The notes kept are put on the nearest sixteenth, and the loop plays the friend picked
 * now, so turning PRESET under a loop plays it on someone else.
 *
 * Time is kept in the render (loop_render, before the voices start their block): it counts in, plays the notes due
 * in this block and ends a recording at the end of its time round; the main loop asks it things (lp_ask) and adds the
 * notes played (loop_key_on, loop_key_off), the only writer of the notes. The screen: a ring over the landscape, the
 * loop's time round it clockwise from the top, a hand sweeping round with the music; each note a bubble in its pitch's
 * colour, higher notes further out, with a trail as long as it was held; a bubble swells as the hand plays it. */
#define LOOP_BEAT (44100u * 60u / LOOP_BPM)    /* 26,460 samples */
#define LOOP_BEATS 8u
#define LOOP_LEN (LOOP_BEAT * LOOP_BEATS)      /* 211,680 samples: 4.8 s */
#define LOOP_STEP (LOOP_BEAT / 4u)             /* a sixteenth: where notes are put */
#define LOOP_COUNT 4u                          /* the count-in's clicks, a beat apart: a bar */
#define LOOP_EV 384u                           /* notes on and off, all layers */
#define LOOP_LAYERS 6u
#define LOOP_NONE 0xFFFFu
enum { LP_EMPTY, LP_COUNT, LP_REC, LP_PLAY, LP_DUB, LP_STOP };
enum { LC_REC = 1, LC_PLAY, LC_CANCEL, LC_CLEAR, LC_OFF };
static const char *const LOOP_SAY[6] = {"", "", "RECORDING", "LOOPING", "ONE MORE", "STOPPED"};

/* an event: its time in eights of a sample (15 bits) << 17 | note << 10 | velocity << 3 (0: off) | layer */
#define EV(t8, note, vel, layer) ((uint32_t)(t8) << 17 | (uint32_t)(note) << 10 | (uint32_t)(vel) << 3 | (uint32_t)(layer))
#define EV_T(e) (((e) >> 17) * 8u)
#define EV_NOTE(e) ((int32_t)((e) >> 10 & 127u))
#define EV_VEL(e) ((e) >> 3 & 127u)
#define EV_LAYER(e) ((e) & 7u)
static struct {
    volatile uint32_t ev[LOOP_EV];
    volatile uint32_t n;                 /* the notes kept (the main loop writes; the render reads up to here) */
    uint16_t dur[LOOP_EV];               /* each note on's length, eights of a sample (for the screen) */
    uint16_t layer_at[LOOP_LAYERS + 1u]; /* where each layer's notes start */
    volatile uint8_t layers;             /* the layers done (the render adds one at a recording's end) */
    volatile uint8_t state;              /* LP_*: the render's */
    volatile uint32_t pos, count, dub_left, dub_from;   /* the render's: samples into the loop, the count-in, a layer */
    volatile uint8_t dub_after;          /* the count-in leads to a layer (from STOPPED), not the first recording */
    volatile uint8_t ask[8];             /* the main loop's asks (LC_*), a ring: it writes, the render reads */
    volatile uint32_t ask_w, ask_r;
    uint32_t sounding[4];                /* the notes the loop has on (the render) */
    uint16_t rec_raw[128], rec_q[128];   /* a key held while recording: when, as played and as kept (eights) */
    uint8_t rec_layer[128];
    uint8_t said;                        /* the state last said in the band */
} lp;

static void lp_ask(uint8_t c)
{
    if (lp.ask_w - lp.ask_r < 8u) {
        lp.ask[lp.ask_w % 8u] = c;
        lp.ask_w++;
    }
}

/* ------------------------------------------------------------------ the render's side --- */
static void lp_hush(void)
{
    uint32_t k;
    for (k = 0; k < 128u; k++)
        if (lp.sounding[k >> 5] >> (k & 31u) & 1u)
            wt_midi_off((int32_t)k);
    lp.sounding[0] = lp.sounding[1] = lp.sounding[2] = lp.sounding[3] = 0;
}

static void lp_play_span(uint32_t a, uint32_t b, uint32_t skip_layer)   /* the notes due in [a, b) */
{
    uint32_t i, n = lp.n;
    for (i = 0; i < n; i++) {
        uint32_t e = lp.ev[i], t = EV_T(e), v = EV_VEL(e);
        int32_t note = EV_NOTE(e);
        if (t < a || t >= b || EV_LAYER(e) == skip_layer)
            continue;
        if (v) {
            wt_midi_seq_on(note, v);     /* (a friend with a sequence plays it, as it does under a hand) */
            lp.sounding[note >> 5] |= 1u << (note & 31);
        } else if (lp.sounding[note >> 5] >> (note & 31) & 1u) {
            wt_midi_off(note);
            lp.sounding[note >> 5] &= ~(1u << (note & 31));
        }
    }
}

static void loop_render(uint32_t n)      /* the render, before the voices start the block */
{
    uint32_t st;
    while (lp.ask_r != lp.ask_w) {       /* the main loop's asks */
        uint8_t c = lp.ask[lp.ask_r % 8u];
        lp.ask_r++;
        st = lp.state;
        if (c == LC_REC) {
            if (st == LP_EMPTY || st == LP_STOP) {   /* the count-in: to the first recording, or a layer from the top */
                lp.dub_after = st == LP_STOP;
                lp.count = 0;
                lp.state = LP_COUNT;
            } else if (st == LP_PLAY) {  /* a layer, from here, once round */
                lp.dub_left = LOOP_LEN;
                lp.dub_from = lp.pos;
                lp.state = LP_DUB;
            } else if (st == LP_DUB || st == LP_REC) {   /* done sooner */
                lp.layers++;
                lp.state = LP_PLAY;
            }
        } else if (c == LC_PLAY) {
            if (st == LP_PLAY || st == LP_DUB || st == LP_REC) {
                if (st != LP_PLAY)
                    lp.layers++;         /* (a recording stopped: what it has is kept) */
                lp_hush();
                lp.state = LP_STOP;
            } else if (st == LP_STOP) {
                lp.pos = 0;
                lp.state = LP_PLAY;
                wt_beat_top();
            } else if (st == LP_COUNT) {
                lp.state = lp.dub_after ? LP_STOP : LP_EMPTY;
            }
        } else if (c == LC_CANCEL) {     /* a layer being recorded, away (the main loop drops its notes) */
            lp_hush();
            if (st == LP_DUB)
                lp.state = LP_PLAY;
            else if (st == LP_REC || st == LP_COUNT)
                lp.state = lp.layers ? LP_STOP : LP_EMPTY;
        } else if (c == LC_CLEAR) {
            lp_hush();
            lp.state = LP_EMPTY;
            lp.pos = 0;
        } else if (c == LC_OFF) {        /* LOOP left: quiet, kept for coming back */
            lp_hush();
            if (st == LP_REC || st == LP_DUB)
                lp.layers++;
            lp.state = lp.layers ? LP_STOP : LP_EMPTY;
        }
    }
    st = lp.state;
    if (st == LP_COUNT)                  /* the sequences keep the loop's time (wt.c), and the count-in's */
        wt_seq_sync(lp.count, LOOP_STEP, 16u);
    else if (st == LP_REC || st == LP_PLAY || st == LP_DUB)
        wt_seq_sync(lp.pos, LOOP_STEP, LOOP_BEATS * 4u);
    if (st == LP_COUNT) {                /* four clicks a beat apart, the first the strongest, then the loop from the top */
        uint32_t c0 = lp.count, c1 = c0 + n;
        if (c0 == 0u)
            wt_drum(3u, 1.0f);
        else if (c0 / LOOP_BEAT != c1 / LOOP_BEAT && c1 < LOOP_COUNT * LOOP_BEAT)
            wt_drum(3u, 0.7f);
        if (c1 >= LOOP_COUNT * LOOP_BEAT) {
            lp.pos = c1 - LOOP_COUNT * LOOP_BEAT;
            wt_beat_top();               /* (a groove under it: its bar from the loop's top) */
            if (lp.dub_after) {
                lp.dub_left = LOOP_LEN;
                lp.dub_from = 0;
                lp.state = LP_DUB;
            } else {
                wt_drum(3u, 0.5f);       /* (the first beat's click) */
                lp.state = LP_REC;
            }
        } else {
            lp.count = c1;
        }
        return;
    }
    if (st == LP_REC || st == LP_PLAY || st == LP_DUB) {
        uint32_t a = lp.pos, b = a + n, skip = st == LP_PLAY ? 99u : lp.layers;   /* (not the notes being played in) */
        if (st == LP_REC && a / LOOP_BEAT != (b - 1u) / LOOP_BEAT && b < LOOP_LEN)
            wt_drum(3u, 0.3f);           /* the first time round: a soft click a beat, to keep time */
        lp_play_span(a, b < LOOP_LEN ? b : LOOP_LEN, skip);
        if (b >= LOOP_LEN) {             /* round again (a groove under it: its bar from the top again) */
            b -= LOOP_LEN;
            wt_beat_top();
            lp_play_span(0, b, skip);
            if (st == LP_REC) {          /* the first recording done: it loops */
                lp.layers++;
                lp.state = LP_PLAY;
            }
        }
        lp.pos = b;
        if (st == LP_DUB) {
            if (lp.dub_left <= n) {      /* a layer done */
                lp.layers++;
                lp.state = LP_PLAY;
            } else {
                lp.dub_left -= n;
            }
        }
    }
}

/* ------------------------------------------------------------------ the main loop's side --- */
static int lp_recording(void) { return lp.state == LP_REC || lp.state == LP_DUB; }

static void loop_key_on(int32_t note, uint32_t vel)   /* a note played in LOOP: kept if it's recording */
{
    uint32_t t = lp.pos, q;
    if (!lp_recording() || lp.n >= LOOP_EV - 1u || note < 0 || note > 127 || lp.layers >= LOOP_LAYERS)
        return;
    q = (t + LOOP_STEP / 2u) / LOOP_STEP * LOOP_STEP % LOOP_LEN;   /* on the nearest sixteenth */
    lp.rec_raw[note] = (uint16_t)(t / 8u);
    lp.rec_q[note] = (uint16_t)(q / 8u);
    lp.rec_layer[note] = lp.layers;
    lp.dur[lp.n] = (uint16_t)(LOOP_STEP / 16u);
    lp.ev[lp.n] = EV(q / 8u, note, vel ? vel : 1u, lp.layers);
    lp.n++;
}

static void loop_key_off(int32_t note)
{
    uint32_t i, dur, off;
    if (note < 0 || note > 127 || lp.rec_raw[note] == LOOP_NONE)
        return;
    dur = (lp.pos + LOOP_LEN - (uint32_t)lp.rec_raw[note] * 8u) % LOOP_LEN;   /* as long as it was held */
    if (dur < LOOP_STEP / 2u)
        dur = LOOP_STEP / 2u;
    if (dur > LOOP_LEN - LOOP_STEP)
        dur = LOOP_LEN - LOOP_STEP;
    off = ((uint32_t)lp.rec_q[note] * 8u + dur) % LOOP_LEN;
    for (i = lp.n; i-- > 0u;)            /* its note on's length, for the screen */
        if (EV_NOTE(lp.ev[i]) == note && EV_VEL(lp.ev[i]) && EV_LAYER(lp.ev[i]) == lp.rec_layer[note]) {
            lp.dur[i] = (uint16_t)(dur / 8u);
            break;
        }
    if (lp.n < LOOP_EV)
        lp.ev[lp.n++] = EV(off / 8u, note, 0u, lp.rec_layer[note]);
    lp.rec_raw[note] = LOOP_NONE;
}

static void loop_undo(void)              /* SEQ: the newest layer away (the one being recorded first) */
{
    uint32_t k;
    for (k = 0; k < 128u; k++)
        lp.rec_raw[k] = LOOP_NONE;
    if (lp.state == LP_COUNT || lp_recording()) {
        lp.n = lp.layer_at[lp.layers];
        lp_ask(LC_CANCEL);
        app_say("UNDO", "");
        return;
    }
    if (!lp.layers) {
        app_say("NOTHING", "YET");
        return;
    }
    lp.layers--;
    lp.n = lp.layer_at[lp.layers];
    if (!lp.layers) {
        lp_ask(LC_CLEAR);
        app_say("ALL GONE", "");
    } else {
        lp_ask(LC_CANCEL);               /* (its notes, quiet) */
        app_say("UNDO", "");
    }
}

static void loop_button(uint32_t b)      /* REC, PLAY, SEQ in LOOP */
{
    gm.card_at = 0;                      /* (the card goes, as at a key) */
    if (b == B_REC) {
        if (lp.state == LP_EMPTY || lp.state == LP_STOP || lp.state == LP_PLAY)
            lp.layer_at[lp.layers] = (uint16_t)lp.n;   /* (a new layer's notes start here) */
        if (lp.layers >= LOOP_LAYERS && lp.state != LP_DUB) {
            app_say("FULL", "");
            return;
        }
        lp_ask(LC_REC);
    } else if (b == B_PLAY) {
        if (lp.state == LP_EMPTY)
            app_say("PRESS REC", "");
        else
            lp_ask(LC_PLAY);
    } else if (b == B_SEQ) {
        loop_undo();
    }
}

static void loop_mode_left(void)         /* ALGORITHM turned away from LOOP */
{
    uint32_t k;
    for (k = 0; k < 128u; k++)
        loop_key_off((int32_t)k);
    lp_ask(LC_OFF);
}

static void loop_init(void)
{
    uint32_t k;
    for (k = 0; k < 128u; k++)
        lp.rec_raw[k] = LOOP_NONE;
}

static void loop_tick(void)              /* the main loop: what the loop is doing, said in the band */
{
    uint32_t st = lp.state;
    if (set.mode != KM_LOOP) {           /* (left: quiet, not over the next mode's name) */
        lp.said = (uint8_t)st;
        return;
    }
    if (st != lp.said) {
        lp.said = (uint8_t)st;
        if (st == LP_DUB) {
            char t[8];
            int_text((int32_t)lp.layers + 1, t);
            app_say("LAYER", t);
        } else if (LOOP_SAY[st][0]) {
            app_say(LOOP_SAY[st], "");
        }
    }
}

static uint32_t loop_buttons(uint32_t now)   /* REC lit while it records (blinking in the count-in), PLAY while it
                                                plays, SEQ while there's a layer to take away */
{
    uint32_t b = 0, st = lp.state;
    if (st == LP_REC || st == LP_DUB || (st == LP_COUNT && (now / 150u) % 2u == 0u))
        b |= 1u << B_REC;
    if (st == LP_PLAY || st == LP_DUB || st == LP_REC)
        b |= 1u << B_PLAY;
    if (lp.layers || lp_recording())
        b |= 1u << B_SEQ;
    return b;
}

/* ------------------------------------------------------------------ the screen --- */
#define LR_X 120
#define LR_Y 146
#define LR_R 90                          /* the ring */
static const uint32_t PITCH_RGB[12] = {0xEC3440u, 0xF45A34u, 0xFF8C1Eu, 0xFFB227u, 0xFFD82Eu, 0x9AD044u,
                                       0x50C85Au, 0x24C4BEu, 0x3880F4u, 0x5A6CF0u, 0x9658E2u, 0xFF6FB5u};

static void lp_disc(int32_t cx, int32_t cy, int32_t r, uint16_t c, int32_t y0, int32_t h)   /* a filled circle */
{
    int32_t dy;
    if (cy + r < y0 || cy - r >= y0 + h)
        return;
    for (dy = -r; dy <= r; dy++) {
        int32_t y = cy + dy, w;
        if (y < y0 || y >= y0 + h)
            continue;
        w = (int32_t)fm_sqrtf((float)(r * r - dy * dy) + 0.5f);
        cv_rect(cx - w, y - y0, 2 * w + 1, 1, c);
    }
}

static void lp_at(float turns, float r, int32_t *x, int32_t *y)   /* a place on the clock: turns from the top */
{
    *x = LR_X + (int32_t)(r * fm_sin_turns(turns));
    *y = LR_Y - (int32_t)(r * fm_sin_turns(turns + 0.25f));
}

static float lp_radius(int32_t note) { return fm_clampf(24.0f + (float)(note - 50) * 1.6f, 20.0f, 82.0f); }

static void lp_dim(int32_t y0, int32_t h, int32_t r)   /* the landscape inside the ring, darker: the notes over it */
{
    int32_t y;
    for (y = y0; y < y0 + h; y++) {
        int32_t dy = y - LR_Y, w, x;
        uint16_t *q;
        if (dy < -r || dy > r)
            continue;
        w = (int32_t)fm_sqrtf((float)(r * r - dy * dy));
        q = &cv_px[(uint32_t)(y - y0) * 240u];
        for (x = LR_X - w < 0 ? 0 : LR_X - w; x <= LR_X + w && x < 240; x++) {
            uint16_t c = swap16(q[x]);   /* (the canvas holds each pixel turned) */
            c = (uint16_t)(((c >> 2) & 0x39E7u) + ((c >> 3) & 0x18E3u));   /* three eighths as bright */
            q[x] = swap16(c);
        }
    }
}

static void loop_overlay(int32_t y0, int32_t h, uint32_t now)
{
    uint32_t i, n = lp.n, st = lp.state, k;
    float hand = (float)lp.pos / (float)LOOP_LEN, from = 0.0f, done = 0.0f;
    int32_t x, y;
    uint16_t white = 0xFFFFu, red = c565(0xEC3440u), dark = c565(0x1C1230u);
    int going = st == LP_PLAY || st == LP_DUB || st == LP_REC;
    if (set.mode != KM_LOOP)
        return;
    lp_dim(y0, h, LR_R + 4);
    if (st == LP_REC) {
        done = hand;
    } else if (st == LP_DUB) {
        from = (float)lp.dub_from / (float)LOOP_LEN;
        done = 1.0f - (float)lp.dub_left / (float)LOOP_LEN;
    }
    for (k = 0; k < 160u; k++) {         /* the ring: a colour a beat; while recording, the part still to come grey */
        float t = (float)k / 160.0f, u = t - from;
        uint32_t rgb = PITCH_RGB[(k * LOOP_BEATS / 160u) * 3u / 2u % 12u];
        if ((st == LP_REC || st == LP_DUB) && (u < 0.0f ? u + 1.0f : u) > done)
            rgb = 0x5A5070u;
        else if (st == LP_EMPTY || st == LP_COUNT || st == LP_STOP)
            rgb = rgb_mix(rgb, 0x1C1230u, 0.45f);
        lp_at(t, (float)LR_R, &x, &y);
        if (y >= y0 - 3 && y < y0 + h + 3)
            cv_rect(x - 2, y - 2 - y0, 4, 4, c565(rgb));
    }
    for (k = 0; k < LOOP_BEATS; k++) {   /* the beats: white, the bars' bigger */
        lp_at((float)k / LOOP_BEATS, (float)LR_R, &x, &y);
        lp_disc(x, y, k % 4u ? 3 : 5, white, y0, h);
    }
    for (i = 0; i < n; i++) {            /* each note's trail */
        uint32_t e = lp.ev[i], j, steps;
        float t, r, len;
        uint16_t c;
        if (!EV_VEL(e))
            continue;
        t = (float)EV_T(e) / (float)LOOP_LEN;
        r = lp_radius(EV_NOTE(e));
        c = c565(PITCH_RGB[(uint32_t)EV_NOTE(e) % 12u]);
        len = (float)lp.dur[i] * 8.0f / (float)LOOP_LEN;
        steps = (uint32_t)(len * r * 6.28f / 2.0f);   /* a dot every two pixels along it */
        for (j = 1; j <= steps && j < 120u; j++) {
            lp_at(t + len * (float)j / (float)steps, r, &x, &y);
            if (y >= y0 - 2 && y < y0 + h + 2)
                cv_rect(x - 1, y - 1 - y0, 3, 3, c);
        }
    }
    for (i = 0; i < n; i++) {            /* each note's bubble: it swells as the hand plays it */
        uint32_t e = lp.ev[i], rgb;
        float t, since;
        int32_t rr;
        if (!EV_VEL(e))
            continue;
        t = (float)EV_T(e) / (float)LOOP_LEN;
        rgb = PITCH_RGB[(uint32_t)EV_NOTE(e) % 12u];
        lp_at(t, lp_radius(EV_NOTE(e)), &x, &y);
        since = hand - t;
        if (since < 0.0f)
            since += 1.0f;
        rr = 4 + (int32_t)(EV_VEL(e) / 40u);
        if (going && since < 0.08f) {
            int32_t big = rr + (int32_t)(8.0f * (1.0f - since / 0.08f));
            lp_disc(x, y, big + 2, white, y0, h);
            lp_disc(x, y, big, c565(rgb), y0, h);
            lp_disc(x, y, big / 2, c565(rgb_mix(rgb, 0xFFFFFFu, 0.7f)), y0, h);
        } else {
            lp_disc(x, y, rr + 1, dark, y0, h);
            lp_disc(x, y, rr, c565(rgb), y0, h);
            lp_disc(x - 1, y - 1, 1, c565(rgb_mix(rgb, 0xFFFFFFu, 0.6f)), y0, h);   /* (a shine) */
        }
    }
    if (going || st == LP_STOP) {        /* the hand */
        uint16_t c = st == LP_STOP ? c565(0x8C82A8u) : st == LP_PLAY ? white : c565(0xFF8C9Au);
        for (k = 10; k < LR_R; k += 2) {
            lp_at(hand, (float)k, &x, &y);
            if (y >= y0 - 2 && y < y0 + h + 2)
                cv_rect(x - 1, y - 1 - y0, 3, 3, c);
        }
        lp_at(hand, (float)LR_R, &x, &y);
        lp_disc(x, y, 7, dark, y0, h);
        lp_disc(x, y, 6, c, y0, h);
    }
    /* the middle: what's happening */
    if (st == LP_EMPTY) {                /* REC to start: a red button, breathing */
        int32_t r = 22 + (int32_t)(2.0f * fm_sin_turns((float)(now % 1600u) / 1600.0f));
        lp_disc(LR_X, LR_Y, r + 2, dark, y0, h);
        lp_disc(LR_X, LR_Y, r, red, y0, h);
        if (LR_Y - 7 < y0 + h && LR_Y + 7 >= y0)
            kf_text(LR_X - 17, LR_Y - 7 - y0, "REC", 3, 2);
    } else if (st == LP_COUNT) {         /* the count: 1, 2, 3, 4 */
        char d[2] = {(char)('1' + lp.count / LOOP_BEAT), 0};
        lp_disc(LR_X, LR_Y, 30, dark, y0, h);
        if (LR_Y - 21 < y0 + h && LR_Y + 21 >= y0)
            kf_text(LR_X - 15, LR_Y - 21 - y0, d, 1, 6);
    } else if (st == LP_REC || st == LP_DUB) {   /* recording: the red light on */
        lp_disc(LR_X, LR_Y, 11, dark, y0, h);
        if ((now / 300u) % 2u == 0u)
            lp_disc(LR_X, LR_Y, 9, red, y0, h);
    } else {                             /* the layers, a dot each */
        lp_disc(LR_X, LR_Y, 12, dark, y0, h);
        for (k = 0; k < lp.layers; k++) {
            float t = lp.layers > 1u ? (float)k / (float)lp.layers : 0.0f;
            lp_at(t, lp.layers > 1u ? 6.0f : 0.0f, &x, &y);
            lp_disc(x, y, 4, c565(PITCH_RGB[(k * 5u) % 12u]), y0, h);
        }
    }
}
