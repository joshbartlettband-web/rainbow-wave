/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: the screen's landscape and the friend in it (screen.h), apart from app.c so it is built for speed
 * (-O2, like the sound) where the rest is built small. The screen is a landscape of rainbow lines from edge to edge,
 * and the friend stands in it, modelled in 3D (tools/blender_friends.py: sculpt_art.h) and spinning all the way
 * round. Each line is one slice of the friend: its colours where the light falls, the line's own rainbow in its
 * shade, the rainbow's dark between the lines. Each line also carries a wave of the friend's table as a ripple, the
 * front line the first wave and the back line the last, and the lines answer the notes: the ripples swell with the
 * sound, the line playing the wave now (white) leaps the most, and higher notes make them run faster. */
#include <stdint.h>
#include "plat.h"
#include "fastmath.h"
#include "wt.h"
#include "fx.h"
#include "screen.h"
#include "sculpt_art.h"
#include "pack.h"
#ifndef SCULPT_WARP
#define SCULPT_WARP 0.0f                 /* (a sculpt_art.h from before: the angles evenly round) */
#endif

static screen_in_t in;                   /* the app's side, this frame */

static uint16_t swap16(uint32_t c) { return (uint16_t)(((c >> 8) & 0xFFu) | ((c & 0xFFu) << 8)); }

