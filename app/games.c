/* SPDX-License-Identifier: GPL-3.0-only */
/* Rainbow Wave: ALGORITHM's games and cards, as in Rainbow mode (felucca-rainbow kid.c), #included from app.c.
 *
 * The card: when ALGORITHM turns, a few words on how the mode plays, over the landscape, for the grown-up to read
 * out; it goes after CARD_MS or at the first key. The band shows the mode's picture while its name is up.
 *
 * The games (keys at OCT 0 in all four, where their notes are):
 *   GUESS     the friend sings a note, the child finds it. Three right in a row and there is one more note it may
 *             ask (C G at first, then E D A F B C). Two wrong and the key blinks. PLAY: hear it again.
 *   FOLLOW    a song to learn: the next key lights, the band shows its letter, the song's picture its friend.
 *             SEQ: the next song.
 *   CHORDS    four chords a lesson: hold exactly the keys that light. PLAY: a slow, swung LOFI beat, a bar a chord
 *             (its bass on the root), the next chord blinking a beat early. SEQ: the next lesson.
 *   COPY ME   the friend plays a pattern, lighting each key, the child plays it back; a note more each time, up to
 *             eight (a star, then from two again). Three wrong in a row and it gets a note shorter. PLAY: again.
 * A win: confetti and a cheer, a few notes up the C chord. */

/* the cards: up to three lines of 17 */
static const char *const MODE_CARD[KM_N] = {
    "EVERY KEY PLAYS\nONE NOTE\nTRY THE KNOBS TOO",  "EVERY KEY PLAYS\nA BIG CHORD\nFIND MAGIC ONES",
    "BLACK KEY CHORDS\nSWEEP THE WHITE\nKEYS TO STRUM", "HOLD A BLACK KEY\nPLAY A TUNE ON\nTHE WHITE KEYS",
    "A FRIEND SINGS\nFIND THE NOTE\nPLAY HEARS AGAIN", "PLAY THE KEY\nTHAT LIGHTS UP\nSEQ PICKS A SONG",
    "HOLD ALL THE KEYS\nTHAT LIGHT UP\nSEQ PICKS LESSONS", "LISTEN TO THE\nFRIEND\nTHEN PLAY IT BACK"};
#define CARD_MS 7000u
#define PARTY_MS 1600u

static int game_on(void) { return set.mode >= KM_GUESS; }
_Static_assert(sizeof MODE_PIX / sizeof MODE_PIX[0] == KM_N, "a picture for each mode (tools/crew_art.py)");

/* a key as a one-byte string (its number + 1, never the end of a string): songs and lessons are written with these
 * side by side, K_C4 K_E4 K_G4, a byte a note. Key 0 is F3 */
#define K_F3 "\x01"
#define K_G3 "\x03"
#define K_A3 "\x05"
#define K_B3 "\x07"
#define K_C4 "\x08"
#define K_D4 "\x0a"
#define K_E4 "\x0c"
#define K_F4 "\x0d"
#define K_G4 "\x0f"
#define K_A4 "\x11"
#define K_B4 "\x13"
#define K_C5 "\x14"
#define K_D5 "\x16"
#define K_E5 "\x18"
#define K_F5 "\x19"

/* FOLLOW's songs (old ones, free to use; Rainbow mode's), each fitting the keys at OCT 0, and a friend whose picture
 * stands for it, so a child who can't read knows it */
