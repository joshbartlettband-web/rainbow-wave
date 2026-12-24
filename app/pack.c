/* SPDX-License-Identifier: GPL-3.0-only
 * Rainbow Wave: expansion packs (Josh's idea, as Rainbow mode has them). A pack is more friends for the families who
 * want them, without making the firmware bigger for everyone: tools/make_pack.py writes one (build/packs/NAME.rwpk),
 * the installer page sends it over USB as the companion's file "pack" (fm1-base docs/COMPANION.md), and it sits in
 * PACK_LO .. + PACK_ROOM, read in place. Its friends come after the built-in ones in PRESET, each with its picture,
 * its sound (a recipe of crew.c's shapes and spectra, CREW_SHAPES and CREW_SPECS, by number), its sculpt for the
 * screen, its waves' names and its buddy. Removing it erases its head, and its friends go with it.
 *
 * The bytes (little-endian, every part on a 4-byte boundary):
 *   head (64): "RWPK", u16 version (1), u16 friends (1 .. PACK_MAX), u32 size, u32 CRC-32 of bytes 64 .. size,
 *              name[16], u32 each friend's offset [PACK_MAX]
 *   friend:    name[16], u32 rgb, u8 shape (0xFF none: CREW_SHAPES), u8 spectrum (0xFF none: CREW_SPECS), u8 engine,
 *              i8 octave, f32 attack decay sustain release shape0 sweep wiggle_hz wiggle e1 e2, f32 p[16],
 *              u8 buddy[7], u8 its sequence (its place in SEQS and one, sequences.h; 0 none), u16 palette[16], u8 pixels[1152], wave names [16][16],
 *              f32 the sculpt's unit, u16 its palette[16], u32 its data's offset and length, u32 its face patches'
 *              offset and four lengths (offsets from the pack's start) */
#include "pack.h"
#include "crew_art.h"
#include "wave_names.h"
#include "buddies.h"
#include "sequences.h"

typedef struct {
    char name[16];
    uint32_t rgb;
    uint8_t shape, spec, engine;
    int8_t octave;
    float env[10];
    float p[16];
    uint8_t buddy[8];
    uint16_t pal[16];
    uint8_t pix[48 * 48 / 2];
    char wave[16][16];
    float unit;
    uint16_t spal[16];
    uint32_t data_at, data_len, fx_at, fx_len[4];
} pack_friend_t;
_Static_assert(sizeof(pack_friend_t) == 1640u, "a pack friend's bytes (tools/make_pack.py FRIEND)");

typedef struct {
    char magic[4];
    uint16_t version, n;
    uint32_t size, crc;
    char name[16];
    uint32_t at[PACK_MAX];
} pack_head_t;
_Static_assert(sizeof(pack_head_t) == 64u, "a pack's head (tools/make_pack.py)");

static struct {
    uint32_t n, size;                    /* its friends (0: none), its bytes */
    const uint8_t *base;                 /* in place */
    const pack_friend_t *f[PACK_MAX];
    crew_t crew[PACK_MAX];
    char name[17];
    pack_head_t head;                    /* a write's head, kept until its commit */
    uint32_t erased, wsize;              /* a write: the sectors erased so far (a bit each), its size */
} pk;

static uint32_t pk_crc(uint32_t c, const uint8_t *p, uint32_t n)   /* zlib's CRC-32, a bit at a time (only when a
                                                                     pack is checked: at start and after a write) */
{
    uint32_t i, k;
    c = ~c;
    for (i = 0; i < n; i++) {
        c ^= p[i];
        for (k = 0; k < 8u; k++)
            c = (c >> 1) ^ (0xEDB88320u & (0u - (c & 1u)));
    }
    return ~c;
}