static uint16_t c565(uint32_t rgb)
{
    return (uint16_t)(((rgb >> 19) & 0x1Fu) << 11 | ((rgb >> 10) & 0x3Fu) << 5 | ((rgb >> 3) & 0x1Fu));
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

uint32_t screen_mouth(void);

#define TLMAX 80                         /* the lines */
#define SC_PX 92.0f                      /* screen pixels to a unit of the sculpt */
#define SC_LIFT 0.155f                   /* of SC_PX: the figure lifted off the ground, so its sides show */
#define SC_FOOT 6                        /* slices over which the figure's foot eases down into the ground */
/* The view: the friend is seen from a little above (Josh's pick), and it moves (vw). A point toward you
 * by z is drawn vw * z higher up the screen: from below what is nearer is higher, from above lower. Each cell of a
 * line keeps where the landscape is there (ty, its high nine bits, + 128) and how far the friend stands off it (its low
 * seven, + 64, up), and tpix the friend's colour, its lowest bit 0. With that bit 1 there is no friend there; and if the
 * next is 1 too, the friend's line next to it ends here, and the rest (as in ty) is how far its far side stands off: from
 * below its underside is seen up to there, from above its top. */
#define NONE 1u
#define IS_FRIEND(p) (!((p) & 1u))
#define TY_Y(t) ((int32_t)((t) >> 7) - 128)
#define TY_OFF(t) ((int32_t)((t) & 127u) - 64)
#define CAP(off) ((uint16_t)((uint32_t)(clampi((off), -63, 63) + 64) << 2 | 3u))
#define CAP_OFF(p) ((int32_t)((p) >> 2 & 127u) - 64)
static int32_t clampi(int32_t v, int32_t lo, int32_t hi) { return v < lo ? lo : v > hi ? hi : v; }
static uint16_t ty[TLMAX][240] PLAT_POOL;
static uint16_t tpix[TLMAX][240] PLAT_POOL;
static int16_t row_top[TLMAX], row_low[TLMAX];   /* each line's highest row in the landscape, the friend's lowest on it */
static uint8_t col_a[240], col_b[240];   /* each column's first and last line with the friend in it (a > b: none) */
#define VIEW (-0.22f)                    /* where it is seen from: under 0 above, 0 level, over 0 below */
#define VIEW_BOB 0.06f                   /* how far it bobs, and how long a bob takes */
#define VIEW_BOB_MS 4000u
#define VIEW_NOTE 0.14f                  /* how far the highest and the lowest keys move it */
static float vw = VIEW;                  /* now */
static uint16_t tcol[TLMAX], tfill[TLMAX];
static uint16_t lsw[TLMAX], fsw[TLMAX];  /* each line's colour and fill, turned for the canvas once a frame */
static const int32_t nl = TLMAX;
static float sc_cos[256], sc_sin[256];   /* a turn in 256 steps */
static float sc_kc[SCULPT_ANG], sc_ks[SCULPT_ANG];   /* the angles round a slice, closer together in front (SCULPT_WARP) */
static int32_t sc_n = -1, sc_foot;      /* the friend unpacked (the crew's index); its lowest slice */
static sculpt_src_t sc_src;              /* its sculpt: sculpt_art.h's, or a pack friend's (pack.c) */
static uint8_t sc_buf[SCULPT_UNPACKED] PLAT_POOL;   /* its sculpt, unpacked: per slice its pieces, per piece x, z and
                                                       SCULPT_ANG of [distance, direction, colour << 4 | tilt] */
static uint32_t sc_row[SCULPT_ROWS];     /* where each slice starts in sc_buf */
/* the face: a blink, a singing mouth and a glow are patches of colour over the friend (SCULPT_FX: 0 the eyes shut,
   1 the mouth a little open, 2 wide, 3 what glows lit: Pumpkin's face, Firefly's tail, Rocket's flame). Each byte a patch changes is kept here first, to put back when it is taken off */
#define SC_KEEP 2048u
static uint16_t sc_keep_at[SC_KEEP] PLAT_POOL;
static uint8_t sc_keep[SC_KEEP] PLAT_POOL;
static uint32_t sc_kept, sc_face;        /* how many kept; what is on now (bit 0 the blink, bits 1-2 the mouth, bit 3
                                            the glow) */
static struct {
    uint32_t sounding, kick_at;          /* the voices sounding; when the newest note began */
    uint32_t blink_at, seed;             /* the next blink; a little random for when */
    int32_t head_x, head_y;              /* the friend's highest point on the screen */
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
    const uint32_t *pl = PALETTE[in.bg];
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

static uint16_t mix565(uint16_t a, uint16_t b, float t)   /* a toward b by t */
{
    float u = 1.0f - t;
    uint32_t r = (uint32_t)((float)(a >> 11) * u + (float)(b >> 11) * t),
             g = (uint32_t)((float)(a >> 5 & 63u) * u + (float)(b >> 5 & 63u) * t),
             bl = (uint32_t)((float)(a & 31u) * u + (float)(b & 31u) * t);
    return (uint16_t)(r << 11 | g << 5 | bl);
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
static int sculpt_find(uint32_t f, sculpt_src_t *src)   /* friend f's sculpt: 0 = it has one */
{
    uint32_t x, j;
    for (x = 0; x < SCULPT_N; x++)
        if (SCULPT_FOR[x] == f) {
            src->data = &SCULPT_DATA[SCULPT_AT[x]];
            src->pal = SCULPT_PAL[x];
            src->unit = SCULPT_UNIT[x];
            for (j = 0; j < 5u; j++)
                src->fx[j] = &SCULPT_FX[SCULPT_FX_AT[x * 4u + j]];
            return 0;
        }
    return pack_sculpt(f, src);
}

static void sculpt_unpack(int32_t n, const sculpt_src_t *src)
{
    static uint8_t fill[SCULPT_ANG];
    const uint8_t *s = src->data;
    const float unit = src->unit, ur = unit * 127.0f / 255.0f, dy = 1.44f / (float)(SCULPT_ROWS - 1u);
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
    sc_src = *src;
    sc_kept = sc_face = 0;
}

static void sculpt_patch(uint32_t j)     /* one of the face's patches on (see SCULPT_FX) */
{
    const uint8_t *s = sc_src.fx[j], *e = sc_src.fx[j + 1u];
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

static void sculpt_face(uint32_t want)   /* bit 0: eyes shut; bits 1-2: the mouth, 0 shut, 1 a little open, 2 wide;
                                            bit 3: lit */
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
    if (want & 8u)
        sculpt_patch(3);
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
 * prof (its z, units toward you; the farthest into back) and tpix, lit by how each point faces the light (in shade, its colour with the line's
 * rainbow, rb, over it) */
static float sculpt_row(int32_t d, float g, float ca, float sa, float *prof, float *back, uint16_t rb)   /* -> how much
                                            of its depth it stands with: 1, less near its foot */
{
    float v = (float)(SCULPT_ROWS - 1) + 8.0f - g * ((float)(SCULPT_ROWS - 1) + 42.0f);   /* (its own height) */
    const float unit = sc_src.unit, ur = unit * 127.0f / 255.0f;
    int32_t row = (int32_t)(v + 0.5f), n, k;
    const uint8_t *p;
    float sink = 1.0f;
    if (v < -0.5f || row < 0 || row >= (int32_t)SCULPT_ROWS)
        return 0.0f;
    if (sc_foot - row < SC_FOOT) {       /* near its foot the figure eases down into the ground, so its front
                                            carries on into the landscape instead of standing on a wall */
        float u = fm_clampf((float)(sc_foot - row) / (float)SC_FOOT, 0.0f, 1.0f);
        sink = u * u * (3.0f - 2.0f * u);
    }
    p = &sc_buf[sc_row[row]];
    for (n = *p++; n > 0; n--, p += 2u + 3u * SCULPT_ANG) {
        static uint16_t lit[SCULPT_ANG];  /* each point's colour, lit (once a point: it is the same all along its edge) */
        const uint8_t *pt = p + 2;
        float cx = (float)(int8_t)p[0] * unit, cz = (float)(int8_t)p[1] * unit, psx = 0.0f, pz = 0.0f;
        for (k = 0; k < (int32_t)SCULPT_ANG; k++) {   /* the light, from in front and to the left whichever way it
                                                         faces: its colour where the light falls, the line's rainbow in
                                                         its shade */
            const uint8_t *q = &pt[k * 3];
            float up = ((float)(q[2] & 15u) - 7.5f) * (1.0f / 7.5f);
            float flat = fm_sqrtf(fm_clampf(1.0f - up * up, 0.0f, 1.0f));
            float ox = sc_cos[q[1]] * flat, oz = sc_sin[q[1]] * flat;
            float nx = ox * ca + oz * sa, nz = oz * ca - ox * sa, lam = (-0.45f * nx + 0.89f * nz) * 0.85f + 0.4f * up;   /* (and a little from above) */
            uint16_t col = sc_src.pal[q[2] >> 4];
            lit[k] = lam > 0.15f ? shade565(col, 0.8f + 0.2f * lam)    /* in its shade, its own colour
                                                                            dimmed with the line's rainbow over it:
                                                                            the waves run across it, and it stays itself */
                   : lam > -0.25f ? mix565(shade565(col, 0.75f), rb, 0.45f) : mix565(shade565(col, 0.55f), shade565(rb, 0.8f), 0.45f);
        }
        for (k = 0; k <= (int32_t)SCULPT_ANG; k++) {
            int32_t kk = k % (int32_t)SCULPT_ANG;
            float r = (float)pt[kk * 3] * ur, x = cx + r * sc_kc[kk], z = cz + r * sc_ks[kk];
            float sx = 120.0f + (x * ca + z * sa) * SC_PX, sz = z * ca - x * sa;
            if (k) {
                int32_t near = sx <= psx, lo = (int32_t)(near ? sx : psx), hi = (int32_t)(near ? psx : sx), cx2;
                float dz = sx != psx ? (sz - pz) / (sx - psx) : 0.0f, z0 = near ? pz : sz, z1 = near ? sz : pz;
                float zlo = z0 < z1 ? z0 : z1, zhi = z0 < z1 ? z1 : z0;
                if (lo < 0)
                    lo = 0;
                if (hi > 239)
                    hi = 239;
                if (near) {              /* its near side (the angles go round so that it runs to the left): seen */
                    uint16_t ca2 = lit[k - 1] & 0xFFFEu, cb2 = lit[kk] & 0xFFFEu;
                    float mid = (sx + psx) * 0.5f;
                    for (cx2 = lo; cx2 <= hi; cx2++) {
                        float zc = fm_clampf(sz + ((float)cx2 - sx) * dz, zlo, zhi);
                        if (zc >= prof[cx2]) {
                            prof[cx2] = zc;
                            tpix[d][cx2] = (float)cx2 > mid ? ca2 : cb2;
                        }
                    }
                } else {                 /* its far side: only how far it goes, for its top or its underside */
                    for (cx2 = lo; cx2 <= hi; cx2++) {
                        float zc = fm_clampf(sz + ((float)cx2 - sx) * dz, zlo, zhi);
                        if (zc < back[cx2])
                            back[cx2] = zc;
                    }
                }
            }
            psx = sx;
            pz = sz;
        }
    }
    return sink;
}

/* ------------------------------------------------------------------ the buddy --- */
/* The friend's buddy (the second sound under its own), small, going round it: nearer it is lower and bigger and passes
 * in front, further higher and smaller, behind. There is no room to unpack a second sculpt, so its slices are read from
 * the packed bytes again each frame (as sculpt_unpack reads them) and drawn into a picture of a byte a pixel: bit 7 it
 * is there, bits 4 and 5 how dark, the rest its colour. Drawn solid, with an ink edge like the band's pictures, so it
 * stands out from the lines. It faces you, swaying, and sings when the friend does. */
#define BD_W 56
#define BD_H 48
static uint8_t bd_px[BD_H][BD_W];
static struct {
    int32_t who, x, y;                   /* whose it is (-1 none); its picture's corner on the screen */
    int32_t front;                       /* it passes in front of the friend now */
    float turn, size;                    /* round the friend, 0..1; its size, growing when it comes */
    uint32_t at, frame;
    uint16_t pal[3][16];                 /* its colours lit, half lit, in the shade, turned for the canvas */
} bd = {.who = -1};

static void buddy_draw(const sculpt_src_t *src, float px, float ca, float sa, uint32_t mouth)
{
    static uint8_t r[SCULPT_ANG], col[SCULPT_ANG];
    static float zb[BD_W];
    const uint8_t *s = src->data, *f = src->fx[mouth], *fe = mouth ? src->fx[mouth + 1u] : f;   /* (0: shut) */
    static float tc[SCULPT_ANG], ts[SCULPT_ANG];   /* a point's way out from its piece's middle, turned and sized */
    const float unit = src->unit, ur = unit * 127.0f / 255.0f * px, up = px * 1.18f * 1.44f / (float)(SCULPT_ROWS - 1u);
    int32_t row, last = -1, x, pc, n;
    uint32_t i, k;
    for (k = 0; k < SCULPT_ANG; k++) {
        tc[k] = (sc_kc[k] * ca + sc_ks[k] * sa) * ur;
        ts[k] = (sc_ks[k] * ca - sc_kc[k] * sa) * ur;
    }
    for (row = 0; row < BD_H; row++)
        for (x = 0; x < BD_W; x++)
            bd_px[row][x] = 0;
    for (row = 0; row < (int32_t)SCULPT_ROWS; row++) {
        int32_t y = (int32_t)((float)BD_H * 0.5f + ((float)row - (float)(SCULPT_ROWS - 1u) * 0.5f) * up);
        int draw = y != last && y >= 0 && y < BD_H;
        if (draw) {
            last = y;
            for (x = 0; x < BD_W; x++)
                zb[x] = -1e9f;
        }
        n = *s++;
        for (pc = 0; pc < n; pc++) {     /* a piece: its edge, then its colours */
            float cx = (float)(int8_t)s[0] * unit, cz = (float)(int8_t)s[1] * unit, psx = 0.0f, psz = 0.0f, ox, oz;
            uint32_t how = s[2], cnt = how ? SCULPT_HALF : SCULPT_ANG, ni = 2u;
            int32_t v = s[3];
            s += 3;
#define NIB() ((s[ni >> 1] >> ((ni & 1u) ? 0 : 4)) & 15u)
            for (i = 0; i < cnt; i++) {
                uint32_t at = how == 1u ? (SCULPT_ANG * 3u / 4u + i) % SCULPT_ANG : i;
                if (i) {
                    uint32_t q = NIB();
                    ni++;
                    if (q == 15u) {
                        v = (int32_t)NIB() << 4;
                        ni++;
                        v |= (int32_t)NIB();
                        ni++;
                    } else {
                        v += (q & 1u) ? -(int32_t)((q + 1u) >> 1) : (int32_t)(q >> 1);
                    }
                }
                r[at] = (uint8_t)v;
                if (how)                 /* (and its mirror's) */
                    r[(how == 1u ? SCULPT_ANG / 2u + SCULPT_ANG - at : SCULPT_ANG - at) % SCULPT_ANG] = (uint8_t)v;
            }
#undef NIB
            s += (ni + 1u) >> 1;
            for (k = 0; k < SCULPT_ANG;) {
                uint32_t b = *s++, run = (b & 15u) + 1u;
                for (; run && k < SCULPT_ANG; run--)
                    col[k++] = (uint8_t)(b >> 4);
            }
            while (f + 4 <= fe && (f[0] < row || (f[0] == row && f[1] <= pc))) {   /* the open mouth over them */
                if (f[0] == row && f[1] == pc)
                    for (i = 0; i < f[3]; i++)
                        col[(f[2] + i) % SCULPT_ANG] = (f[4u + (i >> 1)] >> ((i & 1u) ? 0 : 4)) & 15u;
                f += 4u + ((f[3] + 1u) >> 1);
            }
            if (!draw)
                continue;
            ox = (float)BD_W * 0.5f + (cx * ca + cz * sa) * px;   /* its middle, then each point out from it */
            oz = (cz * ca - cx * sa) * px;
            for (k = 0; k <= SCULPT_ANG; k++) {
                uint32_t kk = k < SCULPT_ANG ? k : 0u;
                float rr = (float)r[kk], sx = ox + rr * tc[kk], sz = oz + rr * ts[kk];
                if (k && sx < psx) {     /* (the angles go round so that only its near side runs to the left) */
                    int32_t lo = (int32_t)sx, hi = (int32_t)psx;
                    float ex = sx - psx, ez = sz - psz, l2 = ex * ex + ez * ez, dz;
                    float lam = -(0.45f * ez + 0.89f * ex);   /* the edge's outside to the light, as the friend's: against
                                                                 0.62 and 0.2 of its length */
                    uint8_t c = (uint8_t)(0x80u | (lam <= 0.0f || lam * lam < 0.04f * l2 ? 0x20u : lam * lam < 0.384f * l2 ? 0x10u : 0u) |
                                          col[kk]);
                    lo = lo < 0 ? 0 : lo;
                    hi = hi > BD_W - 1 ? BD_W - 1 : hi;
                    dz = lo >= hi ? 0.0f : ez / ex;
                    for (x = lo; x <= hi; x++) {
                        float z = sz + ((float)x - sx) * dz;
                        if (z > zb[x]) {
                            zb[x] = z;
                            bd_px[y][x] = c;
                        }
                    }
                }
                psx = sx;
                psz = sz;
            }
        }
    }
}

static void buddy_geom(uint32_t now, uint32_t mouth)
{
    float dt = (float)(now - bd.at) * 0.001f, c, sn, near, px, ang;
    sculpt_src_t src;
    uint32_t k;
    bd.at = now;
    if (in.buddy < 0 || sculpt_find((uint32_t)in.buddy, &src)) {
        bd.who = -1;
        return;
    }
    if (bd.who != in.buddy) {            /* another: it grows from nothing */
        bd.who = in.buddy;
        bd.size = 0.0f;
        for (k = 0; k < 16u; k++) {
            bd.pal[0][k] = swap16(src.pal[k]);
            bd.pal[1][k] = swap16(shade565(src.pal[k], 0.82f));
            bd.pal[2][k] = swap16(shade565(src.pal[k], 0.6f));
        }
    }
    dt = fm_clampf(dt, 0.0f, 0.1f);
    bd.turn += dt * in.buddy_rate;
    bd.turn -= fm_floorf(bd.turn);
    bd.size += (1.0f - bd.size) * (1.0f - fm_expf(-dt * 8.0f));
    c = fm_sin_turns(bd.turn + 0.25f);
    sn = fm_sin_turns(bd.turn);          /* 1 nearest you, -1 furthest */
    near = 0.92f + 0.08f * sn;
    px = (24.0f + 4.0f * in.buddy_level) * near * bd.size;
    ang = FM_TWO_PI * (0.09f * fm_sin_turns((float)(now % 3000u) * (1.0f / 3000.0f)) - 0.05f * sn);
    if (++bd.frame % 3u == 0u || bd.size < 0.9f)   /* (its picture every third frame: it moves every one) */
        buddy_draw(&src, px < 1.0f ? 1.0f : px, fm_cosf(ang), fm_sinf(ang), mouth);
    bd.front = sn > 0.0f;
    bd.x = (int32_t)(120.0f + 88.0f * c) - BD_W / 2;
    bd.y = (int32_t)(140.0f + 40.0f * sn + 4.0f * fm_sin_turns((float)(now % 1700u) * (1.0f / 1700.0f))) - BD_H / 2;
}

/* The landscape for this frame. The pedals change it too, each its own way: ECHO a fainter copy of the ripples
 * just behind them (PING PONG on alternate sides), CHORUS the colours shimmer, JET a bright band sweeps back, DRIVE the ripples swell and clip (FUZZ
 * fizzes), TREMOLO the light pulses, VIBRATO the ripples sway, REVERSE the friend turns backwards, HALL all swells
 * slowly and glows, CRUSH it goes blocky, RADIO it goes old-photo brown. And the voice pedals: WARP more ripples
 * (SYNC) or bunched ones (BEND), UNISON the lines out of step, GLIDE the white line sliding to its place, FILTER the
 * ripples smoother
 * (LOW PASS) or spikier (HIGH PASS). */
void screen_geom(const screen_in_t *i, float pos)
{
    static float prof[240], back_z[240], tapers[240] PLAT_POOL;   /* (the pool: RAM is short) */
    static int8_t cap[240];              /* the line above: how far its far side stood off */
    uint32_t now = plat_ms(), sounding = wt_sounding();
    uint32_t e_echo = fx_get(FX_ECHO), e_mod = fx_get(FX_MOD), e_drive = fx_get(FX_DRIVE), e_wob = fx_get(FX_WOBBLE),
             e_verb = fx_get(FX_VERB), e_lofi = fx_get(FX_LOFI), v_warp = wt_vget(WV_WARP),
             v_uni = wt_vget(WV_UNISON), v_filt = wt_vget(WV_FILTER);
    int32_t d, x;
    float base_pos;
    in = *i;
    base_pos = in.base_pos;
    float level = fm_clampf(wt_level() * 3.0f, 0.0f, 1.0f);
    float amp = (3.5f + 22.0f * level) * (e_drive ? 1.35f : 1.0f);   /* the ripple: it swells with the sound */
    float ang = FM_TWO_PI * ((float)(now % 9000u) * (1.0f / 9000.0f) + in.spin);   /* round every nine seconds */
    float ca, sa;
    float swell = (float)(now % (e_verb == 2u ? 6400u : 3200u)) / (e_verb == 2u ? 6400.0f : 3200.0f), kick;
    float glow = e_verb == 2u ? 0.22f : 0.0f;
    float shimmer = (float)(now % 1400u) * (1.0f / 1400.0f), sweep = (float)(now % 2000u) * (1.0f / 2000.0f);
    float pulse = e_wob == 1u ? 0.5f * (0.5f + 0.5f * fm_sin_turns((float)(now % 560u) * (1.0f / 560.0f))) : 0.0f;
    float sway = (float)(now % 800u) * (1.0f / 800.0f), cycles = v_warp == 1u ? 2.0f : 1.0f;
    uint32_t dark = PALETTE[in.bg][6];
    int hi, rest;
    if (e_verb == 1u)                    /* REVERSE: the other way round */
        ang = -ang;
    ca = fm_cosf(ang);
    sa = fm_sinf(ang);
    if (sc_cos[0] == 0.0f) {
        sculpt_init();
        for (x = 0; x < 240; x++)        /* each line's ends drawn in: the same every frame */
            tapers[x] = fm_sqrtf(fm_sin_turns((float)x * (1.0f / 239.0f) * 0.5f));
    }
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
    if ((int32_t)in.friend != sc_n) {    /* a new friend: its sculpt unpacked */
        sculpt_src_t src;
        if (!sculpt_find(in.friend, &src))
            sculpt_unpack((int32_t)in.friend, &src);
        else
            sc_n = -1;
    }
    if (sc_n < 0)
        return;
    {                                    /* the face: a blink every few seconds; singing, the mouth open with the sound,
                                            wide for a moment at each new note; what glows lit while it sounds,
                                            flickering a little like a candle */
        uint32_t want = 0;
        if (lv.blink_at == 0u || now > lv.blink_at + 150u) {   /* (the last one over: when the next is) */
            lv.seed = lv.seed * 1664525u + 1013904223u;
            lv.blink_at = now + 2200u + (lv.seed >> 16) % 3800u;
        }
        if (now >= lv.blink_at && now < lv.blink_at + 150u)
            want |= 1u;
        if (sounding)
            want |= (kick < 0.25f || level > 0.5f ? 2u : 1u) << 1;
        if (sounding && ((now >> 6) * 2654435761u >> 28) > 2u)   /* (off for a moment now and then) */
            want |= 8u;
        sculpt_face(want);
    }
    {                                    /* the view: from a little above, bobbing slowly, and nodding with the notes
                                            (the high ones seen from further above, the low ones from nearly level) */
        static uint32_t at;
        float want = VIEW + VIEW_BOB * fm_sin_turns((float)(now % VIEW_BOB_MS) * (1.0f / (float)VIEW_BOB_MS));
        float dt = (float)(now - at) * 0.001f;
        int32_t note = wt_newest();
        if (note >= 0)
            want -= VIEW_NOTE * fm_clampf(((float)note - 66.0f) * (1.0f / 13.0f), -1.0f, 1.0f);
        at = now;
        vw += (want - vw) * (dt > 0.5f ? 1.0f : 1.0f - fm_expf(-dt * (note >= 0 ? 9.0f : 3.0f)));
    }
    for (x = 0; x < 240; x++) {
        col_a[x] = TLMAX;
        col_b[x] = 0;
    }
    for (d = 0; d < nl; d++) {
        float sink;
        int32_t least = 1000, low;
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
            prof[x] = -9.0f;
            back_z[x] = 9.0f;
            tpix[d][x] = NONE;
        }
        sink = sculpt_row(d, g, ca, sa, prof, back_z, c565(c)) * SC_PX;
        if (f0 >= WT_FRAMES - 1u)
            f0 = WT_FRAMES - 2u;
        ff = fp - (float)f0;
        wa = wt_frame(f0);
        wb = wt_frame(f0 + 1u);
        if (e_lofi != 1u && v_warp != 2u && !e_echo && !v_filt && !e_drive) {   /* no pedal that bends the ripples: the
                                            same as below without asking at every point (most of the screen's time) */
            const float b0 = in.flow + g * 0.35f + off + 2.0f, du = cycles * (1.0f / 239.0f);
            for (x = 0; x < 240; x++) {
                float si = ((float)x * du + b0) * WT_LEN, fr, s0, s1, y;
                uint32_t j = (uint32_t)si;
                int32_t yi;
                fr = si - (float)j;
                j %= WT_LEN;
                s0 = (float)wa[j] + (float)(wa[j + 1u] - wa[j]) * fr;
                s1 = (float)wb[j] + (float)(wb[j + 1u] - wb[j]) * fr;
                y = base - ((s0 + (s1 - s0) * ff) * (0.8f / 32768.0f) + 0.25f) * a * tapers[x];
                yi = clampi((int32_t)y, -128, 383);
                ty[d][x] = (uint16_t)((uint32_t)(yi + 128) << 7 | 64u);
                if (yi < least)
                    least = yi;
            }
        } else for (x = 0; x < 240; x++) {
            float u = (float)x * (1.0f / 239.0f), taper = tapers[x], uw = u, si, fr, w, y;
            int32_t jj;
            uint32_t j;
            if (e_lofi == 1u)            /* CRUSH: the ripples in steps */
                uw = (float)(x / 8 * 8) * (1.0f / 239.0f);
            if (v_warp == 2u)            /* BEND: the ripples bunched to the left */
                uw = uw * uw;
            si = (uw * cycles + in.flow + g * 0.35f + off + 2.0f) * WT_LEN;   /* (each line a little on: the ripples roll) */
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
            y = base - (w * 0.8f + 0.25f) * a * taper;
            if (e_lofi == 1u)
                y = (float)(((int32_t)y + 512) / 4 * 4 - 512);
            {
                int32_t yi = clampi((int32_t)y, -128, 383);
                ty[d][x] = (uint16_t)((uint32_t)(yi + 128) << 7 | 64u);
                if (yi < least)
                    least = yi;
            }
        }
        row_top[d] = (int16_t)least;
        low = -1000;
        for (x = 0; x < 240; x++) {      /* the friend on it, and where a part of it ends */
            if (IS_FRIEND(tpix[d][x])) {
                int32_t bo = (int32_t)((fm_minf(back_z[x], prof[x]) * vw + SC_LIFT) * sink), off = (int32_t)((prof[x] * vw + SC_LIFT) * sink), yl;
                off = clampi(off, -63, 63);
                ty[d][x] = (uint16_t)((ty[d][x] & ~127u) | (uint32_t)(off + 64));
                yl = TY_Y(ty[d][x]) - off;
                if (yl > low)
                    low = yl;
                cap[x] = (int8_t)clampi(bo, -63, 63);
                if (col_a[x] > d)
                    col_a[x] = (uint8_t)d;
                col_b[x] = (uint8_t)d;
                if (vw < 0.0f && d && !IS_FRIEND(tpix[d - 1][x]))   /* from above: its top, back to its far side */
                    tpix[d - 1][x] = CAP(bo);
            } else if (vw >= 0.0f && d && IS_FRIEND(tpix[d - 1][x])) {   /* from below: the underside of the line above */
                tpix[d][x] = CAP(cap[x]);
            }
        }
        row_low[d] = (int16_t)low;
        switch (in.fill) {              /* the fill under each line (HOME + K2) */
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
        else if (in.fill == 4u)         /* (SOLID: the line lighter than its fill) */
            tcol[d] = c565(rgb_mix(c, 0xFFFFFFu, 0.4f));
        else
            tcol[d] = c565(c);
    }
    buddy_geom(now, sc_face >> 1 & 3u);
    for (d = 0; d < nl; d++) {           /* (turned for the canvas once, here) */
        lsw[d] = swap16(tcol[d]);
        fsw[d] = swap16(tfill[d]);
    }
    {                                    /* the friend's head: its highest point, where the notes rise from */
        int32_t top = 999, sum = 0, cnt = 0;
        for (x = 0; x < 240; x++)
            for (d = col_a[x]; d <= col_b[x]; d++) {
                int32_t y = TY_Y(ty[d][x]) - TY_OFF(ty[d][x]);
                if (IS_FRIEND(tpix[d][x]) && y < top + 3) {
                    if (y < top - 3) {
                        top = y;
                        sum = cnt = 0;
                    }
                    sum += x;
                    cnt++;
                }
            }
        lv.head_x = cnt ? sum / cnt : 120;
        lv.head_y = top < 999 ? top : 120;
    }
}

int screen_buddy(void) { return (int)bd.who; }
void screen_forget(void) { sc_n = -1; }   /* (a pack friend's sculpt may be gone from the flash) */
int screen_head(int32_t *x, int32_t *y) { *x = lv.head_x; *y = lv.head_y; return sc_n >= 0; }
int screen_has_mouth(void)               /* the friend has a mouth that sings (SCULPT_FX), else notes rise */
{
    return sc_n >= 0 && sc_src.fx[3] != sc_src.fx[1];
}

static void buddy_column(uint16_t *px, int32_t x, int32_t y0, int32_t end)   /* its picture's column at x, over what is there */
{
    int32_t bx = x - bd.x, y, a = bd.y - 1, b = bd.y + BD_H + 1;
    if (bd.who < 0 || bx < -1 || bx > BD_W)
        return;
    a = a < y0 ? y0 : a;
    b = b > end ? end : b;
#define BD_AT(yy, xx) ((yy) >= 0 && (yy) < BD_H && (xx) >= 0 && (xx) < BD_W ? bd_px[yy][xx] : 0u)
    for (y = a; y < b; y++) {
        int32_t by = y - bd.y;
        uint32_t p = BD_AT(by, bx);
        if (p)
            px[(y - y0) * 240 + x] = bd.pal[p >> 4 & 3u][p & 15u];
        else if (BD_AT(by - 1, bx) | BD_AT(by + 1, bx) | BD_AT(by, bx - 1) | BD_AT(by, bx + 1))
            px[(y - y0) * 240 + x] = swap16(c565(0x341A3Au));
    }
#undef BD_AT
}

/* one of the friend's lines in column x: the line at y, its fill over rows a .. b - 1 */
static inline void friend_span(uint16_t *px, int32_t x, int32_t d, uint16_t p, int32_t y, int32_t a, int32_t b,
                               int32_t y0, int32_t end)
{
    uint16_t fc = in.fill == 4u ? swap16(p)   /* (SOLID: the friend solid too) */
        : swap16((uint16_t)(((p >> 1) & 0x7BEFu) + ((swap16(fsw[d]) >> 1) & 0x7BEFu)));   /* else the dark between its
                                            lines is its own colour half sunk into the line's: the waves run over it and
                                            it stays itself */
    uint16_t *q;
    int32_t r;
    a = a < y0 ? y0 : a;
    b = b > end ? end : b;
    for (r = a, q = &px[(a - y0) * 240 + x]; r < b; r++, q += 240)
        *q = fc;
    if (y >= y0 && y < end)
        px[(y - y0) * 240 + x] = tcol[d] != 0xFFFFu ? swap16(p) : lsw[d];
}

static void friend_column(uint16_t *px, int32_t x, int32_t y0, int32_t end, int32_t first)   /* first: the first line,
                                            from its head, that comes down to the strip */
{
    int32_t d, y, top;
    if (col_a[x] > col_b[x])
        return;
    if (vw >= 0.0f) {                /* then the friend over it. From below: from its foot up, a line showing where it
                                        is higher than all under it, filled down to them (or to its underside's end) */
        top = 240;
        for (d = col_b[x]; d >= (int32_t)col_a[x] && top > y0; d--) {
            uint16_t p = tpix[d][x], c;
            int32_t to = top;
            if (!IS_FRIEND(p))
                continue;
            y = TY_Y(ty[d][x]) - TY_OFF(ty[d][x]);
            if (y >= top)
                continue;
            c = d + 1 < nl ? tpix[d + 1][x] : NONE;
            if ((c & 3u) == 3u) {
                int32_t far = TY_Y(ty[d][x]) - CAP_OFF(c) + 1;
                to = far < to ? far : to;
            }
            friend_span(px, x, d, p, y, y + 1, to, y0, end);
            top = y;
        }
    } else {                         /* from above: from its top down, a line showing where it is lower than all over
                                        it, filled up to them (or back to its top's far edge) */
        int32_t low = first ? y0 - 1 : -1000;   /* (what is over the strip only hides what is over it) */
        for (d = col_a[x] > first ? col_a[x] : first; d <= (int32_t)col_b[x] && low < end; d++) {
            uint16_t p = tpix[d][x], c;
            int32_t from = low + 1;
            if (!IS_FRIEND(p))
                continue;
            y = TY_Y(ty[d][x]) - TY_OFF(ty[d][x]);
            if (y <= low)
                continue;
            c = d ? tpix[d - 1][x] : NONE;
            if (d == 0 || !IS_FRIEND(c)) {
                int32_t far = (c & 3u) == 3u ? TY_Y(ty[d][x]) - CAP_OFF(c) : y;
                from = far > from ? far : from;
            }
            friend_span(px, x, d, p, y, from, y, y0, end);
            low = y;
        }
    }
}

void screen_strip(uint16_t *px, int32_t y0, int32_t h)   /* rows y0 .. y0 + h - 1, into px (turned for the canvas) */
{
    int32_t x, d, y, r, end = y0 + h, front = nl - 1, first = 0;
    uint16_t under = fsw[0];             /* (no sky: the back line's dark, in case a ripple dips below the top) */
    for (r = 0; r < h * 240; r++)
        px[r] = under;
    while (front > 0 && row_top[front] >= end)   /* the lines all below the strip: nothing of theirs in it */
        front--;
    while (first < nl - 1 && row_low[first] < y0)   /* the friend's all above it */
        first++;
    for (x = 0; x < 240; x++) {          /* each column, front to back: what is higher than all in front shows; once
                                            what is in front reaches above the strip, nothing further back shows in it */
        int32_t top = 240;
        for (d = front; d >= 0 && top > y0; d--) {
            y = TY_Y(ty[d][x]);
            if (y >= top)
                continue;
            if (y < end) {
                int32_t a = y < y0 ? y0 : y, b = top > end ? end : top;
                uint16_t *q = &px[(a - y0) * 240 + x], fc = fsw[d];
                if (a == y) {
                    *q = lsw[d];
                    q += 240;
                    a++;
                }
                for (; a < b; a++, q += 240)
                    *q = fc;
            }
            top = y;
        }
        if (!bd.front)                   /* the buddy, behind the friend... */
            buddy_column(px, x, y0, end);
        friend_column(px, x, y0, end, first);
        if (bd.front)                    /* ...or in front */
            buddy_column(px, x, y0, end);
    }
}

uint32_t screen_mouth(void) { return sc_face >> 1 & 3u; }