typedef struct { const char *name, *notes, *pic; } song_t;
static const song_t SONGS[] = {
    {"TWINKLE", K_C4 K_C4 K_G4 K_G4 K_A4 K_A4 K_G4 K_F4 K_F4 K_E4 K_E4 K_D4 K_D4 K_C4 K_G4 K_G4 K_F4 K_F4 K_E4 K_E4
                K_D4 K_G4 K_G4 K_F4 K_F4 K_E4 K_E4 K_D4 K_C4 K_C4 K_G4 K_G4 K_A4 K_A4 K_G4 K_F4 K_F4 K_E4 K_E4 K_D4
                K_D4 K_C4, "STAR"},
    {"MARY", K_E4 K_D4 K_C4 K_D4 K_E4 K_E4 K_E4 K_D4 K_D4 K_D4 K_E4 K_G4 K_G4 K_E4 K_D4 K_C4 K_D4 K_E4 K_E4 K_E4
             K_E4 K_D4 K_D4 K_E4 K_D4 K_C4, "SHEEP"},
    {"HOT CROSS BUNS", K_E4 K_D4 K_C4 K_E4 K_D4 K_C4 K_C4 K_C4 K_C4 K_C4 K_D4 K_D4 K_D4 K_D4 K_E4 K_D4 K_C4, "DONUT"},
    {"ROW YOUR BOAT", K_C4 K_C4 K_C4 K_D4 K_E4 K_E4 K_D4 K_E4 K_F4 K_G4 K_C5 K_C5 K_C5 K_G4 K_G4 K_G4 K_E4 K_E4
                      K_E4 K_C4 K_C4 K_C4 K_G4 K_F4 K_E4 K_D4 K_C4, "FISH"},
    {"OLD MACDONALD", K_G4 K_G4 K_G4 K_D4 K_E4 K_E4 K_D4 K_B4 K_B4 K_A4 K_A4 K_G4 K_D4 K_G4 K_G4 K_G4 K_D4 K_E4
                      K_E4 K_D4 K_B4 K_B4 K_A4 K_A4 K_G4, "PIG"},
    {"FRERE JACQUES", K_C4 K_D4 K_E4 K_C4 K_C4 K_D4 K_E4 K_C4 K_E4 K_F4 K_G4 K_E4 K_F4 K_G4 K_G4 K_A4 K_G4 K_F4
                      K_E4 K_C4 K_G4 K_A4 K_G4 K_F4 K_E4 K_C4 K_C4 K_G3 K_C4 K_C4 K_G3 K_C4, "BEAR"},
    {"LONDON BRIDGE", K_G4 K_A4 K_G4 K_F4 K_E4 K_F4 K_G4 K_D4 K_E4 K_F4 K_E4 K_F4 K_G4 K_G4 K_A4 K_G4 K_F4 K_E4
                      K_F4 K_G4 K_D4 K_G4 K_E4 K_C4, "TRAIN"},
    {"ODE TO JOY", K_E4 K_E4 K_F4 K_G4 K_G4 K_F4 K_E4 K_D4 K_C4 K_C4 K_D4 K_E4 K_E4 K_D4 K_D4 K_E4 K_E4 K_F4 K_G4
                   K_G4 K_F4 K_E4 K_D4 K_C4 K_C4 K_D4 K_E4 K_D4 K_C4 K_C4, "PIANO PAL"},
    {"JINGLE BELLS", K_E4 K_E4 K_E4 K_E4 K_E4 K_E4 K_E4 K_G4 K_C4 K_D4 K_E4 K_F4 K_F4 K_F4 K_F4 K_F4 K_E4 K_E4 K_E4
                     K_E4 K_G4 K_G4 K_F4 K_D4 K_C4, "SNOWMAN"},
    {"HAPPY BIRTHDAY", K_G3 K_G3 K_A3 K_G3 K_C4 K_B3 K_G3 K_G3 K_A3 K_G3 K_D4 K_C4 K_G3 K_G3 K_G4 K_E4 K_C4 K_B3
                       K_A3 K_F4 K_F4 K_E4 K_C4 K_D4 K_C4, "CUPCAKE"},
    {"ITSY BITSY", K_G3 K_C4 K_C4 K_C4 K_D4 K_E4 K_E4 K_E4 K_D4 K_C4 K_D4 K_E4 K_C4 K_E4 K_E4 K_F4 K_G4 K_G4 K_F4
                   K_E4 K_F4 K_G4 K_E4 K_C4 K_C4 K_D4 K_E4 K_E4 K_D4 K_C4 K_D4 K_E4 K_C4, "SPIDER"},
    {"YANKEE DOODLE", K_C4 K_C4 K_D4 K_E4 K_C4 K_E4 K_D4 K_G3 K_C4 K_C4 K_D4 K_E4 K_C4 K_B3 K_G3 K_C4 K_C4 K_D4
                      K_E4 K_F4 K_E4 K_D4 K_C4 K_B3 K_G3 K_A3 K_B3 K_C4 K_C4, "PEACOCK"},
    {"OH SUSANNA", K_C4 K_D4 K_E4 K_G4 K_G4 K_A4 K_G4 K_E4 K_C4 K_D4 K_E4 K_E4 K_D4 K_C4 K_D4 K_C4 K_D4 K_E4 K_G4
                   K_G4 K_A4 K_G4 K_E4 K_C4 K_D4 K_E4 K_E4 K_D4 K_D4 K_C4, "HORSE"},
    {"AMAZING GRACE", K_G3 K_C4 K_E4 K_C4 K_E4 K_D4 K_C4 K_A3 K_G3 K_G3 K_C4 K_E4 K_C4 K_E4 K_D4 K_G4, "RAINBOW"},
    {"SILENT NIGHT", K_G4 K_A4 K_G4 K_E4 K_G4 K_A4 K_G4 K_E4 K_D5 K_D5 K_B4 K_C5 K_C5 K_G4 K_A4 K_A4 K_C5 K_B4 K_A4
                     K_G4 K_A4 K_G4 K_E4 K_A4 K_A4 K_C5 K_B4 K_A4 K_G4 K_A4 K_G4 K_E4 K_D5 K_D5 K_F5 K_D5 K_B4 K_C5
                     K_E5 K_C5 K_G4 K_E4 K_G4 K_F4 K_D4 K_C4, "NIGHT LIGHT"},
    {"JOY TO WORLD", K_C5 K_B4 K_A4 K_G4 K_F4 K_E4 K_D4 K_C4 K_G4 K_A4 K_A4 K_B4 K_B4 K_C5 K_C5 K_C5 K_B4 K_A4 K_G4
                     K_G4 K_F4 K_E4 K_C5 K_C5 K_B4 K_A4 K_G4 K_G4 K_F4 K_E4 K_E4 K_E4 K_E4 K_E4 K_E4 K_F4 K_G4 K_F4
                     K_E4 K_D4 K_D4 K_D4 K_D4 K_D4 K_E4 K_F4 K_E4 K_D4 K_C4, "ROCKET"},
    {"AU CLAIR", K_C4 K_C4 K_C4 K_D4 K_E4 K_D4 K_C4 K_E4 K_D4 K_D4 K_C4 K_C4 K_C4 K_C4 K_D4 K_E4 K_D4 K_C4 K_E4
                 K_D4 K_D4 K_C4, "OWL"},
    {"FARMER IN DELL", K_G3 K_C4 K_C4 K_C4 K_C4 K_C4 K_D4 K_E4 K_E4 K_E4 K_E4 K_E4 K_G4 K_G4 K_A4 K_G4 K_E4 K_C4
                       K_D4 K_E4 K_E4 K_D4 K_D4 K_C4, "SUNFLOWER"},
    {"THE SAINTS", K_C4 K_E4 K_F4 K_G4 K_C4 K_E4 K_F4 K_G4 K_C4 K_E4 K_F4 K_G4 K_E4 K_C4 K_E4 K_D4 K_E4 K_E4 K_D4
                   K_C4 K_C4 K_E4 K_G4 K_G4 K_G4 K_F4 K_E4 K_F4 K_G4 K_E4 K_C4 K_D4 K_C4, "SAX CAT"},
    {"MICHAEL ROW", K_C4 K_E4 K_G4 K_E4 K_G4 K_A4 K_G4 K_E4 K_G4 K_A4 K_G4 K_E4 K_G4 K_G4 K_E4 K_F4 K_E4 K_D4 K_C4
                    K_D4 K_E4 K_D4 K_C4, "WHALE"},
    {"CLEMENTINE", K_C4 K_C4 K_C4 K_G3 K_E4 K_E4 K_E4 K_C4 K_C4 K_E4 K_G4 K_G4 K_F4 K_E4 K_D4 K_D4 K_E4 K_F4 K_F4
                   K_E4 K_D4 K_E4 K_C4 K_C4 K_E4 K_D4 K_G3 K_B3 K_D4 K_C4, "DUCKY"},
    {"LIGHTLY ROW", K_G4 K_E4 K_E4 K_F4 K_D4 K_D4 K_C4 K_D4 K_E4 K_F4 K_G4 K_G4 K_G4 K_G4 K_E4 K_E4 K_E4 K_F4 K_D4
                    K_D4 K_D4 K_C4 K_E4 K_G4 K_G4 K_E4 K_E4 K_E4 K_D4 K_D4 K_D4 K_D4 K_D4 K_E4 K_F4 K_E4 K_E4 K_E4
                    K_E4 K_E4 K_F4 K_G4 K_G4 K_E4 K_E4 K_E4 K_F4 K_D4 K_D4 K_D4 K_C4 K_E4 K_G4 K_G4 K_C4, "SEAHORSE"},
    {"BRAHMS LULLABY", K_E4 K_E4 K_G4 K_E4 K_E4 K_G4 K_E4 K_G4 K_C5 K_B4 K_A4 K_A4 K_G4 K_D4 K_E4 K_F4 K_D4 K_D4
                       K_E4 K_F4 K_D4 K_F4 K_B4 K_A4 K_G4 K_B4 K_C5 K_C4 K_C4 K_C5 K_A4 K_F4 K_G4 K_E4 K_C4 K_F4
                       K_G4 K_A4 K_G4 K_C4 K_C4 K_C5 K_A4 K_F4 K_G4 K_E4 K_C4 K_F4 K_E4 K_D4 K_C4, "PANDA"},
    {"WE WISH YOU", K_G4 K_C5 K_C5 K_D5 K_C5 K_B4 K_A4 K_A4 K_A4 K_D5 K_D5 K_E5 K_D5 K_C5 K_B4 K_G4 K_G4 K_E5 K_E5
                    K_F5 K_E5 K_D5 K_C5 K_A4 K_G4 K_G4 K_A4 K_D5 K_B4 K_C5, "PENGUIN"},
    {"POP WEASEL", K_C4 K_C4 K_D4 K_D4 K_E4 K_G4 K_E4 K_C4 K_C4 K_C4 K_D4 K_D4 K_E4 K_C4 K_C4 K_C4 K_D4 K_D4 K_E4
                   K_G4 K_E4 K_C4 K_A4 K_D4 K_F4 K_E4 K_C4, "MONKEY"},
    {"ROCK-A-BYE", K_E4 K_G4 K_E5 K_D5 K_C5 K_E4 K_G4 K_C5 K_B4 K_F4 K_G4 K_F5 K_E5 K_D5 K_D5 K_C5 K_A4 K_G4 K_E4
                   K_G4 K_E5 K_D5 K_C5 K_E4 K_G4 K_C5 K_B4 K_G4 K_C5 K_F5 K_E5 K_C5 K_D5 K_A4 K_B4 K_C5, "BUNNY"},
    {"HICKORY DOCK", K_E4 K_F4 K_G4 K_G4 K_A4 K_B4 K_C5 K_G4 K_E4 K_F4 K_G4 K_G4 K_A4 K_B4 K_C5 K_G4 K_C5 K_C5 K_B4
                     K_B4 K_A4 K_A4 K_G4 K_G4 K_A4 K_G4 K_F4 K_E4 K_D4 K_C4, "KITTY"},
    {"IF YOURE HAPPY", K_G3 K_G3 K_C4 K_C4 K_C4 K_C4 K_C4 K_C4 K_B3 K_C4 K_D4 K_F4 K_F4 K_G3 K_G3 K_D4 K_D4 K_D4
                       K_D4 K_D4 K_D4 K_C4 K_D4 K_E4 K_F4 K_F4 K_E4 K_E4 K_F4 K_F4 K_F4 K_F4 K_A3 K_A3 K_F4 K_F4
                       K_E4 K_E4 K_E4 K_D4 K_C4 K_C4 K_E4 K_E4 K_D4 K_D4 K_D4 K_C4 K_B3 K_B3 K_A3 K_B3 K_C4 K_F4
                       K_F4, "FROG"},
    {"HUMPTY DUMPTY", K_E4 K_G4 K_F4 K_A4 K_G4 K_A4 K_B4 K_C5 K_E4 K_G4 K_F4 K_A4 K_G4 K_E4 K_C4 K_D4 K_E4 K_E4
                      K_G4 K_F4 K_F4 K_A4 K_G4 K_A4 K_B4 K_C5 K_E5 K_E5 K_C5 K_F5 K_F5 K_E5 K_D5 K_C5 K_B4 K_C5,
     "KING AXOLOTL"},
    {"LAVENDER BLUE", K_G4 K_D5 K_D5 K_D5 K_C5 K_B4 K_A4 K_G4 K_G4 K_E5 K_E5 K_E5 K_G4 K_D5 K_D5 K_D5 K_C5 K_B4
                      K_A4 K_G4 K_C5 K_B4 K_A4 K_G4, "MORNING GLORY"},
    {"JOLLY FELLOW", K_G4 K_B4 K_B4 K_B4 K_A4 K_B4 K_C5 K_B4 K_B4 K_A4 K_A4 K_A4 K_G4 K_A4 K_B4 K_G4 K_G4 K_B4 K_B4
                     K_B4 K_A4 K_B4 K_C5 K_E5 K_E5 K_D5 K_D5 K_C5 K_A4 K_G4, "ICE CREAM"},
    {"MULBERRY BUSH", K_F4 K_F4 K_F4 K_F4 K_A4 K_C5 K_A4 K_F4 K_F4 K_G4 K_G4 K_G4 K_F4 K_E4 K_D4 K_C4 K_F4 K_F4
                      K_F4 K_F4 K_A4 K_C5 K_A4 K_F4 K_F4 K_G4 K_G4 K_C4 K_C4 K_F4 K_F4, "BUTTERFLY"},
    {"HEY DIDDLE", K_E4 K_E4 K_E4 K_E4 K_F4 K_G4 K_D4 K_D4 K_D4 K_D4 K_C4 K_D4 K_E4 K_E4 K_E4 K_F4 K_G4 K_D4 K_E4
                   K_F4 K_F4 K_F4 K_F4 K_G4 K_A4 K_G4 K_E4 K_C4 K_D4 K_E4 K_G3 K_G3 K_G3 K_A3 K_B3 K_C4, "COW"},
    {"MY BONNIE", K_C4 K_A4 K_G4 K_F4 K_G4 K_F4 K_D4 K_C4 K_A3 K_C4 K_A4 K_G4 K_F4 K_F4 K_E4 K_F4 K_G4 K_C4 K_A4
                  K_G4 K_F4 K_G4 K_F4 K_D4 K_C4 K_A3 K_C4 K_D4 K_G4 K_F4 K_E4 K_D4 K_E4 K_F4 K_C4 K_F4 K_D4 K_G4
                  K_E4 K_E4 K_E4 K_E4 K_D4 K_E4 K_F4 K_G4 K_A4 K_C4 K_F4 K_D4 K_G4 K_E4 K_E4 K_E4 K_E4 K_D4 K_E4
                  K_F4, "OCTOPUS"},
};
#define NSONGS (sizeof SONGS / sizeof SONGS[0])

