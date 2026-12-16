#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Rainbow Wave: the beats (HOME + PRESET), written out as app/dsp/grooves.h for wt.c.

Each beat is four bars of sixteen steps: bars 1 to 3 play its pattern, bar 4 its fill (the pattern with a turn at the
end, unless the beat gives its own). Drum lanes: kick, snare, clap, hat (x closed, o open, r a roll of two, t of
three), rim. The bass is one bar's rhythm, written in A minor (MIDI notes; 0 a rest, 1 holds; 2 the bar's root, for
CHORDS' LOFI), moved along the white keys a bar at a time by the beat's progression (steps up or down the scale: 0, -2,
-5, -1 is Am, F, C, G), so every bass note is a white key and anything played on the keys fits. is808: the bass is an
808 that drops into its note and rings. Run it after changing a beat:

    python3 app/tools/grooves.py
"""
from pathlib import Path

APP = Path(__file__).resolve().parents[1]

AM_F_C_G, AM_G_F_G, AM_AM_F_G, AM_C_G_F, C_AM_F_G, ONE = (0, -2, -5, -1), (0, -1, -2, -1), (0, 0, -2, -1), \
    (0, 2, -1, -2), (2, 0, -2, -1), (0, 0, 0, 0)

# name, BPM, swing (hundredths of a step), swing by eighths, 808, kick, snare, clap, hat, rim, bass, progression, fill
G = [
    # LOFI: CHORDS' own (its bass on each bar's root: wt_beat_roots)
    ("LOFI", 78, 36, 1, 0, "x.....x.........", "....x.......x...", None, "x.x.x.x.x.x.x.x.", None,
     [2] + [1] * 15, ONE, {}),
    # the first set: dance, rap, hip hop and breaks
    ("BOOM BAP", 90, 14, 0, 0, "x.....x...x.x...", "....x.......x...", None, "x.x.x.x.x.x.x.o.", None,
     [45, 0, 0, 0, 0, 0, 45, 0, 0, 0, 52, 0, 55, 0, 0, 0], AM_G_F_G, {"snare": "....x.......x.xx"}),
    ("TRAP", 140, 0, 0, 1, "x......x..x.....", "........x.......", "........x.......", "x.x.x.xrx.x.x.t.", None,
     [45, 1, 1, 1, 1, 1, 1, 48, 1, 1, 52, 1, 1, 1, 1, 1], AM_F_C_G, {"hat": "x.x.xrxrx.t.trtr"}),
    ("HOUSE", 124, 0, 0, 0, "x...x...x...x...", None, "....x.......x...", "x.o.x.o.x.o.x.o.", None,
     [0, 0, 45, 0, 0, 0, 45, 0, 0, 0, 48, 0, 0, 0, 52, 0], AM_F_C_G, {"clap": "....x.......x.xx"}),
    ("BREAKS", 132, 6, 0, 0, "x.x.......xx....", "....x..x.x..x..x", None, "x.x.x.x.x.x.x.x.", None,
     [45, 0, 0, 0, 0, 0, 0, 45, 0, 0, 52, 0, 0, 0, 48, 0], AM_G_F_G, {"snare": "....x..x.x..xxxx"}),
    ("SLIDE", 142, 0, 0, 1, "x......x..x...x.", "........x.....x.", None, "x..x..x.x..x.t.x", None,
     [52, 1, 1, 1, 1, 1, 50, 1, 1, 1, 48, 1, 1, 1, 45, 1], AM_AM_F_G, {}),
    ("DEMBOW", 96, 0, 0, 0, "x...x...x...x...", "...x..x....x..x.", None, "x.x.x.x.x.x.x.x.", None,
     [45, 0, 0, 45, 0, 0, 45, 0, 52, 0, 0, 52, 0, 0, 52, 0], AM_F_C_G, {}),
    ("DRUM AND BASS", 172, 0, 0, 0, "x.........x.....", "....x.......x...", None, "x.x.x.x.x.x.x.xx",
     "...x.......x....", [45, 1, 1, 1, 1, 1, 1, 1, 48, 1, 1, 1, 52, 1, 50, 1], AM_F_C_G,
     {"snare": "....x..x..x.xxxx"}),
    ("AFROBEATS", 104, 8, 0, 0, "x.....x.x.....x.", None, "....x.......x...", "x.xxx.xxx.xxx.x.",
     "...x..x....x..x.", [45, 0, 0, 45, 0, 0, 0, 0, 43, 0, 0, 43, 0, 0, 40, 0], AM_C_G_F, {}),
    ("JERSEY CLUB", 140, 0, 0, 0, "x..x..x.x..x..x.", None, "....x.......x...", "x.x.x.x.x.x.x.x.", None,
     [45, 0, 0, 45, 0, 0, 45, 0, 52, 0, 0, 52, 0, 0, 55, 0], AM_F_C_G, {"kick": "x..x..x.x.xxxxxx"}),
    ("GARAGE", 132, 12, 0, 0, "x.........x.....", "....x.......x...", None, "..o...o...o...o.", "...x..x..x....x.",
     [45, 0, 0, 0, 0, 0, 45, 0, 0, 0, 43, 0, 0, 0, 40, 0], C_AM_F_G, {}),
    ("AMAPIANO", 112, 4, 0, 1, "x...x...x...x...", None, "....x.......x...", "x.xxx.xxx.xxx.xx",
     "...x..x....x.x..", [45, 0, 0, 48, 0, 0, 52, 0, 0, 0, 50, 0, 48, 0, 0, 0], AM_F_C_G, {}),
    ("BAILE FUNK", 130, 0, 0, 1, "x..x...x..x.x...", None, "...x..x....x..x.", None, None,
     [45, 0, 0, 45, 0, 0, 0, 45, 0, 0, 45, 0, 45, 0, 0, 0], AM_G_F_G, {"clap": "...x..x....xxxxx"}),
    ("DANCEHALL", 100, 6, 0, 0, "x..x....x..x....", "......x.......x.", None, "x.x.x.x.x.x.x.x.", "..x...x...x...x.",
     [52, 0, 0, 52, 0, 0, 0, 0, 50, 0, 0, 50, 0, 0, 0, 0], AM_F_C_G, {}),
    ("NEW JACK", 104, 25, 0, 0, "x..x..x...x..x..", "....x.......x...", "....x.......x...", "x.x.x.x.x.x.x.x.", None,
     [45, 0, 0, 45, 0, 0, 50, 0, 52, 0, 0, 48, 0, 0, 47, 0], AM_F_C_G, {}),
    # the second set
    ("PHONK", 130, 0, 0, 1, "x.....x...x.....", "....x.......x...", None, "x.x.x.x.x.x.x.x.", "x.xx.xx.x.xx.xx.",
     [45, 1, 1, 1, 1, 1, 45, 1, 1, 1, 52, 1, 1, 1, 1, 1], AM_AM_F_G, {}),
    ("CHILLHOP", 82, 28, 0, 0, "x.......x.x.....", "....x.......x...", None, "x.x.x.x.x.x.x.x.", "...........x....",
     [45, 1, 1, 1, 0, 0, 0, 0, 48, 1, 1, 1, 0, 0, 0, 0], C_AM_F_G, {}),
    ("FOOTWORK", 160, 0, 0, 1, "x..x..x...x..x..", "....x.......x...", None, "xrx.xrx.xrx.xrx.", None,
     [45, 0, 0, 45, 0, 0, 45, 0, 0, 0, 45, 0, 0, 45, 0, 0], AM_G_F_G, {"kick": "x..x..x..x..xxxx"}),
    ("TECHNO", 128, 0, 0, 0, "x...x...x...x...", None, "....x.......x...", "..o...o...o...o.", "x.x.x.x.x.x.x.x.",
     [45, 0, 45, 0, 45, 0, 45, 0, 45, 0, 45, 0, 45, 0, 45, 0], AM_AM_F_G, {}),
    ("MOOMBAHTON", 108, 0, 0, 0, "x...x...x...x...", "...x..x....x..x.", None, "x.x.x.x.x.x.x.x.", None,
     [45, 0, 0, 45, 0, 0, 48, 0, 0, 0, 48, 0, 52, 0, 50, 0], AM_F_C_G, {}),
    ("GO GO", 96, 20, 0, 0, "x..x....x.x.....", "....x.......x...", None, "x.x.x.x.x.x.x.x.", "x..x..x...x.x...",
     [45, 0, 0, 45, 0, 0, 52, 0, 0, 0, 50, 0, 48, 0, 0, 0], AM_G_F_G, {}),
    ("BOUNCE", 102, 0, 0, 0, "x..x..x.x.....x.", "....x.......x...", "....x.......x...", "x.x.x.x.x.x.x.x.", None,
     [45, 0, 0, 45, 0, 0, 0, 0, 52, 0, 0, 0, 55, 0, 0, 0], AM_F_C_G, {}),
    ("ELECTRO", 125, 0, 0, 1, "x.....x...x.....", "....x.......x...", "....x.......x...", "xxxxxxxxxxxxxxxx", None,
     [45, 0, 0, 45, 0, 0, 52, 0, 0, 52, 0, 0, 50, 0, 48, 0], AM_C_G_F, {"snare": "....x.......xxxx"}),
    ("BIG BEAT", 130, 0, 0, 0, "x.....x.x.x.....", "....x.......x...", None, "o.x.o.x.o.x.o.x.", None,
     [45, 0, 0, 45, 0, 0, 45, 0, 48, 0, 0, 48, 0, 0, 50, 0], AM_G_F_G, {"snare": "....x..x.xx.xxxx"}),
    ("LATIN TRAP", 90, 0, 0, 1, "x..x...x..x.....", "...x..x....x..x.", None, "x.x.x.xrx.x.x.t.", None,
     [45, 1, 1, 1, 1, 1, 1, 48, 1, 1, 52, 1, 1, 1, 1, 1], AM_F_C_G, {}),
]

LANES = ("kick", "snare", "clap", "hat", "rim")
WHITE = [0, 2, 4, 5, 7, 9, 11]


def shift(note, deg):
    """a white key moved deg steps along the white keys"""
    if note < 3:
        return note
    o, pc = divmod(note, 12)
    i = WHITE.index(pc) + deg
    o += i // 7
    return o * 12 + WHITE[i % 7]


def fill(name, lane, bar):
    """bar 4's lane: the beat's own, or the pattern with a turn on its last four steps"""
    if lane == "snare" and bar and name != "LOFI":
        return bar[:12] + "x.xx"
    if lane == "kick" and bar:
        return bar[:12] + "x..."
    return bar


def main():
    out = ["/* Made by tools/grooves.py: do not edit. The beats, four bars of sixteen steps: each lane bars 1 to 3 then",
           " * bar 4 (32 characters); the bass written out for all four bars (64 steps, on the white keys) */",
           "static const groove_t GROOVE[] = {"]
    for name, bpm, swing, by8, is808, *lanes_bass in G:
        lanes, bass, prog, own = lanes_bass[:5], lanes_bass[5], lanes_bass[6], lanes_bass[7]
        cells = []
        for ln, bar in zip(LANES, lanes):
            b4 = own.get(ln, fill(name, ln, bar))
            if bar is None and b4 is None:
                cells.append("0")
                continue
            a, b = bar or "." * 16, b4 or "." * 16
            assert len(a) == 16 and len(b) == 16, (name, ln)
            cells.append(f'"{a}{b}"')
        b64 = [shift(n, prog[k]) for k in range(4) for n in bass]
        for n in b64:
            assert n < 3 or n % 12 in WHITE, (name, n)
        out.append(f'    {{"{name}", {bpm}, {swing}, {by8}, {is808}, {", ".join(cells)},')
        out.append("     {" + ", ".join(str(n) for n in b64) + "}},")
    out.append("};")
    (APP / "dsp" / "grooves.h").write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"dsp/grooves.h: {len(G)} beats")


if __name__ == "__main__":
    main()