static void pack_scan(void)              /* the pack in the flash, checked: its friends, or none */
{
    const uint8_t *b = plat_data(PACK_LO);
    const pack_head_t *h = (const pack_head_t *)b;
    uint32_t i, k;
    pk.n = pk.size = 0;
    pk.name[0] = 0;
    if (!b || h->magic[0] != 'R' || h->magic[1] != 'W' || h->magic[2] != 'P' || h->magic[3] != 'K' ||
        h->version != 1u || h->n < 1u || h->n > PACK_MAX || h->size < 64u || h->size > PACK_ROOM ||
        pk_crc(0, b + 64, h->size - 64u) != h->crc)
        return;
    for (i = 0; i < h->n; i++) {
        const pack_friend_t *f = (const pack_friend_t *)(b + h->at[i]);
        crew_t *c = &pk.crew[i];
        if (h->at[i] < 64u || h->at[i] + sizeof(pack_friend_t) > h->size || (h->at[i] & 3u) ||
            (f->shape != 0xFFu && f->shape >= CREW_NSHAPES) || (f->spec != 0xFFu && f->spec >= CREW_NSPECS) ||
            (f->shape == 0xFFu) == (f->spec == 0xFFu) || f->engine > WE_AIR || f->buddy[0] >= CREW_N ||
            f->data_at + f->data_len > h->size || f->fx_at + f->fx_len[0] + f->fx_len[1] + f->fx_len[2] +
            f->fx_len[3] > h->size || f->name[15] != 0)
            return;                      /* (anything amiss: no pack at all) */
        pk.f[i] = f;
        c->name = f->name;
        c->rgb = f->rgb;
        c->sound = (wt_sound_t){f->shape == 0xFFu ? 0 : CREW_SHAPES[f->shape], f->spec == 0xFFu ? 0 : CREW_SPECS[f->spec],
                                f->env[0], f->env[1], f->env[2], f->env[3], f->env[4], f->env[5], f->env[6], f->env[7],
                                f->octave, f->p, f->engine, f->env[8], f->env[9]};
    }
    for (k = 0; k < 16u && h->name[k]; k++)
        pk.name[k] = h->name[k] >= ' ' && h->name[k] < 127 ? h->name[k] : '?';
    pk.name[k] = 0;
    pk.base = b;
    pk.size = h->size;
    pk.n = h->n;
}

uint32_t crew_count(void) { return CREW_N + pk.n; }
uint32_t pack_friends(void) { return pk.n; }
const char *pack_name(void) { return pk.name; }
const crew_t *crew_at(uint32_t f) { return f < CREW_N ? &CREW[f] : f - CREW_N < pk.n ? &pk.crew[f - CREW_N] : &CREW[0]; }
const uint8_t *crew_pix(uint32_t f) { return f < CREW_N || f - CREW_N >= pk.n ? CREW_PIX[f < CREW_N ? f : 0] : pk.f[f - CREW_N]->pix; }
const uint16_t *crew_pal(uint32_t f) { return f < CREW_N || f - CREW_N >= pk.n ? CREW_PAL[f < CREW_N ? f : 0] : pk.f[f - CREW_N]->pal; }
const char *crew_wave_name(uint32_t f, uint32_t w)
{
    if (f < CREW_N || f - CREW_N >= pk.n)
        return WAVE_NAMES[f < CREW_N ? f : 0][w & 15u];
    return pk.f[f - CREW_N]->wave[w & 15u][15] ? "" : pk.f[f - CREW_N]->wave[w & 15u];
}
const uint8_t *crew_buddy_pick(uint32_t f)
{
    return f < CREW_N || f - CREW_N >= pk.n ? BUDDY_PICK[f < CREW_N ? f : 0] : pk.f[f - CREW_N]->buddy;
}

const wt_seq_t *crew_seq(uint32_t f)     /* its sequence, 0 none (a pack's newer than this firmware: none) */
{
    uint32_t s = f < CREW_N ? CREW_SEQ[f] : f - CREW_N < pk.n ? pk.f[f - CREW_N]->buddy[7] : 0u;
    return s && s <= NSEQS ? &SEQS[s - 1u] : 0;
}