static uint32_t song_key(uint32_t song, uint32_t i)   /* note i of a song as a key, 99 past its end */
{
    const char *s = SONGS[song % NSONGS].notes;
    for (; *s; s++)
        if (!i--)
            return (uint32_t)(uint8_t)*s - 1u;
    return 99u;
}

/* CHORDS' lessons (u/Yablan's idea in Rainbow mode): four chords each, from first chords to lofi, voiced so the hand
 * barely moves. A token: its name (_ a space), =, its keys; a space between tokens */
#define LESSON_LEN 4u
typedef struct { const char *name, *chords; } lesson_t;
static const lesson_t LESSONS[] = {
    {"FIRST CHORDS", "C_MAJOR=" K_C4 K_E4 K_G4 " F_MAJOR=" K_C4 K_F4 K_A4 " G_MAJOR=" K_B3 K_D4 K_G4
                     " C_MAJOR=" K_C4 K_E4 K_G4},
    {"POP FOUR", "C_MAJOR=" K_C4 K_E4 K_G4 " G_MAJOR=" K_B3 K_D4 K_G4 " A_MINOR=" K_C4 K_E4 K_A4
                 " F_MAJOR=" K_C4 K_F4 K_A4},
    {"SEVENTHS", "C_MAJ7=" K_C4 K_E4 K_G4 K_B4 " A_MIN7=" K_C4 K_E4 K_G4 K_A4 " D_MIN7=" K_C4 K_D4 K_F4 K_A4
                 " G_SEVEN=" K_B3 K_D4 K_F4 K_G4},
    {"LOFI", "F_MAJ7=" K_F3 K_A3 K_C4 K_E4 " E_MIN7=" K_G3 K_B3 K_D4 K_E4 " D_MIN7=" K_F3 K_A3 K_C4 K_D4
             " C_MAJ7=" K_G3 K_B3 K_C4 K_E4},
    {"LOFI JAZZ", "D_MIN9=" K_F3 K_A3 K_C4 K_E4 " G_13=" K_F3 K_A3 K_B3 K_E4 " C_MAJ9=" K_G3 K_B3 K_D4 K_E4
                  " C_MAJ9=" K_G3 K_B3 K_D4 K_E4},   /* (rootless: the beat's bass plays the root) */
};
#define NLESSONS (sizeof LESSONS / sizeof LESSONS[0])

