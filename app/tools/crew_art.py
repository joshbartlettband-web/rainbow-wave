#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the crew, from Rainbow mode (tools/gen_kid_art.py in a felucca-rainbow checkout): every one of its
friends, the ones drawn after TV and film characters swapped for Rainbow mode's own original stand-ins (STAND_INS).

Writes, all committed (the release builder needs neither Rainbow mode nor PIL):

  crew_art.h       the pictures: 48 by 48, each with its own 16 colours (CREW_PAL, RGB565; index 0 see-through) and
                   two pixels a byte (CREW_PIX, the left one in the high four bits); and ALGORITHM's pictures, one for
                   each way the keys play (MODE_PAL, MODE_PIX: Rainbow mode's ICONS, in its order)
  dsp/crew_list.h  the crew in PRESET's order: each friend's name, its band's colour (the picture's commonest) and its
                   sound (dsp/crew.c's S_* recipes, chosen here after its sound in Rainbow mode)
  words.tsv        the names for the screen reader, added below the ones already there

Rainbow Wave's first fourteen keep their places (a saved friend stays the same), then Rainbow mode's own order, then
Rainbow Wave's own (own_friends.py):

  RAINBOW_DIR=../felucca-rainbow python3 app/tools/crew_art.py      (from the top)
"""
import os
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
if not os.environ.get("RAINBOW_DIR"):
    raise SystemExit("crew_art.py: set RAINBOW_DIR to a felucca-rainbow checkout (its tools/gen_kid_art.py has the art)")
ROOT = Path(os.environ["RAINBOW_DIR"]).resolve()
sys.path.insert(0, str(ROOT / "tools"))
import gen_kid_art as g  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
import own_friends  # noqa: E402

FIRST = ["DUCKY", "KITTY", "POM-POM", "WOBBLE", "STRETCH", "QUEEN BUTTERFLY", "PEACOCK", "AXOLOTL", "COOL DUCKY",
         "UNICORN", "APRIL", "FLYTRAP", "NIGHT LIGHT", "BOOMBOX"]

# each friend's sound: a recipe in dsp/crew.c, after its sound in Rainbow mode (firmware/src/kid.c, KID_SOUND)
SOUND = {
    "DUCKY": "S_DUCKY", "KITTY": "S_KITTY", "POM-POM": "S_POMPOM", "WOBBLE": "S_WOBBLE", "STRETCH": "S_STRETCH",
    "QUEEN BUTTERFLY": "S_QUEEN", "PEACOCK": "S_PEACOCK", "AXOLOTL": "S_AXOLOTL", "COOL DUCKY": "S_COOLDUCKY",
    "UNICORN": "S_UNICORN", "APRIL": "S_APRIL", "FLYTRAP": "S_FLYTRAP", "NIGHT LIGHT": "S_NIGHTLIGHT",
    "BOOMBOX": "S_BOOMBOX",
    "PINK DUCKY": "S_FLUTE", "GIRAFFE": "S_MARIMBA", "GOO": "S_WOWBASS", "GOOBERT": "S_SQUISH",
    "SPOTTY PUP": "S_PULSELEAD", "FUZZY": "S_VOXLEAD", "BIG BLUE": "S_FULLORGAN", "SCISSORS": "S_DRUMKIT",
    "GHOST": "S_CHOIR", "SPIDER": "S_SYNCLEAD", "BUTTERFLY": "S_BELL", "FROG": "S_SAY_GREEN", "ROBOT": "S_8BIT",
    "RAINBOW": "S_SAY_INDIGO", "PRINCESS DUCKY": "S_SAY_VIOLET", "FOX": "S_SAY_ORANGE", "CHICK": "S_SAY_YELLOW",
    "PUMPKIN": "S_GLITCH", "BUNNY": "S_PLUCK", "PANDA": "S_PAD", "PENGUIN": "S_WAVELEAD", "OWL": "S_WHISPER",
    "BEE": "S_SAY_B", "LADYBUG": "S_SAY_RED", "DINO": "S_ACID", "WHALE": "S_SAY_BLUE", "OCTOPUS": "S_SAY_EIGHT",
    "FISH": "S_FMPLUCK", "TURTLE": "S_HANDDRUM", "ICE CREAM": "S_RINGBELL", "CUPCAKE": "S_JAZZPERC",
    "ROCKET": "S_ARCADE", "STRAWBERRY": "S_PLUCK", "STAR": "S_CHIME", "T-REX": "S_GROWL", "BAT": "S_THEREMIN",
    "HORSE": "S_TWANG", "CACTUS": "S_TWANG", "VACUUM": "S_HOOVER", "ALIEN": "S_SWOOPSAWS", "BEAT BOT": "S_DRUMKIT",
    "TOY DRUM": "S_TOYDRUM", "BONGO": "S_BONGO", "MONKEY": "S_CYMBAL", "ELEPHANT": "S_BRASS", "RACE CAR": "S_SYNCLEAD",
    "JELLYFISH": "S_STRINGS", "BEAR": "S_SAWBASS", "SNOWMAN": "S_RINGBELL", "CRAB": "S_CLAV", "WOLF": "S_HOWL",
    "CAMEL": "S_SAWLEAD", "SCIENTIST": "S_ACID", "SUNFLOWER": "S_SOFTACID", "RAINBOW MOM": "S_RESO",
    "DRAGON DUCK": "S_DRAGON", "GREEN GRANNY": "S_CHORD_GOSPEL", "GREEN QUEEN": "S_STRINGS", "KING AXOLOTL": "S_FANFARE",
    "PIXIE": "S_TWINKLE", "MORNING GLORY": "S_WIND", "ALLEY CAT": "S_FATBASS", "LION CUB": "S_CHORD_ORGAN",
    "SQUIRREL": "S_WIRE", "GOLDENROD": "S_STRINGS", "PIANO PAL": "S_PIANO", "FLUTE BIRD": "S_FLUTE",
    "SAX CAT": "S_SAX", "COW": "S_DRONE", "PIG": "S_ORGAN", "SHEEP": "S_PWMSTRINGS", "SHARK": "S_FMBASS",
    "SEAHORSE": "S_GLASS", "STARFISH": "S_SAY_FIVE", "SNAIL": "S_SNAIL", "CATERPILLAR": "S_BOOP", "FIREFLY": "S_PING",
    "TRICERATOPS": "S_TUBA", "STEGOSAURUS": "S_RASPY", "PIZZA": "S_MARIMBA", "DONUT": "S_WIDEPAD",
    "BANANA": "S_BOING", "TRAIN": "S_CHUG", "FIRE TRUCK": "S_SIREN", "SCHOOL BUS": "S_TOMS",
    "HELICOPTER": "S_WHOOSH", "HOT DOG": "S_KAZOO", "GOLD DUCKY": "S_ROCKORGAN",
    "OFFICE DAD": "S_ELEVATOR", "BAGPIPE": "S_BAGPIPE", "SKATEBOARD": "S_GRIND", "SILLY GOOSE": "S_HONK",
    "COOL SUN": "S_SUNNY",                                                # (Rainbow Wave's own: own_friends.py)
}
SPOKEN = {"POM-POM": "pom pom", "T-REX": "t rex"}
BAND = {"DUCKY": 0xFFD82E, "KITTY": 0xFF9CC8, "POM-POM": 0xFF6EB4, "WOBBLE": 0x50C85A, "STRETCH": 0xFF8C1E,
        "QUEEN BUTTERFLY": 0x3CB4DC, "PEACOCK": 0x2EB8A6, "AXOLOTL": 0xFF9CB8, "COOL DUCKY": 0x3880F4,
        "UNICORN": 0xC88CFF, "APRIL": 0xC88C50, "FLYTRAP": 0x8CDC3C, "NIGHT LIGHT": 0x9658E2,
        "BOOMBOX": 0xEC3440,                                               # (the first fourteen's own, chosen by hand)
        "SKATEBOARD": 0x9658E2, "SILLY GOOSE": 0xFF8424}                   # (and where the commonest is the outline)
KEY = 0xF81F                                                               # see-through


def rgb565(r, gr, b):
    v = (r >> 3) << 11 | (gr >> 2) << 5 | b >> 3
    return 0xF81E if v == KEY else v                                       # (a real magenta stays visible)


def crew():
    """[(name, picture function)] in PRESET's order, the look-alikes swapped for their stand-ins"""
    out = []
    for name, f in g.FRIENDS:
        if name in g.STAND_INS:
            name, f = g.STAND_INS[name]
        out.append((name, f))
    art = dict(out)
    rest = [(n, f) for n, f in out if n not in FIRST]
    return [(n, art[n]) for n in FIRST] + rest + own_friends.own_icons(g)   # (then Rainbow Wave's own)


def pack(im):
    """a 48 by 48 picture: its palette (index 0 see-through) and its pixels, two a byte"""
    px = [rgb565(r, gr, b) if a >= 128 else KEY for r, gr, b, a in (im.getpixel((x, y)) for y in range(48) for x in range(48))]
    counts = {}
    for v in px:
        if v != KEY:
            counts[v] = counts.get(v, 0) + 1
    pal = [KEY] + sorted(counts, key=lambda v: -counts[v])[:15]

    def near(v):
        if v in pal:
            return pal.index(v)
        r, gg, b = v >> 11, v >> 5 & 63, v & 31
        return min(range(1, len(pal)), key=lambda i: (r - (pal[i] >> 11)) ** 2 + ((gg - (pal[i] >> 5 & 63)) // 2) ** 2 + (b - (pal[i] & 31)) ** 2)
    idx = [near(v) for v in px]
    return pal + [0] * (16 - len(pal)), bytes(idx[i] << 4 | idx[i + 1] for i in range(0, 48 * 48, 2))


def icon_echo():                        # ECHO BEAT: a drum, and its beat coming back as rings
    p = g.Pic()
    for r, c in ((22, "lpurple"), (18, "purple")):          # the echo: rings behind it
        p.ell(24, 24, r, r, c)
    p.ell(24, 24, 15, 15, "dpurple")
    p.rect(11, 22, 37, 38, "red")                            # the drum: its side
    for x in (14, 20, 26, 32):                               # its laces
        p.line([(x, 23), (x + 4, 37)], "cream", 1)
    p.ell(24, 38, 13, 4, "dred")
    p.ell(24, 22, 13, 5, "cream")                            # its head
    p.line([(8, 6), (21, 20)], "tan", 2)                     # two sticks
    p.line([(40, 6), (28, 20)], "tan", 2)
    p.ell(8, 6, 2, 2, "dtan"); p.ell(40, 6, 2, 2, "dtan")
    return p.done()


def icon_hilo():                        # HIGH OR LOW: a note going up, a note going down
    p = g.Pic()
    p.poly([(12, 2), (22, 15), (16, 15), (16, 24), (8, 24), (8, 15), (2, 15)], "green")
    p.poly([(35, 45), (45, 32), (39, 32), (39, 23), (31, 23), (31, 32), (25, 32)], "orange")
    def note(x, y, c):
        p.ell(x, y, 4, 3, c); p.rect(x + 3, y - 10, x + 4, y, c); p.rect(x + 3, y - 10, x + 8, y - 9, c)
    note(30, 14, "blue")
    note(10, 40, "purple")
    return p.done()


QUESTION = ("..XXXX..",              # the "?": a curve over to the right, down into the stem, the dot apart; a cell is
            ".XXXXXX.",              # 2 by 2 pixels (Rainbow mode's was a ring with a notch, which read as a lollipop)
            "XX....XX",
            "XX....XX",
            "......XX",
            ".....XX.",
            "....XX..",
            "...XX...",
            "...XX...",
            "........",
            "...XX...",
            "...XX...")


def icon_guess():                       # GUESS: a speech bubble, a note and a question (Rainbow mode's, the "?" redrawn)
    p = g.Pic()
    p.ell(24, 20, 21, 17, "white")
    p.poly([(12, 32), (20, 34), (8, 44)], "white")               # its tail
    p.ell(14, 26, 4, 3, "blue"); p.rect(17, 10, 18, 26, "blue"); p.rect(17, 10, 23, 12, "blue")   # a note
    for y, row in enumerate(QUESTION):
        for x, c in enumerate(row):
            if c == "X":
                p.rect(26 + 2 * x, 7 + 2 * y, 27 + 2 * x, 8 + 2 * y, "orange")
    return p.done()


def icon_loop():                        # LOOP: a ring of rainbow going round, an arrow at its end, a red record dot
    p = g.Pic()
    cols = ["red", "orange", "yellow", "green", "blue", "purple"]
    for i, c in enumerate(cols):                            # the ring, a colour every sixty degrees, from the top
        p.pie(24, 25, 20, -90 + 60 * i, -30 + 60 * i - (14 if i == 5 else 0), c)
    p.ell(24, 25, 12, 12, None)                             # its hole
    p.poly([(17, 1), (26, 5), (17, 10)], "purple")          # the arrow, carrying round to the start
    p.ell(24, 25, 7, 7, "dred")                             # the record dot
    p.ell(23, 24, 6, 6, "red")
    p.rect(20, 21, 21, 22, "white")
    return p.done()


EXTRA_ICONS = [icon_echo, icon_hilo]    # ALGORITHM's pictures after Rainbow mode's: Rainbow Wave's own games


def main():
    friends = crew()
    pix, pals, rows = [], [], []
    for name, f in friends:
        im = f().im.convert("RGBA")
        assert im.size == (48, 48), name
        px = [rgb565(r, gr, b) if a >= 128 else KEY for r, gr, b, a in (im.getpixel((x, y)) for y in range(48) for x in range(48))]
        counts = {}
        for v in px:
            if v != KEY:
                counts[v] = counts.get(v, 0) + 1
        pal = [KEY] + sorted(counts, key=lambda v: -counts[v])[:15]
        if len(counts) > 15:
            print(f"  {name}: {len(counts)} colours, the rarest {len(counts) - 15} to the nearest")

        def near(v):
            if v in pal:
                return pal.index(v)
            r, gg, b = v >> 11, v >> 5 & 63, v & 31
            return min(range(1, len(pal)), key=lambda i: (r - (pal[i] >> 11)) ** 2 + ((gg - (pal[i] >> 5 & 63)) // 2) ** 2 + (b - (pal[i] & 31)) ** 2)
        idx = [near(v) for v in px]
        pix.append(bytes(idx[i] << 4 | idx[i + 1] for i in range(0, 48 * 48, 2)))
        pals.append(pal + [0] * (16 - len(pal)))
        # the band's colour: the commonest colour that is neither the outline's nor nearly black or white
        best = next((v for v in sorted(counts, key=lambda v: -counts[v])
                     if 60 < ((v >> 11) * 8 + (v >> 5 & 63) * 4 + (v & 31) * 8) < 640), pal[1])
        rgb = BAND.get(name, ((best >> 11) * 255 // 31) << 16 | ((best >> 5 & 63) * 255 // 63) << 8 | (best & 31) * 255 // 31)
        if name not in SOUND:
            raise SystemExit(f"crew_art.py: {name} has no sound in SOUND")
        rows.append(f'    F("{name}", 0x{rgb:06X}u, {SOUND[name]}),')
    n = len(friends)
    h = ["/* Made by tools/crew_art.py from Rainbow mode's tools/gen_kid_art.py: do not edit. The crew's pictures: 48 by",
         " * 48, each with its own 16 colours (CREW_PAL, RGB565, index 0 see-through) and two pixels a byte (CREW_PIX, the",
         " * left one in the high four bits). */", "#pragma once", "#include <stdint.h>", "#define CREW_ART_W 48",
         f"static const uint16_t CREW_PAL[{n}][16] = {{"]
    for (name, _), pal in zip(friends, pals):
        h.append("    {" + ",".join(f"0x{v:04X}" for v in pal) + "},   /* " + name + " */")
    h.append("};")
    h.append(f"static const uint8_t CREW_PIX[{n}][48 * 48 / 2] = {{")
    for (name, _), p in zip(friends, pix):
        h.append(f"    {{ /* {name} */")
        for i in range(0, len(p), 48):
            h.append("        " + ",".join(str(b) for b in p[i:i + 48]) + ",")
        h.append("    },")
    h.append("};")
    icons = [icon_guess if f is g.icon_guess else f for f in g.ICONS] + EXTRA_ICONS   # (ours where redrawn)
    icons.insert(4, icon_loop)                                    # (LOOP: after the four ways to play, before the games)
    modes = [pack(f().im.convert("RGBA")) for f in icons]        # ALGORITHM's pictures
    h.append(f"/* ALGORITHM's pictures, one for each way the keys play (Rainbow mode's ICONS, in its order, then ours) */")
    h.append(f"static const uint16_t MODE_PAL[{len(modes)}][16] = {{")
    for pal, _ in modes:
        h.append("    {" + ",".join(f"0x{v:04X}" for v in pal) + "},")
    h.append("};")
    h.append(f"static const uint8_t MODE_PIX[{len(modes)}][48 * 48 / 2] = {{")
    for (_, px), f in zip(modes, icons):
        h.append(f"    {{ /* {f.__name__} */")
        for i in range(0, len(px), 48):
            h.append("        " + ",".join(str(b) for b in px[i:i + 48]) + ",")
        h.append("    },")
    h.append("};")
    (APP / "crew_art.h").write_text("\n".join(h) + "\n", encoding="utf-8")
    (APP / "dsp" / "crew_list.h").write_text(
        "/* Made by tools/crew_art.py: do not edit. The crew in PRESET's order: F(name, the band's colour, sound) */\n"
        f"#define CREW_LIST_N {n}u\n#define CREW_LIST \\\n" + " \\\n".join(rows) + "\n", encoding="utf-8")
    words = (APP / "words.tsv").read_text(encoding="utf-8").splitlines()
    have = {w.split("\t")[0] for w in words if "\t" in w}
    add = [f"{name}\t{SPOKEN.get(name, name.lower())}" for name, _ in friends if name not in have]
    if add:
        at = max(i for i, w in enumerate(words) if w.split("\t")[0] in {nm for nm, _ in friends}) + 1
        words[at:at] = add
        (APP / "words.tsv").write_text("\n".join(words) + "\n", encoding="utf-8")
    print(f"crew_art.h, dsp/crew_list.h: {n} friends; words.tsv: {len(add)} names added")


if __name__ == "__main__":
    main()