int pack_sculpt(uint32_t f, sculpt_src_t *s)   /* (the built-in friends' are screen.c's: sculpt_art.h is its) */
{
    const pack_friend_t *p;
    uint32_t j;
    if (f < CREW_N || f - CREW_N >= pk.n || !pk.f[f - CREW_N]->data_len)
        return -1;
    p = pk.f[f - CREW_N];
    s->data = pk.base + p->data_at;
    s->pal = p->spal;
    s->unit = p->unit;
    s->fx[0] = pk.base + p->fx_at;
    for (j = 0; j < 4u; j++)
        s->fx[j + 1u] = s->fx[j] + p->fx_len[j];
    return 0;
}

/* the companion's file "pack" (app.h APP_FILES): the store's settings come first (APP_FILE_OBJS), then this, file 0 of
 * the app's own. A write erases the old pack's head at once (its friends are gone from then), each sector as the data
 * reaches it, and writes the new head last, once the whole of it came and its CRC-32 was checked: a cable pulled half
 * way leaves no pack, never half a one */
static void pack_changed(void);          /* (app.c: a friend that went with the pack, and the lists, again) */

int app_file(uint32_t i, plat_file_info_t *f)
{
    if (i)
        return -1;
    f->name = "pack";
    f->kind = PLAT_FK_BANK;
    f->flags = PLAT_FF_READ | PLAT_FF_WRITE | PLAT_FF_DELETE;
    f->size = pk.size;
    f->room = PACK_ROOM;
    return 0;
}

int app_file_read(uint32_t i, uint32_t off, uint8_t *dst, uint32_t n)
{
    uint32_t k;
    if (i || off > pk.size || n > pk.size - off || !pk.base)
        return -1;
    for (k = 0; k < n; k++)
        dst[k] = pk.base[off + k];
    return 0;
}

int app_file_begin(uint32_t i, uint32_t size)
{
    if (i || size < sizeof(pack_head_t) || size > PACK_ROOM)
        return -1;
    if (plat_data_erase(PACK_LO))        /* the old one gone */
        return -1;
    pk.erased = 1u;
    pk.wsize = size;
    pk.n = pk.size = 0;
    pack_changed();
    return 0;
}

int app_file_write(uint32_t i, uint32_t off, const uint8_t *src, uint32_t n)
{
    uint32_t k;
    if (i || off > pk.wsize || n > pk.wsize - off)
        return -1;
    for (k = 0; k < n && off + k < sizeof(pack_head_t); k++)   /* the head: kept until the commit */
        ((uint8_t *)&pk.head)[off + k] = src[k];
    src += k;
    off += k;
    n -= k;
    while (n) {
        uint32_t sec = off >> 12, m = 0x1000u - (off & 0xFFFu);
        if (m > n)
            m = n;
        if (!(pk.erased >> sec & 1u)) {
            if (plat_data_erase(PACK_LO + (sec << 12)))
                return -1;
            pk.erased |= 1u << sec;
        }
        if (plat_data_write(PACK_LO + off, src, m))
            return -1;
        src += m;
        off += m;
        n -= m;
    }
    return 0;
}

int app_file_commit(uint32_t i, uint32_t size, uint32_t crc)
{
    (void)crc;                           /* (the companion checked the bytes as they came; the pack's own CRC-32 is
                                            checked again from the flash) */
    if (i || size != pk.wsize || plat_data_write(PACK_LO, &pk.head, sizeof pk.head))
        return -1;
    pack_scan();
    pack_changed();
    if (!pk.n) {                         /* (not a pack after all: none) */
        plat_data_erase(PACK_LO);
        return -1;
    }
    return 0;
}

int app_file_delete(uint32_t i)
{
    if (i || plat_data_erase(PACK_LO))
        return -1;
    pack_scan();
    pack_changed();
    return 0;
}