/* chord i of a lesson: its keys (a bit a key), its root's pitch class, its name (the band's), 0 none */
static uint32_t lesson_chord(uint32_t lesson, uint32_t i, uint32_t *root, char *name, uint32_t cap)
{
    static const uint8_t PC[7] = {9, 11, 0, 2, 4, 5, 7};   /* A .. G */
    const char *s = LESSONS[lesson % NLESSONS].chords;
    uint32_t keys = 0, j = 0;
    for (; i && *s; s++)
        if (*s == ' ')
            i--;
    if (!*s)
        return 0;
    if (root)
        *root = PC[(*s - 'A') % 7];
    for (; *s && *s != '='; s++)
        if (name && j + 1u < cap)
            name[j++] = *s == '_' ? ' ' : *s;
    if (name)
        name[j] = 0;
    for (s++; *s && *s != ' '; s++)
        keys |= 1u << ((uint32_t)(uint8_t)*s - 1u);
    return keys;
}

static const uint8_t GUESS_KEY[8] = {7, 14, 11, 9, 16, 12, 18, 19};   /* C4 G4 E4 D4 A4 F4 B4 C5: the first two far apart */
static const uint8_t COPY_KEY[5] = {7, 9, 11, 14, 16};                 /* C D E G A: any pattern sounds right */
static const uint8_t CHEER_KEY[4] = {19, 23, 26, 31};                  /* C5 E5 G5 C6 */
#define COPY_MAX 8u
enum { GS_IDLE, GS_SING, GS_WAIT };      /* GUESS */
enum { MS_PAUSE, MS_SHOW, MS_WAIT };     /* COPY ME */

static struct {
    uint32_t card_at, party_at;          /* the card since (0 none), the confetti since (0 none) */
    uint32_t cheer_at;
    uint8_t cheer_i, cheer_n, cheer_on;
    uint8_t g_level, g_target, g_wrong, g_streak, g_state, g_again;
    uint32_t g_at, g_yes, g_try;
    uint8_t f_song, f_pos;
    uint32_t f_done;
    uint8_t m_seq[COPY_MAX], m_len, m_pos, m_i, m_state, m_on, m_wrong;
    uint32_t m_at, m_yes, m_try, m_done;
    uint8_t c_lesson, c_pos, c_ok, c_beat;
    uint32_t c_held, c_yes;
    uint32_t rng;
} gm = {.rng = 0x1234567u};

static uint32_t g_rand(void)
{
    gm.rng ^= gm.rng << 13;
    gm.rng ^= gm.rng >> 17;
    gm.rng ^= gm.rng << 5;
    return gm.rng;
}

static void sing(uint32_t key, int on)  /* the friend sings (or stops) a note itself */
{
    if (on)
        play_on(53 + (int32_t)key, 100u);
    else
        play_off(53 + (int32_t)key);
}

static void cheer_off(void)
{
    if (gm.cheer_on) {
        sing(CHEER_KEY[gm.cheer_i - 1u], 0);
        gm.cheer_on = 0;
    }
}

static void game_win(uint32_t now, uint32_t big)   /* confetti, and the cheer: four notes for a whole song, two else */
{
    gm.party_at = now | 1u;
    cheer_off();
    gm.cheer_n = (uint8_t)(big ? 4u : 2u);
    gm.cheer_i = (uint8_t)(big ? 0u : 1u);
    gm.cheer_at = now;
}

static void cheer_tick(uint32_t now)
{
    if (!gm.cheer_n || (int32_t)(now - gm.cheer_at) < 0)
        return;
    if (gm.cheer_on) {
        cheer_off();
        if (gm.cheer_i >= gm.cheer_n)
            gm.cheer_n = 0;
        else
            gm.cheer_at = now + 40u;
    } else {
        sing(CHEER_KEY[gm.cheer_i], 1);
        gm.cheer_i++;
        gm.cheer_on = 1;
        gm.cheer_at = now + (gm.cheer_i >= gm.cheer_n ? 520u : 110u);
    }
}

static void copy_extend(void)           /* one more note, not the one before */
{
    uint32_t t = COPY_KEY[g_rand() % 5u];
    while (gm.m_len && t == gm.m_seq[gm.m_len - 1u])
        t = COPY_KEY[g_rand() % 5u];
    gm.m_seq[gm.m_len++] = (uint8_t)t;
}

static void copy_stop(void)
{
    if (gm.m_on) {
        sing(gm.m_seq[gm.m_i % COPY_MAX], 0);
        gm.m_on = 0;
    }
}

static void copy_again(uint32_t now, uint32_t in)   /* the friend plays the pattern, in ms */
{
    copy_stop();
    gm.m_state = MS_PAUSE;
    gm.m_at = now + in;
    gm.m_i = gm.m_pos = 0;
}

static void beat_roots(void)            /* the lesson's roots for the beat's bass */
{
    uint8_t r[LESSON_LEN];
    uint32_t c, root = 0;
    for (c = 0; c < LESSON_LEN; c++) {
        lesson_chord(gm.c_lesson, c, &root, 0, 0);
        r[c] = (uint8_t)root;
    }
    wt_beat_roots(r);
}

static void beat_set(int on)
{
    gm.c_beat = (uint8_t)on;
    if (on)
        beat_roots();
    wt_beat(on, 78.0f);
    gm.c_pos = gm.c_ok = 0;
}

static void game_stop(void)             /* everything the games sound, off */
{
    if (gm.g_state == GS_SING)
        sing(gm.g_target, 0);
    copy_stop();
    cheer_off();
    gm.cheer_n = 0;
    if (gm.c_beat)
        beat_set(0);
}

static void game_mode_set(uint32_t now)   /* a mode chosen (ALGORITHM): its card, and its game from the start */
{
    game_stop();
    gm.card_at = now | 1u;
    gm.g_state = GS_IDLE;
    gm.g_at = now + 900u;               /* (GUESS: the first note in a moment) */
    gm.g_level = gm.g_streak = gm.g_wrong = gm.g_again = 0;
    gm.g_yes = gm.g_try = 0;
    gm.f_pos = 0;
    gm.f_done = 0;
    gm.m_len = gm.m_wrong = 0;
    gm.m_yes = gm.m_try = gm.m_done = 0;
    copy_again(now, 900u);
    gm.c_pos = gm.c_ok = 0;
    gm.c_held = ui.keys;
    gm.c_yes = 0;
    gm.rng ^= now * 2654435761u;
}

static void game_button(uint32_t b, uint32_t now)   /* SEQ or PLAY, in a game */
{
    if (b == B_SEQ && set.mode == KM_FOLLOW) {
        gm.f_song = (uint8_t)((gm.f_song + 1u) % NSONGS);
        gm.f_pos = 0;
        gm.f_done = 0;
        app_say(SONGS[gm.f_song].name, "");
    } else if (b == B_SEQ && set.mode == KM_CHORDS) {
        gm.c_lesson = (uint8_t)((gm.c_lesson + 1u) % NLESSONS);
        gm.c_pos = gm.c_ok = 0;
        gm.c_held = ui.keys;
        if (gm.c_beat)
            beat_set(1);
        app_say(LESSONS[gm.c_lesson].name, "");
    } else if (b == B_PLAY && set.mode == KM_GUESS) {   /* the note again */
        if (gm.g_state == GS_SING)
            sing(gm.g_target, 0);
        gm.g_again = gm.g_state != GS_IDLE || gm.g_again;
        gm.g_state = GS_IDLE;
        gm.g_at = now;
    } else if (b == B_PLAY && set.mode == KM_COPY) {    /* the pattern again */
        copy_again(now, 100u);
    } else if (b == B_PLAY && set.mode == KM_CHORDS) {  /* the beat, on or off */
        beat_set(!gm.c_beat);
    }
}

/* every frame. lo: the lowest key pressed just now, -1 none; keys: the keys held */
static void game_tick(int32_t lo, uint32_t keys, uint32_t now)
{
    cheer_tick(now);
    if (lo >= 0)
        gm.card_at = 0;                  /* (a key: the card goes) */
    if (gm.card_at && now - gm.card_at > CARD_MS)
        gm.card_at = 0;
    if (gm.party_at && now - gm.party_at > PARTY_MS)
        gm.party_at = 0;
    if (set.mode == KM_GUESS) {
        uint32_t pool = 2u + gm.g_level;
        if (gm.g_state == GS_IDLE && (int32_t)(now - gm.g_at) >= 0) {
            if (!gm.g_again) {           /* a new note, not the one before */
                uint32_t t = GUESS_KEY[g_rand() % pool];
                while (t == gm.g_target)
                    t = GUESS_KEY[g_rand() % pool];
                gm.g_target = (uint8_t)t;
                gm.g_wrong = 0;
            }
            gm.g_again = 0;
            sing(gm.g_target, 1);
            gm.g_state = GS_SING;
            gm.g_at = now;
        } else if (gm.g_state == GS_SING && now - gm.g_at > 700u) {
            sing(gm.g_target, 0);
            gm.g_state = GS_WAIT;
        }
        if (lo >= 0 && gm.g_state != GS_IDLE) {
            if (gm.g_state == GS_SING)
                sing(gm.g_target, 0);
            if ((uint32_t)lo == gm.g_target) {   /* right: confetti, and the next one */
                gm.g_yes = now | 1u;
                gm.g_try = 0;
                game_win(now, 0);
                if (++gm.g_streak >= 3u && gm.g_level < 6u) {
                    gm.g_level++;
                    gm.g_streak = 0;
                }
                gm.g_at = now + 1700u;
            } else {                     /* not yet: the note again */
                gm.g_try = now | 1u;
                gm.g_yes = 0;
                gm.g_streak = 0;
                gm.g_wrong++;
                gm.g_again = 1;
                gm.g_at = now + 1100u;
            }
            gm.g_state = GS_IDLE;
        }
    } else if (set.mode == KM_FOLLOW) {
        if (gm.f_done && now - gm.f_done > 3000u) {   /* the song again from the start */
            gm.f_done = 0;
            gm.f_pos = 0;
        }
        if (lo >= 0 && !gm.f_done && (uint32_t)lo == song_key(gm.f_song, gm.f_pos)) {
            gm.f_pos++;
            if (song_key(gm.f_song, gm.f_pos) == 99u) {   /* the whole song */
                gm.f_done = now | 1u;
                game_win(now, 1);
            }
        }
    } else if (set.mode == KM_CHORDS) {
        uint32_t want;
        float pos = wt_beat_pos();
        if (gm.c_beat && pos >= 0.0f) {  /* with the beat: a bar a chord */
            uint32_t bar = (uint32_t)(pos * 0.25f) % LESSON_LEN;
            if (bar != gm.c_pos) {
                gm.c_pos = (uint8_t)bar;
                gm.c_ok = 0;
            }
        }
        want = lesson_chord(gm.c_lesson, gm.c_pos, 0, 0, 0);
        if (keys != gm.c_held) {         /* (a change of keys: the same chord twice needs a new press) */
            gm.c_held = keys;
            if (keys == want && !gm.c_ok) {   /* exactly its keys: YES */
                gm.c_yes = now | 1u;
                if (gm.c_beat) {
                    gm.c_ok = 1;
                } else {                 /* at the child's own pace: the next, a party at the end */
                    gm.c_pos = (uint8_t)((gm.c_pos + 1u) % LESSON_LEN);
                    if (!gm.c_pos)
                        game_win(now, 1);
                }
            }
        }
    } else if (set.mode == KM_COPY) {
        if (gm.m_state == MS_PAUSE && (int32_t)(now - gm.m_at) >= 0) {
            if (!gm.m_len) {             /* a new game: two notes */
                copy_extend();
                copy_extend();
            }
            gm.m_state = MS_SHOW;
            gm.m_i = 0;
            gm.m_on = 0;
            gm.m_at = now;
        } else if (gm.m_state == MS_SHOW) {
            if (!gm.m_on && (int32_t)(now - gm.m_at) >= 0) {
                if (gm.m_i < gm.m_len) {
                    sing(gm.m_seq[gm.m_i], 1);
                    gm.m_on = 1;
                    gm.m_at = now + 420u;
                } else {
                    gm.m_state = MS_WAIT;   /* the child's turn */
                    gm.m_pos = 0;
                }
            } else if (gm.m_on && (int32_t)(now - gm.m_at) >= 0) {
                sing(gm.m_seq[gm.m_i], 0);
                gm.m_on = 0;
                gm.m_i++;
                gm.m_at = now + 240u;
            }
        } else if (gm.m_state == MS_WAIT && lo >= 0) {
            if ((uint32_t)lo == gm.m_seq[gm.m_pos]) {
                if (++gm.m_pos >= gm.m_len) {   /* the whole pattern: a party, and a note more */
                    gm.m_yes = now | 1u;
                    gm.m_try = 0;
                    gm.m_wrong = 0;
                    game_win(now, gm.m_len >= COPY_MAX);
                    if (gm.m_len >= COPY_MAX) {   /* the longest: a star, and again from two */
                        gm.m_done = now | 1u;
                        gm.m_len = 0;
                        copy_again(now, 3200u);
                    } else {
                        copy_extend();
                        copy_again(now, 1900u);
                    }
                }
            } else {                     /* not that one: the friend plays it again */
                gm.m_try = now | 1u;
                gm.m_yes = gm.m_done = 0;
                if (++gm.m_wrong >= 3u && gm.m_len > 2u) {
                    gm.m_len--;
                    gm.m_wrong = 0;
                }
                copy_again(now, 1400u);
            }
        }
    }
}

static uint32_t game_lit(uint32_t now)  /* the keys a game lights */
{
    if (set.mode == KM_FOLLOW && !gm.f_done) {
        uint32_t k = song_key(gm.f_song, gm.f_pos);
        return k < NKEYS ? 1u << k : 0u;
    }
    if (set.mode == KM_GUESS && gm.g_wrong >= 2u && (now / 250u) & 1u)
        return 1u << gm.g_target;
    if (set.mode == KM_COPY && gm.m_state == MS_SHOW && gm.m_on)
        return 1u << gm.m_seq[gm.m_i];
    if (set.mode == KM_CHORDS) {
        float pos = wt_beat_pos();
        if (gm.c_beat && pos >= 0.0f && (pos - 4.0f * fm_floorf(pos * 0.25f)) >= 3.0f)   /* the bar's last beat: the next chord blinks */
            return (now / 150u) & 1u ? lesson_chord(gm.c_lesson, (gm.c_pos + 1u) % LESSON_LEN, 0, 0, 0) : 0u;
        return gm.c_ok ? 0u : lesson_chord(gm.c_lesson, gm.c_pos, 0, 0, 0);
    }
    return 0;
}

static uint32_t game_buttons(uint32_t now)   /* the buttons a game lights: SEQ where it picks, PLAY where it plays */
{
    uint32_t b = 0;
    if (set.mode == KM_FOLLOW || set.mode == KM_CHORDS)
        b |= 1u << B_SEQ;
    if (set.mode == KM_GUESS || set.mode == KM_COPY)
        b |= 1u << B_PLAY;
    if (set.mode == KM_CHORDS && (!gm.c_beat || (wt_beat_pos() - fm_floorf(wt_beat_pos())) < 0.5f))
        b |= 1u << B_PLAY;               /* (the beat on: PLAY blinks with it) */
    (void)now;
    return b;
}

/* the band's word in a game, into t; the picture: a friend's (the song's), else -1 for the mode's */
static int32_t game_word(char *t, uint32_t now)
{
    t[0] = 0;
    if (set.mode == KM_GUESS) {
        text_cat(t, gm.g_yes && now - gm.g_yes < 1300u ? "YES!" : gm.g_try && now - gm.g_try < 1500u ? "TRY AGAIN" : "?");
    } else if (set.mode == KM_COPY) {
        text_cat(t, gm.m_yes && now - gm.m_yes < 1500u ? (gm.m_done ? "STAR!" : "YES!")
                    : gm.m_try && now - gm.m_try < 1300u ? "TRY AGAIN"
                    : gm.m_state == MS_WAIT              ? "YOUR TURN"
                                                         : "LISTEN");
    } else if (set.mode == KM_CHORDS) {
        if (gm.c_yes && now - gm.c_yes < 700u)
            text_cat(t, "YES!");
        else
            lesson_chord(gm.c_lesson, gm.c_pos, 0, t, 24);
    } else if (set.mode == KM_FOLLOW) {
        uint32_t i;
        if (gm.f_done) {
            text_cat(t, "YAY!");
        } else {                         /* the next note's letter */
            text_cat(t, PC_NAME[(53u + song_key(gm.f_song, gm.f_pos)) % 12u]);
        }
        for (i = 0; i < CREW_N; i++) {
            const char *x = CREW[i].name, *y = SONGS[gm.f_song].pic;
            while (*x && *x == *y)
                x++, y++;
            if (!*x && !*y)
                return (int32_t)i;
        }
    }
    return -1;
}

/* over the landscape, a strip at a time (rows y0 .. y0+h-1, drawn in the screen's own rows): the card, the confetti */
static void card_line(int32_t y, const char *s, uint32_t n)
{
    kf_text((240 - kf_w(n, 2)) / 2, y, s, n, 2);
}

static void game_overlay(int32_t y0, int32_t h, uint32_t now)
{
    int32_t oy = cv_oy, a = cv_y0, b = cv_y1;
    cv_oy = -y0;                         /* (the strip's rows as the screen's) */
    cv_y0 = 0;
    cv_y1 = h;
    if (gm.party_at) {                   /* confetti: pieces falling, the rainbow's colours */
        static const uint32_t COL[6] = {0xFF4060u, 0xFF9A2Eu, 0xFFE040u, 0x50D070u, 0x40A0FFu, 0xB070F0u};
        uint32_t i, t = now - gm.party_at;
        for (i = 0; i < 36u; i++) {
            uint32_t hsh = (i + 1u) * 2654435761u;
            int32_t x = (int32_t)(hsh >> 8) % 236, sp = 120 + (int32_t)(hsh >> 20) % 160;
            int32_t y = -10 - (int32_t)((hsh >> 4) % 90u) + (int32_t)(t * (uint32_t)sp / 1000u);
            x += (int32_t)(fm_sin_turns((float)t * 0.0012f + (float)i * 0.37f) * 6.0f);
            if (y >= y0 - 6 && y < y0 + h)
                cv_rect(x, y, 5, 4 + (int32_t)(i & 1u) * 2, c565(COL[i % 6u]));
        }
    }
    if (gm.card_at && y0 < 196 && y0 + h > 88) {   /* the card: a box in the friend's colour, white edged */
        const char *s = MODE_CARD[set.mode];
        uint32_t lines = 1, i, n;
        int32_t top, ht;
        for (i = 0; s[i]; i++)
            lines += s[i] == '\n';
        ht = (int32_t)lines * 24 + 18;
        top = 142 - ht / 2;
        cv_rect(6, top, 228, ht, 0xFFFFu);
        cv_rect(10, top + 4, 220, ht - 8, c565(CREW[set.friend].rgb));
        for (i = 0; i < lines; i++) {
            for (n = 0; s[n] && s[n] != '\n'; n++)
                ;
            card_line(top + 13 + (int32_t)i * 24, s, n);
            s += n + (s[n] ? 1u : 0u);
        }
    }
    cv_oy = oy;
    cv_y0 = a;
    cv_y1 = b;
}

static int game_drawn(void) { return gm.card_at || gm.party_at; }
